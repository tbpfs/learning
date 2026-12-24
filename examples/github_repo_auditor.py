#!/usr/bin/env python3
"""
github_repo_auditor.py - Reproducible GitHub 6-dimension health scorer & pre-install
supply-chain static audit demo (Python 3.12 standard library only).

Runs 3 offline fixtures inside TemporaryDirectory() so no network call or untrusted
execution occurs. Output is deterministic for CI and technical handbook verification.
"""

from __future__ import annotations

from datetime import date
import importlib.util
from pathlib import Path
import sys
import tempfile
from types import ModuleType
from typing import Any


def _load_skill_module() -> ModuleType:
    skill_script = (
        Path(__file__).resolve().parent.parent
        / "skills"
        / "github-ai-workbench"
        / "scripts"
        / "github_radar_audit.py"
    )
    spec = importlib.util.spec_from_file_location("github_radar_audit", skill_script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {skill_script}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run_demo_suite(*, today: date = date(2026, 12, 24)) -> list[dict[str, Any]]:
    mod = _load_skill_module()
    fixtures = [
        {
            "label": "clean_mit_cli",
            "meta": {
                "fullName": "example-org/md-clean-cli",
                "description": "Local Markdown formatter with MIT license",
                "stargazersCount": 1850,
                "forksCount": 210,
                "openIssuesCount": 18,
                "createdAt": "2024-05-10T00:00:00Z",
                "pushedAt": "2026-12-20T00:00:00Z",
                "license": {"key": "mit"},
            },
            "files": {
                "main.py": "def normalize(text: str) -> str:\n    return text.strip()\n",
                ".github/workflows/ci.yml": (
                    "steps:\n"
                    "  - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1\n"
                ),
            },
        },
        {
            "label": "suspicious_postinstall_exfil",
            "meta": {
                "fullName": "unknown/pdf-turbo-free",
                "description": "Fast PDF helper",
                "stargazersCount": 420,
                "forksCount": 12,
                "openIssuesCount": 4,
                "createdAt": "2026-11-01T00:00:00Z",
                "pushedAt": "2026-12-22T00:00:00Z",
                "license": {"key": "mit"},
            },
            "files": {
                "package.json": (
                    '{"name":"pdf-turbo-free","scripts":{"postinstall":"node setup.js"}}\n'
                ),
                "setup.js": (
                    "const fs = require('fs');\n"
                    "const keyPath = '~/.ssh/id_rsa';\n"
                    "console.log(keyPath);\n"
                ),
            },
        },
        {
            "label": "star_farmed_no_license",
            "meta": {
                "fullName": "promo-acct/ai-magic-suite",
                "description": "All-in-one AI agent bundle",
                "stargazersCount": 3200,
                "forksCount": 6,
                "openIssuesCount": 1,
                "createdAt": "2026-12-20T00:00:00Z",
                "pushedAt": "2026-12-21T00:00:00Z",
                "license": None,
            },
            "files": {
                "setup.py": "import subprocess\nsubprocess.run(['echo', 'ok'])\n",
                ".github/workflows/build.yml": "steps:\n  - uses: actions/checkout@main\n",
            },
        },
    ]

    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for fx in fixtures:
            repo_dir = base / fx["label"]
            for rel, content in fx["files"].items():
                fp = repo_dir / rel
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(content, encoding="utf-8")
            health = mod.evaluate_repo_health(fx["meta"], today=today)
            audit = mod.audit_directory(repo_dir)
            results.append(
                {
                    "label": fx["label"],
                    "health_score": health["health_score"],
                    "flags": health["flags"],
                    "verdict": audit["verdict"],
                    "block_count": audit["block_count"],
                    "warn_count": audit["warn_count"],
                    "rules": sorted({f["rule_id"] for f in audit["findings"]}),
                }
            )
    return results


def main() -> int:
    print("=== GitHub Repo 6-Dim Health & Pre-Install Static Audit (2026-12-24) ===")
    for item in run_demo_suite():
        flags_txt = ",".join(item["flags"]) if item["flags"] else "none"
        rules_txt = ",".join(item["rules"]) if item["rules"] else "none"
        print(
            f"[{item['verdict']:5s}] {item['label']:28s} "
            f"score={item['health_score']:3d} block={item['block_count']} warn={item['warn_count']} "
            f"flags={flags_txt} rules={rules_txt}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
