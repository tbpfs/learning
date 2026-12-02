#!/usr/bin/env python3
"""Generate verified, zero-dependency, SEO-friendly Google Colab notebooks (.ipynb) for Book 1."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BOOK_ID = "ai-engineering"
OUTLINES_PATH = ROOT / "books" / BOOK_ID / "outlines.json"
OUT_DIR = ROOT / "notebooks" / BOOK_ID
GITHUB_REPO = "tbpfs/learning"
SITE_BASE = f"https://ai-purplemaple.com/learn/books/{BOOK_ID}"

# Single source of truth: chapter_id -> (ASCII SEO-friendly filename, Colab display name)
NOTEBOOK_SPECS: dict[str, tuple[str, str]] = {
    "ch01": (
        "ai-engineer-ch01-bpe-tokenizer-attention.ipynb",
        "AI工程師實戰聖經-Ch01-BPE分詞與Attention.ipynb",
    ),
    "ch02": (
        "ai-engineer-ch02-context-engineering-structured-output.ipynb",
        "AI工程師實戰聖經-Ch02-Context工程與結構化輸出.ipynb",
    ),
    "ch03": (
        "ai-engineer-ch03-hybrid-rag-bm25-vector-rrf.ipynb",
        "AI工程師實戰聖經-Ch03-HybridRAG-BM25與RRF重排.ipynb",
    ),
    "ch04": (
        "ai-engineer-ch04-rag-eval-recall-mrr-faithfulness.ipynb",
        "AI工程師實戰聖經-Ch04-RAG評測Recall-MRR反幻覺.ipynb",
    ),
    "ch05": (
        "ai-engineer-ch05-ai-agent-fsm-tool-calling.ipynb",
        "AI工程師實戰聖經-Ch05-AI-Agent狀態機與ToolCalling.ipynb",
    ),
    "ch06": (
        "ai-engineer-ch06-mcp-server-jsonrpc-python.ipynb",
        "AI工程師實戰聖經-Ch06-手刻MCP-Server與JSON-RPC.ipynb",
    ),
    "ch07": (
        "ai-engineer-ch07-multi-agent-prompt-injection-guard.ipynb",
        "AI工程師實戰聖經-Ch07-多代理協作與PromptInjection防禦.ipynb",
    ),
    "ch08": (
        "ai-engineer-ch08-local-llm-vram-scheduler.ipynb",
        "AI工程師實戰聖經-Ch08-地端LLM調度與顯卡VRAM估算.ipynb",
    ),
    "ch09": (
        "ai-engineer-ch09-spec-driven-ai-quality-gate.ipynb",
        "AI工程師實戰聖經-Ch09-SpecDriven開發與自動化品質閘門.ipynb",
    ),
    "ch10": (
        "ai-engineer-ch10-llmops-cost-router-rate-limiter.ipynb",
        "AI工程師實戰聖經-Ch10-LLMOps成本路由與熔斷限流.ipynb",
    ),
}


def notebook_filename(chapter_id: str) -> str:
    return NOTEBOOK_SPECS[chapter_id][0]


def notebook_colab_name(chapter_id: str) -> str:
    return NOTEBOOK_SPECS[chapter_id][1]


def _to_source_lines(text: str) -> list[str]:
    """Convert text into canonical nbformat source line array with trailing newlines."""
    lines = text.rstrip("\n").splitlines()
    if not lines:
        return []
    return [line + "\n" for line in lines[:-1]] + [lines[-1]]


def _strip_shebang(code: str) -> str:
    lines = code.splitlines()
    if lines and lines[0].startswith("#!"):
        lines = lines[1:]
        while lines and not lines[0].strip():
            lines = lines[1:]
    return "\n".join(lines).rstrip() + "\n"


def build_notebook_dict(chapter: dict[str, Any], next_chapter: dict[str, Any] | None) -> dict[str, Any]:
    ch_id: str = chapter["id"]
    badge: str = chapter["badge"]
    title_tw: str = chapter["title"]["zh-TW"]
    title_en: str = chapter["title"]["en"]
    summary_tw: str = chapter["summary"]["zh-TW"]
    objectives: list[str] = chapter.get("learning_objectives", [])
    example_rel: str = chapter["example_file"]
    example_path = ROOT / example_rel

    if not example_path.is_file():
        raise FileNotFoundError(f"Missing example source: {example_path}")

    code_body = _strip_shebang(example_path.read_text(encoding="utf-8"))
    nb_file = notebook_filename(ch_id)
    nb_rel = f"notebooks/{BOOK_ID}/{nb_file}"
    colab_url = f"https://colab.research.google.com/github/{GITHUB_REPO}/blob/main/{nb_rel}"
    chapter_url = f"{SITE_BASE}/{ch_id}.html"
    github_code_url = f"https://github.com/{GITHUB_REPO}/blob/main/{example_rel}"

    obj_md = "\n".join(f"- {item}" for item in objectives)
    intro_md = (
        f"# 《AI 工程師實戰聖經》{badge}：{title_tw}\n"
        f"**{title_en}**\n\n"
        f"[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)]({colab_url})\n\n"
        f"> 本實戰練習本由 [紫楓出版社（Purple Maple Press）](https://ai-purplemaple.com/learn/) 提供，採 **100% 純 Python 標準庫（零外部依賴、免裝套件、免 API Key）**，點選下方程式碼儲存格即可直接在 Google Colab 雲端實機執行。\n\n"
        f"- 📖 **完整圖文講義、架構圖解與面試題庫**：[{badge} 線上完整章節]({chapter_url})\n"
        f"- 🗺️ **全 10 章自學路線與技能矩陣**：[《AI 工程師實戰聖經》全書總覽]({SITE_BASE}/)\n"
        f"- 💻 **GitHub 原始碼**：[`{example_rel}`]({github_code_url}) ｜ **作者官網**：[紫楓 Purple Maple](https://ai-purplemaple.com/)\n\n"
        f"## 本章摘要\n\n"
        f"{summary_tw}\n\n"
        f"## 學習目標\n\n"
        f"{obj_md}\n"
    )

    if next_chapter is not None:
        nxt_id = next_chapter["id"]
        nxt_badge = next_chapter["badge"]
        nxt_title = next_chapter["title"]["zh-TW"]
        nxt_file = notebook_filename(nxt_id)
        nxt_colab = f"https://colab.research.google.com/github/{GITHUB_REPO}/blob/main/notebooks/{BOOK_ID}/{nxt_file}"
        nxt_line = (
            f"- ➡️ **下一章**：[{nxt_badge} {nxt_title}（完整講義）]({SITE_BASE}/{nxt_id}.html) ｜ "
            f"[直接在 Colab 開啟 {nxt_badge}]({nxt_colab})\n"
        )
    else:
        nxt_line = (
            f"- 🎉 **恭喜完成全書 10 章實作！** 回到 [《AI 工程師實戰聖經》10 週自學路線與面試總檢核]({SITE_BASE}/#ai-engineer-roadmap) 複習全書高頻面試題。\n"
        )

    outro_md = (
        f"## 動手實驗與延伸閱讀\n\n"
        f"1. 試著修改上方程式碼中的測資、超參數或門檻值，重新執行儲存格觀察輸出變化。\n"
        f"2. 在下方自由實驗區呼叫剛定義好的類別與函式，實作自己的邊界案例測試。\n\n"
        f"### 繼續閱讀\n\n"
        f"- 📖 回到本章完整圖文講義與面試題：[{badge} {title_tw}]({chapter_url})\n"
        f"{nxt_line}"
        f"- 🌐 更多免費工程專書與開源專案：[紫楓官方網站 (ai-purplemaple.com)](https://ai-purplemaple.com/)\n"
    )

    sandbox_code = (
        "import sys\n"
        f'print(f"Python {{sys.version.split()[0]}} | {badge} 環境就緒，可直接在這裡呼叫上方定義的類別與函式進行實驗！")'
    )

    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "colab": {
                "provenance": [],
                "name": notebook_colab_name(ch_id),
            },
            "kernelspec": {
                "name": "python3",
                "display_name": "Python 3",
            },
            "language_info": {
                "name": "python",
            },
        },
        "cells": [
            {
                "cell_type": "markdown",
                "id": f"{ch_id}-intro",
                "metadata": {},
                "source": _to_source_lines(intro_md),
            },
            {
                "cell_type": "code",
                "id": f"{ch_id}-impl",
                "metadata": {},
                "execution_count": None,
                "outputs": [],
                "source": _to_source_lines(code_body),
            },
            {
                "cell_type": "markdown",
                "id": f"{ch_id}-outro",
                "metadata": {},
                "source": _to_source_lines(outro_md),
            },
            {
                "cell_type": "code",
                "id": f"{ch_id}-sandbox",
                "metadata": {},
                "execution_count": None,
                "outputs": [],
                "source": _to_source_lines(sandbox_code),
            },
        ],
    }


def build_all() -> list[Path]:
    outlines = json.loads(OUTLINES_PATH.read_text(encoding="utf-8"))
    chapters: list[dict[str, Any]] = outlines["chapters"]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    expected_names = {notebook_filename(ch["id"]) for ch in chapters}
    for old_file in OUT_DIR.glob("*.ipynb"):
        if old_file.name not in expected_names:
            old_file.unlink()

    written: list[Path] = []
    for idx, ch in enumerate(chapters):
        nxt = chapters[idx + 1] if idx + 1 < len(chapters) else None
        nb = build_notebook_dict(ch, nxt)
        out_path = OUT_DIR / notebook_filename(ch["id"])
        out_path.write_text(
            json.dumps(nb, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        written.append(out_path)
    return written


def main() -> int:
    files = build_all()
    print(f"[OK] Generated {len(files)} SEO-friendly Google Colab notebooks under {OUT_DIR.relative_to(ROOT)}")
    for p in files:
        print(f"  - {p.relative_to(ROOT)} ({p.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
