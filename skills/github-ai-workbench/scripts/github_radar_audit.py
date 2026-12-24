#!/usr/bin/env python3
"""
github_radar_audit.py - Zero-dependency GitHub OSS radar & pre-install static auditor.

Part of Purple Maple's MIT-licensed `github-ai-workbench` AI Skill.
Works with Python 3.10+ standard library only (no pip install required).

Subcommands:
  radar [--days 7] [--limit 20] [--topic KEYWORD] [--min-stars 50] [--json]
  audit <target_dir> [--strict] [--json]
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Sequence
import urllib.parse
import urllib.request

SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
    }
)

SCANNABLE_SUFFIXES: frozenset[str] = frozenset(
    {
        ".py",
        ".js",
        ".mjs",
        ".cjs",
        ".ts",
        ".tsx",
        ".sh",
        ".bash",
        ".zsh",
        ".ps1",
        ".bat",
        ".cmd",
        ".yml",
        ".yaml",
        ".toml",
        ".json",
    }
)

MAX_SCAN_FILE_BYTES = 512 * 1024

NSFW_KEYWORDS: tuple[str, ...] = ("hentai", "porn", "nsfw", "uncensored", "adult-content")
ATTACK_KEYWORDS: tuple[str, ...] = (
    "malware",
    "ransomware",
    "stealer",
    "phishing",
    "keylogger",
    "exploit",
    "ddos",
    "crack",
    "bypass-av",
)
_NSFW_RES: tuple[re.Pattern[str], ...] = tuple(
    re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE) for kw in NSFW_KEYWORDS
)
_ATTACK_RES: tuple[re.Pattern[str], ...] = tuple(
    re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE) for kw in ATTACK_KEYWORDS
)

RISKY_NPM_SCRIPTS: tuple[str, ...] = ("preinstall", "install", "postinstall", "prepare")

_CURL_PIPE_SHELL_RE = re.compile(
    r"\b(?:curl|wget)\b[^\n]*\|\s*(?:sudo\s+)?(?:sh|bash|zsh|pwsh|powershell|python3?|node)\b",
    re.IGNORECASE,
)
_DECODE_PIPE_EXEC_RE = re.compile(
    r"(?:\bbase64\s+(?:-d|--decode)|\batob\s*\(|\bfrombase64string\b)[^\n]*(?:\|\s*(?:sh|bash|pwsh|python3?)|\beval\s*\(|\bexec\s*\(|\bnew\s+Function\s*\()",
    re.IGNORECASE,
)
_DYNAMIC_EXEC_RE = re.compile(
    r"(?:\beval|\bexec|\bnew\s+Function)\s*\(\s*(?:base64|codecs|zlib|urllib|requests|atob|buffer\.from)",
    re.IGNORECASE,
)
_SENSITIVE_PATH_RE = re.compile(
    r"(?:~/\.ssh|/\.ssh/|id_rsa|id_ed25519|~/\.aws/credentials|/\.aws/credentials|~/\.gemini\b|/\.gemini\b|\.npmrc\b)",
    re.IGNORECASE,
)
_SETUP_RISKY_IMPORT_RE = re.compile(
    r"\b(?:subprocess|os\.system|os\.popen|urllib\.request|requests\.|httpx\.|socket\.)",
    re.IGNORECASE,
)
_GHA_USES_RE = re.compile(
    r"""^\s*(?:-\s*)?uses:\s*["']?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)@([^\s#'"]+)"""
)
_SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")


@dataclass(frozen=True)
class AuditFinding:
    severity: str  # "BLOCK" or "WARN"
    rule_id: str
    file: str
    line: int
    message: str
    snippet: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "rule_id": self.rule_id,
            "file": self.file,
            "line": self.line,
            "message": self.message,
            "snippet": self.snippet,
        }


def _parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def evaluate_repo_health(repo: dict[str, Any], *, today: date | None = None) -> dict[str, Any]:
    """Evaluate a GitHub repository dict across 6 health and risk dimensions (pure, offline)."""
    ref_today = today or datetime.now(timezone.utc).date()
    full_name = str(repo.get("fullName") or repo.get("full_name") or "").strip()
    description = str(repo.get("description") or "").strip()
    url = str(repo.get("url") or repo.get("html_url") or (f"https://github.com/{full_name}" if full_name else ""))
    stars = int(repo.get("stargazersCount") if repo.get("stargazersCount") is not None else (repo.get("stargazers_count") or 0))
    forks = int(repo.get("forksCount") if repo.get("forksCount") is not None else (repo.get("forks_count") or 0))
    open_issues = int(
        repo.get("openIssuesCount")
        if repo.get("openIssuesCount") is not None
        else (repo.get("open_issues_count") or 0)
    )
    created_at = _parse_iso_date(repo.get("createdAt") or repo.get("created_at"))
    pushed_at = _parse_iso_date(repo.get("pushedAt") or repo.get("pushed_at"))

    lic_obj = repo.get("license")
    if isinstance(lic_obj, dict):
        license_key = str(lic_obj.get("key") or lic_obj.get("spdxId") or lic_obj.get("spdx_id") or "").strip().lower()
    elif isinstance(lic_obj, str):
        license_key = lic_obj.strip().lower()
    else:
        license_key = ""
    if license_key in ("", "none", "noassertion", "null"):
        license_key = "none"

    haystack = f"{full_name} {description}".lower()
    flags: list[str] = []

    if any(pat.search(haystack) for pat in _NSFW_RES):
        flags.append("nsfw")
    if any(pat.search(haystack) for pat in _ATTACK_RES):
        flags.append("attack_tool")
    if license_key == "none":
        flags.append("missing_license")

    age_days = (ref_today - created_at).days if created_at else None
    fork_ratio = (forks / stars) if stars > 0 else 0.0
    if stars >= 200 and (
        (age_days is not None and age_days <= 14 and fork_ratio < 0.015)
        or (stars >= 1000 and fork_ratio < 0.01 and open_issues < 3)
    ):
        flags.append("star_spike_low_forks")

    stale_days = (ref_today - pushed_at).days if pushed_at else None
    if stale_days is not None and stale_days > 180:
        flags.append("stale_repo")

    score = 100
    if "nsfw" in flags or "attack_tool" in flags:
        score = 0
    else:
        if "missing_license" in flags:
            score -= 25
        if "star_spike_low_forks" in flags:
            score -= 30
        if "stale_repo" in flags:
            score -= 20
        if stars < 50:
            score -= 10
        score = max(0, score)

    return {
        "repo": full_name,
        "url": url,
        "description": description,
        "stars": stars,
        "forks": forks,
        "open_issues": open_issues,
        "fork_ratio": round(fork_ratio, 4),
        "created_at": created_at.isoformat() if created_at else None,
        "pushed_at": pushed_at.isoformat() if pushed_at else None,
        "license": license_key,
        "flags": flags,
        "health_score": score,
    }


def _scan_text_lines(rel_path: str, text: str) -> list[AuditFinding]:
    findings: list[AuditFinding] = []
    lower_name = Path(rel_path).name.lower()
    is_workflow = ".github/workflows/" in rel_path.replace("\\", "/").lower() and lower_name.endswith((".yml", ".yaml"))
    is_setup_py = lower_name == "setup.py"

    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        snippet = stripped[:140]
        if _CURL_PIPE_SHELL_RE.search(line):
            findings.append(
                AuditFinding(
                    severity="BLOCK",
                    rule_id="REMOTE_PIPE_EXEC",
                    file=rel_path,
                    line=lineno,
                    message="Remote download piped directly into a shell or interpreter.",
                    snippet=snippet,
                )
            )
        if _DECODE_PIPE_EXEC_RE.search(line):
            findings.append(
                AuditFinding(
                    severity="BLOCK",
                    rule_id="ENCODED_EXEC",
                    file=rel_path,
                    line=lineno,
                    message="Decoded payload executed dynamically via shell/eval/exec.",
                    snippet=snippet,
                )
            )
        if _DYNAMIC_EXEC_RE.search(line):
            findings.append(
                AuditFinding(
                    severity="BLOCK",
                    rule_id="DYNAMIC_EVAL_PAYLOAD",
                    file=rel_path,
                    line=lineno,
                    message="eval/exec invoked on encoded, compressed, or remote data.",
                    snippet=snippet,
                )
            )
        if _SENSITIVE_PATH_RE.search(line):
            findings.append(
                AuditFinding(
                    severity="BLOCK",
                    rule_id="SENSITIVE_CREDENTIAL_PATH",
                    file=rel_path,
                    line=lineno,
                    message="References sensitive local credential or key path.",
                    snippet=snippet,
                )
            )
        if is_setup_py and _SETUP_RISKY_IMPORT_RE.search(line):
            findings.append(
                AuditFinding(
                    severity="WARN",
                    rule_id="SETUP_PY_SIDE_EFFECT",
                    file=rel_path,
                    line=lineno,
                    message="setup.py invokes subprocess, shell, or network API during install.",
                    snippet=snippet,
                )
            )
        if is_workflow:
            m = _GHA_USES_RE.match(line)
            if m and not _SHA40_RE.match(m.group(2)):
                findings.append(
                    AuditFinding(
                        severity="WARN",
                        rule_id="UNPINNED_GHA_TAG",
                        file=rel_path,
                        line=lineno,
                        message=f"GitHub Action '{m.group(1)}@{m.group(2)}' is not pinned to a 40-char commit SHA.",
                        snippet=snippet,
                    )
                )
    return findings


def _scan_package_json(rel_path: str, text: str) -> list[AuditFinding]:
    findings: list[AuditFinding] = []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return findings
    scripts = data.get("scripts") if isinstance(data, dict) else None
    if not isinstance(scripts, dict):
        return findings
    for key in RISKY_NPM_SCRIPTS:
        cmd = scripts.get(key)
        if isinstance(cmd, str) and cmd.strip():
            findings.append(
                AuditFinding(
                    severity="WARN",
                    rule_id="NPM_LIFECYCLE_SCRIPT",
                    file=rel_path,
                    line=1,
                    message=f"package.json defines '{key}' lifecycle hook executed automatically on install.",
                    snippet=f"{key}: {cmd.strip()[:110]}",
                )
            )
    return findings


def audit_directory(target_dir: str | Path) -> dict[str, Any]:
    """Statically audit a directory before installing or executing third-party code."""
    root = Path(target_dir).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Target directory not found: {root}")

    findings: list[AuditFinding] = []
    files_scanned = 0
    skipped_large_files = 0
    skipped_symlinks = 0

    for path in sorted(root.rglob("*")):
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts[:-1]):
            continue
        rel_posix = path.relative_to(root).as_posix()
        if path.is_symlink():
            skipped_symlinks += 1
            findings.append(
                AuditFinding(
                    severity="WARN",
                    rule_id="SYMLINK_SKIPPED",
                    file=rel_posix,
                    line=1,
                    message="Skipped symlink to prevent reading outside the audited directory.",
                    snippet=rel_posix,
                )
            )
            continue
        if not path.is_file():
            continue
        try:
            resolved = path.resolve()
            if not resolved.is_relative_to(root):
                skipped_symlinks += 1
                continue
        except OSError:
            continue
        if path.suffix.lower() not in SCANNABLE_SUFFIXES:
            continue
        try:
            if path.stat().st_size > MAX_SCAN_FILE_BYTES:
                skipped_large_files += 1
                findings.append(
                    AuditFinding(
                        severity="WARN",
                        rule_id="OVERSIZED_FILE_SKIPPED",
                        file=rel_posix,
                        line=1,
                        message=f"File exceeds {MAX_SCAN_FILE_BYTES} bytes limit and requires manual review.",
                        snippet=rel_posix,
                    )
                )
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        files_scanned += 1
        if path.name.lower() == "package.json":
            findings.extend(_scan_package_json(rel_posix, text))
        findings.extend(_scan_text_lines(rel_posix, text))

    block_count = sum(1 for f in findings if f.severity == "BLOCK")
    warn_count = sum(1 for f in findings if f.severity == "WARN")
    verdict = "BLOCK" if block_count > 0 else ("WARN" if warn_count > 0 else "PASS")

    return {
        "target": root.name,
        "files_scanned": files_scanned,
        "skipped_large_files": skipped_large_files,
        "skipped_symlinks": skipped_symlinks,
        "verdict": verdict,
        "block_count": block_count,
        "warn_count": warn_count,
        "findings": [f.to_dict() for f in findings],
    }


def _fetch_via_gh(query: str, limit: int) -> list[dict[str, Any]]:
    cmd = [
        "gh",
        "search",
        "repos",
        query,
        "--sort",
        "stars",
        "--order",
        "desc",
        "--limit",
        str(limit),
        "--json",
        "fullName,description,stargazersCount,forksCount,openIssuesCount,createdAt,pushedAt,license,url",
    ]
    raw = subprocess.check_output(cmd, text=True, encoding="utf-8", timeout=30)
    data = json.loads(raw)
    return data if isinstance(data, list) else []


def _fetch_via_rest_api(query: str, limit: int) -> list[dict[str, Any]]:
    encoded = urllib.parse.urlencode({"q": query, "sort": "stars", "order": "desc", "per_page": str(limit)})
    req = urllib.request.Request(
        f"https://api.github.com/search/repositories?{encoded}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "purple-maple-github-radar-audit/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    items = payload.get("items") if isinstance(payload, dict) else []
    return items if isinstance(items, list) else []


def run_radar(
    *,
    days: int = 7,
    limit: int = 20,
    topic: str = "",
    min_stars: int = 50,
    today: date | None = None,
) -> dict[str, Any]:
    ref_today = today or datetime.now(timezone.utc).date()
    safe_days = max(1, min(365, days))
    safe_limit = max(1, min(100, limit))
    since = (ref_today - timedelta(days=safe_days)).isoformat()
    clauses = [f"created:>{since}", f"stars:>={max(0, min_stars)}"]
    if topic.strip():
        clauses.insert(0, topic.strip())
    query = " ".join(clauses)

    source = "gh-cli"
    try:
        raw_repos = _fetch_via_gh(query, safe_limit)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        source = "github-rest-api"
        raw_repos = _fetch_via_rest_api(query, safe_limit)

    evaluated = [evaluate_repo_health(r, today=ref_today) for r in raw_repos]
    evaluated.sort(key=lambda r: (r["health_score"], r["stars"]), reverse=True)
    return {
        "date": ref_today.isoformat(),
        "source": source,
        "query": query,
        "count": len(evaluated),
        "repos": evaluated,
    }


def _print_radar_text(report: dict[str, Any]) -> None:
    print(f"GitHub Radar ({report['date']} | source={report['source']} | count={report['count']})")
    print(f"Query: {report['query']}")
    print("-" * 72)
    for r in report["repos"]:
        flags_txt = ",".join(r["flags"]) if r["flags"] else "clean"
        print(
            f"[{r['health_score']:3d}] {r['repo']} | stars={r['stars']} forks={r['forks']} "
            f"lic={r['license']} | flags={flags_txt}"
        )
        if r["description"]:
            print(f"      {r['description'][:100]}")


def _print_audit_text(report: dict[str, Any]) -> None:
    print(
        f"Audit Verdict: {report['verdict']} | files={report['files_scanned']} "
        f"block={report['block_count']} warn={report['warn_count']}"
    )
    for f in report["findings"]:
        print(f"  [{f['severity']}] {f['rule_id']} at {f['file']}:{f['line']} - {f['message']}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GitHub OSS radar & pre-install static security auditor.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_radar = sub.add_parser("radar", help="Discover recent GitHub repositories with health flags.")
    p_radar.add_argument("--days", type=int, default=7)
    p_radar.add_argument("--limit", type=int, default=20)
    p_radar.add_argument("--topic", default="")
    p_radar.add_argument("--min-stars", type=int, default=50)
    p_radar.add_argument("--json", action="store_true")

    p_audit = sub.add_parser("audit", help="Statically scan a directory before installing third-party code.")
    p_audit.add_argument("target_dir")
    p_audit.add_argument("--strict", action="store_true", help="Exit 2 when BLOCK findings are detected.")
    p_audit.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "radar":
        try:
            report = run_radar(days=args.days, limit=args.limit, topic=args.topic, min_stars=args.min_stars)
        except Exception as exc:
            print(f"[ERROR] radar failed: {exc}", file=sys.stderr)
            return 1
        if args.json:
            json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
            print()
        else:
            _print_radar_text(report)
        return 0

    try:
        report = audit_directory(args.target_dir)
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    if args.json:
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        _print_audit_text(report)
    if args.strict and report["verdict"] == "BLOCK":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
