#!/usr/bin/env python3
"""
build_site.py - Static Site Generator for Purple Maple AI Learning Hub (`tbpfs/learning`).
Zero external dependencies. Reads guides/, books/, and examples/ch01..ch07, executes Python
reference implementations to capture live output, and renders a trilingual SEO/GEO-optimized
AI & Python tutorial portal (`zh-Hant`, `zh-Hans`, `en`).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence
from xml.sax.saxutils import escape as xml_escape

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from affiliate_config import (  # noqa: E402
    AffiliateResource,
    get_chapter_book_recommendation,
    get_learning_resources,
)
from book_models import (  # noqa: E402
    BookChapterData,
    BookComparisonTable,
    FB_GROUP_URL,
    GITHUB_ISSUES_URL,
    GuideData,
    LoadedBook,
    LoadedGuide,
    LoadedTrack,
    TrackHubEdition,
    discover_books,
    discover_guides,
    discover_tracks,
    validate_aeo_capsule_safe,
    validate_safe_url,
    validate_svg_safe,
)
from algo_lab_i18n import (  # noqa: E402
    ALGO_LAB_LOCALES,
    get_chapter_algo_payload,
)
from chapter_content import CHAPTERS, ChapterSpec, ComparisonTable  # noqa: E402
from i18n import (  # noqa: E402
    LOCALE_BY_CODE,
    LOCALES,
    SITE_BASE_URL,
    asset_canonical_url,
    asset_root_href,
    load_locale_pack,
    localize_code_and_output,
    page_canonical_url,
    page_root_href,
)

ADSENSE_PUBLISHER_ID = "pub-6485917848711473"
ADSENSE_CLIENT_ID = f"ca-{ADSENSE_PUBLISHER_ID}"
ADSENSE_IN_ARTICLE_SLOT_ID = "1673180799"
ENABLE_MANUAL_AD_SLOTS = False  # Pre-approval SEO/UX hygiene: keep <head> verification script + ads.txt, hide empty dashed <ins> boxes until approved
INDEXNOW_KEY = "7f4e9c2a8b1d6035e4a92c7f1b8d3e60"
SITE_LASTMOD = "2026-12-24"
DSA_DATE_PUBLISHED = "2026-03-01"
_TZ_TAIPEI = timezone(timedelta(hours=8))

LEARN_BGM_URL = "https://storage.googleapis.com/aily-media-gen-lang-client-0649311710/learn/bgm/press_deep_focus.mp3?v=82da3b16"
LEARN_BGM_I18N: dict[str, dict[str, str]] = {
    "zh-TW": {
        "off": "專注配樂",
        "on": "配樂播放中",
        "aria": "切換紫楓出版社專注閱讀配樂",
    },
    "zh-CN": {
        "off": "专注配乐",
        "on": "配乐播放中",
        "aria": "切换紫枫出版社专注阅读配乐",
    },
    "en": {
        "off": "Focus Lo-Fi",
        "on": "Lo-Fi Playing",
        "aria": "Toggle Purple Maple Press focus reading music",
    },
}

RSS_FEED_META: dict[str, dict[str, str]] = {
    "zh-TW": {
        "rel_out": "rss.xml",
        "url": f"{SITE_BASE_URL}/rss.xml",
        "link": f"{SITE_BASE_URL}/",
        "lang": "zh-Hant",
        "title": "紫楓出版社｜AI 工程與 Python 技術專書 RSS (繁體中文)",
        "description": "紫楓出版社（Purple Maple Press）免費開源技術專書與 Python 3.12 資料結構演算法講義最新章節摘要 Feed，含實機驗證程式碼與架構圖解導覽。",
        "pub_label": "發布日期：",
        "upd_label": "最後更新：",
    },
    "zh-CN": {
        "rel_out": "zh-cn/rss.xml",
        "url": f"{SITE_BASE_URL}/zh-cn/rss.xml",
        "link": f"{SITE_BASE_URL}/zh-cn/",
        "lang": "zh-Hans",
        "title": "紫枫出版社｜AI 工程与 Python 技术专著 RSS (简体中文)",
        "description": "紫枫出版社（Purple Maple Press）免费开源技术专著与 Python 3.12 数据结构算法讲义最新章节摘要 Feed，含源码实战与架构图解导览。",
        "pub_label": "发布日期：",
        "upd_label": "最后更新：",
    },
    "en": {
        "rel_out": "en/rss.xml",
        "url": f"{SITE_BASE_URL}/en/rss.xml",
        "link": f"{SITE_BASE_URL}/en/",
        "lang": "en",
        "title": "Purple Maple Press | AI Engineering & Python Monographs RSS (English)",
        "description": "Summary RSS feed of new chapters from Purple Maple Press open-source technical monographs and Python 3.12 data structures & algorithms guides.",
        "pub_label": "Published: ",
        "upd_label": "Updated: ",
    },
}


def render_rss_alternate_link(locale_code: str) -> str:
    meta = RSS_FEED_META[locale_code]
    return (
        f'  <link rel="alternate" type="application/rss+xml" '
        f'href="{html.escape(meta["url"])}" title="{html.escape(meta["title"])}">'
    )


def render_dates_meta_html(locale_code: str, date_published: str, date_modified: str) -> str:
    meta = RSS_FEED_META[locale_code]
    pub = html.escape(date_published)
    mod = html.escape(date_modified)
    return (
        f'<span><strong>{html.escape(meta["pub_label"])}</strong><time datetime="{pub}">{pub}</time></span>\n'
        f'          <span><strong>{html.escape(meta["upd_label"])}</strong><time datetime="{mod}">{mod}</time></span>'
    )


def _date_to_rfc2822(date_str: str) -> str:
    try:
        dt = datetime.strptime(date_str[:10], "%Y-%m-%d").replace(tzinfo=_TZ_TAIPEI)
    except ValueError:
        dt = datetime(2026, 11, 25, tzinfo=_TZ_TAIPEI)
    return format_datetime(dt)


def _rss_excerpt(text: str, max_len: int = 240) -> str:
    clean = " ".join(text.split())
    if len(clean) <= max_len:
        return clean
    cut = clean[: max_len - 1]
    if (
        cut[-1].isascii()
        and cut[-1].isalnum()
        and clean[max_len - 1].isascii()
        and clean[max_len - 1].isalnum()
    ):
        space_idx = cut.rfind(" ")
        if space_idx >= max_len - 28:
            cut = cut[:space_idx]
    return cut.rstrip(" ，,。.;；:：-") + "…"


def build_rss_xml(locale_code: str, items: Sequence[dict[str, str]], limit: int = 30) -> str:
    meta = RSS_FEED_META[locale_code]
    sorted_items = sorted(
        items,
        key=lambda x: (x["pub_date"], x["sort_key"]),
        reverse=True,
    )[:limit]
    latest_mod = max((x["mod_date"] for x in sorted_items), default=SITE_LASTMOD)
    item_blocks: list[str] = []
    for it in sorted_items:
        item_blocks.append(
            "    <item>\n"
            f"      <title>{xml_escape(it['title'])}</title>\n"
            f"      <link>{xml_escape(it['link'])}</link>\n"
            f'      <guid isPermaLink="true">{xml_escape(it["link"])}</guid>\n'
            f"      <pubDate>{xml_escape(_date_to_rfc2822(it['pub_date']))}</pubDate>\n"
            f"      <description>{xml_escape(_rss_excerpt(it['summary']))}</description>\n"
            "    </item>"
        )
    items_xml = "\n".join(item_blocks)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{xml_escape(meta['title'])}</title>\n"
        f"    <link>{xml_escape(meta['link'])}</link>\n"
        f"    <description>{xml_escape(meta['description'])}</description>\n"
        f"    <language>{xml_escape(meta['lang'])}</language>\n"
        f"    <lastBuildDate>{xml_escape(_date_to_rfc2822(latest_mod))}</lastBuildDate>\n"
        f'    <atom:link href="{xml_escape(meta["url"])}" rel="self" type="application/rss+xml" />\n'
        f"{items_xml}\n"
        "  </channel>\n"
        "</rss>\n"
    )

CREATOR_SAME_AS: list[str] = [
    "https://x.com/tbpfs1",
    "https://www.facebook.com/tbpfs2/",
    "https://www.tiktok.com/@ai_purple_maple",
    "https://www.linkedin.com/in/tbpfs2/",
    "https://portaly.cc/tbpfs",
    "https://blog.ai-purplemaple.com/",
    "https://open.spotify.com/artist/7D7CLJoxLhsMos8xI9H2kx",
    "https://music.apple.com/tw/artist/purple-maple/1745241062",
    "https://music.youtube.com/channel/UCcEBgbHV3rcee1FfgfHXprw",
    "https://www.youtube.com/@PurpleMapleAI",
    "https://www.pixiv.net/users/3503246",
    "https://github.com/tbpfs",
]

CHAPTER_YOUTUBE_VIDEOS: dict[str, dict[str, Any]] = {
    "ch01": {
        "video_id": "-LmHUlozTqE",
        "title": "[軟體工程師雜談] 輕鬆搞懂資料結構: Array(陣列), Linked list(連結串列) | IT鐵人賽",
        "upload_date": "2020-09-12T12:00:00+08:00",
        "views_label": "67,700+ 次觀看",
        "related": [
            ("ohON8ReJdUw", "【艾莉 VTuber 圖解】兩排學生怎麼一趟排成一排？合併排序串列 (LeetCode #21)"),
            ("MXZprZptdIE", "【艾莉 VTuber 圖解】不知道全長也能刪倒數第N站？固定長度尺子 (LeetCode #19)"),
            ("yRj4Sekz2Ss", "【艾莉 VTuber 圖解】寫程式竟然會走到鬼打牆？操場龜兔賽跑環路檢測 (LeetCode #141)"),
            ("2aSyeVdwATA", "【OpenMotion 動態圖解】單向鏈結串列原地反轉 (LeetCode #206) 三指標移動"),
            ("7xBrPbmOsSs", "輕鬆搞懂資料結構總覽（28,200+ 觀看）"),
            ("RObLhJlg2O8", "程式基礎語法：變數、資料型態、運算符號與陣列"),
        ],
    },
    "ch02": {
        "video_id": "0Kiunabmm0w",
        "title": "[軟體工程師雜談] 輕鬆搞懂資料結構: 堆疊(Stack) 與佇列(Queue) | IT鐵人賽",
        "upload_date": "2020-09-13T12:00:00+08:00",
        "views_label": "35,500+ 次觀看",
        "related": [
            ("lFIRuPJct14", "【艾莉 VTuber 圖解】天氣還要等幾天才回暖？用號碼牌疊盤子看懂單調堆疊 (LeetCode #739)"),
            ("64vXS6pEhYw", "【艾莉 VTuber 圖解】洋芋片筒怎麼排隊買珍奶？雙筒倒茶術看懂雙堆疊佇列 (LeetCode #232)"),
            ("zjf3ykoKISE", "【艾莉 VTuber 圖解】一秒報出全場最低價！雙筒小抄最小堆疊 Min Stack (LeetCode #155)"),
            ("qys8Cs7J0wE", "【零基礎生活圖解】用洋芋片筒與冬天穿衣服 3 分鐘看懂堆疊 Stack 與括號配對 (LeetCode #20)"),
            ("JSKtJqj2pwc", "輕鬆搞懂資料結構：佇列 Queue 詳解（23,900+ 觀看）"),
            ("hWrZPqJZXyg", "Function 函式總整理：基礎、Overload 與 Recursive 遞迴呼叫堆疊"),
        ],
    },
    "ch03": {
        "video_id": "DVDoyB5qDC4",
        "title": "[軟體工程師雜談] 輕鬆搞懂演算法: 快速排序(Quick Sort) 與搜尋排序複雜度 | IT鐵人賽",
        "upload_date": "2020-09-23T12:00:00+08:00",
        "views_label": "23,800+ 次觀看",
        "related": [
            ("diuFReaFP1o", "【艾莉 VTuber 圖解】排隊號碼牌被切半重接怎麼找？用「必有一半整齊」秒懂旋轉二分搜尋 (LeetCode #33)"),
            ("f4s0phnI6mI", "【艾莉 VTuber 圖解】一億筆只找 27 次！用終極密碼看懂二分搜尋 Binary Search (LeetCode #704)"),
            ("3B4dXDxk_ck", "【OpenMotion 動態圖解】30秒徹底搞懂合併排序 Merge Sort 分治法 O(n log n)"),
            ("C9Xes8wH6Co", "輕鬆搞懂演算法：合併排序 Merge Sort（20,500+ 觀看）"),
            ("iwCUOKhIhAA", "演算法概論與 Big-O 時間複雜度（19,100+ 觀看）"),
            ("zO8kaBEy0M4", "氣泡排序、選擇排序、插入排序詳解（18,100+ 觀看）"),
            ("llSvc4rwxi0", "搜尋演算法：二元搜尋 Binary Search（13,300+ 觀看）"),
        ],
    },
    "ch04": {
        "video_id": "xDwFMffqLbw",
        "title": "[軟體工程師雜談] 輕鬆搞懂資料結構: 樹(Tree) 與雜湊表(Hash Table) | IT鐵人賽",
        "upload_date": "2020-09-16T12:00:00+08:00",
        "views_label": "41,900+ 次觀看",
        "related": [
            ("QM0rVv5qWqQ", "【艾莉 VTuber 圖解】只看左小右大竟會整棵樹翻車？用公司預算天花板看懂驗證二元搜尋樹 (LeetCode #98)"),
            ("yzK3BQfBw7Y", "【艾莉 VTuber 圖解】英文單字洗牌就認不出來？用字母配料表條碼看懂字母異位詞分組 (LeetCode #49)"),
            ("iDsIb5Rfn44", "【艾莉 VTuber 圖解】刷題第一題就卡關？用超商取貨末三碼看懂 Two Sum 雜湊表 (LeetCode #1)"),
            ("rr322eEWAUo", "【16:9 動態圖解】雜湊表 Hash Table ＋ LeetCode #1 Two Sum 從 O(n²) 降到 O(n)"),
            ("vPvxEDyxI2w", "輕鬆搞懂資料結構：雜湊 Hash Table（28,000+ 觀看）"),
            ("gA815MIEFg0", "輕鬆搞懂資料結構：集合 Set 與映射 Map（18,900+ 觀看）"),
        ],
    },
    "ch05": {
        "video_id": "c4R27mPT5kY",
        "title": "[軟體工程師雜談] 輕鬆搞懂演算法: 深度優先搜尋(DFS) 與廣度優先搜尋(BFS) | IT鐵人賽",
        "upload_date": "2020-09-27T12:00:00+08:00",
        "views_label": "22,600+ 次觀看",
        "related": [
            ("6sqdqCqpE4Y", "【艾莉 VTuber 圖解】選課先修卡死怎麼抓？用「零先修課先搶」秒懂 Kahn 拓樸排序 (LeetCode #207)"),
            ("2QNj6zzLaRc", "【艾莉 VTuber 圖解】一箱橘子幾分鐘全爛光？用水波同時擴散看懂多源 BFS (LeetCode #994)"),
            ("ebkBxAvyFds", "【零基礎生活圖解】用「水波擴散與迷宮探險」3分鐘看懂 BFS / DFS 與數島嶼 (LeetCode #200)"),
            ("V_ajcNni6wk", "資工系在學些什麼？資料結構、演算法、物件導向（22,600+ 觀看）"),
            ("5hYwLTVK4pY", "資料結構的複雜度 Big-O 總整理（15,000+ 觀看）"),
        ],
    },
    "ch06": {
        "video_id": "M2kYdAA-FHY",
        "title": "[軟體工程師雜談] 輕鬆搞懂演算法: 動態規劃(Dynamic Programming) | IT鐵人賽",
        "upload_date": "2020-09-29T12:00:00+08:00",
        "views_label": "31,700+ 次觀看",
        "related": [
            ("NsDRW3dIyt4", "【艾莉 VTuber 圖解】隔壁兩戶連環警報怎麼破？用存摺二選一秒懂打家劫捨 DP (LeetCode #198)"),
            ("ZZ9SNOJS0c8", "【艾莉 VTuber 圖解】爬十階樓梯有幾種走法？用最後一步倒帶看懂動態規劃 DP (LeetCode #70)"),
            ("WhoRHltIukc", "【零基礎生活圖解】用「筆記本抄小抄與超商找零錢」3分鐘看懂動態規劃 DP (LeetCode #322)"),
            ("iLK48YAXjio", "常用演算法策略：暴力法、貪婪法、分治法、回溯法、分支限界法（26,800+ 觀看）"),
        ],
    },
    "ch07": {
        "video_id": "klbGg8dmYTM",
        "title": "[軟體工程師雜談] 輕鬆搞懂資料結構: 堆積(Heap) 與優先佇列 | IT鐵人賽",
        "upload_date": "2020-09-17T12:00:00+08:00",
        "views_label": "26,800+ 次觀看",
        "related": [
            ("MMmSgggD6d0", "【艾莉 VTuber 圖解】百萬筆點單怎麼秒抓前 K 名？用 VIP 守門員看懂前 K 個高頻元素 (LeetCode #347)"),
            ("sFypmieNopU", "【零基礎生活圖解】用「VIP包廂守門員」3分鐘看懂堆積 Heap 與 Top-K (LeetCode #215)"),
            ("fHBw99bYLuo", "堆積排序 (Heap Sort)、基數排序、桶排序詳解（13,200+ 觀看）"),
        ],
    },
}

UI_ZH_TW: dict[str, Any] = {
    "site_name": "紫楓 AI 實戰教學網｜紫楓出版社",
    "brand_creator_name": "紫楓 (AI王紫楓 / Purple Maple)",
    "brand_website_name": "紫楓官方網站｜王紫楓 (Purple Maple)",
    "brand_anchor_portfolio": "王紫楓（紫楓 / Purple Maple）官方作品集（AI 音樂 ＆ 白瀬アイリ Aily）",
    "brand_anchor_portfolio_short": "王紫楓（紫楓 / Purple Maple）官方作品集",
    "brand_anchor_footer": "王紫楓（紫楓 / Purple Maple）",
    "page_title": "紫楓 AI 實戰教學網｜Claude 認證、AI 工程與 Python",
    "og_title": "紫楓 AI 實戰教學網｜Claude 認證、AI 工程與 Python",
    "skip_to_content": "跳至主要內容",
    "hero_eyebrow": "紫楓出版社・AI 實戰教學網｜AI 認證攻略 × AI 系統工程 × Python 演算法",
    "hero_h1": "紫楓 AI 實戰教學網：從 Claude 認證、AI 工程專書到 Python 演算法",
    "hero_intro_html": (
        "歡迎來到<strong>紫楓教學網</strong>！本站整理 <strong>AI 實戰工程、技術面試與認證備考</strong>核心脈絡——"
        "收錄科技大廠 SWE 面試實戰系列（去識別化社群經驗彙整＋底層系統拆解）、Claude 五張官方證照備考指南、"
        "全 10 章免裝環境 Colab《AI 工程師實戰指南》，並保留經典 7 章 Python 3.12 資料結構與演算法基本功。"
    ),
    "cta_featured_guide_tpl": "最新主打指南：{short_title} →",
    "cta_ai_book": "翻開《AI 工程師實戰指南》（10 章＋Colab）",
    "cta_youtube": "▶ 觀看 YouTube 完整教學播放清單",
    "cta_fb_group": "加入程式與 AI 學習發問社團（FB）",
    "cta_github": "GitHub 原始碼儲存庫",
    "cta_chapter_github": "檢視本章 GitHub 原始碼",
    "og_image_alt": "紫楓（AI王紫楓 / @tbpfs1）AI 實戰教學網與開源技術專書｜原創看板娘白瀬アイリ，紅藍異色瞳（觀看者畫面左側角色右眼緋紅、畫面右側角色左眼蒼藍）",
    "index_keywords": (
        "紫楓, AI王紫楓, Purple Maple, tbpfs, AI 教學網, Claude 證照, Anthropic 官方認證, CCAR-F, CCAR-P, CCDV-F, CCDV-P, CCAO-F, "
        "AI 工程師實戰指南, RAG, MCP, AI Agent, Python教學, 資料結構, 演算法, 動態規劃, 堆積, OOP"
    ),
    "index_desc_tpl": (
        "紫楓出版社免費 AI 實戰教學網：收錄 Claude 五張官方證照備考指南、10 章《AI 工程師實戰指南》（附 Colab）與 7 章 Python 3.12 資料結構演算法講義。"
    ),
    "index_og_desc_tpl": "紫楓 AI 實戰教學網：Claude 五張證照備考指南、10 章《AI 工程師實戰指南》與 Python 3.12 資料結構演算法（{chapter_titles_short}）。",
    "course_name": "紫楓 AI 實戰教學網：AI 認證、AI 系統工程與 Python 演算法",
    "course_desc_tpl": (
        "紫楓（AI王紫楓 / Purple Maple）打造的免費開源 AI 實戰教學網，涵蓋 Claude 官方認證備考指南、《AI 工程師實戰指南》與 Python 3.12 基礎功（{chapter_titles_short}）。"
    ),
    "index_aeo_capsule": (
        "紫楓 AI 實戰教學網（<code>ai-purplemaple.com/learn/</code>）由紫楓出版社免費開源維護，彙整 "
        "<strong>科技大廠 SWE 面試實戰系列</strong>、<strong>2026 Claude 五張官方證照備考指南</strong>、"
        "全 10 章完結附 Google Colab 之《AI 工程師實戰指南》，"
        "以及 7 章 Python 3.12 資料結構與演算法講義（實機執行輸出、複雜度表、CPython 陷阱與 LeetCode 面試詳解）。"
    ),
    "toc_aria": "章節快速導覽",
    "chapter_switcher_aria": "全課程章節切換",
    "section_subnav_aria": "本章段落導覽",
    "section_subnav_label": "本章快速跳轉：",
    "nav_intro": "核心觀念與背景導論",
    "nav_video": "YouTube 實戰教學影片",
    "nav_comparison": "複雜度與特性對照表",
    "nav_walkthrough": "逐步狀態拆解",
    "nav_code": "Python 3.12 完整實作",
    "nav_pitfalls": "CPython 底層陷阱",
    "nav_interview": "LeetCode 題號與面試 FAQ",
    "chapter_link_cta": "獨立章節深度講義 ↗",
    "concepts_heading": "核心觀念與面試重點解析",
    "label_complexity": "時間／空間複雜度：",
    "label_source_path": "原始碼路徑：",
    "code_accordion_summary_tpl": "點擊展開／收合 {badge} Python 3.12 完整實作原始碼與實機執行輸出（<code>{file}</code>）",
    "output_preview_summary_tpl": "展開 {badge} Python 3.12 實機執行輸出預覽（完整程式碼與互動實驗室見獨立章節頁）",
    "output_preview_cta_tpl": "前往 {badge} 獨立章節頁檢視完整 Python 3.12 程式碼、一鍵複製與互動視覺化實驗室 →",
    "code_toolbar_tpl": "Python 3.12 範例實作（{file}）",
    "copy_btn": "複製程式碼",
    "output_label_index": "▶ 實機執行驗證輸出",
    "output_label_chapter": "▶ 實機執行輸出驗證（Python 3.12 實測結果）",
    "deep_dive_summary_tpl": "{badge} 獨立深度講義獨家收錄內容（點擊展開／收合預覽）",
    "deep_dive_table_label": "完整結構化對照表：",
    "deep_dive_faq_label": "本章軟體工程師面試必考問答預告：",
    "deep_dive_cta_tpl": "閱讀 {badge} 完整深度講義（複雜度表 ＋ 逐步圖解 ＋ 面試詳解） →",
    "chapter_title_tpl": "{short_title}｜Python 3.12 互動圖解教學（{badge}）",
    "chapter_desc_tpl": "{summary} 附免費互動視覺化與面試問答。",
    "chapter_keywords_prefix": "紫楓, AI王紫楓, Purple Maple, Python 3.12 教學, ",
    "chapter_eyebrow_tpl": "{badge} 獨立深度講義・Python 3.12 資料結構與演算法實戰",
    "back_to_index_label": "← 返回《從零開始寫程式，輕鬆搞懂資料結構，演算法》全章節總目錄",
    "chapter_intro_heading": "本章背景導論與工程應用場景",
    "chapter_aeo_tpl": (
        "{badge}〈{title}〉的核心目標在於掌握 {summary} 時間／空間複雜度基準為 <code>{complexity}</code>，"
        "並以 Python 3.12 標準庫（<code>{file}</code>）提供零依賴實機驗證範例。"
    ),
    "comparison_heading": "時間與空間複雜度暨底層結構對照表",
    "code_section_heading": "Python 3.12 標準庫完整範例實作與實機輸出",
    "pitfalls_heading": "Python 3.12 底層實作原理與常見實戰陷阱",
    "pitfall_symptom_label": "常見錯誤現象：",
    "pitfall_fix_label": "CPython 底層根因與正確對策：",
    "interview_heading": "LeetCode 經典必刷題號與軟體工程師技術面試 FAQ",
    "interview_table_caption_tpl": "{badge} 對應 LeetCode 必考白板題與解題模板",
    "interview_th_num": "題號",
    "interview_th_title": "題目名稱",
    "interview_th_diff": "難度",
    "interview_th_pattern": "核心解題模式與複雜度",
    "video_heading_tpl": "本章對應 YouTube 實戰教學影片（{views_label}）",
    "video_intro": "建議先觀看紫楓 IT 鐵人賽對應影片建立直覺圖像記憶，再對照下方複雜度表與 Python 3.12 標準庫程式碼動手實作：",
    "video_main_label": "主講影片：",
    "video_playlist_cta": "31 集完整鐵人賽播放清單 ↗",
    "video_related_heading": "本章延伸 YouTube 鐵人賽專題教學影片",
    "video_desc_tpl": "紫楓（AI王紫楓 / Purple Maple）IT 鐵人賽實戰教學影片：{badge} {title}。{summary}",
    "tech_article_headline_tpl": "{badge} {title} — Python 3.12 資料結構與演算法深度講義",
    "breadcrumb_home_name": "紫楓 AI 實戰教學網",
    "resources_heading": "紫楓嚴選：Python 資料結構與演算法實體書／線上課程比較表",
    "resources_note": "合作揭露：以下部分連結為博客來策略聯盟（AP）或合作夥伴推廣連結，透過連結購書或報名課程不會增加您的任何費用，我們可能獲得微薄分潤以支持本站免費開源講義維護。",
    "resources_th_title": "推薦書籍／課程",
    "resources_th_platform": "平台",
    "resources_th_audience": "適合對象",
    "resources_th_highlight": "與本站章節對應重點",
    "resources_th_action": "前往查看",
    "chapter_resource_aria": "本章延伸書單推薦",
    "chapter_resource_note": "合作揭露：此為博客來策略聯盟推廣連結，購書價格與原價相同，您的支持將協助本站持續更新免費 Python 教學講義。",
    "chapter_resource_cta": "前往博客來查找相關書單 ↗",
    "fb_question": "這篇講義對你有幫助嗎？",
    "fb_yes": "✓ 有幫助",
    "fb_no": "待改進",
    "fb_note_placeholder": "選填：哪一段清楚或卡關？（最多 200 字，不公開）",
    "fb_note_aria": "選填原因（不公開）",
    "fb_note_submit": "送出回饋",
    "fb_ask_summary": "還有程式觀念卡關？匿名提問給紫楓（整理進本章 FAQ）",
    "fb_ask_sub": "為維持閱讀版面純淨、杜絕廣告留言，提問不會直接公開；站長審閱後會將高頻問題補入本章技術 FAQ。",
    "fb_ask_placeholder": "輸入你的疑問，例如：為什麼這段時間複雜度是 O(log n)…",
    "fb_ask_aria": "匿名提問內容",
    "fb_ask_submit": "送出提問",
    "pager_aria": "上下章節導覽",
    "pager_prev_tpl": "← 上一章：{badge} {short}",
    "pager_first": "← 已是第一章",
    "pager_home": "返回全章節總目錄",
    "pager_next_tpl": "下一章：{badge} {short} →",
    "pager_last": "已是最後一章 →",
    "study_guide_heading": "軟體工程師基本功修煉指南與常見問答（FAQ）",
    "study_guide_intro": "許多初學者與轉職者在刷題（LeetCode）或準備技術面試時，常陷入「背題目卻不懂底層原理」的困境。點擊下方折疊面板展開三階段循序漸進路線圖：",
    "study_guide_summary": "點擊展開／收合：三階段刷題路線圖與學習建議",
    "study_guide_items": (
        (
            "第一階段（記憶體模型與線性結構）：",
            '先親手實作 <a href="ch01.html">Ch.01 的單向鏈結串列</a>與 <a href="ch02.html">Ch.02 的 Stack / Queue</a>，徹底理解指標（Reference / Pointer）操作與時間複雜度 <code>O(1)</code> vs. <code>O(n)</code> 的差異。',
        ),
        (
            "第二階段（分治搜尋、雜湊查找、樹與圖論架構）：",
            '透過 <a href="ch03.html">Ch.03 的二分搜尋與合併排序（Merge Sort）</a>、<a href="ch04.html">Ch.04 的雜湊表（Hash Table / Two Sum）與二元搜尋樹（BST）</a>，再到 <a href="ch05.html">Ch.05 的圖論走訪（Graph BFS / DFS 最短路徑）與物件導向封裝（OOP）</a>，掌握分治法、空間換取時間與抽象化模組設計的核心精神。',
        ),
        (
            "第三階段（進階動態規劃、優先佇列與白板題實戰）：",
            '深入 <a href="ch06.html">Ch.06 動態規劃與記憶化搜尋（0/1 背包與 LIS）</a>及 <a href="ch07.html">Ch.07 二元堆積與 Top-K 多路合併演算法</a>，搭配各章獨立講義內的複雜度對照表、CPython 底層陷阱解析與 YouTube 鐵人賽教學影片完成實戰修煉。',
        ),
    ),
    "privacy_heading": "隱私權政策與 Cookie 聲明 (Privacy Policy)",
    "privacy_body_html": (
        '本網站（ai-purplemaple.com/learn/）使用 Google AdSense 第三方廣告服務與 Google Analytics (GA4)／Google Tag Manager 網站流量分析服務。'
        'Google 及其合作夥伴會使用 Cookie（包含 DART Cookie），根據使用者造訪本站或其他網站的紀錄提供個人化廣告與匿名流量統計。'
        '您可隨時前往 <a href="https://adssettings.google.com/" target="_blank" rel="noopener noreferrer">Google 廣告設定頁面</a> 停用個人化廣告，'
        '或查閱 <a href="https://policies.google.com/technologies/ads" target="_blank" rel="noopener noreferrer">Google 廣告與隱私權政策</a>。'
        '本站程式碼複製、社團發問模板複製與隨堂互動測驗均於瀏覽器本機執行；讀者於章節講義點擊「有幫助／待改進」時，僅透過加密安全通道傳送匿名滿意度回饋與 HMAC 雜湊限流識別，絕不公開顯示留言或儲存原始 IP。'
    ),
    "footer_blog_label": "紫楓技術與創作日誌",
    "footer_github_label": "GitHub 原始碼",
    "footer_copyright_label": "版權與轉載聲明",
    "footer_copyright_notice": "© 2026 紫楓出版社（Purple Maple / 王紫楓）. All Rights Reserved. 範例程式碼採 MIT 授權；專書內文與原創圖解保留著作權（歡迎附原文連結節錄引用，禁止全文搬運與未授權商用）。",
    "js_copied": "已複製 ✓",
    "js_err_rate": "今天的次數已用完，明天再來",
    "js_err_short": "請至少輸入 5 個字描述你的疑問",
    "js_err_long": "字數請控制在 400 字以內",
    "js_err_generic": "送出失敗，請稍後再試",
    "js_fb_thanks": "感謝回饋！歡迎選填一句原因幫助我們補強講義。",
    "js_fb_local_thanks": "感謝回饋！已記錄於你的本機瀏覽器偏好設定。",
    "js_fb_note_ok": "✓ 已收到你的回饋，謝謝！",
    "qa_heading": "讀到這章有疑問或實作卡關？到紫楓 FB 學習社團發問",
    "qa_body": "為維持閱讀版面純淨、杜絕廣告留言，本章所有技術發問、除錯求助與程式碼健檢統一集中於官方 Facebook 學習社團。點擊下方按鈕可先一鍵複製標準發問模板，再貼到社團發文，紫楓與社群夥伴能更快幫你定位問題！",
    "qa_copy_btn": "一鍵複製發問模板",
    "qa_copy_done": "已複製發問模板 ✓",
    "qa_primary_cta": "前往 FB 學習社團發問 ↗",
    "qa_template_tpl": "【紫楓出版社提問】{chapter_label}\n- 參考頁面：{page_url}\n- 我看到的現象／錯誤訊息：\n- 我已嘗試過的方法：",
    "press_section_heading": "紫楓出版社（Purple Maple Press）技術專書書架",
    "press_section_intro": "比照歐萊禮（O'Reilly）與 MIT Press 教科書標準打造的免費開源技術專書系列：每章皆附實機驗證 Python 3.12 零依賴程式碼、原生架構圖解、生產環境踩坑指南與互動測驗。",
    "book_status_serializing": "連載中（已上線 {pub}/{total} 章）",
    "book_status_completed": "全書完結（共 {total} 章免費開放）",
    "book_status_complete": "全書完結（共 7 章）",
    "cta_open_colab": "在 Google Colab 免費執行 ↗",
    "cta_open_colab_book": "Google Colab 實戰練習本 ↗",
    "book_cta_open": "翻開專書目錄 →",
    "book_cta_start_ch01": "從 Ch.01 開始讀",
    "book_cta_read_dsa": "前往下方 7 章完整目錄 ↓",
    "dsa_book_title": "Python 3.12 資料結構與演算法精解",
    "dsa_book_desc": "涵蓋陣列與鏈結串列、堆疊佇列、二分搜尋與 Merge Sort、雜湊表與 BST、圖論 BFS/DFS、動態規劃與二元堆積 Top-K，結合 31 集 IT 鐵人賽實戰影片與 LeetCode 經典白板題。",
    "dsa_cover_alt": "紫楓出版社《Python 3.12 資料結構與演算法精解》典藏書封插畫：白瀬アイリ（艾莉 / Aily）解析樹與演算法圖譜（觀看者左側緋紅、右側蒼藍異色瞳）",
    "book_back_to_shelf": "← 返回紫楓出版社總書架",
    "book_back_to_toc": "← 返回《{book_title}》全書目錄",
    "book_toc_heading": "全書章節目錄（4 大篇 × 10 章）",
    "book_sidebar_summary": "全書章節目錄（點擊展開／收合）",
    "book_coming_soon": "撰寫中",
    "book_published_badge": "已上線",
    "book_reading_time_tpl": "預估精讀時間：約 {mins} 分鐘",
    "book_audience_label": "適合讀者：",
    "book_objectives_heading": "本章核心實作與驗收重點",
    "book_diagram_heading": "核心系統架構與資料流圖解",
    "book_walkthrough_heading": "關鍵程式碼設計拆解",
    "book_pitfalls_heading": "生產環境實戰踩坑與防禦對策",
    "book_pitfall_symptom_label": "線上故障現象：",
    "book_pitfall_fix_label": "底層根因與工程對策：",
    "book_quiz_heading": "隨堂互動測驗（即時檢核觀念）",
    "book_quiz_intro": "點選選項即可於本機瀏覽器即時對答案與查看深度解析，不傳送任何個人資料。",
    "book_quiz_correct": "✓ 答對了！",
    "book_quiz_wrong": "✗ 再想一下 — ",
    "book_faq_heading": "AI 工程師技術面試高頻問答（FAQ）",
    "book_further_heading": "延伸閱讀與官方原始論文／文件",
    "book_pager_home": "返回本書目錄",
    "book_nav_objectives": "學習目標",
    "book_nav_diagram": "架構圖解",
    "book_nav_comparison": "方案對照表",
    "book_nav_code": "Python 實作",
    "book_nav_pitfalls": "生產踩坑",
    "book_nav_quiz": "隨堂測驗",
    "book_nav_faq": "面試 FAQ",
    "ai_guides_heading": "AI 實戰攻略與大廠面試專題系列",
    "ai_guides_intro": "涵蓋跨國科技大廠 SWE 面試實戰系列（社群經驗彙整＋底層工程拆解）與 AI 官方認證考綱攻略：每篇附路線圖解、對照矩陣、排程表、高頻避雷與本機互動情境自測。",
    "ai_guide_cta_read": "閱讀完整攻略與情境自測 →",
    "dsa_section_heading": "經典基礎功：從零開始寫程式，輕鬆搞懂資料結構，演算法（7 章全收錄）",
    "dsa_section_intro": "保留並持續維護的 7 大 Python 3.12 實機驗證章節：每章含複雜度對照表、CPython 底層陷阱、艾莉 VTuber 圖解長片與 LeetCode 面試詳解。",
    "guide_breadcrumb_group": "實戰攻略與面試專題",
    "guide_back_to_hub": "← 返回紫楓 AI 實戰教學網首頁",
    "guide_takeaways_heading": "本攻略核心結論與檢查範圍",
    "guide_diagram_heading": "核心路線與架構總覽圖",
    "guide_comparison_heading": "核心方案與規格完整對照表",
    "guide_roadmap_heading": "階段實戰排程與檢核門檻",
    "guide_pitfalls_heading": "實戰高頻踩坑與避雷對策",
    "guide_pitfall_symptom_label": "常見翻車現象：",
    "guide_pitfall_fix_label": "根因拆解與正確對策：",
    "guide_quiz_heading": "互動情境自測（即時檢核觀念）",
    "guide_quiz_intro": "點選選項即可於本機瀏覽器即時對答案與查看解題邏輯解析，不傳送任何個人資料。",
    "guide_faq_heading": "實戰常見問答（FAQ）",
    "guide_nav_takeaways": "核心重點",
    "guide_nav_diagram": "架構圖解",
    "guide_nav_matrix": "規格對照",
    "guide_nav_roadmap": "實戰排程",
    "guide_nav_pitfalls": "高頻避雷",
    "guide_nav_quiz": "互動自測",
    "guide_nav_faq": "常見 FAQ",
    "guide_subnav_label": "本攻略快速跳轉：",
    "guide_pager_aria": "攻略延伸閱讀導覽",
    "guide_pager_prev_tpl": "← 上一篇攻略：{short}",
    "guide_pager_next_tpl": "下一篇攻略：{short} →",
    "guide_fb_question": "這篇實戰攻略對你有幫助嗎？",
    "guide_qa_heading": "對本攻略重點或實戰細節有疑問？到紫楓 FB 學習社團交流",
    "guide_qa_body": "為維持閱讀版面純淨、杜絕廣告留言，本攻略的所有技術交流與勘誤回報統一集中於官方 Facebook 學習社團。點下方按鈕可先一鍵複製發問模板，讓大家更快協助定位問題！",
    "learn_eeat_author_prefix": "作者與主編：",
    "learn_eeat_env_label": "驗證環境：",
    "learn_eeat_env_dsa": "Python 3.12 · unittest 實機輸出驗證",
    "learn_eeat_env_book": "Python 3.12 零依賴範例 · test_ai_examples 驗證",
    "learn_eeat_env_algo_traps": "Python 3.12 · AST 掃描與 Big-O 實測",
    "learn_eeat_env_claude_certs": "官方考綱校對＋Python 實機工具驗證與快取基準（無題庫外洩）",
    "learn_eeat_env_interview": "Python 實機範例與終端基準輸出 · unittest 驗證",
    "learn_eeat_env_github_workbench": "Python 3.12 · 6 維度體檢與靜態供應鏈審計實測",
    "tracks_section_heading": "AI 實戰工具專區",
    "tracks_section_intro": "以自然語言一句話操作搭配工程級安全底線；首發 GitHub 工作台專區，附 MIT 開源技能與實機審計範例。",
    "track_cta_open": "進入專區與複製指令卡 →",
    "track_cta_playbook": "閱讀完整實戰手冊 →",
    "track_prompt_copy_btn": "複製指令",
    "track_pillars_heading": "三大核心工作流（藏寶圖 · 時間門 · 任意門）",
    "track_prompts_heading": "常用一句話 AI 指令卡",
    "track_skill_heading": "配套 MIT 開源技能：先審閱再安裝",
    "track_playbooks_heading": "專區深度實戰手冊",
    "track_faq_heading": "專區常見問答（FAQ）",
    "track_back_to_learn": "← 返回紫楓 AI 實戰教學網首頁",
    "track_back_to_hub_tpl": "← 返回 {short}",
    "track_breadcrumb_group": "AI 實戰工具專區",
    "track_safety_boundary_label": "安全底線：",
    "track_expected_outcome_label": "預期結果：",
    "track_skill_cta": "前往 GitHub 審閱原始碼 ↗",
    "track_hub_eyebrow_note": "MIT 開源技能 · 零依賴審計",
    "track_install_platform_label": "適用工具：",
    "track_install_copy_label": "複製安裝指令",
    "track_hub_nav_aria": "專區快速導覽",
    "track_hub_nav_label": "快速跳轉：",
    "track_nav_pillars": "三大工作流",
    "track_nav_prompts": "指令卡",
    "track_nav_skill": "開源技能",
    "track_nav_playbooks": "實戰手冊",
    "track_nav_faq": "常見 FAQ",
    "track_pager_aria": "專區導覽",
    "learn_eeat_scope_note": "實作程式碼與輸出皆依本章指定版本實測或參考一手文件校對；適用邊界與限制請併閱各節說明。",
    "learn_follow_html": (
        '下一章、新影片和新曲會先發在 <a href="https://www.youtube.com/@PurpleMapleAI?sub_confirmation=1" target="_blank" rel="noopener noreferrer">YouTube（訂閱）</a> 與 <a href="https://www.facebook.com/tbpfs2/" target="_blank" rel="noopener noreferrer">Facebook 粉專</a>。'
    ),
    "learn_eeat_footer_heading": "關於作者與勘誤回報",
    "learn_eeat_footer_bio_html": (
        '由 <a href="https://ai-purplemaple.com/about.html">王紫楓（紫楓 / Purple Maple）</a> 編著與維護。'
        '全站範例原始碼公開於 <a href="https://github.com/tbpfs/learning" target="_blank" rel="noopener noreferrer">GitHub</a>；'
        '若發現程式碼錯漏或推導瑕疵，歡迎透過 <a href="https://ai-purplemaple.com/contact.html">聯絡窗口</a> 回報。'
    ),
    "learn_related_articles_heading": "延伸實戰：主站工程長文剖析",
}


def chapter_short_title(ch: ChapterSpec) -> str:
    return ch.short_title or ch.title.split("（")[0]


def run_example(rel_path: str) -> tuple[str, str]:
    """Read source file and execute it to capture stdout."""
    script_path = REPO_ROOT / rel_path
    source = script_path.read_text(encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    return source, proc.stdout.strip()


def execute_all_examples(chapters: Sequence[ChapterSpec]) -> dict[str, tuple[str, str]]:
    """Execute each chapter script exactly once and cache (source_code, live_output) in memory."""
    cache: dict[str, tuple[str, str]] = {}
    for ch in chapters:
        cache[ch.id] = run_example(ch.file)
    return cache


def render_ad_slot(slot_label: str) -> str:
    """Render a CLS-safe responsive Google AdSense inter-chapter ad container when enabled."""
    if not ENABLE_MANUAL_AD_SLOTS:
        return ""
    escaped_label = html.escape(slot_label)
    return f"""
      <aside class="ad-slot-card" aria-label="{escaped_label}">
        <div class="ad-slot-label">ADVERTISEMENT · ({escaped_label})</div>
        <div class="ad-slot-inner">
          <ins class="adsbygoogle"
               style="display:block; text-align:center;"
               data-ad-client="{ADSENSE_CLIENT_ID}"
               data-ad-slot="{ADSENSE_IN_ARTICLE_SLOT_ID}"
               data-ad-layout="in-article"
               data-ad-format="fluid"
               data-full-width-responsive="true"></ins>
          <script>
               (adsbygoogle = window.adsbygoogle || []).push({{}});
          </script>
        </div>
      </aside>"""


def render_json_ld_script(payload: dict[str, Any]) -> str:
    """Serialize structured data safely via json.dumps, escaping </script> and HTML comments."""
    serialized = (
        json.dumps(payload, ensure_ascii=False, indent=2)
        .replace("</", "<\\/")
        .replace("<!--", "<\\!--")
    )
    indented = "\n".join(f"  {line}" for line in serialized.splitlines())
    return f'  <script type="application/ld+json">\n{indented}\n  </script>'


def render_hreflang_and_og_locale(locale_code: str, page_filename: str | None) -> str:
    """Render All-to-All bidirectional hreflang (zh-Hant, zh-Hans, en, x-default) & og:locale meta tags."""
    cur = LOCALE_BY_CODE[locale_code]
    lines: list[str] = []
    for loc in LOCALES:
        href = page_canonical_url(loc.code, page_filename)
        lines.append(f'  <link rel="alternate" hreflang="{loc.hreflang}" href="{href}">')
    x_def = page_canonical_url("zh-TW", page_filename)
    lines.append(f'  <link rel="alternate" hreflang="x-default" href="{x_def}">')
    lines.append(f'  <meta property="og:locale" content="{cur.og_locale}">')
    for loc in LOCALES:
        if loc.code != locale_code:
            lines.append(f'  <meta property="og:locale:alternate" content="{loc.og_locale}">')
    return "\n".join(lines)


def render_lang_switcher(locale_code: str, page_filename: str | None) -> str:
    """Render root-absolute language switcher (never index.html) placed cleanly in Hero."""
    items: list[str] = []
    for loc in LOCALES:
        href = page_root_href(loc.code, page_filename)
        if loc.code == locale_code:
            items.append(
                f'        <span class="lang-pill lang-pill-active" lang="{loc.html_lang}" aria-current="true">{html.escape(loc.switcher_label)}</span>'
            )
        else:
            items.append(
                f'        <a class="lang-pill" href="{href}" lang="{loc.html_lang}" hreflang="{loc.hreflang}">{html.escape(loc.switcher_label)}</a>'
            )
    return (
        '      <nav class="lang-switcher" aria-label="Language">\n'
        + "\n".join(items)
        + "\n      </nav>"
    )


def build_index_json_ld(
    locale_code: str,
    ui: dict[str, Any],
    chapters: Sequence[ChapterSpec],
    chapter_titles_short: str,
    guides: Sequence[LoadedGuide] = (),
) -> dict[str, Any]:
    """Build Schema.org Course JSON-LD with locale-isolated @id and hasPart links."""
    loc = LOCALE_BY_CODE[locale_code]
    index_url = page_canonical_url(locale_code, None)
    has_part = [
        {
            "@type": "TechArticle",
            "@id": f"{page_canonical_url(locale_code, f'guides/{g.slug}.html')}#article",
            "headline": g.editions[locale_code].title,
            "url": page_canonical_url(locale_code, f"guides/{g.slug}.html"),
        }
        for g in guides
    ] + [
        {
            "@type": "TechArticle",
            "@id": f"{page_canonical_url(locale_code, f'{ch.id}.html')}#article",
            "headline": f"{ch.badge} {ch.title}",
            "url": page_canonical_url(locale_code, f"{ch.id}.html"),
        }
        for ch in chapters
    ]
    return {
        "@context": "https://schema.org",
        "@type": "Course",
        "@id": f"{index_url}#course",
        "name": ui["course_name"],
        "description": ui["course_desc_tpl"].format(chapter_titles_short=chapter_titles_short),
        "url": index_url,
        "inLanguage": loc.jsonld_lang,
        "dateModified": SITE_LASTMOD,
        "isPartOf": {
            "@type": "WebSite",
            "@id": "https://ai-purplemaple.com/#website",
            "name": ui["brand_website_name"],
            "url": "https://ai-purplemaple.com/",
        },
        "provider": {
            "@type": "Person",
            "@id": "https://ai-purplemaple.com/#creator",
            "name": ui["brand_creator_name"],
            "url": "https://ai-purplemaple.com/",
            "sameAs": CREATOR_SAME_AS,
        },
        "copyrightHolder": {"@id": "https://ai-purplemaple.com/#creator"},
        "copyrightYear": 2026,
        "license": "https://ai-purplemaple.com/privacy.html#copyright",
        "speakable": {
            "@type": "SpeakableSpecification",
            "cssSelector": [".aeo-capsule", "header.hero h1"],
        },
        "hasPart": has_part,
    }


def build_chapter_json_ld(
    locale_code: str,
    ui: dict[str, Any],
    ch: ChapterSpec,
    yt_videos: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Build per-chapter Schema.org @graph with TechArticle, VideoObject, FAQPage, and BreadcrumbList."""
    loc = LOCALE_BY_CODE[locale_code]
    index_url = page_canonical_url(locale_code, None)
    ch_url = page_canonical_url(locale_code, f"{ch.id}.html")
    creator_ref = {
        "@type": "Person",
        "@id": "https://ai-purplemaple.com/#creator",
        "name": ui["brand_creator_name"],
        "url": "https://ai-purplemaple.com/",
        "sameAs": CREATOR_SAME_AS,
    }
    yt_meta = yt_videos.get(ch.id, yt_videos["ch01"])
    vid_id = yt_meta["video_id"]
    video_node = {
        "@type": "VideoObject",
        "@id": f"{ch_url}#video",
        "name": yt_meta["title"],
        "description": ui["video_desc_tpl"].format(badge=ch.badge, title=ch.title, summary=ch.summary),
        "thumbnailUrl": [
            f"https://i.ytimg.com/vi/{vid_id}/maxresdefault.jpg",
            f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg",
        ],
        "uploadDate": yt_meta["upload_date"],
        "inLanguage": "zh-Hant",
        "contentUrl": f"https://www.youtube.com/watch?v={vid_id}",
        "embedUrl": f"https://www.youtube.com/embed/{vid_id}",
        "author": creator_ref,
        "publisher": creator_ref,
    }
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "TechArticle",
                "@id": f"{ch_url}#article",
                "headline": ui["tech_article_headline_tpl"].format(badge=ch.badge, title=ch.title),
                "description": ui["chapter_desc_tpl"].format(badge=ch.badge, title=ch.title, summary=ch.summary),
                "url": ch_url,
                "mainEntityOfPage": ch_url,
                "image": "https://ai-purplemaple.com/assets/gallery/aily_03.jpg",
                "datePublished": "2026-03-01",
                "dateModified": ch.lastmod,
                "inLanguage": loc.jsonld_lang,
                "proficiencyLevel": "Beginner to Intermediate",
                "dependencies": "Python 3.12",
                "keywords": ", ".join(ch.keywords),
                "author": creator_ref,
                "publisher": creator_ref,
                "copyrightHolder": {"@id": "https://ai-purplemaple.com/#creator"},
                "copyrightYear": 2026,
                "license": "https://ai-purplemaple.com/privacy.html#copyright",
                "speakable": {
                    "@type": "SpeakableSpecification",
                    "cssSelector": [".aeo-capsule", "header.hero h1"],
                },
                "video": {"@id": f"{ch_url}#video"},
                "isPartOf": {
                    "@type": "Course",
                    "@id": f"{index_url}#course",
                    "name": ui["course_name"],
                    "url": index_url,
                },
            },
            video_node,
            {
                "@type": "FAQPage",
                "@id": f"{ch_url}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": faq.question,
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": faq.answer,
                        },
                    }
                    for faq in ch.interview_faqs
                ],
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"{ch_url}#breadcrumb",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": ui["breadcrumb_home_name"],
                        "item": index_url,
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": f"{ch.badge} {ch.title}",
                        "item": ch_url,
                    },
                ],
            },
        ],
    }


def render_video_lecture_section(
    ch: ChapterSpec,
    ui: dict[str, Any],
    yt_videos: dict[str, dict[str, Any]],
) -> str:
    """Render an embedded 16:9 YouTube lecture player and supplementary video links for the chapter."""
    yt_meta = yt_videos.get(ch.id, yt_videos["ch01"])
    vid_id = yt_meta["video_id"]
    vid_title = html.escape(yt_meta["title"])
    views_label = html.escape(yt_meta["views_label"])
    related_items = "\n".join(
        f'          <li>▶ <a href="https://www.youtube.com/watch?v={r_id}" target="_blank" rel="noopener noreferrer">{html.escape(r_title)}</a></li>'
        for r_id, r_title in yt_meta.get("related", [])
    )
    related_block = (
        f"""
        <div class="concepts-box" style="margin-top: 1rem; margin-bottom: 0;">
          <h3>{html.escape(ui["video_related_heading"])}</h3>
          <ul>
{related_items}
          </ul>
        </div>"""
        if related_items
        else ""
    )
    heading = html.escape(ui["video_heading_tpl"].format(views_label=yt_meta["views_label"]))
    return f"""
      <section class="chapter-card" id="video-lecture">
        <h2>{heading}</h2>
        <p class="chapter-summary">{html.escape(ui["video_intro"])}</p>
        <div class="video-embed-container" style="position: relative; width: 100%; padding-bottom: 56.25%; height: 0; overflow: hidden; border-radius: 6px; border: 1px solid var(--border); background: var(--code-bg);">
          <iframe
            src="https://www.youtube.com/embed/{vid_id}"
            title="{vid_title}"
            loading="lazy"
            style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; border: 0;"
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
            referrerpolicy="strict-origin-when-cross-origin"
            allowfullscreen></iframe>
        </div>
        <div class="meta-bar" style="margin-top: 0.85rem; margin-bottom: 0;">
          <span><strong>{html.escape(ui["video_main_label"])}</strong><a href="https://www.youtube.com/watch?v={vid_id}" target="_blank" rel="noopener noreferrer">{vid_title}</a></span>
          <span><a href="https://www.youtube.com/playlist?list=PLhxdaTcUMi3nRM5mtOdQgO4VEtAEsTiYd" target="_blank" rel="noopener noreferrer">{html.escape(ui["video_playlist_cta"])}</a></span>
        </div>{related_block}
      </section>"""


def render_comparison_table(table: ComparisonTable) -> str:
    """Render an accessible, mobile-scrollable HTML comparison table."""
    ths = "".join(f'<th scope="col">{html.escape(h)}</th>' for h in table.headers)
    body_rows: list[str] = []
    for row in table.rows:
        first_cell = f'<th scope="row">{html.escape(row[0])}</th>'
        other_cells = "".join(f"<td>{html.escape(cell)}</td>" for cell in row[1:])
        body_rows.append(f"              <tr>{first_cell}{other_cells}</tr>")
    rows_html = "\n".join(body_rows)
    return f"""
        <div class="table-responsive">
          <table class="comparison-table">
            <caption>{html.escape(table.caption)}</caption>
            <thead>
              <tr>{ths}</tr>
            </thead>
            <tbody>
{rows_html}
            </tbody>
          </table>
        </div>"""


def render_walkthrough(ch: ChapterSpec) -> str:
    """Render step-by-step memory & pointer state walkthrough cards."""
    steps_html: list[str] = []
    for step in ch.walkthrough_steps:
        steps_html.append(
            f"""
          <div class="step-card">
            <div class="step-title">{html.escape(step.step_label)}</div>
            <div class="state-pill"><code>{html.escape(step.state_snapshot)}</code></div>
            <p class="step-desc">{html.escape(step.explanation)}</p>
          </div>"""
        )
    return f"""
      <section class="chapter-card" id="walkthrough">
        <h2>{html.escape(ch.walkthrough_title)}</h2>
        <div class="walkthrough-grid">
{"".join(steps_html)}
        </div>
      </section>"""


def render_pitfalls(ch: ChapterSpec, ui: dict[str, Any]) -> str:
    """Render CPython 3.12 runtime internals & common implementation pitfalls."""
    items_html: list[str] = []
    for pf in ch.pitfalls:
        items_html.append(
            f"""
          <div class="pitfall-card">
            <h3>{html.escape(pf.title)}</h3>
            <p class="pitfall-symptom"><strong>{html.escape(ui["pitfall_symptom_label"])}</strong>{html.escape(pf.symptom)}</p>
            <p class="pitfall-fix"><strong>{html.escape(ui["pitfall_fix_label"])}</strong>{html.escape(pf.root_cause_and_fix)}</p>
          </div>"""
        )
    return f"""
      <section class="chapter-card" id="pitfalls">
        <h2>{html.escape(ui["pitfalls_heading"])}</h2>
        <div class="pitfall-list">
{"".join(items_html)}
        </div>
      </section>"""


def render_interview_section(ch: ChapterSpec, ui: dict[str, Any]) -> str:
    """Render LeetCode problem mapping table and expandable interview FAQs."""
    lc_rows: list[str] = []
    for lc in ch.leetcode_problems:
        lc_rows.append(
            f"              <tr>"
            f'<th scope="row">LeetCode #{lc.number}</th>'
            f"<td>{html.escape(lc.title)}</td>"
            f'<td><span class="diff-badge">{html.escape(lc.difficulty)}</span></td>'
            f"<td>{html.escape(lc.pattern)}</td>"
            f"</tr>"
        )
    lc_rows_html = "\n".join(lc_rows)

    faq_items: list[str] = []
    for faq_idx, faq in enumerate(ch.interview_faqs):
        open_attr = " open" if faq_idx == 0 else ""
        faq_items.append(
            f"""
          <details class="faq-item"{open_attr}>
            <summary>Q. {html.escape(faq.question)}</summary>
            <div class="faq-answer">
              <p>{html.escape(faq.answer)}</p>
            </div>
          </details>"""
        )

    caption = html.escape(ui["interview_table_caption_tpl"].format(badge=ch.badge))
    return f"""
      <section class="chapter-card" id="interview-faq">
        <h2>{html.escape(ui["interview_heading"])}</h2>
        <div class="table-responsive">
          <table class="comparison-table">
            <caption>{caption}</caption>
            <thead>
              <tr>
                <th scope="col">{html.escape(ui["interview_th_num"])}</th>
                <th scope="col">{html.escape(ui["interview_th_title"])}</th>
                <th scope="col">{html.escape(ui["interview_th_diff"])}</th>
                <th scope="col">{html.escape(ui["interview_th_pattern"])}</th>
              </tr>
            </thead>
            <tbody>
{lc_rows_html}
            </tbody>
          </table>
        </div>
        <div class="faq-list">
{"".join(faq_items)}
        </div>
      </section>"""


def render_feedback_section(
    chapter_slug: str,
    chapter_label: str,
    page_url: str,
    locale_code: str,
    ui: dict[str, Any],
    *,
    fb_mode: str = "api",
    is_guide: bool = False,
) -> str:
    """Render minimalist helpfulness vote + FB Group (zh-TW/zh-CN) or GitHub Issues (en) Q&A card."""
    note_form_html = ""
    if fb_mode == "api":
        note_form_html = f"""
        <form class="fb-note" id="fbNoteForm" hidden autocomplete="off">
          <input id="fbNoteInput" maxlength="200" placeholder="{html.escape(ui["fb_note_placeholder"])}" aria-label="{html.escape(ui["fb_note_aria"])}">
          <input class="fb-hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
          <button class="btn btn-secondary" id="fbNoteBtn" type="submit">{html.escape(ui["fb_note_submit"])}</button>
        </form>"""

    qa_url = GITHUB_ISSUES_URL if locale_code == "en" else FB_GROUP_URL
    qa_template = ui["qa_template_tpl"].format(chapter_label=chapter_label, page_url=page_url)
    fb_q_txt = ui["guide_fb_question"] if is_guide and "guide_fb_question" in ui else ui["fb_question"]
    qa_h_txt = ui["guide_qa_heading"] if is_guide and "guide_qa_heading" in ui else ui["qa_heading"]
    qa_b_txt = ui["guide_qa_body"] if is_guide and "guide_qa_body" in ui else ui["qa_body"]

    return f"""
      <section class="chapter-card fb-box" id="fbBox" data-chapter="{html.escape(chapter_slug)}" data-fb-mode="{html.escape(fb_mode)}">
        <div class="fb-row">
          <span class="fb-q">{html.escape(fb_q_txt)}</span>
          <div class="fb-btns">
            <button class="fb-chip" type="button" data-fb-vote="1" aria-pressed="false">{html.escape(ui["fb_yes"])}</button>
            <button class="fb-chip" type="button" data-fb-vote="-1" aria-pressed="false">{html.escape(ui["fb_no"])}</button>
          </div>
        </div>{note_form_html}
        <p class="fb-status" id="fbStatus" aria-live="polite"></p>
        <div class="community-qa-card" id="communityQa">
          <h3>{html.escape(qa_h_txt)}</h3>
          <p class="community-qa-desc">{html.escape(qa_b_txt)}</p>
          <div class="community-qa-actions">
            <a class="btn btn-primary" href="{qa_url}" target="_blank" rel="noopener noreferrer" data-qa-link="1">{html.escape(ui["qa_primary_cta"])}</a>
            <button class="btn btn-secondary qa-copy-btn" type="button" data-qa-template="{html.escape(qa_template, quote=True)}">{html.escape(ui["qa_copy_btn"])}</button>
          </div>
          <p class="fb-status" id="qaCopyStatus" aria-live="polite"></p>
        </div>
      </section>"""


def render_deep_dive_callout(ch: ChapterSpec, ui: dict[str, Any]) -> str:
    """Render an asymmetric information-gain callout on index.html linking to the standalone deep-dive page."""
    faq_previews = "\n".join(
        f'            <li><a href="{ch.id}.html#interview-faq">{html.escape(faq.question)}</a></li>'
        for faq in ch.interview_faqs
    )
    lc_badges = " · ".join(f"LeetCode #{lc.number}" for lc in ch.leetcode_problems)
    summary_text = html.escape(ui["deep_dive_summary_tpl"].format(badge=ch.badge))
    cta_text = html.escape(ui["deep_dive_cta_tpl"].format(badge=ch.badge))
    return f"""
        <details class="deep-dive-callout">
          <summary class="deep-dive-callout-header">
            <strong>{summary_text}</strong>
            <span class="lc-tag-row">{html.escape(lc_badges)}</span>
          </summary>
          <p class="deep-dive-table-hint"><strong>{html.escape(ui["deep_dive_table_label"])}</strong><a href="{ch.id}.html#comparison">{html.escape(ch.comparison_table.caption)}</a></p>
          <p class="deep-dive-table-hint"><strong>{html.escape(ui["deep_dive_faq_label"])}</strong></p>
          <ul class="deep-dive-faq-preview">
{faq_previews}
          </ul>
          <div class="deep-dive-action">
            <a class="btn btn-primary" href="{ch.id}.html">{cta_text}</a>
          </div>
        </details>"""


def render_affiliate_resources_section(
    locale_code: str,
    ui: dict[str, Any],
    resources: Sequence[AffiliateResource],
) -> str:
    """Render localized book & documentation comparison table (sponsored on zh-TW, non-sponsored on zh-CN/en)."""
    rows_html: list[str] = []
    for item in resources:
        rel_val = "sponsored noopener noreferrer" if item.is_sponsored else "noopener noreferrer"
        aff_attrs = (
            f' data-affiliate-partner="{html.escape(item.partner_id)}" data-affiliate-placement="index_table"'
            if (item.is_sponsored or locale_code == "zh-TW")
            else ""
        )
        rows_html.append(
            f"""              <tr>
                <td><strong>{html.escape(item.title)}</strong></td>
                <td>{html.escape(item.partner_label)}</td>
                <td>{html.escape(item.audience)}</td>
                <td>{html.escape(item.highlight)}</td>
                <td><a class="btn btn-secondary aff-btn" href="{html.escape(item.url)}" target="_blank" rel="{rel_val}"{aff_attrs}>{html.escape(item.cta_label)}</a></td>
              </tr>"""
        )
    rows_block = "\n".join(rows_html)
    return f"""
      <section class="study-guide-card affiliate-card" id="recommended-resources">
        <h2>{html.escape(ui["resources_heading"])}</h2>
        <p class="affiliate-disclosure">{html.escape(ui["resources_note"])}</p>
        <div class="table-responsive">
          <table class="comparison-table">
            <thead>
              <tr>
                <th>{html.escape(ui["resources_th_title"])}</th>
                <th>{html.escape(ui["resources_th_platform"])}</th>
                <th>{html.escape(ui["resources_th_audience"])}</th>
                <th>{html.escape(ui["resources_th_highlight"])}</th>
                <th>{html.escape(ui["resources_th_action"])}</th>
              </tr>
            </thead>
            <tbody>
{rows_block}
            </tbody>
          </table>
        </div>
      </section>"""


_ART_PKZIP = {
    "url": "https://ai-purplemaple.com/articles/client-side-pkzip-ico-binary-encoder.html",
    "zh-TW": "零外部依賴純前端實作：PKZIP STORE 與多解析度 ICO 二進位封裝器剖析",
    "zh-CN": "零外部依赖纯前端实现：PKZIP STORE 与多分辨率 ICO 二进制封装剖析",
    "en": "Zero-Dependency Binary Encoding in JS: PKZIP STORE & Multi-Size ICO Builder",
}
_ART_CLOUDRUN = {
    "url": "https://ai-purplemaple.com/articles/cloud-run-dockerignore-cloudflare-caching.html",
    "zh-TW": "Cloud Run 建置包 761MB 瘦身至 1MB 與 Cloudflare 快取排雷實錄",
    "zh-CN": "Cloud Run 构建包 761MB 瘦身至 1MB 与 Cloudflare 缓存排坑实录",
    "en": "Shrinking Cloud Run Build Context from 761 MB to 1 MB & Edge Cache Headers",
}
_ART_GCS_CAS = {
    "url": "https://ai-purplemaple.com/articles/gcs-cas-lockless-state-concurrency.html",
    "zh-TW": "不開資料庫也能防覆寫：GCS ifGenerationMatch 樂觀鎖與 CRDT 墓碑實作",
    "zh-CN": "不开数据库也能防覆盖：GCS ifGenerationMatch 乐观锁与 CRDT 墓碑实现",
    "en": "Lockless Optimistic Concurrency on Object Storage with ifGenerationMatch & CRDTs",
}
_ART_BUILD_PUBLIC = {
    "url": "https://ai-purplemaple.com/build-in-public.html",
    "zh-TW": "單人全端 CI/CD 與自動化測試工程筆記：零漂移部署護欄與 4 個實戰踩雷復盤",
    "zh-CN": "单人全端 CI/CD 与自动化测试工程笔记：零漂移部署护栏与 4 个实战踩坑复盘",
    "en": "Solo Full-Stack CI/CD & Automated Verification Gates: Zero-Drift Release Notes",
}

LEARN_TO_PORTFOLIO_ARTICLE_LINKS: dict[str, list[dict[str, str]]] = {
    "ch01": [_ART_PKZIP],
    "ch02": [_ART_PKZIP],
    "ch03": [_ART_PKZIP],
    "ch04": [_ART_PKZIP],
    "ch05": [_ART_PKZIP],
    "ch06": [_ART_PKZIP],
    "ch07": [_ART_PKZIP],
    "ai-coding-algorithm-traps": [_ART_PKZIP],
    "ai-engineering/ch07": [_ART_CLOUDRUN, _ART_GCS_CAS],
    "ai-engineering/ch08": [_ART_CLOUDRUN, _ART_GCS_CAS],
    "ai-engineering/ch09": [_ART_CLOUDRUN, _ART_GCS_CAS],
    "ai-engineering/ch10": [_ART_CLOUDRUN, _ART_GCS_CAS],
    "llm-rag-agent-system-design-interview": [_ART_CLOUDRUN, _ART_GCS_CAS],
    "code-review-ai-debugging-interview": [_ART_BUILD_PUBLIC],
    "big-tech-swe-interview-roadmap": [_ART_BUILD_PUBLIC],
    "github/ai-agent-playbook": [_ART_CLOUDRUN, _ART_BUILD_PUBLIC],
    "github/gemini-demolab": [_ART_BUILD_PUBLIC, _ART_CLOUDRUN],
}


def render_article_eeat_header(
    locale_code: str,
    ui: dict[str, Any],
    env_note: str,
    *,
    date_published: str | None = None,
    date_modified: str | None = None,
) -> str:
    """Render visible author byline, runtime verification badge, and scope boundary inside <article>."""
    dates_html = ""
    if date_published and date_modified:
        dates_html = f"\n          {render_dates_meta_html(locale_code, date_published, date_modified)}"
    return f"""
      <div class="learn-eeat-bar">
        <span><strong>{html.escape(ui["learn_eeat_author_prefix"])}</strong><a href="https://ai-purplemaple.com/about.html">{html.escape(ui["brand_anchor_footer"])}</a></span>
        <span><strong>{html.escape(ui["learn_eeat_env_label"])}</strong>{html.escape(env_note)}</span>{dates_html}
        <p class="learn-eeat-scope">{html.escape(ui["learn_eeat_scope_note"])}</p>
      </div>"""


def render_related_engineering_articles(
    page_key: str,
    locale_code: str,
    ui: dict[str, Any],
) -> str:
    """Render contextual cross-links from /learn/ chapters/guides back to main-site deep engineering articles."""
    entries = LEARN_TO_PORTFOLIO_ARTICLE_LINKS.get(page_key, [])
    if not entries:
        return ""
    items_html = "\n".join(
        f'          <li><a href="{html.escape(item["url"])}">{html.escape(item[locale_code])}</a></li>'
        for item in entries
    )
    return f"""
      <section class="chapter-card learn-related-articles" id="related-engineering">
        <h2>{html.escape(ui["learn_related_articles_heading"])}</h2>
        <ul>
{items_html}
        </ul>
      </section>"""


def render_article_eeat_footer(
    ui: dict[str, Any],
    *,
    source_file: str | None = None,
) -> str:
    """Render visible author bio, repo traceability, and errata contact box inside </article>."""
    src_line = ""
    if source_file:
        esc_src = html.escape(source_file)
        src_line = (
            f'<p><code>{esc_src}</code> · '
            f'<a href="https://github.com/tbpfs/learning/blob/main/{esc_src}" target="_blank" rel="noopener noreferrer">'
            f'{html.escape(ui["cta_chapter_github"])}</a></p>'
        )
    return f"""
      <aside class="chapter-card learn-author-box" aria-label="{html.escape(ui["learn_eeat_footer_heading"])}">
        <strong>{html.escape(ui["learn_eeat_footer_heading"])}</strong>
        <p>{ui["learn_eeat_footer_bio_html"]}</p>
        {src_line}
        <p class="learn-follow">{ui["learn_follow_html"]}</p>
      </aside>"""


def render_chapter_book_callout(
    locale_code: str,
    ch: ChapterSpec,
    ui: dict[str, Any],
    chapter_resources: dict[str, tuple[str, str]] | None = None,
) -> str:
    """Render Books.com.tw AP reading card on zh-TW, or non-sponsored official docs card on zh-CN / en."""
    if locale_code == "zh-TW":
        label, url = get_chapter_book_recommendation(ch.id)
        rel_val = "sponsored noopener noreferrer"
        aff_attrs = f' data-affiliate-partner="books_ap_{html.escape(ch.id)}" data-affiliate-placement="chapter_footer"'
    else:
        assert chapter_resources is not None
        label, url = chapter_resources[ch.id]
        rel_val = "noopener noreferrer"
        aff_attrs = ""
    return f"""
      <aside class="chapter-card affiliate-chapter-card" aria-label="{html.escape(ui["chapter_resource_aria"])}">
        <div class="aff-ch-row">
          <div>
            <strong>{html.escape(label)}</strong>
            <p class="affiliate-disclosure" style="margin: 0.3rem 0 0;">{html.escape(ui["chapter_resource_note"])}</p>
          </div>
          <a class="btn btn-secondary aff-btn" href="{html.escape(url)}" target="_blank" rel="{rel_val}"{aff_attrs}>{html.escape(ui["chapter_resource_cta"])}</a>
        </div>
      </aside>"""


def render_chapter_pager(
    locale_code: str,
    idx: int,
    chapters: Sequence[ChapterSpec],
    ui: dict[str, Any],
) -> str:
    """Render Prev / Home / Next navigation bar at the bottom of standalone chapter pages."""
    prev_ch = chapters[idx - 1] if idx > 0 else None
    next_ch = chapters[idx + 1] if idx + 1 < len(chapters) else None
    home_href = page_root_href(locale_code, None)

    prev_html = (
        f'<a class="pager-link" href="{prev_ch.id}.html">{html.escape(ui["pager_prev_tpl"].format(badge=prev_ch.badge, short=chapter_short_title(prev_ch)))}</a>'
        if prev_ch
        else f'<span class="pager-link pager-disabled">{html.escape(ui["pager_first"])}</span>'
    )
    next_html = (
        f'<a class="pager-link" href="{next_ch.id}.html">{html.escape(ui["pager_next_tpl"].format(badge=next_ch.badge, short=chapter_short_title(next_ch)))}</a>'
        if next_ch
        else f'<span class="pager-link pager-disabled">{html.escape(ui["pager_last"])}</span>'
    )
    return f"""
      <nav class="chapter-pager" aria-label="{html.escape(ui["pager_aria"])}">
        {prev_html}
        <a class="pager-link pager-home" href="{home_href}">{html.escape(ui["pager_home"])}</a>
        {next_html}
      </nav>"""


def render_shared_styles() -> str:
    """Return shared CSS styles — O'Reilly x MIT Press Classic CS Textbook aesthetic."""
    return """  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Newsreader:ital,opsz,wght@0,6..72,600;0,6..72,700;1,6..72,500&display=swap">
  <style>
    :root {
      /* O'Reilly x MIT Press Classic CS Textbook Palette */
      --bg: #f6f4ef;               /* Warm archival textbook paper */
      --surface: #ffffff;          /* Clean chapter sheet */
      --surface-alt: #f2efe7;      /* Soft warm marginalia inset */
      --border: #dcd5c7;           /* Archival hairline rule */
      --border-strong: #1c1917;    /* Crisp book typography rule */
      --text: #1c1917;             /* Rich charcoal editorial ink */
      --muted: #57534e;            /* Warm stone secondary text */
      --accent: #146c35;           /* Algorithm Forest Green (WCAG AA >= 5.6:1 on paper) */
      --accent-strong: #166534;    /* Deep Pine CTA */
      --accent-soft: #eef8f1;
      --success: #047857;          /* Verification Emerald */
      --warning: #b45309;          /* Textbook Amber Marginalia */
      --danger: #b91c1c;
      --code-bg: #161922;          /* High-contrast Dark Code Editor */
      --code-toolbar: #10131b;
      --code-text: #e6edf3;
      --code-muted: #9aa4b8;
      --code-border: #2a3040;
      --aily-split: linear-gradient(90deg, #fb7185 0% 50%, #38bdf8 50% 100%);
      --font-serif: "Newsreader", "Hiragino Mincho ProN", "Yu Mincho", "BIZ UDPMincho", "Noto Serif TC", Georgia, serif;
      --font-sans: "Hiragino Kaku Gothic ProN", "Yu Gothic", "Microsoft JhengHei", "Noto Sans TC", system-ui, -apple-system, sans-serif;
      --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    }
    :root:lang(zh-Hans) {
      --font-serif: "Newsreader", "Songti SC", "STSong", "SimSun", Georgia, serif;
      --font-sans: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Source Han Sans SC", system-ui, -apple-system, sans-serif;
    }
    :root:lang(en) {
      --font-serif: "Newsreader", Georgia, "Times New Roman", serif;
      --font-sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    }
    * { box-sizing: border-box; }
    html {
      scroll-behavior: smooth;
      -webkit-font-smoothing: antialiased;
      text-rendering: optimizeLegibility;
    }
    body {
      margin: 0;
      font-family: var(--font-sans);
      background-color: var(--bg);
      color: var(--text);
      line-height: 1.76;
      overflow-x: clip;
    }
    .skip-link {
      position: absolute;
      left: -9999px;
      top: 0;
      z-index: 999;
      background: var(--border-strong);
      color: #ffffff;
      padding: 0.65rem 1.1rem;
      font-weight: 700;
      font-size: 0.9rem;
      border-radius: 0 0 4px 0;
    }
    .skip-link:focus {
      left: 0.75rem;
      top: 0.5rem;
      outline: 3px solid var(--accent);
      outline-offset: 2px;
    }
    a {
      color: var(--accent);
      text-decoration: none;
      text-underline-offset: 3px;
    }
    a:hover {
      color: var(--accent-strong);
      text-decoration: underline;
    }
    code {
      font-family: var(--font-mono);
      font-size: 0.88em;
      background: var(--surface-alt);
      color: #14532d;
      padding: 0.12rem 0.38rem;
      border-radius: 3px;
      border: 1px solid #e4ded2;
    }
    pre code {
      background: transparent;
      color: inherit;
      padding: 0;
      border: none;
      font-size: inherit;
    }
    .container {
      max-width: 960px;
      margin: 0 auto;
      padding: 2.5rem 1.35rem 4rem;
    }

    /* Language Switcher Bar */
    .lang-switcher {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.45rem;
      margin-bottom: 1rem;
    }
    .lang-pill {
      display: inline-flex;
      align-items: center;
      padding: 0.24rem 0.72rem;
      min-height: 32px;
      border-radius: 3px;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text);
      font-size: 0.8rem;
      font-weight: 600;
      transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
    }
    a.lang-pill:hover {
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--accent-strong);
      text-decoration: none;
    }
    .lang-pill-active {
      background: var(--accent-strong);
      border-color: var(--accent-strong);
      color: #ffffff;
    }

    /* Book Cover Masthead Hero */
    header.hero {
      background: var(--surface);
      border: 1px solid var(--border);
      border-top: 3px solid var(--border-strong);
      border-left: 6px solid var(--accent);
      border-radius: 4px;
      padding: 2.25rem 2.15rem;
      margin-bottom: 2.25rem;
      box-shadow: 0 2px 10px rgba(28, 25, 23, 0.04);
    }
    .hero-eyebrow {
      display: inline-block;
      font-family: var(--font-mono);
      font-size: 0.78rem;
      font-weight: 600;
      letter-spacing: 0.06em;
      color: var(--accent-strong);
      background: var(--accent-soft);
      border: 1px solid #b6e0c5;
      padding: 0.22rem 0.65rem;
      border-radius: 3px;
      margin-bottom: 0.85rem;
    }
    .hero h1 {
      margin: 0 0 0.85rem;
      font-family: var(--font-serif);
      font-size: clamp(1.65rem, 3.2vw, 2.35rem);
      font-weight: 700;
      line-height: 1.28;
      letter-spacing: -0.01em;
      color: var(--text);
    }
    .hero p {
      margin: 0.5rem 0;
      color: var(--muted);
      font-size: 0.98rem;
    }
    .cta-group {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin-top: 1.5rem;
    }
    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 0.45rem;
      padding: 0.62rem 1.15rem;
      min-height: 44px;
      border-radius: 4px;
      border: 1.5px solid transparent;
      font-family: inherit;
      font-weight: 700;
      font-size: 0.9rem;
      cursor: pointer;
      transition: background-color 0.16s ease, color 0.16s ease, border-color 0.16s ease, transform 0.16s ease;
    }
    .btn:disabled {
      opacity: 0.55;
      cursor: not-allowed;
    }
    .btn:hover {
      transform: translateY(-1px);
      text-decoration: none;
    }
    .btn-primary {
      background: var(--accent-strong);
      border-color: var(--accent-strong);
      color: #ffffff;
    }
    .btn-primary:hover {
      background: var(--text);
      border-color: var(--text);
      color: #ffffff;
    }
    .btn-secondary {
      background: var(--surface);
      color: var(--text);
      border: 1.5px solid var(--border-strong);
    }
    .btn-secondary:hover {
      background: var(--text);
      color: #ffffff;
    }

    /* Syllabus Table of Contents */
    nav.toc, nav.chapter-switcher {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(235px, 1fr));
      gap: 0.85rem;
      margin-bottom: 1.85rem;
    }
    .toc-item {
      background: var(--surface);
      border: 1px solid var(--border);
      border-left: 3px solid var(--border);
      border-radius: 4px;
      padding: 0.95rem 1.1rem;
      display: block;
      transition: border-color 0.16s ease, background-color 0.16s ease;
    }
    .toc-item:hover {
      border-color: var(--accent);
      border-left-color: var(--accent);
      background: var(--accent-soft);
      text-decoration: none;
    }
    .toc-item[aria-current="page"] {
      border-color: var(--accent);
      border-left: 4px solid var(--accent-strong);
      background: var(--accent-soft);
    }
    .toc-item strong {
      display: block;
      color: var(--text);
      margin-top: 0.25rem;
      font-size: 0.94rem;
      line-height: 1.45;
    }
    .section-subnav {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.55rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 0.75rem 1rem;
      margin-bottom: 2rem;
      font-size: 0.86rem;
    }
    .section-subnav a {
      padding: 0.3rem 0.7rem;
      border-radius: 3px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      color: var(--text);
      font-weight: 600;
    }
    .section-subnav a:hover {
      background: var(--accent-strong);
      border-color: var(--accent-strong);
      color: #ffffff;
      text-decoration: none;
    }

    /* Textbook Chapter Cards */
    .chapter-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-top: 2.5px solid var(--border-strong);
      border-radius: 4px;
      padding: 1.85rem 2rem;
      margin-bottom: 2rem;
    }
    .chapter-card h2 {
      margin: 0 0 1rem;
      font-family: var(--font-serif);
      font-size: 1.38rem;
      font-weight: 700;
      color: var(--text);
      line-height: 1.35;
    }
    .chapter-header {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin-bottom: 0.7rem;
      padding-bottom: 0.65rem;
      border-bottom: 1px solid var(--border);
    }
    .badge {
      font-family: var(--font-mono);
      background: var(--accent-strong);
      color: #ffffff;
      border: 1px solid var(--accent-strong);
      padding: 0.16rem 0.6rem;
      border-radius: 3px;
      font-weight: 600;
      font-size: 0.78rem;
      letter-spacing: 0.04em;
    }
    .chapter-header h2 {
      margin: 0;
      font-size: 1.38rem;
    }
    .chapter-summary, .deep-intro-text {
      color: var(--muted);
      margin: 0.55rem 0 1.2rem;
      font-size: 0.98rem;
      line-height: 1.78;
    }
    .meta-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 1.2rem;
      font-size: 0.88rem;
      color: var(--muted);
      background: var(--surface-alt);
      border: 1px solid var(--border);
      padding: 0.65rem 1rem;
      border-radius: 4px;
      margin-bottom: 1.05rem;
    }

    /* Academic Complexity & Comparison Tables */
    .table-responsive {
      width: 100%;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
      margin: 1rem 0 1.4rem;
      border: 1px solid var(--border);
      border-top: 2px solid var(--border-strong);
      border-radius: 3px;
      background: var(--surface);
    }
    table.comparison-table {
      width: 100%;
      min-width: 560px;
      border-collapse: collapse;
      font-size: 0.9rem;
      text-align: left;
      font-variant-numeric: tabular-nums;
    }
    table.comparison-table caption {
      caption-side: top;
      text-align: left;
      padding: 0.78rem 1rem;
      font-family: var(--font-serif);
      font-weight: 700;
      font-size: 0.98rem;
      color: var(--text);
      border-bottom: 1px solid var(--border);
      background: var(--surface-alt);
    }
    table.comparison-table th,
    table.comparison-table td {
      padding: 0.74rem 1rem;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
      color: var(--muted);
    }
    table.comparison-table thead th {
      font-family: var(--font-mono);
      font-size: 0.8rem;
      color: var(--text);
      background: #ede9df;
      border-bottom: 1.5px solid var(--border-strong);
      font-weight: 600;
    }
    table.comparison-table tbody th {
      color: var(--text);
      font-weight: 700;
      width: 24%;
    }
    table.comparison-table tbody tr:hover td,
    table.comparison-table tbody tr:hover th {
      background: #faf9f5;
    }
    .diff-badge {
      display: inline-block;
      padding: 0.12rem 0.52rem;
      border-radius: 3px;
      font-family: var(--font-mono);
      font-size: 0.75rem;
      font-weight: 600;
      background: var(--accent-soft);
      color: var(--accent-strong);
      border: 1px solid #b6e0c5;
    }

    /* Step-by-Step Algorithm Walkthrough */
    .walkthrough-grid {
      display: grid;
      grid-template-columns: 1fr;
      gap: 0.95rem;
    }
    .step-card {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      border-radius: 4px;
      padding: 1.05rem 1.25rem;
    }
    .step-title {
      font-weight: 700;
      color: var(--text);
      margin-bottom: 0.5rem;
    }
    .state-pill {
      background: var(--code-bg);
      border: 1px solid var(--code-border);
      border-radius: 4px;
      padding: 0.5rem 0.8rem;
      margin-bottom: 0.55rem;
      font-family: var(--font-mono);
      font-size: 0.83rem;
      color: #7ee787;
      overflow-x: auto;
    }
    .step-desc {
      margin: 0;
      color: var(--muted);
      font-size: 0.93rem;
    }

    /* O'Reilly-Style Pitfall Marginalia Boxes */
    .pitfall-list {
      display: grid;
      gap: 1rem;
    }
    .pitfall-card {
      background: #fffbeb;
      border: 1px solid #e6cfa0;
      border-left: 4px solid var(--warning);
      border-radius: 4px;
      padding: 1.1rem 1.25rem;
    }
    .pitfall-card h3 {
      margin: 0 0 0.5rem;
      font-size: 1rem;
      font-weight: 700;
      color: #92400e;
    }
    .pitfall-symptom, .pitfall-fix {
      margin: 0.4rem 0 0;
      color: #44403c;
      font-size: 0.92rem;
    }

    /* FAQ & Textbook Accordions */
    .faq-list {
      display: grid;
      gap: 0;
      margin-top: 1.25rem;
      border-top: 2px solid var(--border-strong);
    }
    .faq-item {
      background: transparent;
      border: none;
      border-bottom: 1px solid var(--border);
      border-radius: 0;
      padding: 1rem 0.25rem;
    }
    .faq-item summary {
      cursor: pointer;
      font-weight: 700;
      color: var(--text);
      font-size: 0.98rem;
      list-style: none;
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 1rem;
    }
    .faq-item summary::-webkit-details-marker { display: none; }
    .faq-item summary::after {
      content: "+";
      font-family: var(--font-mono);
      color: var(--accent);
      font-size: 1.15rem;
      flex-shrink: 0;
    }
    .faq-item[open] summary { color: var(--accent-strong); }
    .faq-item[open] summary::after { content: "−"; }
    .faq-answer p {
      margin: 0.65rem 0 0;
      color: var(--muted);
      font-size: 0.94rem;
    }

    .deep-dive-callout {
      margin-top: 1.1rem;
      background: var(--accent-soft);
      border: 1px solid #b6e0c5;
      border-left: 4px solid var(--accent-strong);
      border-radius: 4px;
      padding: 0.95rem 1.2rem;
    }
    .deep-dive-callout-header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
      cursor: pointer;
      user-select: none;
      color: var(--text);
    }
    details.deep-dive-callout[open] .deep-dive-callout-header {
      margin-bottom: 0.65rem;
    }
    .code-accordion,
    .output-preview,
    .study-guide-accordion {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 0.9rem 1.15rem;
      margin-top: 0.8rem;
    }
    .code-accordion-summary,
    .study-guide-summary {
      cursor: pointer;
      font-weight: 700;
      font-size: 0.94rem;
      color: var(--accent-strong);
      user-select: none;
    }
    details.code-accordion[open] .code-accordion-summary,
    details.output-preview[open] .code-accordion-summary,
    details.study-guide-accordion[open] .study-guide-summary {
      margin-bottom: 0.85rem;
    }
    .lc-tag-row {
      font-family: var(--font-mono);
      font-size: 0.76rem;
      font-weight: 600;
      color: var(--accent-strong);
      background: #ffffff;
      border: 1px solid #b6e0c5;
      padding: 0.16rem 0.55rem;
      border-radius: 3px;
    }
    .deep-dive-table-hint {
      margin: 0.35rem 0;
      font-size: 0.9rem;
      color: var(--muted);
    }
    .deep-dive-faq-preview {
      margin: 0.35rem 0 0.95rem;
      padding-left: 1.25rem;
      font-size: 0.89rem;
      color: var(--muted);
    }
    .deep-dive-faq-preview li {
      margin-bottom: 0.25rem;
    }
    .deep-dive-action {
      display: flex;
      justify-content: flex-start;
    }
    .chapter-pager {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.85rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-top: 2px solid var(--border-strong);
      border-radius: 4px;
      padding: 1.1rem 1.35rem;
      margin-top: 2rem;
    }
    .pager-link {
      font-weight: 700;
      font-size: 0.92rem;
    }
    .pager-disabled {
      color: var(--muted);
      opacity: 0.5;
    }

    /* High-Contrast Dark Code Editor & Terminal Output inside Light Textbook */
    .code-container {
      border: 1.5px solid var(--border-strong);
      border-radius: 4px;
      overflow: hidden;
      background: var(--code-bg);
      color: var(--code-text);
      margin-bottom: 1rem;
    }
    .code-toolbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.5rem;
      padding: 0.5rem 1rem;
      background: var(--code-toolbar);
      border-bottom: 1px solid var(--code-border);
      font-family: var(--font-mono);
      font-size: 0.8rem;
      color: var(--code-muted);
    }
    .code-toolbar > span {
      min-width: 0;
      overflow-wrap: anywhere;
    }
    .copy-btn {
      background: #232838;
      color: #f1f5f9;
      border: 1px solid #3c455c;
      border-radius: 3px;
      padding: 0.45rem 0.9rem;
      min-height: 44px;
      min-width: 44px;
      white-space: nowrap;
      flex-shrink: 0;
      font-family: var(--font-mono);
      font-size: 0.78rem;
      font-weight: 600;
      cursor: pointer;
      transition: background-color 0.15s ease, border-color 0.15s ease;
    }
    .copy-btn:hover {
      background: var(--accent-strong);
      border-color: var(--accent);
      color: #ffffff;
    }
    pre {
      margin: 0;
      padding: 1.05rem 1.25rem;
      overflow-x: auto;
      font-family: var(--font-mono);
      font-size: 0.85rem;
      line-height: 1.62;
      color: var(--code-text);
    }
    .output-box {
      background: #10151d;
      border: 1px solid #263342;
      border-left: 4px solid #34d399;
      border-radius: 4px;
      padding: 0.8rem 1.05rem;
    }
    .output-label {
      font-family: var(--font-mono);
      font-size: 0.76rem;
      font-weight: 600;
      letter-spacing: 0.05em;
      color: #6ee7b7;
      margin-bottom: 0.4rem;
    }
    .output-pre {
      padding: 0;
      color: #d1fae5;
      background: transparent;
      font-size: 0.84rem;
    }

    /* Key Concepts Box */
    .concepts-box {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      border-radius: 4px;
      padding: 0.95rem 1.2rem;
      margin-bottom: 1.1rem;
    }
    .concepts-box h3 {
      margin: 0 0 0.5rem;
      font-size: 0.95rem;
      font-weight: 700;
      color: var(--accent-strong);
    }
    .concepts-box ul {
      margin: 0;
      padding-left: 1.2rem;
      color: var(--muted);
      font-size: 0.92rem;
    }
    .concepts-box li {
      margin-bottom: 0.35rem;
    }

    /* AdSense Slot (Clean Archival Frame, Hides Automatically When Unfilled) */
    .ad-slot-card {
      background: var(--surface);
      border: 1px dashed var(--border);
      border-radius: 4px;
      padding: 1rem 1.25rem;
      margin: 1.75rem 0 2.25rem;
      min-height: 140px;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }
    .ad-slot-card:has(ins[data-ad-status="unfilled"]) {
      display: none;
    }
    .ad-slot-label {
      font-family: var(--font-mono);
      font-size: 0.7rem;
      letter-spacing: 0.1em;
      color: var(--muted);
      text-align: center;
      margin-bottom: 0.5rem;
      opacity: 0.75;
    }
    .ad-slot-inner {
      min-height: 90px;
      width: 100%;
    }
    .study-guide-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-top: 2.5px solid var(--border-strong);
      border-radius: 4px;
      padding: 1.85rem 2rem;
      margin-top: 2rem;
      margin-bottom: 2rem;
    }
    .study-guide-card h2 {
      margin-top: 0;
      font-family: var(--font-serif);
      font-size: 1.35rem;
      color: var(--text);
    }
    .study-guide-card p, .study-guide-card li {
      color: var(--muted);
      font-size: 0.95rem;
    }

    /* Textbook Colophon Footer with Aily 2px Heterochromia Top Edge */
    .privacy-policy-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-left: 3px solid var(--accent);
      border-radius: 4px;
      padding: 1.2rem 1.45rem;
      margin-bottom: 1.5rem;
      text-align: left;
    }
    .privacy-policy-card h3 {
      margin: 0 0 0.5rem;
      font-family: var(--font-serif);
      font-size: 0.98rem;
      color: var(--text);
    }
    .privacy-policy-card p {
      margin: 0 0 0.5rem;
      font-size: 0.84rem;
      line-height: 1.68;
      color: var(--muted);
    }
    footer {
      text-align: center;
      color: var(--muted);
      font-size: 0.86rem;
      margin-top: 3rem;
      padding-top: 1.75rem;
      border-top: 2px solid transparent;
      border-image: var(--aily-split) 1;
    }

    /* Anonymous Feedback & Private Q&A Widget (Crisp Light Textbook Inputs) */
    .fb-hp {
      position: absolute !important;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0 0 0 0);
      white-space: nowrap;
      left: -9999px;
    }
    .fb-box {
      padding: 1.35rem 1.65rem;
    }
    .fb-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      flex-wrap: wrap;
    }
    .fb-q {
      font-weight: 700;
      font-size: 0.98rem;
      color: var(--text);
    }
    .fb-btns {
      display: flex;
      gap: 0.55rem;
      flex-wrap: wrap;
    }
    .fb-chip {
      min-height: 40px;
      padding: 0 1rem;
      border-radius: 4px;
      border: 1.5px solid var(--border);
      background: var(--surface-alt);
      color: var(--text);
      font: inherit;
      font-size: 0.88rem;
      font-weight: 600;
      cursor: pointer;
      transition: border-color 0.15s ease, background-color 0.15s ease;
    }
    .fb-chip:hover {
      border-color: var(--accent);
      background: var(--accent-soft);
    }
    .fb-chip.on.up {
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent-strong);
    }
    .fb-chip.on.down {
      background: #fef2f2;
      border-color: var(--danger);
      color: #991b1b;
    }
    .fb-note {
      display: flex;
      gap: 0.6rem;
      margin-top: 0.85rem;
      flex-wrap: wrap;
    }
    .fb-note[hidden] {
      display: none;
    }
    .fb-note input {
      flex: 1;
      min-width: min(100%, 190px);
      height: 42px;
      padding: 0 0.9rem;
      border-radius: 4px;
      border: 1.5px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      font-size: 0.9rem;
    }
    .fb-status {
      margin: 0.55rem 0 0;
      font-size: 0.86rem;
      font-weight: 600;
      color: var(--success);
      min-height: 1.1em;
    }
    .fb-status.err {
      color: var(--danger);
    }
    .fb-ask {
      margin-top: 0.95rem;
      padding-top: 0.9rem;
      border-top: 1px solid var(--border);
      font-size: 0.92rem;
    }
    .fb-ask summary {
      cursor: pointer;
      color: var(--accent-strong);
      font-weight: 700;
    }
    .fb-ask-sub {
      margin: 0.55rem 0 0.7rem;
      font-size: 0.85rem;
      color: var(--muted);
    }
    .fb-ask-form textarea {
      width: 100%;
      padding: 0.65rem 0.9rem;
      border-radius: 4px;
      border: 1.5px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      font-size: 0.92rem;
      resize: vertical;
    }
    .fb-ask-foot {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      margin-top: 0.65rem;
      flex-wrap: wrap;
    }

    /* Key Takeaway / AEO Definition Capsule */
    .aeo-capsule {
      background: var(--accent-soft);
      border: 1px solid #b6e0c5;
      border-left: 4px solid var(--accent-strong);
      border-radius: 4px;
      padding: 0.95rem 1.2rem;
      margin: 0 0 1.5rem;
      font-size: 0.95rem;
      color: var(--text);
      line-height: 1.75;
    }
    .aeo-capsule strong { color: var(--accent-strong); }
    .affiliate-disclosure {
      font-size: 0.84rem;
      color: var(--muted);
      margin: 0.25rem 0 0.9rem;
    }
    .aff-btn {
      white-space: nowrap;
      padding: 0.45rem 0.9rem;
      font-size: 0.85rem;
    }
    .aff-ch-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      flex-wrap: wrap;
    }

    /* Purple Maple Press Bookshelf, Book TOC, Diagrams, Quiz & Community Q&A */
    .read-progress {
      position: fixed;
      top: 0;
      left: 0;
      width: 100%;
      height: 3px;
      background: rgba(28, 25, 23, 0.08);
      z-index: 90;
      pointer-events: none;
    }
    .read-progress-bar {
      width: 100%;
      height: 100%;
      background: var(--accent);
      transform-origin: left center;
      transform: scaleX(0);
      will-change: transform;
    }
    .bookshelf-section {
      background: var(--surface);
      border: 1px solid var(--border);
      border-top: 3px solid var(--border-strong);
      border-radius: 4px;
      padding: 1.8rem 2rem;
      margin-bottom: 2.1rem;
    }
    .bookshelf-section h2 {
      margin: 0 0 0.55rem;
      font-family: var(--font-serif);
      font-size: 1.45rem;
      color: var(--text);
    }
    .bookshelf-intro {
      margin: 0 0 1.35rem;
      color: var(--muted);
      font-size: 0.94rem;
    }
    .bookshelf-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 1.35rem;
    }
    .book-card {
      display: grid;
      grid-template-columns: 148px minmax(0, 1fr);
      gap: 1.15rem;
      align-items: start;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent-strong);
      border-radius: 4px;
      padding: 1.1rem;
    }
    .book-cover-img {
      width: 100%;
      height: auto;
      display: block;
      border-radius: 4px;
      border: 1px solid var(--border);
      box-shadow: 0 4px 12px rgba(28, 25, 23, 0.1);
      background: var(--surface);
    }
    .book-card-body h3 {
      margin: 0.45rem 0 0.4rem;
      font-family: var(--font-serif);
      font-size: 1.08rem;
      line-height: 1.35;
      color: var(--text);
    }
    .book-card-body p {
      margin: 0 0 0.85rem;
      font-size: 0.87rem;
      color: var(--muted);
      line-height: 1.62;
    }
    .book-card-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }
    .book-card-actions .btn {
      padding: 0.46rem 0.82rem;
      min-height: 38px;
      font-size: 0.82rem;
    }
    .book-pill {
      display: inline-block;
      font-family: var(--font-mono);
      font-size: 0.72rem;
      font-weight: 600;
      padding: 0.14rem 0.52rem;
      border-radius: 3px;
      background: var(--accent-soft);
      color: var(--accent-strong);
      border: 1px solid #b6e0c5;
    }
    .book-hero-grid {
      display: grid;
      grid-template-columns: 200px minmax(0, 1fr);
      gap: 1.6rem;
      align-items: start;
    }
    .book-part-card {
      margin-bottom: 1.4rem;
    }
    .book-part-card h3 {
      margin: 0 0 0.75rem;
      font-family: var(--font-serif);
      font-size: 1.14rem;
      color: var(--accent-strong);
      border-bottom: 1px solid var(--border);
      padding-bottom: 0.4rem;
    }
    .book-toc-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.65rem;
    }
    .book-toc-row {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 0.85rem;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 0.85rem 1rem;
    }
    .book-toc-row.is-live {
      border-left: 4px solid var(--accent-strong);
      background: var(--surface);
    }
    .book-toc-row.is-soon {
      opacity: 0.84;
    }
    .book-toc-main strong {
      display: block;
      font-size: 0.96rem;
      color: var(--text);
      margin-bottom: 0.2rem;
    }
    .book-toc-main p {
      margin: 0;
      font-size: 0.85rem;
      color: var(--muted);
    }
    .status-live, .status-soon {
      flex-shrink: 0;
      font-family: var(--font-mono);
      font-size: 0.74rem;
      font-weight: 600;
      padding: 0.16rem 0.55rem;
      border-radius: 3px;
    }
    .status-live {
      background: var(--accent-soft);
      color: var(--accent-strong);
      border: 1px solid #b6e0c5;
    }
    .status-soon {
      background: #ece8de;
      color: var(--muted);
      border: 1px solid var(--border);
    }
    .book-container {
      max-width: 1120px;
    }
    .book-layout {
      display: grid;
      grid-template-columns: 245px minmax(0, 1fr);
      gap: 1.65rem;
      align-items: start;
    }
    .book-toc-drawer {
      position: sticky;
      top: 1.25rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-top: 2.5px solid var(--border-strong);
      border-radius: 4px;
      padding: 0.9rem 1rem;
      font-size: 0.84rem;
    }
    .book-toc-drawer summary {
      cursor: pointer;
      font-weight: 700;
      color: var(--text);
      margin-bottom: 0.65rem;
    }
    .book-sidebar-part {
      font-family: var(--font-mono);
      font-size: 0.72rem;
      color: var(--muted);
      margin: 0.75rem 0 0.3rem;
      font-weight: 600;
    }
    .book-sidebar-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.28rem;
    }
    .book-sidebar-link, .book-sidebar-soon {
      display: block;
      padding: 0.32rem 0.5rem;
      border-radius: 3px;
      line-height: 1.38;
    }
    .book-sidebar-link {
      color: var(--text);
      font-weight: 600;
    }
    .book-sidebar-link[aria-current="page"] {
      background: var(--accent-soft);
      color: var(--accent-strong);
      border-left: 3px solid var(--accent-strong);
    }
    .book-sidebar-soon {
      color: var(--muted);
      opacity: 0.72;
    }
    .book-prose {
      max-width: 74ch;
    }
    .book-prose p {
      margin: 0 0 1.05rem;
      color: var(--text);
      font-size: 0.99rem;
      line-height: 1.84;
    }
    .book-prose ul {
      margin: 0 0 1.1rem;
      padding-left: 1.3rem;
      color: var(--muted);
    }
    .book-prose li {
      margin-bottom: 0.42rem;
    }
    .editorial-callout {
      background: var(--accent-soft);
      border: 1px solid #b6e0c5;
      border-left: 4px solid var(--accent-strong);
      border-radius: 4px;
      padding: 0.95rem 1.15rem;
      margin: 1rem 0 1.35rem;
    }
    .editorial-callout strong {
      display: block;
      color: var(--accent-strong);
      margin-bottom: 0.3rem;
    }
    .diagram-figure {
      margin: 1rem 0 0;
      background: #fdfcf9;
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 1rem;
      text-align: center;
    }
    .diagram-figure svg {
      width: 100%;
      max-width: 760px;
      height: auto;
      display: block;
      margin: 0 auto;
    }
    .diagram-figure figcaption {
      margin-top: 0.65rem;
      font-size: 0.84rem;
      color: var(--muted);
    }
    .quiz-card {
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      border-radius: 4px;
      background: var(--surface-alt);
      padding: 1rem 1.15rem;
      margin: 0 0 1.1rem;
    }
    .quiz-card legend {
      font-weight: 700;
      color: var(--text);
      padding: 0 0.35rem;
      font-size: 0.96rem;
    }
    .quiz-options {
      display: grid;
      gap: 0.5rem;
      margin-top: 0.6rem;
    }
    .quiz-opt {
      text-align: left;
      padding: 0.62rem 0.9rem;
      min-height: 44px;
      border-radius: 4px;
      border: 1.5px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      font-size: 0.9rem;
      cursor: pointer;
      transition: border-color 0.15s ease, background-color 0.15s ease;
    }
    .quiz-opt:hover {
      border-color: var(--accent);
      background: var(--accent-soft);
    }
    .quiz-opt.is-correct {
      background: var(--accent-soft);
      border-color: var(--accent-strong);
      color: var(--accent-strong);
      font-weight: 700;
    }
    .quiz-opt.is-wrong {
      background: #fef2f2;
      border-color: var(--danger);
      color: #991b1b;
    }
    .quiz-feedback {
      margin: 0.7rem 0 0;
      font-size: 0.89rem;
      color: var(--text);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 0.65rem 0.85rem;
    }
    .community-qa-card {
      margin-top: 1.1rem;
      padding-top: 1rem;
      border-top: 1px solid var(--border);
    }
    .community-qa-card h3 {
      margin: 0 0 0.45rem;
      font-family: var(--font-serif);
      font-size: 1.06rem;
      color: var(--text);
    }
    .community-qa-desc {
      margin: 0 0 0.85rem;
      font-size: 0.88rem;
      color: var(--muted);
    }
    .community-qa-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.65rem;
    }
    .guide-feature-list {
      display: flex;
      flex-direction: column;
      gap: 0;
    }
    .guide-feature-item {
      padding: 1.15rem 0;
      border-top: 1px solid var(--border);
    }
    .guide-feature-item:last-child {
      padding-bottom: 0.2rem;
    }
    .guide-feature-meta {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.55rem 0.9rem;
      font-size: 0.82rem;
      color: var(--muted);
      margin-bottom: 0.45rem;
    }
    .guide-feature-item h3 {
      margin: 0 0 0.45rem;
      font-family: var(--font-serif);
      font-size: 1.24rem;
      line-height: 1.38;
      color: var(--text);
    }
    .guide-feature-item p {
      margin: 0 0 0.85rem;
      color: var(--muted);
      font-size: 0.94rem;
      line-height: 1.72;
      max-width: 74ch;
    }
    .guide-feature-points {
      margin: 0 0 0.95rem;
      padding-left: 1.2rem;
      color: var(--text);
      font-size: 0.9rem;
      line-height: 1.65;
    }
    .guide-feature-points li {
      margin-bottom: 0.3rem;
    }
    .dsa-section-header {
      margin: 2.2rem 0 1rem;
      padding-top: 1.4rem;
      border-top: 2px solid var(--border-strong);
    }
    .dsa-section-header h2 {
      margin: 0 0 0.35rem;
      font-family: var(--font-serif);
      font-size: 1.42rem;
      color: var(--text);
    }
    .dsa-section-header p {
      margin: 0;
      color: var(--muted);
      font-size: 0.94rem;
    }
    @media (max-width: 960px) {
      .bookshelf-grid {
        grid-template-columns: 1fr;
      }
      .book-layout {
        grid-template-columns: 1fr;
      }
      .book-toc-drawer {
        position: static;
      }
    }
    /* Interactive Algorithm Visualizer (Algo Lab — O'Reilly x MIT Press Editorial Style) */
    .algo-lab-card {
      border-top: 3px solid var(--accent);
    }
    .al-head-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.65rem;
      margin-bottom: 0.5rem;
    }
    .al-progress {
      display: inline-flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.45rem;
      font-size: 0.8rem;
      font-family: var(--font-mono);
      color: var(--muted);
    }
    .al-done-pill {
      display: inline-block;
      padding: 0.14rem 0.5rem;
      border-radius: 999px;
      background: var(--accent-soft);
      color: var(--accent-strong);
      border: 1px solid #b7e1c4;
      font-weight: 700;
    }
    .al-subtitle {
      margin: 0 0 1rem;
      color: var(--muted);
      font-size: 0.92rem;
    }
    .al-preset-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.45rem;
      margin-bottom: 1rem;
    }
    .al-preset-label {
      font-size: 0.84rem;
      font-weight: 700;
      color: var(--text);
    }
    .al-preset-btn {
      padding: 0.36rem 0.72rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text);
      font-family: var(--font-sans);
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
      transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
    }
    .al-preset-btn:hover {
      border-color: var(--accent);
    }
    .al-preset-btn.is-active {
      background: var(--accent);
      border-color: var(--accent);
      color: #ffffff;
    }
    .al-workspace {
      display: grid;
      grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
      gap: 1rem;
      align-items: stretch;
    }
    .al-stage-panel {
      display: flex;
      flex-direction: column;
      justify-content: center;
      min-height: 230px;
      padding: 1rem;
      border: 1px solid var(--border);
      border-radius: 8px;
      background: var(--bg);
      overflow-x: auto;
    }
    .al-svg {
      display: block;
      width: 100%;
      max-width: 540px;
      height: auto;
      margin: 0 auto;
    }
    .al-code-panel {
      display: flex;
      flex-direction: column;
      border-radius: 8px;
      border: 1px solid var(--code-border);
      background: var(--code-bg);
      color: var(--code-text);
      overflow: hidden;
    }
    .al-code-head {
      padding: 0.5rem 0.8rem;
      background: var(--code-toolbar);
      border-bottom: 1px solid var(--code-border);
      font-family: var(--font-mono);
      font-size: 0.76rem;
      color: var(--code-muted);
    }
    .al-code-body {
      padding: 0.55rem 0;
      font-family: var(--font-mono);
      font-size: 0.79rem;
      line-height: 1.62;
      overflow-x: auto;
      flex: 1 1 auto;
    }
    .al-code-line {
      display: flex;
      gap: 0.65rem;
      padding: 0.12rem 0.8rem;
      border-left: 3px solid transparent;
      white-space: pre;
    }
    .al-code-line.is-active {
      background: rgba(20, 108, 53, 0.34);
      border-left-color: #4ade80;
      color: #ffffff;
    }
    .al-ln {
      min-width: 1.5rem;
      text-align: right;
      color: #6b768d;
      user-select: none;
    }
    .al-vars-bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.45rem;
      margin-top: 0.85rem;
      padding: 0.6rem 0.85rem;
      border-radius: 6px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      font-size: 0.82rem;
    }
    .al-vars-title {
      font-weight: 700;
      color: var(--text);
      margin-right: 0.25rem;
    }
    .al-var-pill {
      display: inline-block;
      padding: 0.16rem 0.52rem;
      border-radius: 4px;
      background: var(--surface);
      border: 1px solid var(--border);
      font-family: var(--font-mono);
      font-size: 0.78rem;
      color: var(--text);
    }
    .al-note {
      margin: 0.75rem 0 0;
      padding: 0.72rem 0.95rem;
      border-radius: 6px;
      border-left: 4px solid var(--accent);
      background: var(--accent-soft);
      color: #14532d;
      font-size: 0.92rem;
      font-weight: 600;
      line-height: 1.6;
    }
    .al-controls {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.5rem;
      margin-top: 0.9rem;
    }
    .al-ctrl-btn {
      min-height: 36px;
      padding: 0.42rem 0.85rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font-family: var(--font-sans);
      font-size: 0.85rem;
      font-weight: 700;
      cursor: pointer;
    }
    .al-ctrl-btn:hover:not(:disabled) {
      border-color: var(--accent);
      color: var(--accent);
    }
    .al-ctrl-btn:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }
    .al-ctrl-btn.is-primary {
      background: var(--accent);
      border-color: var(--accent);
      color: #ffffff;
    }
    .al-ctrl-btn.is-primary:hover {
      background: var(--accent-strong);
      color: #ffffff;
    }
    .al-scrub-wrap {
      display: flex;
      align-items: center;
      gap: 0.65rem;
      flex: 1 1 200px;
      min-width: 170px;
    }
    .al-scrub {
      flex: 1 1 auto;
      accent-color: var(--accent);
      cursor: pointer;
    }
    .al-step-text {
      font-family: var(--font-mono);
      font-size: 0.8rem;
      color: var(--muted);
      white-space: nowrap;
    }
    .al-speed-wrap {
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      font-size: 0.8rem;
      color: var(--muted);
    }
    .al-speed-select {
      min-height: 34px;
      padding: 0.2rem 0.45rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font-family: var(--font-mono);
      font-size: 0.8rem;
    }
    .al-kbd-hint {
      margin: 0.6rem 0 0;
      font-size: 0.78rem;
      color: var(--muted);
    }
    .al-subhead {
      font-size: 0.76rem;
      font-weight: 700;
      font-family: var(--font-mono);
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.04em;
      margin-bottom: 0.4rem;
    }
    .al-tape {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 0.45rem;
    }
    .al-cell {
      min-width: 48px;
      padding: 0.38rem 0.45rem;
      border-radius: 6px;
      border: 1.5px solid var(--border-strong);
      background: var(--surface);
      text-align: center;
      transition: transform 0.16s ease, background 0.16s ease, opacity 0.16s ease;
    }
    .al-cell.al-active {
      border-color: var(--accent);
      background: var(--accent-soft);
      transform: translateY(-2px);
    }
    .al-cell.al-done {
      border-color: var(--accent);
      background: var(--accent);
      color: #ffffff;
    }
    .al-cell.al-done .al-cell-idx,
    .al-cell.al-done .al-cell-tag { color: #d8f5e3; }
    .al-cell.al-warn {
      border-color: var(--warning);
      background: #fef3c7;
    }
    .al-cell.al-err {
      border-color: var(--danger);
      background: #fee2e2;
    }
    .al-cell.al-dim {
      opacity: 0.35;
    }
    .al-cell-idx {
      display: block;
      font-size: 0.68rem;
      font-family: var(--font-mono);
      color: var(--muted);
    }
    .al-cell-val {
      display: block;
      font-size: 1rem;
      font-weight: 700;
      font-family: var(--font-mono);
    }
    .al-cell-tag {
      display: block;
      min-height: 0.9rem;
      font-size: 0.68rem;
      font-weight: 700;
      font-family: var(--font-mono);
      color: var(--accent-strong);
    }
    .al-ch02-grid {
      display: grid;
      grid-template-columns: minmax(0, 1.4fr) minmax(110px, 0.8fr);
      gap: 1rem;
      align-items: start;
    }
    .al-stack-box {
      min-height: 120px;
      padding: 0.5rem;
      border: 2px solid var(--border-strong);
      border-top: none;
      border-radius: 0 0 8px 8px;
      background: var(--surface);
      display: flex;
      flex-direction: column;
      justify-content: flex-end;
      gap: 0.35rem;
    }
    .al-stack-frame {
      padding: 0.3rem 0.5rem;
      border-radius: 4px;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      text-align: center;
      font-family: var(--font-mono);
      font-weight: 700;
    }
    .al-stack-frame.is-top {
      border-color: var(--warning);
      background: #fef3c7;
    }
    .al-bars {
      display: flex;
      align-items: flex-end;
      justify-content: center;
      gap: 0.55rem;
      min-height: 165px;
      padding-top: 1rem;
    }
    .al-bar-col {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 0.3rem;
      flex: 0 1 46px;
    }
    .al-bar {
      width: 100%;
      min-width: 34px;
      border-radius: 5px 5px 0 0;
      display: flex;
      align-items: flex-start;
      justify-content: center;
      padding-top: 0.25rem;
      font-family: var(--font-mono);
      font-size: 0.78rem;
      font-weight: 700;
      color: #ffffff;
      background: #57534e;
    }
    .al-bar.is-active { background: #b45309; }
    .al-bar.is-hit { background: var(--accent); }
    .al-bar.is-dim { opacity: 0.4; }
    .al-bar-idx {
      font-family: var(--font-mono);
      font-size: 0.72rem;
      color: var(--muted);
    }
    .al-kv-row {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
    }
    .al-kv {
      display: inline-block;
      padding: 0.22rem 0.55rem;
      border-radius: 5px;
      border: 1px solid var(--border);
      background: var(--surface);
      font-family: var(--font-mono);
      font-size: 0.78rem;
    }
    .al-kv.is-hit {
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--accent-strong);
      font-weight: 700;
    }
    .al-graph-meta {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 0.75rem;
      margin-top: 0.5rem;
      padding-top: 0.6rem;
      border-top: 1px dashed var(--border);
    }
    .al-dp-table {
      width: 100%;
      border-collapse: collapse;
      font-family: var(--font-mono);
      font-size: 0.8rem;
      background: var(--surface);
    }
    .al-dp-table th,
    .al-dp-table td {
      border: 1px solid var(--border);
      padding: 0.38rem 0.45rem;
      text-align: center;
    }
    .al-dp-table th {
      background: var(--surface-alt);
      font-weight: 700;
      white-space: nowrap;
    }
    .al-dp-table td.is-cur {
      background: var(--accent);
      color: #ffffff;
      font-weight: 700;
    }
    .al-dp-table td.is-ref {
      background: #fef3c7;
      color: #92400e;
      font-weight: 700;
    }
    .al-empty {
      font-size: 0.8rem;
      color: var(--muted);
      text-align: center;
      padding: 0.4rem;
    }
    @media (max-width: 820px) {
      .al-workspace {
        grid-template-columns: 1fr;
      }
      .al-ch02-grid,
      .al-graph-meta {
        grid-template-columns: 1fr;
      }
    }
    @media (max-width: 640px) {
      .container {
        padding: 1.5rem 1rem 3rem;
      }
      header.hero,
      .chapter-card,
      .study-guide-card,
      .bookshelf-section {
        padding: 1.35rem 1.15rem;
      }
      .book-card,
      .book-hero-grid {
        grid-template-columns: 1fr;
      }
      .book-cover-img {
        max-width: 200px;
      }
      .fb-note input {
        font-size: 16px;
      }
    }
    .learn-bgm-pill {
      position: fixed;
      right: 1rem;
      bottom: max(1rem, env(safe-area-inset-bottom));
      z-index: 60;
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      min-height: 44px;
      padding: 0.45rem 0.9rem;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: rgba(255, 255, 255, 0.94);
      color: var(--ink);
      font-family: var(--font-sans);
      font-size: 0.82rem;
      font-weight: 600;
      line-height: 1;
      cursor: pointer;
      box-shadow: 0 6px 20px rgba(15, 23, 42, 0.1);
      backdrop-filter: blur(8px);
      -webkit-backdrop-filter: blur(8px);
      transition: border-color 0.2s ease, background-color 0.2s ease, color 0.2s ease, transform 0.2s ease;
    }
    .learn-bgm-pill:hover {
      border-color: var(--accent);
      color: var(--accent-strong);
      transform: translateY(-1px);
    }
    .learn-bgm-pill.is-playing {
      border-color: var(--accent);
      background: var(--accent);
      color: #ffffff;
    }
    .learn-bgm-pill svg {
      width: 15px;
      height: 15px;
      flex-shrink: 0;
    }
    .learn-bgm-bars {
      display: inline-flex;
      align-items: flex-end;
      gap: 2px;
      height: 12px;
    }
    .learn-bgm-bars i {
      display: block;
      width: 2.5px;
      height: 4px;
      border-radius: 2px;
      background: currentColor;
      opacity: 0.55;
    }
    .learn-bgm-pill.is-playing .learn-bgm-bars i {
      opacity: 1;
      animation: learnBgmEq 1.1s ease-in-out infinite;
    }
    .learn-bgm-pill.is-playing .learn-bgm-bars i:nth-child(2) {
      animation-delay: 0.2s;
    }
    .learn-bgm-pill.is-playing .learn-bgm-bars i:nth-child(3) {
      animation-delay: 0.45s;
    }
    @keyframes learnBgmEq {
      0%, 100% { height: 4px; }
      50% { height: 12px; }
    }
    @media print {
      .learn-bgm-pill { display: none !important; }
    }
    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after {
        animation-duration: 0.01ms !important;
        transition-duration: 0.01ms !important;
        scroll-behavior: auto !important;
      }
    }
    .learn-eeat-bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.45rem 1rem;
      font-size: 0.85rem;
      line-height: 1.55;
      color: var(--muted);
      padding: 0.65rem 0.95rem;
      border: 1px solid var(--border);
      border-left: 3px solid var(--accent);
      border-radius: 4px;
      background: var(--surface);
      margin-bottom: 1.15rem;
    }
    .learn-eeat-bar strong {
      color: var(--text);
    }
    .learn-eeat-scope {
      flex-basis: 100%;
      margin: 0.1rem 0 0;
      font-size: 0.81rem;
      color: var(--muted);
    }
    .learn-related-articles ul {
      margin: 0.5rem 0 0;
      padding-left: 1.2rem;
    }
    .learn-related-articles li + li {
      margin-top: 0.4rem;
    }
    .learn-author-box {
      border-left: 3px solid var(--accent);
    }
    .learn-author-box p {
      margin: 0.45rem 0 0;
      font-size: 0.91rem;
      line-height: 1.72;
      color: var(--muted);
    }
    .track-pillar-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 1rem;
      margin-top: 1rem;
    }
    .track-pillar-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-top: 3px solid var(--accent);
      border-radius: 4px;
      padding: 1.15rem 1.15rem 1.05rem;
    }
    .track-pillar-card h3 {
      margin: 0.45rem 0 0.25rem;
      font-size: 1.04rem;
      line-height: 1.38;
      color: var(--text);
    }
    .track-pillar-sub {
      margin: 0 0 0.55rem;
      font-size: 0.86rem;
      font-weight: 600;
      color: var(--accent-strong);
    }
    .track-pillar-card p {
      margin: 0 0 0.65rem;
      font-size: 0.92rem;
      line-height: 1.68;
      color: var(--text);
    }
    .track-pillar-safety {
      margin: 0;
      padding-top: 0.55rem;
      border-top: 1px solid var(--border);
      font-size: 0.82rem;
      line-height: 1.55;
      color: var(--muted);
    }
    .prompt-card-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 1rem;
      margin-top: 1rem;
    }
    .prompt-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 1rem 1.05rem;
      display: flex;
      flex-direction: column;
      gap: 0.6rem;
    }
    .prompt-card-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
      flex-wrap: wrap;
    }
    .prompt-card h3 {
      margin: 0;
      font-size: 0.98rem;
      line-height: 1.38;
      color: var(--text);
    }
    .prompt-pre {
      margin: 0;
      padding: 0.78rem 0.85rem;
      border-radius: 4px;
      background: var(--code-bg);
      color: var(--code-text);
      border: 1px solid var(--code-border);
      font-family: var(--font-sans);
      font-size: 0.88rem;
      line-height: 1.6;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }
    .prompt-outcome {
      margin: 0;
      font-size: 0.84rem;
      line-height: 1.55;
      color: var(--muted);
    }
    .track-install-list {
      display: grid;
      gap: 0.85rem;
      margin: 1rem 0;
    }
    .track-install-item {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 0.85rem 0.95rem;
    }
    .track-install-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
      margin-bottom: 0.45rem;
      flex-wrap: wrap;
      font-size: 0.88rem;
      color: var(--text);
    }
    .prompt-card-head .copy-btn,
    .track-install-head .copy-btn {
      background: var(--surface-alt);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 3px;
      padding: 0.3rem 0.65rem;
      min-height: 36px;
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
    }
    .prompt-card-head .copy-btn:hover,
    .track-install-head .copy-btn:hover {
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent-strong);
    }
  </style>"""


def render_footer(ui: dict[str, Any]) -> str:
    """Render shared privacy policy, dual-license copyright notice & ecosystem footer with main-site trust links."""
    return f"""    <footer id="privacy">
      <div class="privacy-policy-card">
        <h3>{html.escape(ui["privacy_heading"])}</h3>
        <p>{ui["privacy_body_html"]}</p>
      </div>
      <p style="margin-bottom:0.45rem;">{html.escape(ui["footer_copyright_notice"])} · <a href="https://ai-purplemaple.com/privacy.html#copyright" style="color: var(--accent);">{html.escape(ui["footer_copyright_label"])}</a></p>
      <p>Created by <strong><a href="https://ai-purplemaple.com/" style="color: var(--accent);">{html.escape(ui["brand_anchor_footer"])}</a></strong> · <a href="https://ai-purplemaple.com/articles/" style="color: var(--muted);">Articles</a> · <a href="https://ai-purplemaple.com/about.html" style="color: var(--muted);">About</a> · <a href="https://ai-purplemaple.com/contact.html" style="color: var(--muted);">Contact</a> · <a href="https://ai-purplemaple.com/privacy.html" style="color: var(--muted);">Privacy</a> · <a href="https://ai-purplemaple.com/terms.html" style="color: var(--muted);">Terms</a> · <a href="https://github.com/tbpfs/learning" target="_blank" rel="noopener noreferrer" style="color: var(--muted);">{html.escape(ui["footer_github_label"])}</a></p>
    </footer>"""


def render_copy_script(ui: dict[str, Any], *, include_cms_fetch: bool, locale_code: str = "zh-TW") -> str:
    """Render copy button handler, localized feedback/Q&A client, focus BGM toggle, and (on zh-TW index only) CMS loader."""
    cms_block = ""
    if include_cms_fetch:
        cms_block = """
    if (typeof fetch === 'function') {
      fetch('https://ai-purplemaple.com/api/v1/content')
        .then(function (r) { return r && r.ok ? r.json() : null; })
        .then(function (payload) {
          if (!payload || !payload.ok || !payload.content || !Array.isArray(payload.content.tutorials) || payload.content.tutorials.length === 0) return;
          var container = document.getElementById('cms-tutorials-container');
          if (!container) return;
          payload.content.tutorials.forEach(function (tut, idx) {
            var sec = document.createElement('section');
            sec.className = 'chapter-card';
            var codeId = 'cms-code-' + idx;
            var header = document.createElement('div');
            header.className = 'chapter-header';
            var badge = document.createElement('span');
            badge.className = 'badge';
            badge.textContent = tut.category || '補充講義';
            var h2 = document.createElement('h2');
            h2.textContent = tut.title || '';
            header.appendChild(badge);
            header.appendChild(h2);

            var pSum = document.createElement('p');
            pSum.className = 'chapter-summary';
            pSum.textContent = (tut.summary || '') + (tut.explanation ? ' — ' + tut.explanation : '');

            var compRow = document.createElement('div');
            compRow.className = 'meta-bar';
            var pill = document.createElement('span');
            pill.textContent = tut.complexity || '時間 O(n) / 空間 O(1)';
            compRow.appendChild(pill);

            var wrap = document.createElement('div');
            wrap.className = 'code-container';
            var bar = document.createElement('div');
            bar.className = 'code-toolbar';
            var fnSpan = document.createElement('span');
            fnSpan.textContent = (tut.id || 'supplement_note') + '.py';
            var cpBtn = document.createElement('button');
            cpBtn.type = 'button';
            cpBtn.className = 'copy-btn';
            cpBtn.setAttribute('data-target', codeId);
            cpBtn.textContent = '複製程式碼';
            bar.appendChild(fnSpan);
            bar.appendChild(cpBtn);

            var pre = document.createElement('pre');
            var code = document.createElement('code');
            code.id = codeId;
            code.textContent = tut.code_python || '';
            pre.appendChild(code);
            wrap.appendChild(bar);
            wrap.appendChild(pre);

            sec.appendChild(header);
            sec.appendChild(pSum);
            sec.appendChild(compRow);
            sec.appendChild(wrap);
            container.appendChild(sec);
          });
          bindCopyButtons();
        })
        .catch(function () {});
    }"""

    bgm_i18n = LEARN_BGM_I18N.get(locale_code, LEARN_BGM_I18N["zh-TW"])
    js_msg = json.dumps(
        {
            "copied": ui["js_copied"],
            "errRate": ui["js_err_rate"],
            "errShort": ui["js_err_short"],
            "errLong": ui["js_err_long"],
            "errGeneric": ui["js_err_generic"],
            "fbThanks": ui["js_fb_thanks"],
            "fbLocalThanks": ui["js_fb_local_thanks"],
            "fbNoteOk": ui["js_fb_note_ok"],
            "qaCopyDone": ui["qa_copy_done"],
            "quizCorrect": ui["book_quiz_correct"],
            "quizWrong": ui["book_quiz_wrong"],
            "bgmOff": bgm_i18n["off"],
            "bgmOn": bgm_i18n["on"],
            "bgmAria": bgm_i18n["aria"],
            "bgmUrl": LEARN_BGM_URL,
        },
        ensure_ascii=False,
    )

    return f"""  <script>
    var UI_MSG = {js_msg};
    function copyTextSafe(text, onDone) {{
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {{
        navigator.clipboard.writeText(text).then(onDone).catch(function () {{ fallbackCopy(text, onDone); }});
      }} else {{
        fallbackCopy(text, onDone);
      }}
    }}
    function fallbackCopy(text, onDone) {{
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      try {{ document.execCommand('copy'); if (onDone) onDone(); }} catch (_) {{}}
      document.body.removeChild(ta);
    }}
    function bindCopyButtons() {{
      document.querySelectorAll('.copy-btn').forEach(function (btn) {{
        if (btn.getAttribute('data-bound') === '1') return;
        btn.setAttribute('data-bound', '1');
        btn.addEventListener('click', function () {{
          var targetId = btn.getAttribute('data-target');
          var codeEl = document.getElementById(targetId);
          if (!codeEl) return;
          copyTextSafe(codeEl.textContent || '', function () {{
            var orig = btn.textContent;
            btn.textContent = UI_MSG.copied;
            if (typeof window.gtag === 'function') {{
              window.gtag('event', 'copy_code', {{ chapter_target: targetId }});
            }}
            setTimeout(function () {{ btn.textContent = orig; }}, 1500);
          }});
        }});
      }});
    }}
    bindCopyButtons();
    document.querySelectorAll('.qa-copy-btn').forEach(function (btn) {{
      btn.addEventListener('click', function () {{
        var tpl = btn.getAttribute('data-qa-template') || '';
        var st = document.getElementById('qaCopyStatus');
        copyTextSafe(tpl, function () {{
          var orig = btn.textContent;
          btn.textContent = UI_MSG.qaCopyDone;
          if (st) st.textContent = UI_MSG.qaCopyDone;
          if (typeof window.gtag === 'function') {{
            window.gtag('event', 'copy_qa_template', {{ site: 'learn' }});
          }}
          setTimeout(function () {{ btn.textContent = orig; }}, 2000);
        }});
      }});
    }});
    document.querySelectorAll('[data-qa-link]').forEach(function (el) {{
      el.addEventListener('click', function () {{
        if (typeof window.gtag === 'function') {{
          window.gtag('event', 'community_qa_click', {{ site: 'learn', href: el.getAttribute('href') || '' }});
        }}
      }});
    }});
    document.querySelectorAll('.quiz-opt').forEach(function (btn) {{
      btn.addEventListener('click', function () {{
        var card = btn.closest('.quiz-card');
        if (!card) return;
        var chosen = Number(btn.getAttribute('data-opt-idx'));
        var correct = Number(card.getAttribute('data-answer-idx'));
        card.querySelectorAll('.quiz-opt').forEach(function (b) {{
          var idx = Number(b.getAttribute('data-opt-idx'));
          b.classList.remove('is-correct', 'is-wrong');
          b.setAttribute('aria-pressed', idx === chosen ? 'true' : 'false');
          if (idx === correct) b.classList.add('is-correct');
          else if (idx === chosen) b.classList.add('is-wrong');
        }});
        var fb = card.querySelector('.quiz-feedback');
        if (fb) {{
          var prefix = (chosen === correct ? UI_MSG.quizCorrect : UI_MSG.quizWrong).trim();
          var exp = fb.getAttribute('data-explanation') || '';
          fb.textContent = prefix + ' ' + exp;
          fb.hidden = false;
        }}
      }});
    }});
    (function () {{
      var bar = document.getElementById('readProgressBar');
      if (!bar) return;
      function updateBar() {{
        var doc = document.documentElement;
        var maxScroll = Math.max(1, doc.scrollHeight - window.innerHeight);
        var ratio = Math.min(1, Math.max(0, window.scrollY / maxScroll));
        bar.style.transform = 'scaleX(' + ratio.toFixed(4) + ')';
      }}
      window.addEventListener('scroll', updateBar, {{ passive: true }});
      updateBar();
    }})();
    document.querySelectorAll('[data-affiliate-partner]').forEach(function (el) {{
      el.addEventListener('click', function () {{
        if (typeof window.gtag === 'function') {{
          window.gtag('event', 'affiliate_click', {{
            partner: el.getAttribute('data-affiliate-partner') || '',
            site: 'learn',
            placement: el.getAttribute('data-affiliate-placement') || 'unknown'
          }});
        }}
      }});
    }});
    (function () {{
      var fbBox = document.getElementById('fbBox');
      if (!fbBox) return;
      var chId = fbBox.getAttribute('data-chapter') || '';
      var fbMode = fbBox.getAttribute('data-fb-mode') || 'api';
      var apiBase = ['https://ai-purplemaple.com', 'api', 'v1'].join('/');
      var fbKey = 'learnFb:' + chId;
      var curVote = 0;

      function setStatus(el, msg, isErr) {{
        if (!el) return;
        el.classList.toggle('err', Boolean(isErr));
        el.textContent = msg || '';
      }}

      function errText(code) {{
        if (code === 'rate_limited') return UI_MSG.errRate;
        if (code === 'too_short') return UI_MSG.errShort;
        if (code === 'too_long') return UI_MSG.errLong;
        return UI_MSG.errGeneric;
      }}

      function setFbBtns(v) {{
        curVote = v;
        fbBox.querySelectorAll('[data-fb-vote]').forEach(function (b) {{
          var bv = Number(b.getAttribute('data-fb-vote'));
          var on = bv === v;
          b.classList.toggle('on', on);
          b.classList.toggle('up', bv === 1 && on);
          b.classList.toggle('down', bv === -1 && on);
          b.setAttribute('aria-pressed', on ? 'true' : 'false');
        }});
      }}

      function postJson(endpoint, body) {{
        return fetch(apiBase + '/' + endpoint, {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(body)
        }}).then(function (r) {{
          return r.json().catch(function () {{ return {{}}; }}).then(function (d) {{
            if (!r.ok) throw new Error((d && d.error) || 'error');
            return d;
          }});
        }});
      }}

      try {{
        var saved = Number(localStorage.getItem(fbKey) || 0);
        if (saved === 1 || saved === -1) setFbBtns(saved);
      }} catch (_) {{}}

      var fbStatus = document.getElementById('fbStatus');
      var noteForm = document.getElementById('fbNoteForm');

      fbBox.querySelectorAll('[data-fb-vote]').forEach(function (btn) {{
        btn.addEventListener('click', function () {{
          var vote = Number(btn.getAttribute('data-fb-vote'));
          var prevVote = curVote;
          if (fbMode === 'local') {{
            if (vote === prevVote) {{
              setStatus(fbStatus, UI_MSG.fbLocalThanks, false);
              return;
            }}
            setFbBtns(vote);
            try {{ localStorage.setItem(fbKey, String(vote)); }} catch (_) {{}}
            setStatus(fbStatus, UI_MSG.fbLocalThanks, false);
            if (typeof window.gtag === 'function') {{
              window.gtag('event', 'chapter_feedback', {{ chapter_id: chId, vote: vote }});
            }}
            return;
          }}
          if (typeof fetch !== 'function') return;
          if (vote === prevVote) {{
            if (noteForm) noteForm.hidden = false;
            setStatus(fbStatus, UI_MSG.fbThanks, false);
            return;
          }}
          setFbBtns(vote);
          postJson('learn-feedback', {{ slug: chId, vote: vote, note: '' }})
            .then(function () {{
              try {{ localStorage.setItem(fbKey, String(vote)); }} catch (_) {{}}
              if (noteForm) noteForm.hidden = false;
              setStatus(fbStatus, UI_MSG.fbThanks, false);
              if (typeof window.gtag === 'function') {{
                window.gtag('event', 'chapter_feedback', {{ chapter_id: chId, vote: vote }});
              }}
            }})
            .catch(function (err) {{
              setFbBtns(prevVote);
              setStatus(fbStatus, errText(err && err.message), true);
            }});
        }});
      }});

      if (noteForm && fbMode === 'api' && typeof fetch === 'function') {{
        noteForm.addEventListener('submit', function (e) {{
          e.preventDefault();
          var inp = document.getElementById('fbNoteInput');
          var noteBtn = document.getElementById('fbNoteBtn');
          var note = ((inp && inp.value) || '').trim();
          if (!note) return;
          var hp = noteForm.elements.website ? noteForm.elements.website.value : '';
          if (noteBtn) noteBtn.disabled = true;
          postJson('learn-feedback', {{ slug: chId, vote: curVote || 1, note: note, website: hp }})
            .then(function () {{
              if (inp) inp.value = '';
              noteForm.hidden = true;
              setStatus(fbStatus, UI_MSG.fbNoteOk, false);
            }})
            .catch(function (err) {{
              setStatus(fbStatus, errText(err && err.message), true);
            }})
            .finally(function () {{
              if (noteBtn) noteBtn.disabled = false;
            }});
        }});
      }}
    }})();
    (function () {{
      if (typeof document === 'undefined' || !document.body || typeof Audio !== 'function') return;
      var BGM_KEY = 'pm_learn_bgm_enabled';
      var TARGET_VOL = 0.28;
      var audio = null;
      var fadeTimer = null;
      var isPlaying = false;
      var wantPlay = false;

      var btn = document.createElement('button');
      btn.type = 'button';
      btn.id = 'learn-bgm-pill';
      btn.className = 'learn-bgm-pill';
      btn.setAttribute('aria-pressed', 'false');
      btn.setAttribute('aria-label', UI_MSG.bgmAria);

      var bars = document.createElement('span');
      bars.className = 'learn-bgm-bars';
      bars.setAttribute('aria-hidden', 'true');
      bars.appendChild(document.createElement('i'));
      bars.appendChild(document.createElement('i'));
      bars.appendChild(document.createElement('i'));

      var labelEl = document.createElement('span');
      labelEl.textContent = UI_MSG.bgmOff;
      btn.appendChild(bars);
      btn.appendChild(labelEl);
      document.body.appendChild(btn);

      function syncBtn() {{
        btn.classList.toggle('is-playing', isPlaying);
        btn.setAttribute('aria-pressed', isPlaying ? 'true' : 'false');
        labelEl.textContent = isPlaying ? UI_MSG.bgmOn : UI_MSG.bgmOff;
      }}

      function clearFade() {{
        if (fadeTimer) {{
          clearInterval(fadeTimer);
          fadeTimer = null;
        }}
      }}

      function fadeTo(target, ms, onDone) {{
        clearFade();
        if (!audio) {{ if (onDone) onDone(); return; }}
        var start = audio.volume;
        var steps = Math.max(1, Math.round(ms / 30));
        var step = 0;
        fadeTimer = setInterval(function () {{
          step += 1;
          var t = Math.min(1, step / steps);
          try {{ audio.volume = Math.max(0, Math.min(1, start + (target - start) * t)); }} catch (_) {{}}
          if (t >= 1) {{
            clearFade();
            if (onDone) onDone();
          }}
        }}, 30);
      }}

      function ensureAudio() {{
        if (!audio) {{
          audio = new Audio();
          audio.loop = true;
          audio.preload = 'none';
          audio.volume = 0;
          audio.src = UI_MSG.bgmUrl;
        }}
        return audio;
      }}

      function startBgm() {{
        var a = ensureAudio();
        wantPlay = true;
        try {{ localStorage.setItem(BGM_KEY, '1'); }} catch (_) {{}}
        a.volume = 0;
        var p = a.play();
        if (p && typeof p.then === 'function') {{
          p.then(function () {{
            isPlaying = true;
            syncBtn();
            fadeTo(TARGET_VOL, 450);
          }}).catch(function () {{
            isPlaying = false;
            syncBtn();
          }});
        }} else {{
          isPlaying = true;
          syncBtn();
          fadeTo(TARGET_VOL, 450);
        }}
      }}

      function stopBgm(persistOff) {{
        if (persistOff) {{
          wantPlay = false;
          try {{ localStorage.setItem(BGM_KEY, '0'); }} catch (_) {{}}
        }}
        isPlaying = false;
        syncBtn();
        if (!audio) return;
        fadeTo(0, 300, function () {{
          try {{ audio.pause(); }} catch (_) {{}}
        }});
      }}

      btn.addEventListener('click', function () {{
        if (isPlaying) {{
          stopBgm(true);
        }} else {{
          startBgm();
        }}
      }});

      document.addEventListener('visibilitychange', function () {{
        if (document.hidden) {{
          if (isPlaying) stopBgm(false);
        }} else if (wantPlay && !isPlaying) {{
          startBgm();
        }}
      }});

      // Mutual exclusion with embedded YouTube video lectures
      document.addEventListener('click', function (ev) {{
        var target = ev.target;
        if (target && typeof target.closest === 'function' && target.closest('.yt-facade-btn, .video-lecture-card a, iframe')) {{
          if (isPlaying) stopBgm(true);
        }}
      }});
      window.addEventListener('blur', function () {{
        var ae = document.activeElement;
        if (ae && ae.tagName === 'IFRAME' && isPlaying) {{
          stopBgm(true);
        }}
      }});
    }})();{cms_block}
  </script>"""


def render_workbench_tracks_section(
    locale_code: str,
    ui: dict[str, Any],
    tracks: Sequence[LoadedTrack],
) -> str:
    """Render the reusable AI Workbench Tracks showcase at the top of /learn/."""
    if not tracks:
        return ""
    cards: list[str] = []
    for tr in tracks:
        ed = tr.hub_editions[locale_code]
        hub_href = html.escape(page_root_href(locale_code, f"{tr.track_id}/"))
        pillar_items = "\n".join(
            f"              <li><strong>{html.escape(p.step)}</strong> {html.escape(p.title)}</li>"
            for p in ed.pillars
        )
        playbook_cta = ""
        if tr.playbooks:
            first_pb = tr.playbooks[0].editions[locale_code]
            pb_href = html.escape(page_root_href(locale_code, f"{tr.track_id}/{first_pb.slug}.html"))
            playbook_cta = f'\n                <a class="btn btn-secondary" href="{pb_href}">{html.escape(ui["track_cta_playbook"])}</a>'
        cards.append(
            f"""          <section class="guide-feature-item">
            <div class="guide-feature-meta">
              <span class="book-pill">{html.escape(ed.badge)}</span>
              <span>{html.escape(ui["track_hub_eyebrow_note"])}</span>
              <span><time datetime="{html.escape(ed.date_published)}">{html.escape(ed.date_published)}</time></span>
            </div>
            <h3><a href="{hub_href}" style="color: inherit;">{html.escape(ed.title)}</a></h3>
            <p>{html.escape(ed.description)}</p>
            <ul class="guide-feature-points">
{pillar_items}
            </ul>
            <div class="book-card-actions">
              <a class="btn btn-primary" href="{hub_href}">{html.escape(ui["track_cta_open"])}</a>{playbook_cta}
            </div>
          </section>"""
        )
    joined = "\n".join(cards)
    return f"""
      <section class="bookshelf-section" id="ai-workbench-tracks" aria-labelledby="aiWorkbenchTracksHeading">
        <h2 id="aiWorkbenchTracksHeading">{html.escape(ui["tracks_section_heading"])}</h2>
        <p class="bookshelf-intro">{html.escape(ui["tracks_section_intro"])}</p>
        <div class="guide-feature-list">
{joined}
        </div>
      </section>"""


def build_track_hub_json_ld(
    locale_code: str,
    ui: dict[str, Any],
    track: LoadedTrack,
) -> dict[str, Any]:
    """Build Schema.org @graph (CollectionPage + SoftwareSourceCode + FAQPage + BreadcrumbList) for a Track Hub."""
    loc = LOCALE_BY_CODE[locale_code]
    ed = track.hub_editions[locale_code]
    home_url = page_canonical_url(locale_code, None)
    hub_url = page_canonical_url(locale_code, f"{track.track_id}/")
    creator_ref = {
        "@type": "Person",
        "@id": "https://ai-purplemaple.com/#creator",
        "name": ui["brand_creator_name"],
        "url": "https://ai-purplemaple.com/",
        "sameAs": CREATOR_SAME_AS,
    }
    sk = ed.skill
    sw_id_ref = f"{hub_url}#software"
    has_part = [
        {
            "@type": "TechArticle",
            "name": pb.editions[locale_code].title,
            "url": page_canonical_url(locale_code, f"{track.track_id}/{pb.slug}.html"),
        }
        for pb in track.playbooks
    ]
    collection_node: dict[str, Any] = {
        "@type": "CollectionPage",
        "@id": f"{hub_url}#collection",
        "name": ed.title,
        "description": ed.description,
        "url": hub_url,
        "inLanguage": loc.jsonld_lang,
        "datePublished": ed.date_published,
        "dateModified": ed.date_modified,
        "keywords": ", ".join(ed.keywords),
        "author": creator_ref,
        "publisher": creator_ref,
        "mentions": [{"@id": sw_id_ref}],
        "hasPart": has_part,
        "isPartOf": {
            "@type": "Course",
            "@id": f"{home_url}#course",
            "name": ui["course_name"],
            "url": home_url,
        },
    }
    graph: list[dict[str, Any]] = [
        collection_node,
        {
            "@type": "SoftwareSourceCode",
            "@id": sw_id_ref,
            "name": sk.name,
            "description": sk.summary,
            "codeRepository": sk.repo_url,
            "programmingLanguage": sk.programming_language,
            "license": sk.license_url,
            "version": sk.version,
            "author": {"@id": "https://ai-purplemaple.com/#creator"},
            "creator": {"@id": "https://ai-purplemaple.com/#creator"},
        },
        {
            "@type": "FAQPage",
            "@id": f"{hub_url}#faq",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": faq.question,
                    "acceptedAnswer": {"@type": "Answer", "text": faq.answer},
                }
                for faq in ed.faqs
            ],
        },
        {
            "@type": "BreadcrumbList",
            "@id": f"{hub_url}#breadcrumb",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": ui["breadcrumb_home_name"], "item": home_url},
                {"@type": "ListItem", "position": 2, "name": ui["track_breadcrumb_group"], "item": f"{home_url}#ai-workbench-tracks"},
                {"@type": "ListItem", "position": 3, "name": ed.short_title, "item": hub_url},
            ],
        },
    ]
    return {"@context": "https://schema.org", "@graph": graph}


def render_track_hub_page(
    locale_code: str,
    ui: dict[str, Any],
    track: LoadedTrack,
) -> str:
    """Render a reusable trilingual AI Workbench Track Hub (strictly 0 <article> tags)."""
    ed: TrackHubEdition = track.hub_editions[locale_code]
    aeo_errors = validate_aeo_capsule_safe(ed.aeo_capsule)
    if aeo_errors:
        raise ValueError(f"Invalid aeo_capsule in track/{track.track_id}/{locale_code}: {aeo_errors}")
    sk = ed.skill
    if not sk.repo_url.lower().startswith("https://") or not validate_safe_url(sk.repo_url):
        raise ValueError(f"Unsafe skill.repo_url in track/{track.track_id}/{locale_code}: {sk.repo_url!r}")
    if not sk.license_url.lower().startswith("https://") or not validate_safe_url(sk.license_url):
        raise ValueError(f"Unsafe skill.license_url in track/{track.track_id}/{locale_code}: {sk.license_url!r}")

    loc = LOCALE_BY_CODE[locale_code]
    rel_path = f"{track.track_id}/"
    hub_url = page_canonical_url(locale_code, rel_path)
    home_href = page_root_href(locale_code, None)
    og_img = asset_canonical_url("/assets/cover-ai-engineering.webp")

    pillars_html = "\n".join(
        f"""          <section class="track-pillar-card">
            <span class="book-pill">{html.escape(p.step)}</span>
            <h3>{html.escape(p.title)}</h3>
            <p class="track-pillar-sub">{html.escape(p.subtitle)}</p>
            <p>{html.escape(p.description)}</p>
            <p class="track-pillar-safety"><strong>{html.escape(ui["track_safety_boundary_label"])}</strong>{html.escape(p.safety_note)}</p>
          </section>"""
        for p in ed.pillars
    )

    prompt_cards_html: list[str] = []
    for card in ed.prompt_cards:
        dom_id = f"prompt-{track.track_id}-{card.id}"
        prompt_cards_html.append(
            f"""          <section class="prompt-card" id="{html.escape(dom_id)}-card">
            <div class="prompt-card-head">
              <span class="book-pill">{html.escape(card.badge)}</span>
              <button type="button" class="copy-btn" data-target="{html.escape(dom_id)}">{html.escape(ui["track_prompt_copy_btn"])}</button>
            </div>
            <h3>{html.escape(card.title)}</h3>
            <pre class="prompt-pre"><code id="{html.escape(dom_id)}">{html.escape(card.prompt)}</code></pre>
            <p class="prompt-outcome"><strong>{html.escape(ui["track_expected_outcome_label"])}</strong>{html.escape(card.expected_outcome)}</p>
          </section>"""
        )
    prompts_joined = "\n".join(prompt_cards_html)

    install_blocks: list[str] = []
    for idx, (platform, install_prompt) in enumerate(sk.install_prompts, start=1):
        inst_id = f"skill-install-{track.track_id}-{idx}"
        install_blocks.append(
            f"""          <div class="track-install-item">
            <div class="track-install-head">
              <span><strong>{html.escape(ui["track_install_platform_label"])}</strong>{html.escape(platform)}</span>
              <button type="button" class="copy-btn" data-target="{html.escape(inst_id)}">{html.escape(ui["track_install_copy_label"])}</button>
            </div>
            <pre class="prompt-pre"><code id="{html.escape(inst_id)}">{html.escape(install_prompt)}</code></pre>
          </div>"""
        )
    install_joined = "\n".join(install_blocks)
    safety_diff_items = "\n".join(
        f"              <li>{html.escape(pt)}</li>" for pt in sk.safety_diff_points
    )

    playbooks_html: list[str] = []
    first_pb_href = ""
    for pb in track.playbooks:
        gd = pb.editions[locale_code]
        pb_href = html.escape(page_root_href(locale_code, f"{track.track_id}/{gd.slug}.html"))
        if not first_pb_href:
            first_pb_href = pb_href
        pts = "\n".join(f"              <li>{html.escape(tk)}</li>" for tk in gd.takeaways[:3])
        playbooks_html.append(
            f"""          <section class="guide-feature-item">
            <div class="guide-feature-meta">
              <span class="book-pill">{html.escape(gd.badge)}</span>
              <span>{html.escape(gd.category_label)}</span>
              <span><time datetime="{html.escape(gd.date_published)}">{html.escape(gd.date_published)}</time></span>
              <span>{html.escape(ui["book_reading_time_tpl"].format(mins=gd.reading_minutes))}</span>
            </div>
            <h3><a href="{pb_href}" style="color: inherit;">{html.escape(gd.title)}</a></h3>
            <p>{html.escape(gd.summary)}</p>
            <ul class="guide-feature-points">
{pts}
            </ul>
            <div class="book-card-actions">
              <a class="btn btn-primary" href="{pb_href}">{html.escape(ui["track_cta_playbook"])}</a>
            </div>
          </section>"""
        )
    playbooks_joined = "\n".join(playbooks_html)

    faq_items = "\n".join(
        f"""          <details class="faq-item"{' open' if idx == 0 else ''}>
            <summary>Q. {html.escape(faq.question)}</summary>
            <div class="faq-answer"><p>{html.escape(faq.answer)}</p></div>
          </details>"""
        for idx, faq in enumerate(ed.faqs)
    )
    hero_primary_cta = (
        f'<a class="btn btn-primary" href="{first_pb_href}">{html.escape(ui["track_cta_playbook"])}</a>'
        if first_pb_href
        else f'<a class="btn btn-primary" href="#prompt-cards">{html.escape(ui["track_nav_prompts"])}</a>'
    )
    fb_cta = (
        f'\n        <a class="btn btn-secondary" href="{FB_GROUP_URL}" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_fb_group"])}</a>'
        if locale_code in ("zh-TW", "zh-CN")
        else f'\n        <a class="btn btn-secondary" href="{GITHUB_ISSUES_URL}" target="_blank" rel="noopener noreferrer">GitHub Issues</a>'
    )
    next_note = (
        f'\n        <p class="bookshelf-intro" style="margin-top: 1rem;">{html.escape(ed.next_tracks_note)}</p>'
        if ed.next_tracks_note
        else ""
    )
    json_ld_block = render_json_ld_script(build_track_hub_json_ld(locale_code, ui, track))

    return f"""<!DOCTYPE html>
<html lang="{loc.html_lang}">
<head>
  <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-WNSFQT5V"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'G-B24GXZ32MW');
  </script>
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-B24GXZ32MW"></script>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <title>{html.escape(ed.seo_title)}</title>
  <meta name="description" content="{html.escape(ed.description)}">
  <meta name="keywords" content="{html.escape(', '.join(ed.keywords))}">
  <meta name="google-adsense-account" content="{ADSENSE_CLIENT_ID}">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT_ID}" crossorigin="anonymous"></script>
  <link rel="canonical" href="{hub_url}">
{render_hreflang_and_og_locale(locale_code, rel_path)}
{render_rss_alternate_link(locale_code)}
  <meta property="og:site_name" content="{html.escape(ui["site_name"])}">
  <meta property="og:url" content="{hub_url}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{html.escape(ed.seo_title)}">
  <meta property="og:description" content="{html.escape(ed.description)}">
  <meta property="og:image" content="{og_img}">
  <meta property="og:image:alt" content="{html.escape(ui["og_image_alt"])}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@tbpfs1">
  <meta name="twitter:creator" content="@tbpfs1">
  <meta name="twitter:title" content="{html.escape(ed.seo_title)}">
  <meta name="twitter:description" content="{html.escape(ed.description)}">
  <meta name="twitter:image" content="{og_img}">
  <meta name="twitter:image:alt" content="{html.escape(ui["og_image_alt"])}">
{json_ld_block}
{render_shared_styles()}
</head>
<body>
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <div class="container">
    <header class="hero">
{render_lang_switcher(locale_code, rel_path)}
      <span class="hero-eyebrow">{html.escape(ed.badge)} · {html.escape(ui["track_hub_eyebrow_note"])}</span>
      <h1>{html.escape(ed.title)}</h1>
      <p><a href="{home_href}">{html.escape(ui["track_back_to_learn"])}</a></p>
      <p>{html.escape(ed.subtitle)}</p>
      <div class="meta-bar" style="margin-top: 0.9rem; margin-bottom: 0;">
        <span><strong>{html.escape(ui["book_audience_label"])}</strong>{html.escape(ed.audience)}</span>
        {render_dates_meta_html(locale_code, ed.date_published, ed.date_modified)}
      </div>
      <div class="cta-group">
        {hero_primary_cta}
        <a class="btn btn-secondary" href="#prompt-cards">{html.escape(ui["track_nav_prompts"])}</a>
        <a class="btn btn-secondary" href="#companion-skill">{html.escape(ui["track_nav_skill"])}</a>{fb_cta}
      </div>
    </header>

    <nav class="section-subnav" aria-label="{html.escape(ui["track_hub_nav_aria"])}">
      <span>{html.escape(ui["track_hub_nav_label"])}</span>
      <a href="#pillars">{html.escape(ui["track_nav_pillars"])}</a>
      <a href="#prompt-cards">{html.escape(ui["track_nav_prompts"])}</a>
      <a href="#companion-skill">{html.escape(ui["track_nav_skill"])}</a>
      <a href="#playbooks">{html.escape(ui["track_nav_playbooks"])}</a>
      <a href="#faq">{html.escape(ui["track_nav_faq"])}</a>
    </nav>

    <main id="main-content">
      <p class="aeo-capsule">{ed.aeo_capsule}</p>

      <section class="chapter-card" id="pillars">
        <h2>{html.escape(ui["track_pillars_heading"])}</h2>
        <div class="track-pillar-grid">
{pillars_html}
        </div>
      </section>

      <section class="chapter-card" id="prompt-cards">
        <h2>{html.escape(ui["track_prompts_heading"])}</h2>
        <div class="prompt-card-grid">
{prompts_joined}
        </div>
      </section>

      <section class="chapter-card" id="companion-skill">
        <h2>{html.escape(ui["track_skill_heading"])}</h2>
        <aside class="editorial-callout">
          <strong>{html.escape(sk.name)} v{html.escape(sk.version)} · {html.escape(sk.programming_language)} · MIT</strong>
          <p style="margin: 0;">{html.escape(sk.summary)}</p>
        </aside>
        <div class="track-install-list">
{install_joined}
        </div>
        <details class="study-guide-accordion">
          <summary class="study-guide-summary">{html.escape(sk.safety_diff_summary)}</summary>
          <ul>
{safety_diff_items}
          </ul>
        </details>
        <div class="cta-group" style="margin-top: 1rem;">
          <a class="btn btn-primary" href="{html.escape(sk.repo_url)}" target="_blank" rel="noopener noreferrer">{html.escape(ui["track_skill_cta"])}</a>
        </div>
      </section>

      <section class="bookshelf-section" id="playbooks">
        <h2>{html.escape(ui["track_playbooks_heading"])}</h2>
        <div class="guide-feature-list">
{playbooks_joined}
        </div>{next_note}
      </section>

      <section class="chapter-card" id="faq">
        <h2>{html.escape(ui["track_faq_heading"])}</h2>
        <div class="faq-list">
{faq_items}
        </div>
      </section>

      {render_article_eeat_footer(ui)}

      <nav class="chapter-pager" aria-label="{html.escape(ui["track_pager_aria"])}">
        <a class="pager-link" href="{home_href}">{html.escape(ui["track_back_to_learn"])}</a>
        {f'<a class="pager-link" href="{first_pb_href}">{html.escape(ui["track_cta_playbook"])}</a>' if first_pb_href else ''}
      </nav>
    </main>

{render_footer(ui)}
  </div>
{render_copy_script(ui, include_cms_fetch=False, locale_code=locale_code)}
</body>
</html>
"""


def render_ai_guides_section(
    locale_code: str,
    ui: dict[str, Any],
    guides: Sequence[LoadedGuide],
) -> str:
    """Render the flagship AI guides & certification playbooks section at the top of /learn/."""
    if not guides:
        return ""
    items: list[str] = []
    for g in guides:
        ed = g.editions[locale_code]
        href = html.escape(page_root_href(locale_code, f"guides/{ed.slug}.html"))
        pts = "\n".join(
            f"            <li>{html.escape(tk)}</li>" for tk in ed.takeaways[:3]
        )
        items.append(
            f"""          <section class="guide-feature-item">
            <div class="guide-feature-meta">
              <span class="book-pill">{html.escape(ed.badge)}</span>
              <span>{html.escape(ed.category_label)}</span>
              <span><time datetime="{html.escape(ed.date_published)}">{html.escape(ed.date_published)}</time></span>
              <span>{html.escape(ui["book_reading_time_tpl"].format(mins=ed.reading_minutes))}</span>
            </div>
            <h3><a href="{href}" style="color: inherit;">{html.escape(ed.title)}</a></h3>
            <p>{html.escape(ed.summary)}</p>
            <ul class="guide-feature-points">
{pts}
            </ul>
            <div class="book-card-actions">
              <a class="btn btn-primary" href="{href}">{html.escape(ui["ai_guide_cta_read"])}</a>
            </div>
          </section>"""
        )
    items_joined = "\n".join(items)
    return f"""
      <section class="bookshelf-section" id="ai-guides" aria-labelledby="aiGuidesHeading">
        <h2 id="aiGuidesHeading">{html.escape(ui["ai_guides_heading"])}</h2>
        <p class="bookshelf-intro">{html.escape(ui["ai_guides_intro"])}</p>
        <div class="guide-feature-list">
{items_joined}
        </div>
      </section>"""


def build_guide_json_ld(
    locale_code: str,
    ui: dict[str, Any],
    guide: GuideData,
    *,
    route_prefix: str = "guides",
    parent_hub_rel: str | None = None,
    parent_hub_label: str | None = None,
) -> dict[str, Any]:
    """Build Schema.org @graph (TechArticle + FAQPage + BreadcrumbList) for a standalone guide or track playbook."""
    loc = LOCALE_BY_CODE[locale_code]
    home_url = page_canonical_url(locale_code, None)
    rel_path = f"{route_prefix}/{guide.slug}.html"
    guide_url = page_canonical_url(locale_code, rel_path)
    parent_item_url = (
        page_canonical_url(locale_code, parent_hub_rel)
        if parent_hub_rel
        else f"{home_url}#ai-guides"
    )
    parent_item_name = parent_hub_label or ui["guide_breadcrumb_group"]
    og_asset = guide.og_image or "/assets/cover-ai-engineering.webp"
    creator_ref = {
        "@type": "Person",
        "@id": "https://ai-purplemaple.com/#creator",
        "name": ui["brand_creator_name"],
        "url": "https://ai-purplemaple.com/",
        "sameAs": CREATOR_SAME_AS,
    }
    article_node: dict[str, Any] = {
        "@type": "TechArticle",
        "@id": f"{guide_url}#article",
        "headline": guide.title,
        "description": guide.description,
        "url": guide_url,
        "mainEntityOfPage": guide_url,
        "image": asset_canonical_url(og_asset),
        "inLanguage": loc.jsonld_lang,
        "datePublished": guide.date_published,
        "dateModified": guide.date_modified,
        "keywords": ", ".join(guide.keywords),
        "author": creator_ref,
        "publisher": creator_ref,
        "copyrightHolder": {"@id": "https://ai-purplemaple.com/#creator"},
        "copyrightYear": 2026,
        "license": "https://ai-purplemaple.com/privacy.html#copyright",
        "isPartOf": {
            "@type": "Course",
            "@id": f"{home_url}#course",
            "name": ui["course_name"],
            "url": home_url,
        },
        "speakable": {
            "@type": "SpeakableSpecification",
            "cssSelector": [".aeo-capsule", "header.hero h1"],
        },
    }
    graph: list[dict[str, Any]] = [article_node]
    if guide.youtube_video is not None:
        yv = guide.youtube_video
        video_id_ref = f"{guide_url}#video"
        article_node["video"] = {"@id": video_id_ref}
        graph.append(
            {
                "@type": "VideoObject",
                "@id": video_id_ref,
                "name": yv.title,
                "description": yv.description,
                "thumbnailUrl": [
                    f"https://i.ytimg.com/vi/{yv.video_id}/maxresdefault.jpg",
                    f"https://i.ytimg.com/vi/{yv.video_id}/hqdefault.jpg",
                ],
                "uploadDate": yv.upload_date,
                "duration": yv.duration,
                "inLanguage": yv.in_language,
                "contentUrl": f"https://www.youtube.com/watch?v={yv.video_id}",
                "embedUrl": f"https://www.youtube.com/embed/{yv.video_id}",
                "author": creator_ref,
                "publisher": creator_ref,
            }
        )
    if guide.software_tool is not None:
        st = guide.software_tool
        sw_id_ref = f"{guide_url}#software"
        article_node["mentions"] = [{"@id": sw_id_ref}]
        creator_id_ref = {"@id": "https://ai-purplemaple.com/#creator"}
        graph.append(
            {
                "@type": "SoftwareSourceCode",
                "@id": sw_id_ref,
                "name": st.name,
                "description": st.description,
                "codeRepository": st.code_repository,
                "programmingLanguage": st.programming_language,
                "license": st.license_url,
                "version": st.version,
                "author": creator_id_ref,
                "creator": creator_id_ref,
            }
        )
    graph.extend(
        [
            {
                "@type": "FAQPage",
                "@id": f"{guide_url}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": f.question,
                        "acceptedAnswer": {"@type": "Answer", "text": f.answer},
                    }
                    for f in guide.faqs
                ],
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"{guide_url}#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": ui["breadcrumb_home_name"], "item": home_url},
                    {"@type": "ListItem", "position": 2, "name": parent_item_name, "item": parent_item_url},
                    {"@type": "ListItem", "position": 3, "name": guide.short_title, "item": guide_url},
                ],
            },
        ]
    )
    return {
        "@context": "https://schema.org",
        "@graph": graph,
    }


def _render_book_table_html(tbl: BookComparisonTable) -> str:
    ths = "".join(f'<th scope="col">{html.escape(h)}</th>' for h in tbl.headers)
    rows = "\n".join(
        "              <tr>"
        + f'<th scope="row">{html.escape(row[0])}</th>'
        + "".join(f"<td>{html.escape(c)}</td>" for c in row[1:])
        + "</tr>"
        for row in tbl.rows
    )
    return f"""          <div class="table-responsive">
            <table class="comparison-table">
              <caption>{html.escape(tbl.caption)}</caption>
              <thead>
                <tr>{ths}</tr>
              </thead>
              <tbody>
{rows}
              </tbody>
            </table>
          </div>"""


def render_guide_page(
    locale_code: str,
    ui: dict[str, Any],
    guide: GuideData,
    *,
    prev_guide: GuideData | None = None,
    next_guide: GuideData | None = None,
    route_prefix: str = "guides",
    parent_hub_rel: str | None = None,
    parent_hub_label: str | None = None,
) -> str:
    """Render a standalone trilingual AI guide or track playbook page with diagram, matrices, pitfalls, quiz & FAQ."""
    svg_errors = validate_svg_safe(guide.diagram_svg)
    if svg_errors:
        raise ValueError(f"Invalid diagram_svg in guide/{guide.slug}/{locale_code}: {svg_errors}")
    aeo_errors = validate_aeo_capsule_safe(guide.aeo_capsule)
    if aeo_errors:
        raise ValueError(f"Invalid aeo_capsule in guide/{guide.slug}/{locale_code}: {aeo_errors}")
    for idx, fr in enumerate(guide.further_reading):
        if not validate_safe_url(fr.url):
            raise ValueError(
                f"Unsafe further_reading[{idx}] URL in guide/{guide.slug}/{locale_code}: {fr.url!r}"
            )
    if guide.software_tool is not None:
        st_chk = guide.software_tool
        if not st_chk.code_repository.lower().startswith("https://") or not validate_safe_url(st_chk.code_repository):
            raise ValueError(
                f"Unsafe software_tool.code_repository URL in guide/{guide.slug}/{locale_code}: {st_chk.code_repository!r}"
            )
        if not st_chk.license_url.lower().startswith("https://") or not validate_safe_url(st_chk.license_url):
            raise ValueError(
                f"Unsafe software_tool.license_url URL in guide/{guide.slug}/{locale_code}: {st_chk.license_url!r}"
            )

    loc = LOCALE_BY_CODE[locale_code]
    rel_path = f"{route_prefix}/{guide.slug}.html"
    guide_url = page_canonical_url(locale_code, rel_path)
    home_href = page_root_href(locale_code, None)
    parent_href = page_root_href(locale_code, parent_hub_rel) if parent_hub_rel else home_href
    parent_back_label = (
        ui["track_back_to_hub_tpl"].format(short=parent_hub_label)
        if parent_hub_rel and parent_hub_label
        else ui["guide_back_to_hub"]
    )
    ai_book_href = page_root_href(locale_code, "books/ai-engineering/")
    og_asset = guide.og_image or "/assets/cover-ai-engineering.webp"
    og_img = asset_canonical_url(og_asset)

    def _sec_h(key: str, ui_key: str) -> str:
        return guide.section_headings.get(key) or ui[ui_key]

    def _nav_l(key: str, ui_key: str) -> str:
        return guide.nav_labels.get(key) or ui[ui_key]

    quiz_intro_txt = guide.quiz_intro or ui["guide_quiz_intro"]

    takeaways_html = "\n".join(f"            <li>{html.escape(item)}</li>" for item in guide.takeaways)
    prose_sections_html: list[str] = []
    for sec in guide.sections:
        paras = "\n".join(f"          <p>{html.escape(p)}</p>" for p in sec.paragraphs)
        bullets = ""
        if sec.bullets:
            li_items = "\n".join(f"            <li>{html.escape(b)}</li>" for b in sec.bullets)
            bullets = f"\n          <ul>\n{li_items}\n          </ul>"
        callout = ""
        if sec.callout_title and sec.callout_body:
            callout = (
                f'\n          <aside class="editorial-callout">'
                f"<strong>{html.escape(sec.callout_title)}</strong>"
                f"<p style=\"margin:0;\">{html.escape(sec.callout_body)}</p>"
                f"</aside>"
            )
        code_block = ""
        if sec.code_snippet:
            code_dom_id = f"code-guide-{guide.slug}-{sec.id}"
            code_lbl = html.escape(sec.code_title or "Python Live Benchmark")
            code_block = (
                f'\n          <div class="code-container">'
                f'\n            <div class="code-toolbar">'
                f'\n              <span>{code_lbl}</span>'
                f'\n              <button type="button" class="copy-btn" data-target="{html.escape(code_dom_id)}">{html.escape(ui["copy_btn"])}</button>'
                f'\n            </div>'
                f'\n            <pre><code id="{html.escape(code_dom_id)}">{html.escape(sec.code_snippet)}</code></pre>'
                f'\n          </div>'
            )
            if sec.code_output:
                code_block += (
                    f'\n          <div class="output-box">'
                    f'\n            <div class="output-label">{html.escape(ui["output_label_chapter"])}</div>'
                    f'\n            <pre class="output-pre">{html.escape(sec.code_output)}</pre>'
                    f'\n          </div>'
                )
        prose_sections_html.append(
            f"""      <section class="chapter-card" id="{html.escape(sec.id)}">
        <h2>{html.escape(sec.heading)}</h2>
        <div class="book-prose">
{paras}{bullets}{callout}{code_block}
        </div>
      </section>"""
        )

    pitfalls_html = "\n".join(
        f"""          <div class="pitfall-card">
            <h3>{html.escape(pf.title)}</h3>
            <p class="pitfall-symptom"><strong>{html.escape(ui["guide_pitfall_symptom_label"])}</strong>{html.escape(pf.symptom)}</p>
            <p class="pitfall-fix"><strong>{html.escape(ui["guide_pitfall_fix_label"])}</strong>{html.escape(pf.root_cause_and_fix)}</p>
          </div>"""
        for pf in guide.pitfalls
    )

    quiz_blocks: list[str] = []
    for q_idx, q in enumerate(guide.quiz, start=1):
        opts = "\n".join(
            f'            <button class="quiz-opt" type="button" data-opt-idx="{o_idx}" aria-pressed="false">{html.escape(opt)}</button>'
            for o_idx, opt in enumerate(q.options)
        )
        quiz_blocks.append(
            f"""        <fieldset class="quiz-card" data-answer-idx="{q.answer_index}">
          <legend>Q{q_idx}. {html.escape(q.question)}</legend>
          <div class="quiz-options">
{opts}
          </div>
          <p class="quiz-feedback" data-explanation="{html.escape(q.explanation, quote=True)}" hidden aria-live="polite"></p>
        </fieldset>"""
        )

    faq_items = "\n".join(
        f"""          <details class="faq-item"{' open' if idx == 0 else ''}>
            <summary>Q. {html.escape(faq.question)}</summary>
            <div class="faq-answer"><p>{html.escape(faq.answer)}</p></div>
          </details>"""
        for idx, faq in enumerate(guide.faqs)
    )

    further_block = ""
    if guide.further_reading:
        fr_lines: list[str] = []
        for item in guide.further_reading:
            is_internal = item.url.startswith(f"{SITE_BASE_URL}/") or item.url.startswith("/learn/")
            link_attrs = (
                f'href="{html.escape(item.url)}"'
                if is_internal
                else f'href="{html.escape(item.url)}" target="_blank" rel="noopener noreferrer"'
            )
            fr_lines.append(
                f"          <li><a {link_attrs}>{html.escape(item.title)}</a> — {html.escape(item.note)}</li>"
            )
        fr_items = "\n".join(fr_lines)
        further_block = f"""
      <section class="chapter-card" id="further-reading">
        <h2>{html.escape(ui["book_further_heading"])}</h2>
        <div class="book-prose">
          <ul>
{fr_items}
          </ul>
        </div>
      </section>"""

    pager_links: list[str] = []
    if prev_guide is not None:
        p_href = html.escape(page_root_href(locale_code, f"{route_prefix}/{prev_guide.slug}.html"))
        p_lbl = html.escape(ui["guide_pager_prev_tpl"].format(short=prev_guide.short_title))
        pager_links.append(f'        <a class="pager-link" href="{p_href}">{p_lbl}</a>')
    pager_links.append(f'        <a class="pager-link" href="{html.escape(parent_href)}">{html.escape(parent_back_label)}</a>')
    if next_guide is not None:
        n_href = html.escape(page_root_href(locale_code, f"{route_prefix}/{next_guide.slug}.html"))
        n_lbl = html.escape(ui["guide_pager_next_tpl"].format(short=next_guide.short_title))
        pager_links.append(f'        <a class="pager-link" href="{n_href}">{n_lbl}</a>')
    else:
        pager_links.append(f'        <a class="pager-link" href="{ai_book_href}">{html.escape(ui["cta_ai_book"])}</a>')
    pager_links_html = "\n".join(pager_links)

    companion_tool_block = ""
    if guide.software_tool is not None:
        st = guide.software_tool
        st_install = ""
        if st.install_command.strip():
            st_install = f"""
        <div class="code-container">
          <pre><code>{html.escape(st.install_command)}</code></pre>
        </div>"""
        companion_tool_block = f"""
      <section class="chapter-card" id="companion-tool">
        <h2>{html.escape(st.heading)}</h2>
        <aside class="editorial-callout">
          <strong>{html.escape(st.name)} v{html.escape(st.version)} · {html.escape(st.programming_language)} · MIT</strong>
          <p>{html.escape(st.description)}</p>
        </aside>{st_install}
        <div class="cta-group">
          <a class="btn btn-primary" href="{html.escape(st.code_repository)}" target="_blank" rel="noopener noreferrer">{html.escape(st.cta_label)}</a>
        </div>
      </section>"""

    json_ld_block = render_json_ld_script(
        build_guide_json_ld(
            locale_code,
            ui,
            guide,
            route_prefix=route_prefix,
            parent_hub_rel=parent_hub_rel,
            parent_hub_label=parent_hub_label,
        )
    )
    reading_lbl = html.escape(ui["book_reading_time_tpl"].format(mins=guide.reading_minutes))
    prose_sections_joined = "\n".join(prose_sections_html)
    quiz_blocks_joined = "\n".join(quiz_blocks)
    comp_table_html = _render_book_table_html(guide.comparison_table)
    roadmap_table_html = _render_book_table_html(guide.roadmap_table)

    video_nav_chip = ""
    video_section_html = ""
    if guide.youtube_video is not None:
        yv = guide.youtube_video
        v_nav_lbl = html.escape(guide.nav_labels.get("video") or ui["nav_video"])
        video_nav_chip = f'\n      <a href="#video-lecture">{v_nav_lbl}</a>'
        v_heading = html.escape(yv.heading or ui["nav_video"])
        v_intro = html.escape(yv.intro or yv.description)
        v_title = html.escape(yv.title)
        v_watch_lbl = html.escape(yv.watch_label or ui["video_main_label"])
        v_pl_span = ""
        if yv.playlist_id:
            v_pl_lbl = html.escape(yv.playlist_label or ui["video_playlist_cta"])
            v_pl_span = (
                f'\n          <span><a href="https://www.youtube.com/playlist?list={html.escape(yv.playlist_id)}" '
                f'target="_blank" rel="noopener noreferrer">{v_pl_lbl}</a></span>'
            )
        video_section_html = f"""
      <section class="chapter-card" id="video-lecture">
        <h2>{v_heading}</h2>
        <p class="chapter-summary">{v_intro}</p>
        <div class="video-embed-container" style="position: relative; width: 100%; padding-bottom: 56.25%; height: 0; overflow: hidden; border-radius: 6px; border: 1px solid var(--border); background: var(--code-bg);">
          <iframe
            src="https://www.youtube.com/embed/{html.escape(yv.video_id)}"
            title="{v_title}"
            loading="lazy"
            style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; border: 0;"
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
            referrerpolicy="strict-origin-when-cross-origin"
            allowfullscreen></iframe>
        </div>
        <div class="meta-bar" style="margin-top: 0.85rem; margin-bottom: 0;">
          <span><strong>{v_watch_lbl}</strong><a href="https://www.youtube.com/watch?v={html.escape(yv.video_id)}" target="_blank" rel="noopener noreferrer">{v_title}</a></span>{v_pl_span}
        </div>
      </section>"""

    guide_env_key = {
        "ai-coding-algorithm-traps": "learn_eeat_env_algo_traps",
        "claude-certifications-30-day-guide": "learn_eeat_env_claude_certs",
        "ai-agent-playbook": "learn_eeat_env_github_workbench",
        "gemini-demolab": "learn_eeat_env_github_workbench",
    }.get(guide.slug, "learn_eeat_env_interview")
    guide_eeat_head = render_article_eeat_header(
        locale_code,
        ui,
        ui[guide_env_key],
        date_published=guide.date_published,
        date_modified=guide.date_modified,
    )
    related_key = f"{route_prefix}/{guide.slug}" if route_prefix != "guides" else guide.slug
    guide_related = render_related_engineering_articles(related_key, locale_code, ui)
    guide_eeat_foot = render_article_eeat_footer(ui)

    return f"""<!DOCTYPE html>
<html lang="{loc.html_lang}">
<head>
  <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-WNSFQT5V"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'G-B24GXZ32MW');
  </script>
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-B24GXZ32MW"></script>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <title>{html.escape(guide.seo_title)}</title>
  <meta name="description" content="{html.escape(guide.description)}">
  <meta name="keywords" content="{html.escape(', '.join(guide.keywords))}">
  <meta name="google-adsense-account" content="{ADSENSE_CLIENT_ID}">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT_ID}" crossorigin="anonymous"></script>
  <link rel="canonical" href="{guide_url}">
{render_hreflang_and_og_locale(locale_code, rel_path)}
{render_rss_alternate_link(locale_code)}
  <meta property="og:site_name" content="{html.escape(ui["site_name"])}">
  <meta property="og:url" content="{guide_url}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{html.escape(guide.seo_title)}">
  <meta property="og:description" content="{html.escape(guide.description)}">
  <meta property="og:image" content="{og_img}">
  <meta property="og:image:alt" content="{html.escape(ui["og_image_alt"])}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@tbpfs1">
  <meta name="twitter:creator" content="@tbpfs1">
  <meta name="twitter:title" content="{html.escape(guide.seo_title)}">
  <meta name="twitter:description" content="{html.escape(guide.description)}">
  <meta name="twitter:image" content="{og_img}">
  <meta name="twitter:image:alt" content="{html.escape(ui["og_image_alt"])}">
{json_ld_block}
{render_shared_styles()}
</head>
<body>
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <div class="read-progress" aria-hidden="true"><div class="read-progress-bar" id="readProgressBar"></div></div>
  <div class="container">
    <header class="hero">
{render_lang_switcher(locale_code, rel_path)}
      <span class="hero-eyebrow">{html.escape(guide.badge)} · {html.escape(guide.category_label)}</span>
      <h1>{html.escape(guide.title)}</h1>
      <p><a href="{html.escape(parent_href)}">{html.escape(parent_back_label)}</a></p>
      <p>{html.escape(guide.summary)}</p>
      <div class="meta-bar" style="margin-top: 1rem; margin-bottom: 0;">
        <span>{reading_lbl}</span>
        <span><strong>{html.escape(ui["book_audience_label"])}</strong>{html.escape(guide.audience)}</span>
        {render_dates_meta_html(locale_code, guide.date_published, guide.date_modified)}
      </div>
      <div class="cta-group">
        <a class="btn btn-primary" href="#quiz">{html.escape(_nav_l("quiz", "guide_nav_quiz"))}</a>
        <a class="btn btn-secondary" href="#roadmap">{html.escape(_nav_l("roadmap", "guide_nav_roadmap"))}</a>
        <a class="btn btn-secondary" href="{ai_book_href}">{html.escape(ui["cta_ai_book"])}</a>
      </div>
    </header>

    <nav class="section-subnav" aria-label="{html.escape(ui["section_subnav_aria"])}">
      <span>{html.escape(ui["guide_subnav_label"])}</span>
      <a href="#takeaways">{html.escape(_nav_l("takeaways", "guide_nav_takeaways"))}</a>{video_nav_chip}
      <a href="#diagram">{html.escape(_nav_l("diagram", "guide_nav_diagram"))}</a>
      <a href="#matrix">{html.escape(_nav_l("matrix", "guide_nav_matrix"))}</a>
      <a href="#roadmap">{html.escape(_nav_l("roadmap", "guide_nav_roadmap"))}</a>
      <a href="#pitfalls">{html.escape(_nav_l("pitfalls", "guide_nav_pitfalls"))}</a>
      <a href="#quiz">{html.escape(_nav_l("quiz", "guide_nav_quiz"))}</a>
      <a href="#faq">{html.escape(_nav_l("faq", "guide_nav_faq"))}</a>
    </nav>

    <main id="main-content">
      <article class="content-article">
{guide_eeat_head}
      <section class="chapter-card" id="takeaways">
        <h2>{html.escape(_sec_h("takeaways", "guide_takeaways_heading"))}</h2>
        <p class="aeo-capsule">{guide.aeo_capsule}</p>
        <div class="concepts-box">
          <ul>
{takeaways_html}
          </ul>
        </div>
      </section>

{prose_sections_joined}
{video_section_html}
      <section class="chapter-card" id="diagram">
        <h2>{html.escape(_sec_h("diagram", "guide_diagram_heading"))}</h2>
        <figure class="diagram-figure">
          {guide.diagram_svg}
          <figcaption>{html.escape(guide.diagram_caption)}</figcaption>
        </figure>
      </section>

      <section class="chapter-card" id="matrix">
        <h2>{html.escape(_sec_h("comparison", "guide_comparison_heading"))}</h2>
{comp_table_html}
      </section>

      <section class="chapter-card" id="roadmap">
        <h2>{html.escape(_sec_h("roadmap", "guide_roadmap_heading"))}</h2>
{roadmap_table_html}
      </section>

      <section class="chapter-card" id="pitfalls">
        <h2>{html.escape(_sec_h("pitfalls", "guide_pitfalls_heading"))}</h2>
        <div class="pitfall-list">
{pitfalls_html}
        </div>
      </section>

      <section class="chapter-card" id="quiz">
        <h2>{html.escape(_sec_h("quiz", "guide_quiz_heading"))}</h2>
        <p class="chapter-summary">{html.escape(quiz_intro_txt)}</p>
{quiz_blocks_joined}
      </section>

      <section class="chapter-card" id="faq">
        <h2>{html.escape(_sec_h("faq", "guide_faq_heading"))}</h2>
        <div class="faq-list">
{faq_items}
        </div>
      </section>{companion_tool_block}{further_block}{guide_related}{guide_eeat_foot}
      </article>

{render_feedback_section(f"guide-{guide.slug}", f"{guide.badge} {guide.title}", guide_url, locale_code, ui, fb_mode="local", is_guide=True)}

      <nav class="chapter-pager" aria-label="{html.escape(ui["guide_pager_aria"])}">
{pager_links_html}
      </nav>
    </main>

{render_footer(ui)}
  </div>
{render_copy_script(ui, include_cms_fetch=False, locale_code=locale_code)}
</body>
</html>
"""


def render_bookshelf_section(
    locale_code: str,
    ui: dict[str, Any],
    books: Sequence[LoadedBook],
) -> str:
    """Render the Purple Maple Press 2-book showcase shelf on localized index pages."""
    cards: list[str] = []
    for book in books:
        meta = book.meta
        pub_count = len(book.published_chapter_ids)
        total_count = len(book.outlines)
        book_href = page_root_href(locale_code, f"books/{meta.id}/")
        status_label = (
            ui["book_status_completed"].format(pub=pub_count, total=total_count)
            if total_count > 0 and pub_count >= total_count
            else ui["book_status_serializing"].format(pub=pub_count, total=total_count)
        )
        ch01_cta = ""
        if book.published_chapter_ids:
            first_id = book.published_chapter_ids[0]
            first_href = page_root_href(locale_code, f"books/{meta.id}/{first_id}.html")
            ch01_cta = f'<a class="btn btn-secondary" href="{first_href}">{html.escape(ui["book_cta_start_ch01"])}</a>'
        cards.append(
            f"""          <section class="book-card">
            <a href="{book_href}">
              <img class="book-cover-img" src="{html.escape(asset_root_href(meta.cover_image))}" width="{meta.cover_width}" height="{meta.cover_height}" loading="lazy" decoding="async" alt="{html.escape(meta.cover_alt[locale_code])}">
            </a>
            <div class="book-card-body">
              <span class="book-pill">{html.escape(status_label)}</span>
              <h3><a href="{book_href}" style="color: inherit;">{html.escape(meta.title[locale_code])}</a></h3>
              <p>{html.escape(meta.description[locale_code])}</p>
              <div class="book-card-actions">
                <a class="btn btn-primary" href="{book_href}">{html.escape(ui["book_cta_open"])}</a>
                {ch01_cta}
              </div>
            </div>
          </section>"""
        )

    # Book 2 (Classic Python 3.12 DSA Handbook — hosted directly on this index page)
    cards.append(
        f"""          <section class="book-card">
            <a href="#ch01">
              <img class="book-cover-img" src="{html.escape(asset_root_href('/assets/cover-python-dsa.webp'))}" width="640" height="857" loading="lazy" decoding="async" alt="{html.escape(ui["dsa_cover_alt"])}">
            </a>
            <div class="book-card-body">
              <span class="book-pill">{html.escape(ui["book_status_complete"])}</span>
              <h3><a href="#ch01" style="color: inherit;">{html.escape(ui["dsa_book_title"])}</a></h3>
              <p>{html.escape(ui["dsa_book_desc"])}</p>
              <div class="book-card-actions">
                <a class="btn btn-primary" href="#ch01">{html.escape(ui["book_cta_read_dsa"])}</a>
              </div>
            </div>
          </section>"""
    )

    cards_joined = "\n".join(cards)
    return f"""
      <section class="bookshelf-section" id="purple-maple-press">
        <h2>{html.escape(ui["press_section_heading"])}</h2>
        <p class="bookshelf-intro">{html.escape(ui["press_section_intro"])}</p>
        <div class="bookshelf-grid">
{cards_joined}
        </div>
      </section>"""


def render_ai_coding_showcase(locale_code: str) -> str:
    """Render the live AI Coding showcase section featuring Shan Hai Bianjing 3D."""
    img_href = html.escape(asset_root_href("/assets/shan-hai-scroll-3d-demo.webp") + "?v=20261126-v4")
    demo_url = (
        "https://tbpfs.github.io/shan-hai-scroll-3d/?lang=en"
        if locale_code == "en"
        else "https://tbpfs.github.io/shan-hai-scroll-3d/"
    )
    repo_url = "https://github.com/tbpfs/shan-hai-scroll-3d"
    svg_url = (
        "https://tbpfs.github.io/formosa-svg-xray/en/"
        if locale_code == "en"
        else "https://tbpfs.github.io/formosa-svg-xray/"
    )
    packs = {
        "zh-TW": {
            "badge": "AI CODING LIVE DEMO · PURE WEBGL2 v4",
            "title": "《山海汴京圖》v4：千里山海四境 × 山海七靈 3D 活古卷",
            "summary": (
                "第一秒以為是張大千潑彩與宋元水墨古卷，滑鼠一拖或點「踏入畫卷」，整幅畫直接破紙化為 380m × 400m 可 360° 第一人稱自由飛行的四大神話仙境——"
                "從汴水虹橋孤舟與躍水錦鯉、蓬萊雲海雙鯤，直飛不周山 75 公尺天然巨型石拱天門仰望 70 公尺翼展應龍穿門而過，再巡遊青丘九尾靈狐與丹山朱鳳。"
                "由紫楓策劃美術方向、Gemini 4 Neon 以純原生 WebGL2 零外部框架全自動寫成（零貼圖、零模型檔、零音檔），支援即時拉開「3D 線框幕簾」透視 104,700+ 三角形。"
            ),
            "heading": "用純粹東方美術藏掉網頁渲染極限：v4 四境七靈潑墨引擎亮點",
            "points": [
                "千里山海四大仙境（380m × 400m）：47 座喀斯特疊峰自無邊鏡面墨海拔起，涵蓋汴水虹橋、蓬萊雲海、75m 不周天門天然石拱與七層寶塔、青丘丹楓嶼與丹山朝陽峰，支援 Shift 馭風 2.4× 加速與六鍵一鍵巡遊。",
                "山海七靈活體生態（104,700+ 三角形）：70m 雙翼流金應龍、北冥雙鯤、三隻丹山朱鳳、兩隻青丘九尾靈狐、兩隻九色發光靈鹿、28 尾躍水錦鯉與 18 隻熱氣流仙鶴，全數在 GPU 頂點著色器即時游動展翅。",
                "潑彩宣紙去 CG 畫風 × 三大博物館級調色：山腳留白溶入鏡海、宣紙毛細滲墨、水彩水痕邊與灑金紙纖徹底抹去塑膠感，可即時切換「潑彩青綠／墨韻丹砂／幽冥青燈」並配以原生古琴泛音。",
            ],
            "alt": "山海汴京圖 v4 WebGL2 即時 3D 潑彩水墨開放世界：左側灑金宣紙古畫與孤舟倒影、右側 104,700 三角形 3D 拓撲線框對照實機畫面",
            "cta_demo": "踏入 3D 水墨畫卷 (Live Demo)",
            "cta_repo": "GitHub 開源原始碼 (MIT)",
            "cta_svg": "另看：Formosa SVG X-Ray 8 層 3D 台灣圖鑑",
        },
        "zh-CN": {
            "badge": "AI CODING LIVE DEMO · PURE WEBGL2 v4",
            "title": "《山海汴京图》v4：千里山海四境 × 山海七灵 3D 活古卷",
            "summary": (
                "第一秒以为是张大千泼彩与宋元水墨古卷，鼠标一拖或点击「踏入画卷」，整幅画直接破纸化为 380m × 400m 可 360° 第一人称自由飞行的四大神话仙境——"
                "从汴水虹桥孤舟与跃水锦鲤、蓬莱云海双鲲，直飞不周山 75 米天然巨型石拱天门仰望 70 米翼展应龙穿门而过，再巡游青丘九尾灵狐与丹山朱凤。"
                "由紫枫策划美术方向、Gemini 4 Neon 以纯原生 WebGL2 零外部框架全自动写成，支持实时拉开「3D 线框幕帘」透视 104,700+ 三角形。"
            ),
            "heading": "用纯粹东方美术藏掉网页渲染极限：v4 四境七灵泼墨引擎亮点",
            "points": [
                "千里山海四大仙境（380m × 400m）：47 座喀斯特叠峰自无边镜面墨海拔起，涵盖汴水虹桥、蓬莱云海、75m 不周天门天然石拱与七层宝塔、青丘丹枫屿与丹山朝阳峰，支持 Shift 驭风 2.4× 加速与六键一键巡游。",
                "山海七灵活体生态（104,700+ 三角形）：70m 双翼流金应龙、北冥双鲲、三只丹山朱凤、两只青丘九尾灵狐、两只九色发光灵鹿、28 尾跃水锦鲤与 18 只热气流仙鹤，全数在 GPU 顶点着色器实时游动展翅。",
                "泼彩宣纸去 CG 画风 × 三大博物馆级调色：山脚留白溶入镜海、宣纸毛细渗墨、水彩水痕边与洒金纸纤彻底抹去塑料感，可实时切换「泼彩青绿／墨韵丹砂／幽冥青灯」并配以原生古琴泛音。",
            ],
            "alt": "山海汴京图 v4 WebGL2 实时 3D 泼彩水墨开放世界：左侧洒金宣纸古画与孤舟倒影、右侧 104,700 三角形 3D 几何线框幕帘对照实机截图",
            "cta_demo": "踏入 3D 水墨画卷 (Live Demo)",
            "cta_repo": "GitHub 开源源码 (MIT)",
            "cta_svg": "另看：Formosa SVG X-Ray 台湾 3D 图鉴",
        },
        "en": {
            "badge": "AI CODING LIVE DEMO · PURE WEBGL2 v4",
            "title": "Shan Hai Bianjing 3D v4: 4 Mythic Ink Realms & 7 Living Beasts in Pure WebGL2",
            "summary": (
                "At first glance it looks like an antique Zhang Daqian splash-ink hanging scroll — until you drag the mouse "
                "and glide 360° across a 380m × 400m open Song world spanning 4 mythic realms: past the Rainbow Bridge boatman "
                "and Twin Kuns, straight through the 75m Mount Buzhou Celestial Stone Arch as a 70m Winged Yinglong Dragon swoops overhead, "
                "to Qingqiu Nine-Tailed Spirit Foxes and Danshan Vermilion Phoenixes. Autonomously coded by Gemini 4 Neon in zero-dependency "
                "WebGL2 with a live Painting-to-3D-Wireframe reveal curtain across 104,700+ procedural triangles."
            ),
            "heading": "Fine-Art Direction Over Brute-Force 3D: v4 Four-Realm Splash-Ink Highlights",
            "points": [
                "4 Mythic Song Realms (380m × 400m): 47 multi-shouldered karst peaks rising directly from an infinite mirror ink sea across Bianjing Bridge, Penglai Cloud Sea, the 75m Buzhou Celestial Arch & 7-tier Imperial Pagoda, Qingqiu Maple Isle, and Danshan Sun Peak — with Shift 2.4× Wind-Glide flight.",
                "7 Living Animated Shan Hai Jing Creatures (104,700+ tris): a 70m Winged Ink-Gold Yinglong Dragon, Twin Celestial Kuns, 3 Vermilion Phoenixes with 15m silk plumes, 2 Nine-Tailed Spirit Foxes, 2 Luminous Spirit Stags, 28 Leaping Koi, and 18 Ink Cranes — all articulated in GPU vertex shaders.",
                "Capillary Xuan-paper ink-bleed & 3 museum palettes: zero muddy dirt banks, watercolor wet-edge pigment pooling, gold-flecked paper fibers, and instant switching across Splash Jade, Ink & Cinnabar, and Moonlit Gold with synthesized Guqin harmonics.",
            ],
            "alt": "Shan Hai Bianjing 3D v4 real-time WebGL2 split view showing splash-ink Xuan-paper painting with boatman reflection on the left and 104,700-triangle 3D wireframe mesh on the right",
            "cta_demo": "Enter the 3D Ink Scroll (Live Demo)",
            "cta_repo": "View GitHub Source (MIT)",
            "cta_svg": "Also see: Formosa SVG X-Ray Lab",
        },
    }
    p = packs.get(locale_code, packs["zh-TW"])
    pts = "\n".join(f"            <li>{html.escape(x)}</li>" for x in p["points"])
    return f"""
      <section class="chapter-card" id="ai-coding-showcase" aria-labelledby="aiShowcaseTitle" style="border-left: 4px solid #bf3426;">
        <div class="chapter-header">
          <span class="badge">{html.escape(p["badge"])}</span>
          <h2 id="aiShowcaseTitle">{html.escape(p["title"])}</h2>
        </div>
        <p class="chapter-summary">{html.escape(p["summary"])}</p>
        <figure style="margin: 14px 0 16px;">
          <a href="{demo_url}" target="_blank" rel="noopener noreferrer" style="display:block;border-radius:8px;overflow:hidden;border:1px solid rgba(148,163,184,0.28);">
            <img src="{img_href}" width="1200" height="675" loading="lazy" decoding="async" alt="{html.escape(p["alt"])}" style="display:block;width:100%;height:auto;">
          </a>
        </figure>
        <div class="concepts-box">
          <h3>{html.escape(p["heading"])}</h3>
          <ul>
{pts}
          </ul>
        </div>
        <div class="cta-group" style="margin-top: 14px;">
          <a class="btn btn-primary" href="{demo_url}" target="_blank" rel="noopener noreferrer">{html.escape(p["cta_demo"])}</a>
          <a class="btn btn-secondary" href="{repo_url}" target="_blank" rel="noopener noreferrer">{html.escape(p["cta_repo"])}</a>
          <a class="btn btn-secondary" href="{svg_url}" target="_blank" rel="noopener noreferrer">{html.escape(p["cta_svg"])}</a>
        </div>
      </section>"""


def get_book_cover_faqs(locale_code: str, book_id: str) -> tuple[tuple[str, str], ...]:
    """Return localized FAQ pairs for a Press book cover page (synced verbatim to FAQPage JSON-LD)."""
    if book_id != "ai-engineering":
        return ()
    if locale_code == "zh-CN":
        return (
            (
                "转行或自学 AI 工程师需要深厚的数学与从零训练模型背景吗？",
                "不需要把纯数学推演当作第一步。当前企业大量招聘的是能将大模型、私有知识库（RAG）、工具调用（MCP／Agent）与成本监控稳定接入业务系统的 AI 应用与系统工程师。只要具备基础 Python 语法与 HTTP／JSON 概念，即可按本书 Part I 至 Part IV 的 10 周路线由浅入深掌握核心工程能力。",
            ),
            (
                "2026 年企业面试 AI 工程师最看重哪四大实战能力？",
                "第一是可控的结构化输出与上下文工程（Ch.01–02）；第二是结合 BM25 与向量的混合检索 RAG 及 Recall@K、幻觉量化评测（Ch.03–04）；第三是可控状态机 Agent、MCP JSON-RPC 2.0 协议与防提示词注入／HITL 审批安全防线（Ch.05–07）；第四是本地 GGUF 显存调度、规格驱动验收与双层模型路由降本（Ch.08–10）。",
            ),
            (
                "这本免费专著与市面上只讲 LangChain 或学习资源清单的教程有什么区别？",
                "市面上多数文章只列工具清单或示范调用黑箱 SDK，换个框架便不知如何排障。本书全部 10 章均提供零外部依赖的 Python 3.12 标准库源码并在 CI 自动验证输出，带你亲手写通 BPE 分词、RRF 混合检索、ReAct 状态机、迷你 MCP 服务端与 Token Bucket 限流器，彻底看懂底层机制。",
            ),
            (
                "没有高昂云端 API 或多卡 GPU 预算，也能完成能写进简历的实战作品吗？",
                "完全可以。全书 10 份示例均支持离线与零付费运行，Ch.08 专门拆解消费级单卡如何通过 GGUF 量化显存精算、LM Studio／Ollama 与 SHA-256 断点缓存跑通本地推理，搭配 Ch.09 自动化契约测试与 Ch.10 双层路由成本账本，即可打包成高含金量的 GitHub 作品集。",
            ),
        )
    if locale_code == "en":
        return (
            (
                "Do I need a PhD or deep model-pretraining math to become a production AI Engineer?",
                "No. Most production AI Engineering roles focus on integrating foundation models, Hybrid RAG pipelines, MCP tool servers, safety gates, and cost/latency controls into reliable software systems. With solid Python fundamentals and basic HTTP/JSON fluency, you can follow the 10-week Part I-IV roadmap end to end.",
            ),
            (
                "Which four hands-on capabilities matter most in 2026 AI Engineer technical interviews?",
                "First, deterministic structured outputs and Context Engineering (Ch.01-02); second, BM25 + Vector RRF Hybrid RAG backed by Recall@K, MRR, and faithfulness evals (Ch.03-04); third, bounded ReAct FSM agents, MCP JSON-RPC 2.0 servers, and Indirect Prompt Injection / HITL guardrails (Ch.05-07); fourth, local GGUF VRAM budgeting, Spec-Driven quality gates, and tiered LLMOps routing (Ch.08-10).",
            ),
            (
                "How does this free monograph differ from framework wrappers or generic roadmap link lists?",
                "Instead of wrapping black-box SDKs or linking out to scattered tutorials, every single chapter ships a CI-verified, zero-dependency Python 3.12 reference implementation—hand-rolling BPE tokenization, RRF hybrid retrieval, ReAct FSMs, a JSON-RPC 2.0 MCP server, and a Token Bucket limiter so you understand the primitives underneath every framework.",
            ),
            (
                "Can I build portfolio-ready AI projects without expensive cloud GPU or API bills?",
                "Yes. All 10 scripts run completely offline in CI, and Ch.08 shows how to run quantized GGUF models on a single consumer GPU with accurate VRAM math, LM Studio/Ollama, and SHA-256 checkpoint caching—paired with Ch.09 contract harnesses and Ch.10 cost ledgers for resume-grade GitHub projects.",
            ),
        )
    return (
        (
            "轉職或自學 AI 工程師，需要先精通微積分或從零訓練模型嗎？",
            "不需要把純數學推導當作起點。目前台灣與全球企業需求最大宗的是能把大型語言模型、企業知識庫（RAG）、MCP 工具協定與成本監控穩定串進現有產品的「AI 應用／系統工程師」。只要具備基礎 Python 語法與 HTTP／JSON 觀念，就能照本專書 Part I 至 Part IV 的 10 週實作路線系統化進階。",
        ),
        (
            "2026 年企業面試 AI 工程師最看重哪四大實戰能力？",
            "第一是可控的結構化輸出與 Context 工程（Ch.01–02）；第二是結合 BM25 與向量的 Hybrid RAG 與 Recall@K、幻覺量化評測（Ch.03–04）；第三是受控狀態機 Agent、手刻 MCP JSON-RPC 2.0 伺服器與防間接注入／HITL 人工審批安全防線（Ch.05–07）；第四是地端 GGUF 顯存精算、規格驅動契約驗證與雙層路由省費（Ch.08–10）。",
        ),
        (
            "這套免費專書跟市面上只列資源清單或教 LangChain 呼叫的文章差在哪裡？",
            "多數文章只貼 6 個月清單或示範呼叫黑箱套件，遇到線上幻覺、格式爆掉或限流仍無從除錯。本書全 10 章均附零外部依賴的 Python 3.12 標準庫實機驗證程式碼，帶你從零手刻 BPE 分詞、RRF 混合檢索、ReAct 狀態機、迷你 MCP 伺服器與 Token Bucket 限流器，真正看懂任何框架底層原理。",
        ),
        (
            "沒有高額雲端 API 或多卡 GPU 預算，也能做出寫進履歷的作品集嗎？",
            "完全可以。全書 10 支範例皆可在無網路與零付費環境跑通，Ch.08 更完整拆解消費級單 GPU 如何透過 GGUF 顯存精算、LM Studio／Ollama 與 SHA-256 斷點快取穩定跑批，再結合 Ch.09 規格契約閘門與 Ch.10 雙層路由帳本，就能整理出高說服力的 GitHub 端到端作品。",
        ),
    )


def render_ai_engineer_roadmap_and_faq(
    locale_code: str,
    book: LoadedBook,
    guides: Sequence[LoadedGuide] = (),
) -> str:
    """Render AI Engineer 10-week self-study roadmap, role matrix, interview index, and cover FAQs."""
    if book.meta.id != "ai-engineering":
        return ""
    faqs = get_book_cover_faqs(locale_code, book.meta.id)

    if locale_code == "zh-CN":
        roadmap_heading = "AI 工程师 10 周自学路线与岗位技能矩阵"
        roadmap_intro = "不确定从哪里起步或如何对接企业招聘需求？下表按 4 个阶段对应全书 10 章零依赖源码，帮助你把学习进度直接转化为可写进简历的工程产出。"
        table_caption = "表 0-1：AI 工程师 10 周自学阶段、核心技能与对应章节对照"
        headers = ("学习阶段", "对应章节", "企业核心能力", "可展示作品产出")
        rows = (
            ("第 1–2 周｜大模型底层与输出控制", "Ch.01–Ch.02", "BPE 分词、注意力机制、上下文预算与 JSON 重试", "可复现的 Token 预算与结构化输出封装"),
            ("第 3–4 周｜生产级 RAG 与评测", "Ch.03–Ch.04", "重叠分块、BM25+向量 RRF 混合检索、Recall@K 与防幻觉", "带量化评测门禁的企业知识库检索管线"),
            ("第 5–7 周｜智能体、MCP 与安全", "Ch.05–Ch.07", "ReAct 状态机、JSON-RPC 2.0 MCP 服务端、RBAC 与 HITL", "具最小权限隔离与人工审批闸门的工具智能体"),
            ("第 8–10 周｜本地部署与 LLMOps", "Ch.08–Ch.10", "GGUF 显存精算、断点缓存、规格驱动契约与双层路由限流", "零云端账单本地管线与省 40% 成本的 AI 网关"),
        )
        interview_summary = "AI 工程师高频面试题直达索引（全 10 章精选，点击展开）"
        faq_heading = "AI 工程师自学、转行与本专著常见问题（FAQ）"
    elif locale_code == "en":
        roadmap_heading = "10-Week AI Engineer Self-Study Roadmap & Role Skills Matrix"
        roadmap_intro = "Use this 4-stage study plan to turn all 10 zero-dependency chapters into job-ready engineering artifacts aligned with production AI Engineer hiring rubrics."
        table_caption = "Table 0-1: 10-Week AI Engineer Study Stages, Core Skills & Portfolio Deliverables"
        headers = ("Study Stage", "Chapters", "Production Hiring Skills", "Portfolio Deliverable")
        rows = (
            ("Weeks 1-2 | LLM Internals & Context", "Ch.01-Ch.02", "BPE tokenization, attention math, context packing & JSON retry", "Deterministic context-budget & schema wrapper"),
            ("Weeks 3-4 | Hybrid RAG & Evals", "Ch.03-Ch.04", "Overlap chunking, BM25 + Vector RRF fusion, Recall@K & faithfulness", "Hybrid RAG pipeline with automated eval gate"),
            ("Weeks 5-7 | Agents, MCP & Security", "Ch.05-Ch.07", "Bounded ReAct FSM, JSON-RPC 2.0 MCP server, RBAC & HITL gates", "Least-privilege tool agent with human approval"),
            ("Weeks 8-10 | Local LLMs & LLMOps", "Ch.08-Ch.10", "GGUF VRAM budgeting, SHA-256 cache, SpecContracts & tiered routing", "Offline-tested local runner & cost-saving AI gateway"),
        )
        interview_summary = "AI Engineer Technical Interview Question Index (All 10 Chapters — Expand)"
        faq_heading = "AI Engineer Self-Study, Career Transition & Monograph FAQ"
    else:
        roadmap_heading = "AI 工程師 10 週自學路線與企業職缺技能矩陣"
        roadmap_intro = "不確定怎麼轉職或從哪一章開始讀？下表依 4 個實戰階段對應全書 10 章零依賴程式碼，直接對齊企業 AI 應用／系統工程師職缺能力與履歷作品產出。"
        table_caption = "表 0-1：AI 工程師 10 週自學階段、企業必備技能與履歷產出對照表"
        headers = ("自學階段", "對應章節", "企業職缺核心能力", "履歷可展示作品產出")
        rows = (
            ("第 1–2 週｜LLM 底層與結構化控制", "Ch.01–Ch.02", "BPE 分詞、注意力機制、脈絡預算與 JSON 重試驗證", "可重現的 Token 預算與結構化輸出封裝"),
            ("第 3–4 週｜生產級 RAG 與量化評測", "Ch.03–Ch.04", "重疊切塊、BM25+向量 RRF 混合檢索、Recall@K 與防幻覺", "具自動評測守門的企業知識庫檢索管線"),
            ("第 5–7 週｜AI Agent、MCP 與資安", "Ch.05–Ch.07", "ReAct 狀態機、手刻 JSON-RPC 2.0 MCP、RBAC 與 HITL", "具最小權限隔離與人工審批閘門的工具代理"),
            ("第 8–10 週｜地端部署與 LLMOps", "Ch.08–Ch.10", "GGUF 顯存精算、斷點快取、規格契約與雙層路由限流", "零雲端帳單地端產線與省 40% 成本 AI 閘道器"),
        )
        interview_summary = "AI 工程師高頻面試題直達索引（全 10 章精選，點擊展開）"
        faq_heading = "AI 工程師自學、轉職與本專書常見問題（FAQ）"

    ths = "".join(f'<th scope="col">{html.escape(h)}</th>' for h in headers)
    trs_list: list[str] = []
    for stage, ch_range, skills, deliverable in rows:
        trs_list.append(
            f"              <tr><th scope=\"row\">{html.escape(stage)}</th>"
            f"<td>{html.escape(ch_range)}</td>"
            f"<td>{html.escape(skills)}</td>"
            f"<td>{html.escape(deliverable)}</td></tr>"
        )
    trs_html = "\n".join(trs_list)

    interview_links: list[str] = []
    for cid in book.published_chapter_ids:
        ch_data = book.chapters_by_locale[locale_code][cid]
        if ch_data.interview_faqs:
            q_text = ch_data.interview_faqs[0].question
            interview_links.append(
                f'            <li><a href="{cid}.html#interview-faq"><strong>{html.escape(ch_data.badge)}</strong>：{html.escape(q_text)}</a></li>'
                if locale_code != "en"
                else f'            <li><a href="{cid}.html#interview-faq"><strong>{html.escape(ch_data.badge)}</strong>: {html.escape(q_text)}</a></li>'
            )
    interview_html = "\n".join(interview_links)

    faq_blocks: list[str] = []
    for idx, (q, a) in enumerate(faqs):
        open_attr = " open" if idx == 0 else ""
        faq_blocks.append(
            f"""          <details class="faq-item"{open_attr}>
            <summary>{html.escape(q)}</summary>
            <p>{html.escape(a)}</p>
          </details>"""
        )
    faqs_html = "\n".join(faq_blocks)

    cert_slug = "claude-certifications-30-day-guide"
    has_cert_guide = any(g.slug == cert_slug for g in guides)
    cert_note_html = ""
    if has_cert_guide:
        guide_href = page_root_href(locale_code, f"guides/{cert_slug}.html")
        if locale_code == "zh-CN":
            cert_note_html = (
                f'<p style="margin-top: 1rem;"><strong>同步备考 Anthropic Claude 官方认证？</strong>'
                f'参阅专题指南 <a href="{guide_href}">《2026 Claude 五张官方认证备考指南（CCAO-F 至 CCDV-P）》</a>，'
                f'对照 2026/12/07 新版考纲、四周排期与五道考场情景自测。</p>'
            )
        elif locale_code == "en":
            cert_note_html = (
                f'<p style="margin-top: 1rem;"><strong>Preparing for Anthropic\'s Claude Certifications?</strong> '
                f'Pair these 10 chapters with our <a href="{guide_href}">2026 Claude Official Certifications Study Guide (CCAO-F to CCDV-P)</a>, '
                f'covering December 7 syllabus updates, domain weights, and 5 scenario drills.</p>'
            )
        else:
            cert_note_html = (
                f'<p style="margin-top: 1rem;"><strong>同步備考 Anthropic Claude 官方證照？</strong>'
                f'搭配專題指南 <a href="{guide_href}">《2026 Claude 五張官方證照備考指南（CCAO-F 至 CCDV-P）》</a>，'
                f'直接對照 2026/12/07 新版考綱、四週排程與五題考場情境自測。</p>'
            )

    return f"""
      <section class="chapter-card" id="ai-engineer-roadmap">
        <h2>{html.escape(roadmap_heading)}</h2>
        <p>{html.escape(roadmap_intro)}</p>
        <div class="table-responsive">
          <table class="comparison-table">
            <caption>{html.escape(table_caption)}</caption>
            <thead>
              <tr>{ths}</tr>
            </thead>
            <tbody>
{trs_html}
            </tbody>
          </table>
        </div>
        {cert_note_html}
        <details class="faq-item" style="margin-top: 1.15rem;">
          <summary>{html.escape(interview_summary)}</summary>
          <ul style="margin: 0.75rem 0 0.25rem; padding-left: 1.25rem; line-height: 1.75;">
{interview_html}
          </ul>
        </details>
      </section>

      <section class="chapter-card" id="book-faq">
        <h2>{html.escape(faq_heading)}</h2>
        <div class="faq-list">
{faqs_html}
        </div>
      </section>"""


def build_book_index_json_ld(
    locale_code: str,
    ui: dict[str, Any],
    book: LoadedBook,
) -> dict[str, Any]:
    """Build Schema.org @graph (Book + Course + BreadcrumbList) for a Press book cover page."""
    loc = LOCALE_BY_CODE[locale_code]
    meta = book.meta
    home_url = page_canonical_url(locale_code, None)
    book_url = page_canonical_url(locale_code, f"books/{meta.id}/")
    cover_abs = asset_canonical_url(meta.cover_image)
    creator_ref = {
        "@type": "Person",
        "@id": "https://ai-purplemaple.com/#creator",
        "name": ui["brand_creator_name"],
        "url": "https://ai-purplemaple.com/",
        "sameAs": CREATOR_SAME_AS,
    }
    has_part = [
        {
            "@type": "TechArticle",
            "@id": f"{page_canonical_url(locale_code, f'books/{meta.id}/{cid}.html')}#article",
            "headline": f"{book.chapters_by_locale[locale_code][cid].badge} {book.chapters_by_locale[locale_code][cid].title}",
            "url": page_canonical_url(locale_code, f"books/{meta.id}/{cid}.html"),
        }
        for cid in book.published_chapter_ids
    ]
    graph: list[dict[str, Any]] = [
        {
            "@type": "Book",
            "@id": f"{book_url}#book",
            "name": meta.title[locale_code],
            "alternateName": meta.subtitle[locale_code],
            "description": meta.description[locale_code],
            "url": book_url,
            "image": cover_abs,
            "inLanguage": loc.jsonld_lang,
            "bookFormat": "https://schema.org/EBook",
            "isAccessibleForFree": True,
            "datePublished": meta.date_published,
            "dateModified": meta.date_modified,
            "author": creator_ref,
            "publisher": creator_ref,
            "copyrightHolder": {"@id": "https://ai-purplemaple.com/#creator"},
            "copyrightYear": 2026,
            "license": "https://ai-purplemaple.com/privacy.html#copyright",
            "hasPart": has_part,
        },
        {
            "@type": "Course",
            "@id": f"{book_url}#course",
            "name": meta.title[locale_code],
            "description": meta.description[locale_code],
            "url": book_url,
            "inLanguage": loc.jsonld_lang,
            "provider": creator_ref,
            "speakable": {
                "@type": "SpeakableSpecification",
                "cssSelector": [".aeo-capsule", "header.hero h1"],
            },
            "hasPart": has_part,
        },
        {
            "@type": "BreadcrumbList",
            "@id": f"{book_url}#breadcrumb",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": ui["breadcrumb_home_name"], "item": home_url},
                {"@type": "ListItem", "position": 2, "name": meta.title[locale_code], "item": book_url},
            ],
        },
    ]
    cover_faqs = get_book_cover_faqs(locale_code, meta.id)
    if cover_faqs:
        graph.append(
            {
                "@type": "FAQPage",
                "@id": f"{book_url}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a},
                    }
                    for q, a in cover_faqs
                ],
            }
        )
    return {
        "@context": "https://schema.org",
        "@graph": graph,
    }


def build_book_chapter_json_ld(
    locale_code: str,
    ui: dict[str, Any],
    book: LoadedBook,
    ch: BookChapterData,
) -> dict[str, Any]:
    """Build Schema.org @graph (TechArticle + FAQPage + 3-level BreadcrumbList) for a book chapter."""
    loc = LOCALE_BY_CODE[locale_code]
    meta = book.meta
    home_url = page_canonical_url(locale_code, None)
    book_url = page_canonical_url(locale_code, f"books/{meta.id}/")
    ch_url = page_canonical_url(locale_code, f"books/{meta.id}/{ch.chapter_id}.html")
    cover_abs = asset_canonical_url(meta.cover_image)
    creator_ref = {
        "@type": "Person",
        "@id": "https://ai-purplemaple.com/#creator",
        "name": ui["brand_creator_name"],
        "url": "https://ai-purplemaple.com/",
        "sameAs": CREATOR_SAME_AS,
    }
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "TechArticle",
                "@id": f"{ch_url}#article",
                "headline": f"{ch.badge} {ch.title}",
                "description": ch.summary,
                "url": ch_url,
                "mainEntityOfPage": ch_url,
                "image": cover_abs,
                "datePublished": meta.date_published,
                "dateModified": ch.lastmod,
                "inLanguage": loc.jsonld_lang,
                "dependencies": "Python 3.12",
                "keywords": ", ".join(ch.keywords),
                "author": creator_ref,
                "publisher": creator_ref,
                "copyrightHolder": {"@id": "https://ai-purplemaple.com/#creator"},
                "copyrightYear": 2026,
                "license": "https://ai-purplemaple.com/privacy.html#copyright",
                "speakable": {
                    "@type": "SpeakableSpecification",
                    "cssSelector": [".aeo-capsule", "header.hero h1"],
                },
                "isPartOf": {
                    "@type": "Book",
                    "@id": f"{book_url}#book",
                    "name": meta.title[locale_code],
                    "url": book_url,
                },
            },
            {
                "@type": "FAQPage",
                "@id": f"{ch_url}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": faq.question,
                        "acceptedAnswer": {"@type": "Answer", "text": faq.answer},
                    }
                    for faq in ch.interview_faqs
                ],
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"{ch_url}#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": ui["breadcrumb_home_name"], "item": home_url},
                    {"@type": "ListItem", "position": 2, "name": meta.title[locale_code], "item": book_url},
                    {"@type": "ListItem", "position": 3, "name": f"{ch.badge} {ch.title}", "item": ch_url},
                ],
            },
        ],
    }


def colab_notebook_url(book_id: str, chapter_id: str) -> str | None:
    """Return official GitHub-backed Google Colab launch URL when the chapter notebook exists."""
    nb_dir = REPO_ROOT / "notebooks" / book_id
    if not nb_dir.is_dir():
        return None
    matches = sorted(nb_dir.glob(f"*-{chapter_id}-*.ipynb"))
    if matches:
        return f"https://colab.research.google.com/github/tbpfs/learning/blob/main/notebooks/{book_id}/{matches[0].name}"
    legacy = nb_dir / f"{chapter_id}.ipynb"
    if legacy.is_file():
        return f"https://colab.research.google.com/github/tbpfs/learning/blob/main/notebooks/{book_id}/{legacy.name}"
    return None


def _short_book_title(raw: str) -> str:
    """Return the main book title before any colon/subtitle."""
    return re.split(r"[：:]", raw, maxsplit=1)[0].strip() or raw.strip()


def _clamp_meta_desc(text: str, locale_code: str) -> str:
    """Clamp SERP meta/social description cleanly on sentence or clause boundaries."""
    lim = 155 if locale_code == "en" else 115
    t = text.strip()
    if len(t) <= lim:
        return t
    cut = t[:lim]
    sent_sep = ". " if locale_code == "en" else "。"
    s_idx = cut.rfind(sent_sep)
    if s_idx >= int(lim * 0.55):
        return cut[:s_idx].rstrip() + ("." if locale_code == "en" else "。")

    seps = (",", ";") if locale_code == "en" else ("；", "、", "，")
    depth = 0
    best = -1
    for i, ch in enumerate(cut):
        if ch in "（(":
            depth += 1
        elif ch in "）)" and depth > 0:
            depth -= 1
        elif depth == 0 and ch in seps:
            if locale_code == "en" and i + 1 < len(cut) and cut[i + 1] != " ":
                continue
            best = i

    if best < int(lim * 0.45):
        best = cut.rfind(" ") if locale_code == "en" else lim
        if best < int(lim * 0.45):
            best = lim

    res = cut[:best].rstrip(" ，、；：,;:")
    if locale_code == "en":
        for tail in (" and", " or", " with", " from", " to", " by", " for", " of", " in", " on", " over", " semantic"):
            if res.endswith(tail):
                res = res[: -len(tail)].rstrip(" ,;:")
        for tail in (" over", " and", " or", " with", " from", " to", " by", " for", " of", " in", " on"):
            if res.endswith(tail):
                res = res[: -len(tail)].rstrip(" ,;:")
        return res.rstrip(".") + "."
    return res + ("。" if not res.endswith("。") else "")


def render_book_index_page(
    locale_code: str,
    ui: dict[str, Any],
    book: LoadedBook,
    guides: Sequence[LoadedGuide] = (),
) -> str:
    """Render a localized Press Book Cover & Part I-IV TOC page."""
    loc = LOCALE_BY_CODE[locale_code]
    meta = book.meta
    rel_path = f"books/{meta.id}/"
    book_url = page_canonical_url(locale_code, rel_path)
    home_href = page_root_href(locale_code, None)
    cover_abs = asset_canonical_url(meta.cover_image)
    short_book = _short_book_title(meta.title[locale_code])
    if locale_code == "zh-TW":
        page_title = f"{short_book}：全 10 章自學專書｜紫楓出版社"
    elif locale_code == "zh-CN":
        page_title = f"{short_book}：全 10 章自学专著｜紫枫出版社"
    else:
        page_title = f"{short_book} | Purple Maple Press"
    meta_desc = _clamp_meta_desc(meta.description[locale_code], locale_code)
    pub_set = set(book.published_chapter_ids)
    status_label = (
        ui["book_status_completed"].format(pub=len(pub_set), total=len(book.outlines))
        if len(book.outlines) > 0 and len(pub_set) >= len(book.outlines)
        else ui["book_status_serializing"].format(pub=len(pub_set), total=len(book.outlines))
    )

    start_cta = ""
    if book.published_chapter_ids:
        first_id = book.published_chapter_ids[0]
        start_cta = f'<a class="btn btn-primary" href="{first_id}.html">{html.escape(ui["book_cta_start_ch01"])}</a>'
    fb_cta = (
        f'\n            <a class="btn btn-secondary" href="{FB_GROUP_URL}" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_fb_group"])}</a>'
        if locale_code in ("zh-TW", "zh-CN")
        else ""
    )
    first_colab = colab_notebook_url(meta.id, book.published_chapter_ids[0]) if book.published_chapter_ids else None
    colab_book_cta = (
        f'\n            <a class="btn btn-secondary" href="{html.escape(first_colab)}" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_open_colab_book"])}</a>'
        if first_colab
        else ""
    )

    parts_html: list[str] = []
    for part in meta.parts:
        rows: list[str] = []
        for cid in part.chapters:
            outline = book.outlines_by_id[cid]
            title_txt = outline.title[locale_code]
            summary_txt = outline.summary[locale_code]
            if cid in pub_set:
                rows.append(
                    f"""          <li class="book-toc-row is-live">
            <div class="book-toc-main">
              <strong><a href="{cid}.html">{html.escape(outline.badge)} {html.escape(title_txt)}</a></strong>
              <p>{html.escape(summary_txt)}</p>
            </div>
            <span class="status-live">{html.escape(ui["book_published_badge"])}</span>
          </li>"""
                )
            else:
                rows.append(
                    f"""          <li class="book-toc-row is-soon">
            <div class="book-toc-main">
              <strong><span>{html.escape(outline.badge)} {html.escape(title_txt)}</span></strong>
              <p>{html.escape(summary_txt)}</p>
            </div>
            <span class="status-soon">{html.escape(ui["book_coming_soon"])}</span>
          </li>"""
                )
        rows_joined = "\n".join(rows)
        parts_html.append(
            f"""        <section class="book-part-card" id="{html.escape(part.id)}">
          <h3>{html.escape(part.title[locale_code])}</h3>
          <ol class="book-toc-list">
{rows_joined}
          </ol>
        </section>"""
        )

    parts_joined = "\n".join(parts_html)
    roadmap_faq_html = render_ai_engineer_roadmap_and_faq(locale_code, book, guides=guides)
    json_ld_block = render_json_ld_script(build_book_index_json_ld(locale_code, ui, book))

    return f"""<!DOCTYPE html>
<html lang="{loc.html_lang}">
<head>
  <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-WNSFQT5V"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'G-B24GXZ32MW');
  </script>
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-B24GXZ32MW"></script>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <title>{html.escape(page_title)}</title>
  <meta name="description" content="{html.escape(meta_desc)}">
  <meta name="keywords" content="{html.escape(meta.keywords[locale_code])}">
  <meta name="google-adsense-account" content="{ADSENSE_CLIENT_ID}">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT_ID}" crossorigin="anonymous"></script>
  <link rel="canonical" href="{book_url}">
{render_hreflang_and_og_locale(locale_code, rel_path)}
{render_rss_alternate_link(locale_code)}
  <meta property="og:site_name" content="{html.escape(ui["site_name"])}">
  <meta property="og:url" content="{book_url}">
  <meta property="og:type" content="book">
  <meta property="og:title" content="{html.escape(page_title)}">
  <meta property="og:description" content="{html.escape(meta_desc)}">
  <meta property="og:image" content="{cover_abs}">
  <meta property="og:image:alt" content="{html.escape(meta.cover_alt[locale_code])}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@tbpfs1">
  <meta name="twitter:creator" content="@tbpfs1">
  <meta name="twitter:title" content="{html.escape(page_title)}">
  <meta name="twitter:description" content="{html.escape(meta_desc)}">
  <meta name="twitter:image" content="{cover_abs}">
  <meta name="twitter:image:alt" content="{html.escape(meta.cover_alt[locale_code])}">
{json_ld_block}
{render_shared_styles()}
</head>
<body>
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <div class="container">
    <header class="hero">
{render_lang_switcher(locale_code, rel_path)}
      <div class="book-hero-grid">
        <img class="book-cover-img" src="{html.escape(asset_root_href(meta.cover_image))}" width="{meta.cover_width}" height="{meta.cover_height}" decoding="async" alt="{html.escape(meta.cover_alt[locale_code])}">
        <div>
          <span class="hero-eyebrow">{html.escape(meta.eyebrow[locale_code])}</span>
          <h1>{html.escape(meta.title[locale_code])}</h1>
          <p><a href="{home_href}">{html.escape(ui["book_back_to_shelf"])}</a></p>
          <p>{html.escape(meta.subtitle[locale_code])}</p>
          <div class="meta-bar" style="margin-top: 0.85rem; margin-bottom: 0.9rem;">
            <span><strong>{html.escape(ui["learn_eeat_author_prefix"])}</strong><a href="https://ai-purplemaple.com/about.html">{html.escape(ui["brand_anchor_footer"])}</a></span>
            <span><strong>{html.escape(ui["book_audience_label"])}</strong>{html.escape(meta.audience[locale_code])}</span>
            {render_dates_meta_html(locale_code, meta.date_published, meta.date_modified)}
          </div>
          <div class="cta-group">
            {start_cta}
            <span class="book-pill" style="align-self: center;">{html.escape(status_label)}</span>{colab_book_cta}{fb_cta}
            <a class="btn btn-secondary" href="https://github.com/tbpfs/learning" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_github"])}</a>
          </div>
        </div>
      </div>
    </header>

    <main id="main-content">
      <p class="aeo-capsule">{meta.aeo_capsule[locale_code]}</p>
      <section class="chapter-card" id="book-toc">
        <h2>{html.escape(ui["book_toc_heading"])}</h2>
{parts_joined}
      </section>{roadmap_faq_html}{render_article_eeat_footer(ui)}
    </main>

{render_footer(ui)}
  </div>
{render_copy_script(ui, include_cms_fetch=False, locale_code=locale_code)}
</body>
</html>
"""


def render_book_chapter_page(
    locale_code: str,
    ui: dict[str, Any],
    book: LoadedBook,
    ch: BookChapterData,
    source_code: str,
    live_output: str,
) -> str:
    """Render a standalone Purple Maple Press chapter page with sticky TOC, SVG diagram, code & quiz."""
    svg_errors = validate_svg_safe(ch.diagram_svg)
    if svg_errors:
        raise ValueError(f"Invalid diagram_svg in {book.meta.id}/{locale_code}/{ch.chapter_id}: {svg_errors}")
    ch_colab_url = colab_notebook_url(book.meta.id, ch.chapter_id)
    colab_ch_cta = (
        f'\n        <a class="btn btn-secondary" href="{html.escape(ch_colab_url)}" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_open_colab"])}</a>'
        if ch_colab_url
        else ""
    )

    loc = LOCALE_BY_CODE[locale_code]
    meta = book.meta
    rel_path = f"books/{meta.id}/{ch.chapter_id}.html"
    ch_url = page_canonical_url(locale_code, rel_path)
    book_href = page_root_href(locale_code, f"books/{meta.id}/")
    cover_abs = asset_canonical_url(meta.cover_image)
    ch_outline = book.outlines_by_id[ch.chapter_id]
    short_ch = ch_outline.short_title[locale_code]
    short_book = _short_book_title(meta.title[locale_code])
    if locale_code == "en":
        page_title = f"{ch.badge} {short_ch} | {short_book.removeprefix('The ')}"
    else:
        page_title = f"{ch.badge} {short_ch}｜{short_book}"
    ch_meta_desc = _clamp_meta_desc(ch.summary, locale_code)
    pub_ids = book.published_chapter_ids
    pub_set = set(pub_ids)
    pub_idx = pub_ids.index(ch.chapter_id)

    # Single shared responsive Book TOC drawer (1 DOM instance -> keeps DOM lean)
    sidebar_parts: list[str] = []
    for part in meta.parts:
        items: list[str] = []
        for cid in part.chapters:
            outline = book.outlines_by_id[cid]
            label = f"{outline.badge} {outline.short_title[locale_code]}"
            if cid in pub_set:
                cur = ' aria-current="page"' if cid == ch.chapter_id else ""
                items.append(f'            <li><a class="book-sidebar-link" href="{cid}.html"{cur}>{html.escape(label)}</a></li>')
            else:
                items.append(
                    f'            <li><span class="book-sidebar-soon">{html.escape(label)} ({html.escape(ui["book_coming_soon"])})</span></li>'
                )
        items_joined = "\n".join(items)
        sidebar_parts.append(
            f"""          <div class="book-sidebar-part">{html.escape(part.title[locale_code])}</div>
          <ul class="book-sidebar-list">
{items_joined}
          </ul>"""
        )

    objectives_html = "\n".join(f"            <li>{html.escape(item)}</li>" for item in ch.learning_objectives)

    prose_sections_html: list[str] = []
    for sec in ch.sections:
        paras = "\n".join(f"          <p>{html.escape(p)}</p>" for p in sec.paragraphs)
        bullets = ""
        if sec.bullets:
            li_items = "\n".join(f"            <li>{html.escape(b)}</li>" for b in sec.bullets)
            bullets = f"\n          <ul>\n{li_items}\n          </ul>"
        callout = ""
        if sec.callout_title and sec.callout_body:
            callout = (
                f'\n          <aside class="editorial-callout">'
                f"<strong>{html.escape(sec.callout_title)}</strong>"
                f"<p style=\"margin:0;\">{html.escape(sec.callout_body)}</p>"
                f"</aside>"
            )
        code_block = ""
        if sec.code_snippet:
            code_dom_id = f"code-ch-{ch.chapter_id}-{sec.id}"
            code_lbl = html.escape(sec.code_title or "Python Live Benchmark")
            code_block = (
                f'\n          <div class="code-container">'
                f'\n            <div class="code-toolbar">'
                f'\n              <span>{code_lbl}</span>'
                f'\n              <button type="button" class="copy-btn" data-target="{html.escape(code_dom_id)}">{html.escape(ui["copy_btn"])}</button>'
                f'\n            </div>'
                f'\n            <pre><code id="{html.escape(code_dom_id)}">{html.escape(sec.code_snippet)}</code></pre>'
                f'\n          </div>'
            )
            if sec.code_output:
                code_block += (
                    f'\n          <div class="output-box">'
                    f'\n            <div class="output-label">{html.escape(ui["output_label_chapter"])}</div>'
                    f'\n            <pre class="output-pre">{html.escape(sec.code_output)}</pre>'
                    f'\n          </div>'
                )
        prose_sections_html.append(
            f"""      <section class="chapter-card" id="{html.escape(sec.id)}">
        <h2>{html.escape(sec.heading)}</h2>
        <div class="book-prose">
{paras}{bullets}{callout}{code_block}
        </div>
      </section>"""
        )

    # Comparison table
    tbl = ch.comparison_table
    tbl_ths = "".join(f'<th scope="col">{html.escape(h)}</th>' for h in tbl.headers)
    tbl_rows = "\n".join(
        "              <tr>"
        + f'<th scope="row">{html.escape(row[0])}</th>'
        + "".join(f"<td>{html.escape(c)}</td>" for c in row[1:])
        + "</tr>"
        for row in tbl.rows
    )

    walkthrough_items = "\n".join(f"            <li>{html.escape(w)}</li>" for w in ch.code_walkthrough)
    pitfalls_html = "\n".join(
        f"""          <div class="pitfall-card">
            <h3>{html.escape(pf.title)}</h3>
            <p class="pitfall-symptom"><strong>{html.escape(ui["book_pitfall_symptom_label"])}</strong>{html.escape(pf.symptom)}</p>
            <p class="pitfall-fix"><strong>{html.escape(ui["book_pitfall_fix_label"])}</strong>{html.escape(pf.root_cause_and_fix)}</p>
          </div>"""
        for pf in ch.pitfalls
    )

    quiz_blocks: list[str] = []
    for q_idx, q in enumerate(ch.quiz, start=1):
        opts = "\n".join(
            f'            <button class="quiz-opt" type="button" data-opt-idx="{o_idx}" aria-pressed="false">{html.escape(opt)}</button>'
            for o_idx, opt in enumerate(q.options)
        )
        quiz_blocks.append(
            f"""        <fieldset class="quiz-card" data-answer-idx="{q.answer_index}">
          <legend>Q{q_idx}. {html.escape(q.question)}</legend>
          <div class="quiz-options">
{opts}
          </div>
          <p class="quiz-feedback" data-explanation="{html.escape(q.explanation, quote=True)}" hidden aria-live="polite"></p>
        </fieldset>"""
        )

    faq_items = "\n".join(
        f"""          <details class="faq-item"{' open' if idx == 0 else ''}>
            <summary>Q. {html.escape(faq.question)}</summary>
            <div class="faq-answer"><p>{html.escape(faq.answer)}</p></div>
          </details>"""
        for idx, faq in enumerate(ch.interview_faqs)
    )

    further_block = ""
    if ch.further_reading:
        fr_items = "\n".join(
            f'          <li><a href="{html.escape(item.url)}" target="_blank" rel="noopener noreferrer">{html.escape(item.title)}</a> — {html.escape(item.note)}</li>'
            for item in ch.further_reading
        )
        further_block = f"""
      <section class="chapter-card" id="further-reading">
        <h2>{html.escape(ui["book_further_heading"])}</h2>
        <div class="book-prose">
          <ul>
{fr_items}
          </ul>
        </div>
      </section>"""

    # Pager skips unpublished chapters
    prev_cid = pub_ids[pub_idx - 1] if pub_idx > 0 else None
    next_cid = pub_ids[pub_idx + 1] if pub_idx + 1 < len(pub_ids) else None
    if prev_cid:
        po = book.outlines_by_id[prev_cid]
        prev_html = f'<a class="pager-link" href="{prev_cid}.html">{html.escape(ui["pager_prev_tpl"].format(badge=po.badge, short=po.short_title[locale_code]))}</a>'
    else:
        prev_html = f'<span class="pager-link pager-disabled">{html.escape(ui["pager_first"])}</span>'
    if next_cid:
        no = book.outlines_by_id[next_cid]
        next_html = f'<a class="pager-link" href="{next_cid}.html">{html.escape(ui["pager_next_tpl"].format(badge=no.badge, short=no.short_title[locale_code]))}</a>'
    else:
        next_html = f'<span class="pager-link pager-disabled">{html.escape(ui["pager_last"])}</span>'

    json_ld_block = render_json_ld_script(build_book_chapter_json_ld(locale_code, ui, book, ch))
    toolbar_lbl = html.escape(ui["code_toolbar_tpl"].format(file=ch.example_file))
    reading_lbl = html.escape(ui["book_reading_time_tpl"].format(mins=ch.reading_minutes))
    back_book_lbl = html.escape(ui["book_back_to_toc"].format(book_title=meta.title[locale_code]))
    sidebar_joined = "\n".join(sidebar_parts)
    prose_sections_joined = "\n".join(prose_sections_html)
    quiz_blocks_joined = "\n".join(quiz_blocks)

    return f"""<!DOCTYPE html>
<html lang="{loc.html_lang}">
<head>
  <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-WNSFQT5V"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'G-B24GXZ32MW');
  </script>
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-B24GXZ32MW"></script>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <title>{html.escape(page_title)}</title>
  <meta name="description" content="{html.escape(ch_meta_desc)}">
  <meta name="keywords" content="{html.escape(', '.join(ch.keywords))}">
  <meta name="google-adsense-account" content="{ADSENSE_CLIENT_ID}">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT_ID}" crossorigin="anonymous"></script>
  <link rel="canonical" href="{ch_url}">
{render_hreflang_and_og_locale(locale_code, rel_path)}
{render_rss_alternate_link(locale_code)}
  <meta property="og:site_name" content="{html.escape(ui["site_name"])}">
  <meta property="og:url" content="{ch_url}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{html.escape(page_title)}">
  <meta property="og:description" content="{html.escape(ch_meta_desc)}">
  <meta property="og:image" content="{cover_abs}">
  <meta property="og:image:alt" content="{html.escape(meta.cover_alt[locale_code])}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@tbpfs1">
  <meta name="twitter:creator" content="@tbpfs1">
  <meta name="twitter:title" content="{html.escape(page_title)}">
  <meta name="twitter:description" content="{html.escape(ch_meta_desc)}">
  <meta name="twitter:image" content="{cover_abs}">
  <meta name="twitter:image:alt" content="{html.escape(meta.cover_alt[locale_code])}">
{json_ld_block}
{render_shared_styles()}
</head>
<body>
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <div class="read-progress" aria-hidden="true"><div class="read-progress-bar" id="readProgressBar"></div></div>
  <div class="container book-container">
    <header class="hero">
{render_lang_switcher(locale_code, rel_path)}
      <span class="hero-eyebrow">{html.escape(meta.eyebrow[locale_code])} · {html.escape(ch.badge)}</span>
      <h1>{html.escape(ch.badge + " " + ch.title)}</h1>
      <p><a href="{book_href}">{back_book_lbl}</a></p>
      <p>{html.escape(ch.summary)}</p>
      <div class="meta-bar" style="margin-top: 1rem; margin-bottom: 0;">
        <span>{reading_lbl}</span>
        <span><strong>{html.escape(ui["label_source_path"])}</strong><code>{html.escape(ch.example_file)}</code></span>
        {render_dates_meta_html(locale_code, meta.date_published, ch.lastmod)}
      </div>
      <div class="cta-group">
        <a class="btn btn-primary" href="#code-section">{html.escape(ui["book_nav_code"])}</a>{colab_ch_cta}
        <a class="btn btn-secondary" href="https://github.com/tbpfs/learning/blob/main/{html.escape(ch.example_file)}" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_chapter_github"])}</a>
        <a class="btn btn-secondary" href="{book_href}">{html.escape(ui["book_pager_home"])}</a>
      </div>
    </header>

    <nav class="section-subnav" aria-label="{html.escape(ui["section_subnav_aria"])}">
      <span>{html.escape(ui["section_subnav_label"])}</span>
      <a href="#objectives">{html.escape(ui["book_nav_objectives"])}</a>
      <a href="#diagram">{html.escape(ui["book_nav_diagram"])}</a>
      <a href="#comparison">{html.escape(ui["book_nav_comparison"])}</a>
      <a href="#code-section">{html.escape(ui["book_nav_code"])}</a>
      <a href="#pitfalls">{html.escape(ui["book_nav_pitfalls"])}</a>
      <a href="#quiz">{html.escape(ui["book_nav_quiz"])}</a>
      <a href="#interview-faq">{html.escape(ui["book_nav_faq"])}</a>
    </nav>

    <div class="book-layout">
      <aside aria-label="{html.escape(ui["book_toc_heading"])}">
        <details class="book-toc-drawer" open>
          <summary>{html.escape(ui["book_sidebar_summary"])}</summary>
{sidebar_joined}
        </details>
      </aside>

      <main id="main-content">
        <article class="content-article">
{render_article_eeat_header(locale_code, ui, ui["learn_eeat_env_book"], date_published=meta.date_published, date_modified=ch.lastmod)}
        <section class="chapter-card" id="objectives">
          <h2>{html.escape(ui["book_objectives_heading"])}</h2>
          <p class="aeo-capsule">{ch.aeo_capsule}</p>
          <div class="concepts-box">
            <ul>
{objectives_html}
            </ul>
          </div>
        </section>

{prose_sections_joined}

        <section class="chapter-card" id="diagram">
          <h2>{html.escape(ui["book_diagram_heading"])}</h2>
          <figure class="diagram-figure">
            {ch.diagram_svg}
            <figcaption>{html.escape(ch.diagram_caption)}</figcaption>
          </figure>
        </section>

        <section class="chapter-card" id="comparison">
          <h2>{html.escape(ui["comparison_heading"])}</h2>
          <div class="table-responsive">
            <table class="comparison-table">
              <caption>{html.escape(tbl.caption)}</caption>
              <thead>
                <tr>{tbl_ths}</tr>
              </thead>
              <tbody>
{tbl_rows}
              </tbody>
            </table>
          </div>
        </section>

        <section class="chapter-card" id="code-section">
          <h2>{html.escape(ui["code_section_heading"])}</h2>
          <div class="concepts-box">
            <h3>{html.escape(ui["book_walkthrough_heading"])}</h3>
            <ul>
{walkthrough_items}
            </ul>
          </div>
          <div class="code-container">
            <div class="code-toolbar">
              <span>{toolbar_lbl}</span>
              <button type="button" class="copy-btn" data-target="code-{html.escape(meta.id)}-{html.escape(ch.chapter_id)}">{html.escape(ui["copy_btn"])}</button>
            </div>
            <pre><code id="code-{html.escape(meta.id)}-{html.escape(ch.chapter_id)}">{html.escape(source_code)}</code></pre>
          </div>
          <div class="output-box">
            <div class="output-label">{html.escape(ui["output_label_chapter"])}</div>
            <pre class="output-pre">{html.escape(live_output)}</pre>
          </div>
        </section>

        <section class="chapter-card" id="pitfalls">
          <h2>{html.escape(ui["book_pitfalls_heading"])}</h2>
          <div class="pitfall-list">
{pitfalls_html}
          </div>
        </section>

        <section class="chapter-card" id="quiz">
          <h2>{html.escape(ui["book_quiz_heading"])}</h2>
          <p class="chapter-summary">{html.escape(ui["book_quiz_intro"])}</p>
{quiz_blocks_joined}
        </section>

        <section class="chapter-card" id="interview-faq">
          <h2>{html.escape(ui["book_faq_heading"])}</h2>
          <div class="faq-list">
{faq_items}
          </div>
        </section>{further_block}{render_related_engineering_articles(f"{meta.id}/{ch.chapter_id}", locale_code, ui)}{render_article_eeat_footer(ui, source_file=ch.example_file)}
        </article>

{render_feedback_section(f"{meta.id}-{ch.chapter_id}", f"{meta.title[locale_code]} — {ch.badge} {ch.title}", ch_url, locale_code, ui, fb_mode="local")}

        <nav class="chapter-pager" aria-label="{html.escape(ui["pager_aria"])}">
          {prev_html}
          <a class="pager-link pager-home" href="{book_href}">{html.escape(ui["book_pager_home"])}</a>
          {next_html}
        </nav>
      </main>
    </div>

{render_footer(ui)}
  </div>
{render_copy_script(ui, include_cms_fetch=False, locale_code=locale_code)}
</body>
</html>
"""


def render_index_page(
    locale_code: str,
    ui: dict[str, Any],
    chapters: Sequence[ChapterSpec],
    exec_cache: dict[str, tuple[str, str]],
    chapter_titles_short: str,
    resources: Sequence[AffiliateResource],
    books: Sequence[LoadedBook] = (),
    guides: Sequence[LoadedGuide] = (),
    tracks: Sequence[LoadedTrack] = (),
) -> str:
    """Render a localized Course Hub index.html (summary cards + progressive disclosure code sandbox)."""
    loc = LOCALE_BY_CODE[locale_code]
    index_url = page_canonical_url(locale_code, None)
    cards_html: list[str] = []
    toc_items_html: list[str] = []

    for idx, ch in enumerate(chapters, start=1):
        _source_code, live_output = exec_cache[ch.id]
        escaped_out = html.escape(live_output)
        escaped_title = html.escape(ch.title)
        escaped_summary = html.escape(ch.summary)
        escaped_complexity = html.escape(ch.complexity)
        escaped_file = html.escape(ch.file)
        concepts_items = "\n".join(f"            <li>{html.escape(pt)}</li>" for pt in ch.concepts)
        short_name = html.escape(chapter_short_title(ch))
        open_attr = " open" if idx == 1 else ""

        toc_items_html.append(
            f"""      <a class="toc-item" href="#{ch.id}">
        <span class="badge">{ch.badge}</span>
        <strong>{short_name}</strong>
      </a>"""
        )

        acc_summary = ui["output_preview_summary_tpl"].format(
            badge=html.escape(ch.badge), file=escaped_file
        )
        preview_cta = html.escape(ui["output_preview_cta_tpl"].format(badge=ch.badge))

        cards_html.append(
            f"""
      <section class="chapter-card" id="{ch.id}">
        <div class="chapter-header">
          <span class="badge">{ch.badge}</span>
          <h2><a href="{ch.id}.html" style="color: inherit;">{escaped_title}</a></h2>
          <a href="{ch.id}.html" style="margin-left: auto; font-size: 0.86rem; font-weight: 600;">{html.escape(ui["chapter_link_cta"])}</a>
        </div>
        <p class="chapter-summary">{escaped_summary}</p>
        <div class="concepts-box">
          <h3>{html.escape(ui["concepts_heading"])}</h3>
          <ul>
{concepts_items}
          </ul>
        </div>
        <div class="meta-bar">
          <span><strong>{html.escape(ui["label_complexity"])}</strong>{escaped_complexity}</span>
          <span><strong>{html.escape(ui["label_source_path"])}</strong><code>{escaped_file}</code></span>
          {render_dates_meta_html(locale_code, DSA_DATE_PUBLISHED, ch.lastmod)}
        </div>
        <details class="output-preview"{open_attr}>
          <summary class="code-accordion-summary">{acc_summary}</summary>
          <div class="output-box">
            <div class="output-label">{html.escape(ui["output_label_index"])}</div>
            <pre class="output-pre">{escaped_out}</pre>
          </div>
          <p style="margin: 0.65rem 0 0; font-size: 0.9rem;"><a href="{ch.id}.html">{preview_cta}</a></p>
        </details>
{render_deep_dive_callout(ch, ui)}
      </section>"""
        )
        cards_html.append(render_ad_slot(f"Ch.0{idx} Ad Slot"))

    all_cards = "\n".join(cards_html)
    toc_block = "\n".join(toc_items_html)
    index_desc_esc = html.escape(ui["index_desc_tpl"].format(chapter_titles_short=chapter_titles_short))
    index_og_desc_esc = html.escape(ui["index_og_desc_tpl"].format(chapter_titles_short=chapter_titles_short))
    og_title_esc = html.escape(ui.get("og_title", ui["page_title"]))
    json_ld_block = render_json_ld_script(
        build_index_json_ld(locale_code, ui, chapters, chapter_titles_short, guides=guides)
    )

    fb_cta = (
        f'\n        <a class="btn btn-secondary" href="{FB_GROUP_URL}" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_fb_group"])}</a>'
        if locale_code in ("zh-TW", "zh-CN")
        else ""
    )
    cms_div = '\n      <div id="cms-tutorials-container"></div>' if locale_code == "zh-TW" else ""
    tracks_html = render_workbench_tracks_section(locale_code, ui, tracks) if tracks else ""
    guides_html = render_ai_guides_section(locale_code, ui, guides) if guides else ""
    bookshelf_html = render_bookshelf_section(locale_code, ui, books) if books else ""
    showcase_html = render_ai_coding_showcase(locale_code)
    ai_book_href = page_root_href(locale_code, "books/ai-engineering/")
    featured_guide_cta = ""
    ai_book_btn_class = "btn btn-primary"
    if guides:
        fg_ed = guides[0].editions[locale_code]
        fg_href = html.escape(page_root_href(locale_code, f"guides/{fg_ed.slug}.html"))
        fg_label = ui["cta_featured_guide_tpl"].format(short_title=fg_ed.short_title)
        featured_guide_cta = f'<a class="btn btn-primary" href="{fg_href}">{html.escape(fg_label)}</a>\n        '
        ai_book_btn_class = "btn btn-secondary"
    dsa_header_html = f"""
      <div class="dsa-section-header" id="python-dsa-fundamentals">
        <h2>{html.escape(ui["dsa_section_heading"])}</h2>
        <p>{html.escape(ui["dsa_section_intro"])}</p>
      </div>"""
    study_items_html = "\n".join(
        f"            <li><strong>{html.escape(label)}</strong>{body_html}</li>"
        for label, body_html in ui["study_guide_items"]
    )

    return f"""<!DOCTYPE html>
<html lang="{loc.html_lang}">
<head>
  <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-WNSFQT5V"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'G-B24GXZ32MW');
  </script>
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-B24GXZ32MW"></script>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <title>{html.escape(ui["page_title"])}</title>
  <meta name="description" content="{index_desc_esc}">
  <meta name="keywords" content="{html.escape(ui["index_keywords"])}">
  <meta name="google-adsense-account" content="{ADSENSE_CLIENT_ID}">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT_ID}" crossorigin="anonymous"></script>
  <link rel="canonical" href="{index_url}">
{render_hreflang_and_og_locale(locale_code, None)}
  <link rel="alternate" type="text/markdown" href="{SITE_BASE_URL}/llms.txt" title="LLM Chapter Index">
  <link rel="alternate" type="text/markdown" href="{SITE_BASE_URL}/llms-full.txt" title="LLM Full Tutorial & Code Corpus">
{render_rss_alternate_link(locale_code)}
  <meta property="og:site_name" content="{html.escape(ui["site_name"])}">
  <meta property="og:url" content="{index_url}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{og_title_esc}">
  <meta property="og:description" content="{index_og_desc_esc}">
  <meta property="og:image" content="https://ai-purplemaple.com/assets/gallery/aily_03.jpg">
  <meta property="og:image:alt" content="{html.escape(ui["og_image_alt"])}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@tbpfs1">
  <meta name="twitter:creator" content="@tbpfs1">
  <meta name="twitter:title" content="{og_title_esc}">
  <meta name="twitter:description" content="{index_og_desc_esc}">
  <meta name="twitter:image" content="https://ai-purplemaple.com/assets/gallery/aily_03.jpg">
  <meta name="twitter:image:alt" content="{html.escape(ui["og_image_alt"])}">
{json_ld_block}
{render_shared_styles()}
</head>
<body>
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <div class="container">
    <header class="hero">
{render_lang_switcher(locale_code, None)}
      <span class="hero-eyebrow">{html.escape(ui["hero_eyebrow"])}</span>
      <h1>{html.escape(ui["hero_h1"])}</h1>
      <p>{ui["hero_intro_html"]}</p>
      <div class="meta-bar" style="margin-top: 0.85rem; margin-bottom: 0.9rem;">
        <span><strong>{html.escape(ui["learn_eeat_author_prefix"])}</strong><a href="https://ai-purplemaple.com/about.html">{html.escape(ui["brand_anchor_footer"])}</a></span>
        {render_dates_meta_html(locale_code, DSA_DATE_PUBLISHED, SITE_LASTMOD)}
      </div>
      <div class="cta-group">
        {featured_guide_cta}<a class="{ai_book_btn_class}" href="{ai_book_href}">{html.escape(ui["cta_ai_book"])}</a>
        <a class="btn btn-secondary" href="https://www.youtube.com/playlist?list=PLhxdaTcUMi3nRM5mtOdQgO4VEtAEsTiYd" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_youtube"])}</a>
        <a class="btn btn-secondary" href="https://ai-purplemaple.com/" target="_blank" rel="noopener noreferrer">{html.escape(ui["brand_anchor_portfolio"])}</a>{fb_cta}
        <a class="btn btn-secondary" href="https://github.com/tbpfs/learning" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_github"])}</a>
      </div>
    </header>

    <main id="main-content">
      <p class="aeo-capsule">{ui["index_aeo_capsule"]}</p>{tracks_html}{guides_html}{bookshelf_html}{showcase_html}{cms_div}{dsa_header_html}
      <nav class="toc" aria-label="{html.escape(ui["toc_aria"])}">
{toc_block}
      </nav>
{all_cards}
{render_affiliate_resources_section(locale_code, ui, resources)}

      <section class="study-guide-card" id="study-guide">
        <h2>{html.escape(ui["study_guide_heading"])}</h2>
        <p>{html.escape(ui["study_guide_intro"])}</p>
        <details class="study-guide-accordion">
          <summary class="study-guide-summary">{html.escape(ui["study_guide_summary"])}</summary>
          <ul>
{study_items_html}
          </ul>
        </details>
      </section>{render_article_eeat_footer(ui)}
    </main>

{render_footer(ui)}
  </div>

{render_copy_script(ui, include_cms_fetch=(locale_code == "zh-TW"), locale_code=locale_code)}
</body>
</html>
"""


def render_algo_lab_section(locale_code: str, ch: ChapterSpec) -> str:
    """Render the zero-dependency interactive step-by-step algorithm visualizer card for Ch.01-Ch.07."""
    pack = ALGO_LAB_LOCALES[locale_code]
    payload = get_chapter_algo_payload(locale_code, ch.id)
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    heading = html.escape(pack["heading_tpl"].format(badge=ch.badge))
    return f"""      <section class="chapter-card algo-lab-card" id="algo-lab" aria-labelledby="algo-lab-heading">
        <div id="algoLabApp" tabindex="0">
          <div class="al-head-row">
            <h2 id="algo-lab-heading" style="margin:0;">{heading}</h2>
            <div class="al-progress" id="algoLabProgress" aria-live="polite"></div>
          </div>
          <p class="al-subtitle">{html.escape(pack["subtitle"])}</p>
          <div class="al-preset-row">
            <span class="al-preset-label">{html.escape(pack["label_preset"])}</span>
            <div id="algoLabPresets" style="display:flex;flex-wrap:wrap;gap:0.45rem;"></div>
          </div>
          <div class="al-workspace">
            <div class="al-stage-panel" id="algoLabStage"></div>
            <div class="al-code-panel">
              <div class="al-code-head">{html.escape(pack["label_code_head"])}</div>
              <div class="al-code-body" id="algoLabCode"></div>
            </div>
          </div>
          <div class="al-vars-bar">
            <span class="al-vars-title">{html.escape(pack["label_vars"])}:</span>
            <div id="algoLabVars" style="display:flex;flex-wrap:wrap;gap:0.4rem;"></div>
          </div>
          <p class="al-note" id="algoLabNote" aria-live="polite"></p>
          <div class="al-controls">
            <button type="button" class="al-ctrl-btn" id="algoBtnReset">⏮ {html.escape(pack["btn_reset"])}</button>
            <button type="button" class="al-ctrl-btn" id="algoBtnPrev">◀ {html.escape(pack["btn_prev"])}</button>
            <button type="button" class="al-ctrl-btn is-primary" id="algoBtnPlay" aria-pressed="false">▶ {html.escape(pack["btn_play"])}</button>
            <button type="button" class="al-ctrl-btn" id="algoBtnNext">{html.escape(pack["btn_next"])} ▶</button>
            <div class="al-scrub-wrap">
              <input type="range" class="al-scrub" id="algoLabScrub" min="0" max="1" value="0" aria-label="Step Timeline">
              <span class="al-step-text" id="algoLabStepText">1 / 1</span>
            </div>
            <label class="al-speed-wrap">
              <span>{html.escape(pack["label_speed"])}</span>
              <select class="al-speed-select" id="algoLabSpeed">
                <option value="1500">0.5x</option>
                <option value="900" selected>1x</option>
                <option value="450">2x</option>
              </select>
            </label>
          </div>
          <p class="al-kbd-hint">{html.escape(pack["kbd_hint"])}</p>
        </div>
        <noscript><p class="al-note">{html.escape(pack["noscript_fallback"])}</p></noscript>
        <script type="application/json" id="algoLabData">{payload_json}</script>
      </section>"""


def render_chapter_page(
    locale_code: str,
    ui: dict[str, Any],
    idx: int,
    chapters: Sequence[ChapterSpec],
    exec_cache: dict[str, tuple[str, str]],
    yt_videos: dict[str, dict[str, Any]],
    chapter_resources: dict[str, tuple[str, str]] | None = None,
) -> str:
    """Render a standalone deep-dive tutorial page (ch01.html .. ch07.html) for a given locale."""
    loc = LOCALE_BY_CODE[locale_code]
    ch = chapters[idx]
    source_code, live_output = exec_cache[ch.id]
    page_filename = f"{ch.id}.html"
    ch_url = page_canonical_url(locale_code, page_filename)
    home_href = page_root_href(locale_code, None)

    short_t = chapter_short_title(ch)
    if locale_code == "zh-Hant" and ch.id == "ch01":
        raw_ch_title = "Python 陣列教學：list、array 與 NumPy 差別、用法與複雜度圖解"
    else:
        raw_ch_title = ui["chapter_title_tpl"].format(badge=ch.badge, title=ch.title, short_title=short_t)
    raw_ch_desc = ui["chapter_desc_tpl"].format(badge=ch.badge, title=ch.title, short_title=short_t, summary=ch.summary)
    if locale_code == "en" and len(raw_ch_desc) > 155:
        cut = raw_ch_desc[:154].rsplit(" ", 1)[0].rstrip(",;:- ")
        raw_ch_desc = f"{cut}…"
    ch_title_esc = html.escape(raw_ch_title)
    ch_desc_esc = html.escape(raw_ch_desc)
    ch_keywords_esc = html.escape(ui["chapter_keywords_prefix"] + ", ".join(ch.keywords))
    json_ld_block = render_json_ld_script(build_chapter_json_ld(locale_code, ui, ch, yt_videos))

    switcher_items: list[str] = []
    for item in chapters:
        current_attr = ' aria-current="page"' if item.id == ch.id else ""
        short_label = html.escape(chapter_short_title(item))
        switcher_items.append(
            f"""      <a class="toc-item" href="{item.id}.html"{current_attr}>
        <span class="badge">{item.badge}</span>
        <strong>{short_label}</strong>
      </a>"""
        )
    switcher_html = "\n".join(switcher_items)

    concepts_items = "\n".join(f"            <li>{html.escape(pt)}</li>" for pt in ch.concepts)
    escaped_code = html.escape(source_code)
    escaped_out = html.escape(live_output)
    escaped_complexity = html.escape(ch.complexity)
    escaped_file = html.escape(ch.file)
    ch_eyebrow = html.escape(ui["chapter_eyebrow_tpl"].format(badge=ch.badge))
    ch_aeo = ui["chapter_aeo_tpl"].format(
        badge=html.escape(ch.badge),
        title=html.escape(ch.title),
        summary=html.escape(ch.summary),
        complexity=escaped_complexity,
        file=escaped_file,
    )
    toolbar_lbl = html.escape(ui["code_toolbar_tpl"].format(file=ch.file))

    return f"""<!DOCTYPE html>
<html lang="{loc.html_lang}">
<head>
  <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-WNSFQT5V"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'G-B24GXZ32MW');
  </script>
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-B24GXZ32MW"></script>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <title>{ch_title_esc}</title>
  <meta name="description" content="{ch_desc_esc}">
  <meta name="keywords" content="{ch_keywords_esc}">
  <meta name="google-adsense-account" content="{ADSENSE_CLIENT_ID}">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT_ID}" crossorigin="anonymous"></script>
  <link rel="canonical" href="{ch_url}">
{render_hreflang_and_og_locale(locale_code, page_filename)}
{render_rss_alternate_link(locale_code)}
  <meta property="og:site_name" content="{html.escape(ui["site_name"])}">
  <meta property="og:url" content="{ch_url}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{ch_title_esc}">
  <meta property="og:description" content="{ch_desc_esc}">
  <meta property="og:image" content="https://ai-purplemaple.com/assets/gallery/aily_03.jpg">
  <meta property="og:image:alt" content="{html.escape(ui["og_image_alt"])}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@tbpfs1">
  <meta name="twitter:creator" content="@tbpfs1">
  <meta name="twitter:title" content="{ch_title_esc}">
  <meta name="twitter:description" content="{ch_desc_esc}">
  <meta name="twitter:image" content="https://ai-purplemaple.com/assets/gallery/aily_03.jpg">
  <meta name="twitter:image:alt" content="{html.escape(ui["og_image_alt"])}">
{json_ld_block}
{render_shared_styles()}
</head>
<body>
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <div class="container">
    <header class="hero">
{render_lang_switcher(locale_code, page_filename)}
      <span class="hero-eyebrow">{ch_eyebrow}</span>
      <h1>{html.escape(ch.badge + " " + ch.title)}</h1>
      <p><a href="{home_href}">{html.escape(ui["back_to_index_label"])}</a></p>
      <p>{html.escape(ch.summary)}</p>
      <div class="cta-group">
        <a class="btn btn-primary" href="https://www.youtube.com/playlist?list=PLhxdaTcUMi3nRM5mtOdQgO4VEtAEsTiYd" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_youtube"])}</a>
        <a class="btn btn-secondary" href="https://ai-purplemaple.com/" target="_blank" rel="noopener noreferrer">{html.escape(ui["brand_anchor_portfolio_short"])}</a>
        <a class="btn btn-secondary" href="https://github.com/tbpfs/learning/blob/main/{escaped_file}" target="_blank" rel="noopener noreferrer">{html.escape(ui["cta_chapter_github"])}</a>
      </div>
    </header>

    <nav class="chapter-switcher" aria-label="{html.escape(ui["chapter_switcher_aria"])}">
{switcher_html}
    </nav>

    <nav class="section-subnav" aria-label="{html.escape(ui["section_subnav_aria"])}">
      <span>{html.escape(ui["section_subnav_label"])}</span>
      <a href="#intro">{html.escape(ui["nav_intro"])}</a>
      <a href="#algo-lab">{html.escape(ALGO_LAB_LOCALES[locale_code]["nav_label"])}</a>
      <a href="#video-lecture">{html.escape(ui["nav_video"])}</a>
      <a href="#comparison">{html.escape(ui["nav_comparison"])}</a>
      <a href="#walkthrough">{html.escape(ui["nav_walkthrough"])}</a>
      <a href="#code-section">{html.escape(ui["nav_code"])}</a>
      <a href="#pitfalls">{html.escape(ui["nav_pitfalls"])}</a>
      <a href="#interview-faq">{html.escape(ui["nav_interview"])}</a>
    </nav>

    <main id="main-content">
      <article class="content-article">
{render_article_eeat_header(locale_code, ui, ui["learn_eeat_env_dsa"])}
      <section class="chapter-card" id="intro">
        <h2>{html.escape(ui["chapter_intro_heading"])}</h2>
        <p class="aeo-capsule">{ch_aeo}</p>
        <p class="deep-intro-text">{html.escape(ch.deep_intro)}</p>
        <div class="concepts-box">
          <h3>{html.escape(ui["concepts_heading"])}</h3>
          <ul>
{concepts_items}
          </ul>
        </div>
        <div class="meta-bar">
          <span><strong>{html.escape(ui["label_complexity"])}</strong>{escaped_complexity}</span>
          <span><strong>{html.escape(ui["label_source_path"])}</strong><code>{escaped_file}</code></span>
          {render_dates_meta_html(locale_code, DSA_DATE_PUBLISHED, ch.lastmod)}
        </div>
      </section>

{render_algo_lab_section(locale_code, ch)}

{render_video_lecture_section(ch, ui, yt_videos)}

      <section class="chapter-card" id="comparison">
        <h2>{html.escape(ui["comparison_heading"])}</h2>
{render_comparison_table(ch.comparison_table)}
      </section>

{render_walkthrough(ch)}

{render_ad_slot(f"{ch.badge} Mid Ad Slot")}

      <section class="chapter-card" id="code-section">
        <h2>{html.escape(ui["code_section_heading"])}</h2>
        <div class="code-container">
          <div class="code-toolbar">
            <span>{toolbar_lbl}</span>
            <button type="button" class="copy-btn" data-target="code-{ch.id}">{html.escape(ui["copy_btn"])}</button>
          </div>
          <pre><code id="code-{ch.id}">{escaped_code}</code></pre>
        </div>
        <div class="output-box">
          <div class="output-label">{html.escape(ui["output_label_chapter"])}</div>
          <pre class="output-pre">{escaped_out}</pre>
        </div>
      </section>

{render_pitfalls(ch, ui)}

{render_interview_section(ch, ui)}

{render_related_engineering_articles(ch.id, locale_code, ui)}

{render_chapter_book_callout(locale_code, ch, ui, chapter_resources=chapter_resources)}

{render_article_eeat_footer(ui, source_file=ch.file)}
      </article>

{render_feedback_section(ch.id, f"{ch.badge} {ch.title}", ch_url, locale_code, ui, fb_mode="api")}

{render_ad_slot(f"{ch.badge} Footer Ad Slot")}

{render_chapter_pager(locale_code, idx, chapters, ui)}
    </main>

{render_footer(ui)}
  </div>

{render_copy_script(ui, include_cms_fetch=False, locale_code=locale_code)}
  <script defer src="{html.escape(asset_root_href("assets/algo-lab.js"))}?v=20261203-r1"></script>
</body>
</html>
"""


def format_markdown_table(table: ComparisonTable) -> str:
    """Convert ComparisonTable into GitHub Flavored Markdown table for llms-full.txt."""
    header_line = "| " + " | ".join(table.headers) + " |"
    sep_line = "| " + " | ".join("---" for _ in table.headers) + " |"
    row_lines = ["| " + " | ".join(row) + " |" for row in table.rows]
    return "\n".join([f"#### {table.caption}", header_line, sep_line, *row_lines])


def build_site(
    out_dir: Path,
    *,
    guides_dir: Path | None = None,
    tracks_dir: Path | None = None,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove stale generated guides directories across locales to prevent orphan HTML on unpublish/rename
    for stale_gdir in (out_dir / "guides", out_dir / "zh-cn" / "guides", out_dir / "en" / "guides"):
        if stale_gdir.is_dir():
            shutil.rmtree(stale_gdir)
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    (out_dir / "CNAME").write_text("learn.ai-purplemaple.com\n", encoding="utf-8")
    (out_dir / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")
    (out_dir / "ads.txt").write_text(
        f"google.com, {ADSENSE_PUBLISHER_ID}, DIRECT, f08c47fec0942fa0\n",
        encoding="utf-8",
    )
    (out_dir / "robots.txt").write_text(
        "User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /cdn-cgi/\n\n"
        "User-agent: OAI-SearchBot\nAllow: /\n\n"
        "User-agent: ChatGPT-User\nAllow: /\n\n"
        "User-agent: GPTBot\nAllow: /\n\n"
        "User-agent: PerplexityBot\nAllow: /\n\n"
        "User-agent: Claude-SearchBot\nAllow: /\n\n"
        "User-agent: Claude-User\nAllow: /\n\n"
        "User-agent: ClaudeBot\nAllow: /\n\n"
        "User-agent: anthropic-ai\nAllow: /\n\n"
        "User-agent: Google-Extended\nAllow: /\n\n"
        "User-agent: Applebot-Extended\nAllow: /\n\n"
        "User-agent: Amazonbot\nAllow: /\n\n"
        "User-agent: Meta-ExternalAgent\nAllow: /\n\n"
        "User-agent: DuckAssistBot\nAllow: /\n\n"
        "User-agent: YouBot\nAllow: /\n\n"
        "User-agent: Twitterbot\nAllow: /\n\n"
        "User-agent: GrokBot\nAllow: /\n\n"
        "User-agent: xAI-Bot\nAllow: /\n\n"
        "User-agent: xAI-SearchBot\nAllow: /\n\n"
        "User-agent: Bravebot\nAllow: /\n\n"
        f"Sitemap: {SITE_BASE_URL}/sitemap.xml\n"
        f"# LLMs Chapter Index: {SITE_BASE_URL}/llms.txt\n"
        f"# LLMs Full Code & Output Corpus: {SITE_BASE_URL}/llms-full.txt\n",
        encoding="utf-8",
    )

    assets_src = REPO_ROOT / "assets"
    if assets_src.is_dir():
        shutil.copytree(assets_src, out_dir / "assets", dirs_exist_ok=True)

    books = discover_books(REPO_ROOT / "books")
    guides = discover_guides(guides_dir if guides_dir is not None else (REPO_ROOT / "guides"))
    effective_tracks_dir = tracks_dir if tracks_dir is not None else (REPO_ROOT / "tracks")
    tracks = discover_tracks(effective_tracks_dir)
    if effective_tracks_dir.is_dir():
        from book_models import RESERVED_TRACK_IDS, TRACK_ID_RE
        for child in effective_tracks_dir.iterdir():
            tid = child.name
            if child.is_dir() and TRACK_ID_RE.match(tid) and tid not in RESERVED_TRACK_IDS:
                for stale_tdir in (out_dir / tid, out_dir / "zh-cn" / tid, out_dir / "en" / tid):
                    if stale_tdir.is_dir():
                        shutil.rmtree(stale_tdir)
    book_exec_cache: dict[tuple[str, str], tuple[str, str]] = {}
    for book in books:
        for cid in book.published_chapter_ids:
            ch_tw = book.chapters_by_locale["zh-TW"][cid]
            book_exec_cache[(book.meta.id, cid)] = run_example(ch_tw.example_file)

    raw_exec_cache = execute_all_examples(CHAPTERS)

    llms_chapter_lines: list[str] = []
    llms_zh_cn_lines: list[str] = []
    llms_en_lines: list[str] = []
    llms_full_sections: list[str] = []
    sitemap_urls: list[tuple[str, str, str]] = []
    rss_items_by_locale: dict[str, list[dict[str, str]]] = {
        "zh-TW": [],
        "zh-CN": [],
        "en": [],
    }

    # 1. Build Traditional Chinese (root) + full corpus
    sitemap_urls.append((page_canonical_url("zh-TW", None), "1.0", SITE_LASTMOD))

    # 1t. Build AI Workbench Tracks (zh-TW)
    for tr in tracks:
        t_ed = tr.hub_editions["zh-TW"]
        tdir = out_dir / tr.track_id
        tdir.mkdir(parents=True, exist_ok=True)
        t_url = page_canonical_url("zh-TW", f"{tr.track_id}/")
        sitemap_urls.append((t_url, "0.95", t_ed.date_modified))
        llms_chapter_lines.append(
            f"- [{t_ed.badge}：{t_ed.title}]({t_url}): {t_ed.short_title}（{t_ed.date_modified}）"
        )
        (tdir / "index.html").write_text(
            render_track_hub_page("zh-TW", UI_ZH_TW, tr),
            encoding="utf-8",
        )
        pillar_md = "\n".join(f"- **{p.step} {p.title}**：{p.description}" for p in t_ed.pillars)
        prompt_md = "\n".join(f"- **{c.badge} {c.title}**：`{c.prompt}`" for c in t_ed.prompt_cards)
        llms_full_sections.append(
            f"## {t_ed.badge} {t_ed.title}\n"
            f"- **專區網址**：{t_url}\n"
            f"- **發布／更新日期**：{t_ed.date_published} / {t_ed.date_modified}\n"
            f"- **配套開源技能**：{t_ed.skill.name} ({t_ed.skill.repo_url})\n\n"
            f"### 三大核心工作流\n{pillar_md}\n\n"
            f"### 一句話 AI 指令卡\n{prompt_md}"
        )
        for p_idx, pb in enumerate(tr.playbooks):
            pd = pb.editions["zh-TW"]
            prev_pd = tr.playbooks[p_idx - 1].editions["zh-TW"] if p_idx > 0 else None
            next_pd = tr.playbooks[p_idx + 1].editions["zh-TW"] if p_idx + 1 < len(tr.playbooks) else None
            pb_url = page_canonical_url("zh-TW", f"{tr.track_id}/{pd.slug}.html")
            sitemap_urls.append((pb_url, "0.95", pd.date_modified))
            rss_items_by_locale["zh-TW"].append(
                {
                    "title": f"{pd.badge} {pd.title}",
                    "link": pb_url,
                    "summary": pd.summary,
                    "pub_date": pd.date_published,
                    "mod_date": pd.date_modified,
                    "sort_key": f"4-track-{tr.track_id}-{pd.slug}",
                }
            )
            llms_chapter_lines.append(
                f"- [{pd.badge}：{pd.title}]({pb_url}): {pd.category_label}（{pd.date_modified}）"
            )
            (tdir / f"{pd.slug}.html").write_text(
                render_guide_page(
                    "zh-TW",
                    UI_ZH_TW,
                    pd,
                    prev_guide=prev_pd,
                    next_guide=next_pd,
                    route_prefix=tr.track_id,
                    parent_hub_rel=f"{tr.track_id}/",
                    parent_hub_label=t_ed.short_title,
                ),
                encoding="utf-8",
            )
            pb_sec_md = "\n\n".join(
                f"### {sec.heading}\n" + "\n\n".join(sec.paragraphs) for sec in pd.sections
            )
            llms_full_sections.append(
                f"## {pd.badge} {pd.title}\n"
                f"- **手冊網址**：{pb_url}\n"
                f"- **發布／更新日期**：{pd.date_published} / {pd.date_modified}\n"
                f"- **摘要**：{pd.summary}\n\n"
                f"{pb_sec_md}"
            )

    # 1a. Build standalone AI guides (zh-TW) — consistent order (guides -> DSA -> books) across all locales
    for g_idx, g in enumerate(guides):
        gd = g.editions["zh-TW"]
        prev_gd = guides[g_idx - 1].editions["zh-TW"] if g_idx > 0 else None
        next_gd = guides[g_idx + 1].editions["zh-TW"] if g_idx + 1 < len(guides) else None
        gdir = out_dir / "guides"
        gdir.mkdir(parents=True, exist_ok=True)
        g_url = page_canonical_url("zh-TW", f"guides/{gd.slug}.html")
        sitemap_urls.append((g_url, "0.95", gd.date_modified))
        rss_items_by_locale["zh-TW"].append(
            {
                "title": f"{gd.badge} {gd.title}",
                "link": g_url,
                "summary": gd.summary,
                "pub_date": gd.date_published,
                "mod_date": gd.date_modified,
                "sort_key": f"3-guide-{gd.slug}",
            }
        )
        llms_chapter_lines.append(
            f"- [{gd.badge}：{gd.title}]({g_url}): {gd.category_label}（{gd.date_modified}）"
        )
        (gdir / f"{gd.slug}.html").write_text(
            render_guide_page("zh-TW", UI_ZH_TW, gd, prev_guide=prev_gd, next_guide=next_gd),
            encoding="utf-8",
        )
        g_takeaways_md = "\n".join(f"- {tk}" for tk in gd.takeaways)
        g_sec_parts: list[str] = []
        for sec in gd.sections:
            blk = [f"### {sec.heading}", *sec.paragraphs]
            if sec.bullets:
                blk.append("\n".join(f"- {b}" for b in sec.bullets))
            if sec.callout_title and sec.callout_body:
                blk.append(f"> **{sec.callout_title}**：{sec.callout_body}")
            g_sec_parts.append("\n\n".join(blk))
        g_sec_md = "\n\n".join(g_sec_parts)
        g_pitfalls_md = "\n".join(
            f"- **{pf.title}**：{pf.symptom} → {pf.root_cause_and_fix}" for pf in gd.pitfalls
        )
        g_faq_md = "\n".join(
            f"- **Q: {fq.question}**\n  - A: {fq.answer}" for fq in gd.faqs
        )
        g_sw_line = (
            f"- **開源配套工具**：{gd.software_tool.name} ({gd.software_tool.code_repository})\n"
            if gd.software_tool is not None
            else ""
        )
        llms_full_sections.append(
            f"## {gd.badge} {gd.title}\n"
            f"- **專題網址**：{g_url}\n"
            f"- **發布／更新日期**：{gd.date_published} / {gd.date_modified}\n"
            f"- **摘要**：{gd.summary}\n"
            f"{g_sw_line}\n"
            f"### 核心重點\n{g_takeaways_md}\n\n"
            f"{g_sec_md}\n\n"
            f"### 核心規格對照表\n{format_markdown_table(gd.comparison_table)}\n\n"
            f"### 實戰排程表\n{format_markdown_table(gd.roadmap_table)}\n\n"
            f"### 高頻踩坑與對策\n{g_pitfalls_md}\n\n"
            f"### 常見問答（FAQ）\n{g_faq_md}"
        )

    for ch in CHAPTERS:
        source_code, live_output = raw_exec_cache[ch.id]
        ch_url = page_canonical_url("zh-TW", f"{ch.id}.html")
        sitemap_urls.append((ch_url, "0.9", ch.lastmod))
        rss_items_by_locale["zh-TW"].append(
            {
                "title": f"{ch.badge} {ch.title}",
                "link": ch_url,
                "summary": ch.summary,
                "pub_date": DSA_DATE_PUBLISHED,
                "mod_date": ch.lastmod,
                "sort_key": f"1-{ch.id}",
            }
        )
        llms_chapter_lines.append(
            f"- [{ch.badge} {ch.title}]({ch_url}): `{ch.file}` — {ch.complexity}"
        )

        concept_md = "\n".join(f"  - {pt}" for pt in ch.concepts)
        walkthrough_md = "\n".join(
            f"  - **{st.step_label}** (`{st.state_snapshot}`)：{st.explanation}"
            for st in ch.walkthrough_steps
        )
        pitfalls_md = "\n".join(
            f"  - **{pf.title}**：{pf.symptom} → {pf.root_cause_and_fix}"
            for pf in ch.pitfalls
        )
        leetcode_md = "\n".join(
            f"  - **LeetCode #{lc.number} {lc.title}** ({lc.difficulty})：{lc.pattern}"
            for lc in ch.leetcode_problems
        )
        faq_md = "\n".join(
            f"  - **Q: {faq.question}**\n    - A: {faq.answer}"
            for faq in ch.interview_faqs
        )

        llms_full_sections.append(
            f"## {ch.badge} {ch.title}\n"
            f"- **獨立章節網址**：{ch_url}\n"
            f"- **原始碼路徑**：`{ch.file}`\n"
            f"- **時間／空間複雜度**：{ch.complexity}\n"
            f"- **章節摘要**：{ch.summary}\n"
            f"- **深度導論**：{ch.deep_intro}\n"
            f"- **核心觀念與面試重點**：\n{concept_md}\n\n"
            f"### 結構化複雜度對照表\n"
            f"{format_markdown_table(ch.comparison_table)}\n\n"
            f"### {ch.walkthrough_title}\n"
            f"{walkthrough_md}\n\n"
            f"### Python 3.12 底層原理與實戰陷阱\n"
            f"{pitfalls_md}\n\n"
            f"### 對應 LeetCode 經典題號與技術面試 FAQ\n"
            f"{leetcode_md}\n\n"
            f"{faq_md}\n\n"
            f"### Python 3.12 完整範例原始碼 (`{ch.file}`)\n"
            f"```python\n{source_code.rstrip()}\n```\n\n"
            f"### CI 實機執行輸出驗證\n"
            f"```text\n{live_output}\n```"
        )

    chapter_titles_short_tw = "、".join(f"{ch.badge} {chapter_short_title(ch)}" for ch in CHAPTERS)
    index_html = render_index_page(
        "zh-TW",
        UI_ZH_TW,
        CHAPTERS,
        raw_exec_cache,
        chapter_titles_short_tw,
        get_learning_resources(),
        books=books,
        guides=guides,
        tracks=tracks,
    )
    index_path = out_dir / "index.html"
    index_path.write_text(index_html, encoding="utf-8")

    for idx, ch in enumerate(CHAPTERS):
        ch_html = render_chapter_page(
            "zh-TW",
            UI_ZH_TW,
            idx,
            CHAPTERS,
            raw_exec_cache,
            CHAPTER_YOUTUBE_VIDEOS,
        )
        (out_dir / f"{ch.id}.html").write_text(ch_html, encoding="utf-8")

    # 1b. Build Purple Maple Press books (zh-TW)
    for book in books:
        bdir = out_dir / "books" / book.meta.id
        bdir.mkdir(parents=True, exist_ok=True)
        book_url = page_canonical_url("zh-TW", f"books/{book.meta.id}/")
        sitemap_urls.append((book_url, "0.95", book.meta.date_modified))
        llms_chapter_lines.append(
            f"- [專書：{book.meta.title['zh-TW']}]({book_url}): 已上線 {len(book.published_chapter_ids)}/{len(book.outlines)} 章"
        )
        (bdir / "index.html").write_text(
            render_book_index_page("zh-TW", UI_ZH_TW, book, guides=guides),
            encoding="utf-8",
        )
        for cid in book.published_chapter_ids:
            bch = book.chapters_by_locale["zh-TW"][cid]
            bsrc, bout = book_exec_cache[(book.meta.id, cid)]
            bch_url = page_canonical_url("zh-TW", f"books/{book.meta.id}/{cid}.html")
            sitemap_urls.append((bch_url, "0.9", bch.lastmod))
            rss_items_by_locale["zh-TW"].append(
                {
                    "title": f"{book.meta.title['zh-TW'].split('：')[0]} — {bch.badge} {bch.title}",
                    "link": bch_url,
                    "summary": bch.summary,
                    "pub_date": book.meta.date_published,
                    "mod_date": bch.lastmod,
                    "sort_key": f"2-{book.meta.id}-{cid}",
                }
            )
            llms_chapter_lines.append(
                f"- [{book.meta.title['zh-TW']} — {bch.badge} {bch.title}]({bch_url}): `{bch.example_file}`"
            )
            (bdir / f"{cid}.html").write_text(
                render_book_chapter_page("zh-TW", UI_ZH_TW, book, bch, bsrc, bout),
                encoding="utf-8",
            )
            sec_md = "\n\n".join(
                f"### {sec.heading}\n" + "\n\n".join(sec.paragraphs) for sec in bch.sections
            )
            llms_full_sections.append(
                f"## {book.meta.title['zh-TW']} — {bch.badge} {bch.title}\n"
                f"- **獨立章節網址**：{bch_url}\n"
                f"- **原始碼路徑**：`{bch.example_file}`\n"
                f"- **章節摘要**：{bch.summary}\n\n"
                f"{sec_md}\n\n"
                f"### Python 3.12 完整範例原始碼 (`{bch.example_file}`)\n"
                f"```python\n{bsrc.rstrip()}\n```\n\n"
                f"### CI 實機執行輸出驗證\n"
                f"```text\n{bout}\n```"
            )

    # 2. Build Simplified Chinese (/zh-cn/) and International English (/en/)
    for loc_code in ("zh-CN", "en"):
        loc = LOCALE_BY_CODE[loc_code]
        pack = load_locale_pack(loc_code)
        loc_chapters: Sequence[ChapterSpec] = pack["chapters"]
        loc_ui: dict[str, Any] = pack["ui"]
        loc_yt: dict[str, dict[str, Any]] = pack["youtube"]
        loc_resources: Sequence[AffiliateResource] = pack["resources"]
        loc_ch_resources: dict[str, tuple[str, str]] = pack["chapter_resources"]
        code_map = pack["code_replacements"]
        out_map = pack["output_replacements"]

        loc_exec_cache: dict[str, tuple[str, str]] = {}
        for ch in loc_chapters:
            raw_src, raw_out = raw_exec_cache[ch.id]
            loc_exec_cache[ch.id] = localize_code_and_output(
                loc_code, ch.id, raw_src, raw_out, code_map, out_map
            )

        sep = "、" if loc_code == "zh-CN" else ", "
        loc_titles_short = sep.join(f"{ch.badge} {chapter_short_title(ch)}" for ch in loc_chapters)

        loc_dir = out_dir / loc.output_subdir
        loc_dir.mkdir(parents=True, exist_ok=True)
        sitemap_urls.append((page_canonical_url(loc_code, None), "1.0", SITE_LASTMOD))

        loc_index_html = render_index_page(
            loc_code,
            loc_ui,
            loc_chapters,
            loc_exec_cache,
            loc_titles_short,
            loc_resources,
            books=books,
            guides=guides,
            tracks=tracks,
        )
        (loc_dir / "index.html").write_text(loc_index_html, encoding="utf-8")

        target_llms_list = llms_zh_cn_lines if loc_code == "zh-CN" else llms_en_lines
        # 2t. Build AI Workbench Tracks for zh-CN / en
        for tr in tracks:
            t_ed = tr.hub_editions[loc_code]
            tdir = loc_dir / tr.track_id
            tdir.mkdir(parents=True, exist_ok=True)
            t_url = page_canonical_url(loc_code, f"{tr.track_id}/")
            sitemap_urls.append((t_url, "0.95", t_ed.date_modified))
            target_llms_list.append(
                f"- [{t_ed.badge} {t_ed.title}]({t_url}): {t_ed.short_title} ({t_ed.date_modified})"
            )
            (tdir / "index.html").write_text(
                render_track_hub_page(loc_code, loc_ui, tr),
                encoding="utf-8",
            )
            for p_idx, pb in enumerate(tr.playbooks):
                pd = pb.editions[loc_code]
                prev_pd = tr.playbooks[p_idx - 1].editions[loc_code] if p_idx > 0 else None
                next_pd = tr.playbooks[p_idx + 1].editions[loc_code] if p_idx + 1 < len(tr.playbooks) else None
                pb_url = page_canonical_url(loc_code, f"{tr.track_id}/{pd.slug}.html")
                sitemap_urls.append((pb_url, "0.95", pd.date_modified))
                rss_items_by_locale[loc_code].append(
                    {
                        "title": f"{pd.badge} {pd.title}",
                        "link": pb_url,
                        "summary": pd.summary,
                        "pub_date": pd.date_published,
                        "mod_date": pd.date_modified,
                        "sort_key": f"4-track-{tr.track_id}-{pd.slug}",
                    }
                )
                target_llms_list.append(
                    f"- [{pd.badge} {pd.title}]({pb_url}): {pd.category_label} ({pd.date_modified})"
                )
                (tdir / f"{pd.slug}.html").write_text(
                    render_guide_page(
                        loc_code,
                        loc_ui,
                        pd,
                        prev_guide=prev_pd,
                        next_guide=next_pd,
                        route_prefix=tr.track_id,
                        parent_hub_rel=f"{tr.track_id}/",
                        parent_hub_label=t_ed.short_title,
                    ),
                    encoding="utf-8",
                )
        # 2a. Build standalone AI guides for zh-CN / en
        for g_idx, g in enumerate(guides):
            gd = g.editions[loc_code]
            prev_gd = guides[g_idx - 1].editions[loc_code] if g_idx > 0 else None
            next_gd = guides[g_idx + 1].editions[loc_code] if g_idx + 1 < len(guides) else None
            gdir = loc_dir / "guides"
            gdir.mkdir(parents=True, exist_ok=True)
            g_url = page_canonical_url(loc_code, f"guides/{gd.slug}.html")
            sitemap_urls.append((g_url, "0.95", gd.date_modified))
            rss_items_by_locale[loc_code].append(
                {
                    "title": f"{gd.badge} {gd.title}",
                    "link": g_url,
                    "summary": gd.summary,
                    "pub_date": gd.date_published,
                    "mod_date": gd.date_modified,
                    "sort_key": f"3-guide-{gd.slug}",
                }
            )
            target_llms_list.append(
                f"- [{gd.badge} {gd.title}]({g_url}): {gd.category_label} ({gd.date_modified})"
            )
            (gdir / f"{gd.slug}.html").write_text(
                render_guide_page(loc_code, loc_ui, gd, prev_guide=prev_gd, next_guide=next_gd),
                encoding="utf-8",
            )
        for idx, ch in enumerate(loc_chapters):
            ch_url = page_canonical_url(loc_code, f"{ch.id}.html")
            sitemap_urls.append((ch_url, "0.9", ch.lastmod))
            rss_items_by_locale[loc_code].append(
                {
                    "title": f"{ch.badge} {ch.title}",
                    "link": ch_url,
                    "summary": ch.summary,
                    "pub_date": DSA_DATE_PUBLISHED,
                    "mod_date": ch.lastmod,
                    "sort_key": f"1-{ch.id}",
                }
            )
            target_llms_list.append(
                f"- [{ch.badge} {ch.title}]({ch_url}): `{ch.file}` — {ch.complexity}"
            )
            loc_ch_html = render_chapter_page(
                loc_code,
                loc_ui,
                idx,
                loc_chapters,
                loc_exec_cache,
                loc_yt,
                chapter_resources=loc_ch_resources,
            )
            (loc_dir / f"{ch.id}.html").write_text(loc_ch_html, encoding="utf-8")

        # 2b. Build Purple Maple Press books for zh-CN / en
        for book in books:
            bdir = loc_dir / "books" / book.meta.id
            bdir.mkdir(parents=True, exist_ok=True)
            book_url = page_canonical_url(loc_code, f"books/{book.meta.id}/")
            sitemap_urls.append((book_url, "0.95", book.meta.date_modified))
            target_llms_list.append(
                f"- [{book.meta.title[loc_code]}]({book_url}): {len(book.published_chapter_ids)}/{len(book.outlines)}"
            )
            (bdir / "index.html").write_text(
                render_book_index_page(loc_code, loc_ui, book, guides=guides),
                encoding="utf-8",
            )
            for cid in book.published_chapter_ids:
                bch = book.chapters_by_locale[loc_code][cid]
                raw_src, raw_out = book_exec_cache[(book.meta.id, cid)]
                loc_src, loc_out = localize_code_and_output(
                    loc_code,
                    cid,
                    raw_src,
                    raw_out,
                    {cid: bch.code_replacements},
                    {cid: bch.output_replacements},
                )
                bch_url = page_canonical_url(loc_code, f"books/{book.meta.id}/{cid}.html")
                sitemap_urls.append((bch_url, "0.9", bch.lastmod))
                book_short_title = book.meta.title[loc_code].split("：")[0].split(":")[0]
                rss_items_by_locale[loc_code].append(
                    {
                        "title": f"{book_short_title} — {bch.badge} {bch.title}",
                        "link": bch_url,
                        "summary": bch.summary,
                        "pub_date": book.meta.date_published,
                        "mod_date": bch.lastmod,
                        "sort_key": f"2-{book.meta.id}-{cid}",
                    }
                )
                target_llms_list.append(
                    f"- [{book.meta.title[loc_code]} — {bch.badge} {bch.title}]({bch_url}): `{bch.example_file}`"
                )
                (bdir / f"{cid}.html").write_text(
                    render_book_chapter_page(loc_code, loc_ui, book, bch, loc_src, loc_out),
                    encoding="utf-8",
                )

    total_pages = len(sitemap_urls)
    sitemap_entries = "\n".join(
        f"  <url>\n    <loc>{loc_url}</loc>\n    <lastmod>{lastmod}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>{prio}</priority>\n  </url>"
        for loc_url, prio, lastmod in sitemap_urls
    )
    (out_dir / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{sitemap_entries}\n"
        "</urlset>\n",
        encoding="utf-8",
    )

    for loc_code, feed_meta in RSS_FEED_META.items():
        rss_path = out_dir / feed_meta["rel_out"]
        rss_path.parent.mkdir(parents=True, exist_ok=True)
        rss_path.write_text(build_rss_xml(loc_code, rss_items_by_locale[loc_code]), encoding="utf-8")

    ecosystem_footer_md = (
        "## 紫楓 (Purple Maple) 生態系相關網站\n"
        "- [品牌完整權威知識庫 (Brand Full Corpus)](https://ai-purplemaple.com/llms-full.txt)\n"
        "- [官方作品集與商業委託中心](https://ai-purplemaple.com/): 原創看板娘白瀬アイリ（艾莉 / Aily / Shirase Airi）視覺畫廊、Suno AI 原創音樂精選與雙語價目表\n"
        "- [互動式委託估價單試算器](https://quote.ai-purplemaple.com/): AI 動漫插畫與原創音樂即時雙語試算\n"
        "- [艾莉的秘密星空（今日星運占卜與星夜紅線抽籤 おみくじ）](https://game.ai-purplemaple.com/): 免費中日雙語瀏覽器互動小遊戲\n"
        "- [府城保衛戰（臺南巷戰 3D 戰術射擊）](https://fps.ai-purplemaple.com/): Three.js 3D 寫實巷戰遊戲\n"
        "- [時空守護者（國小八大國度・小甲魚大冒險）](https://edu.ai-purplemaple.com/): 108 課綱互動式冒險學習平台\n"
        "- [星界斷章：星律前奏曲（機甲交鋒音遊）](https://astral.ai-purplemaple.com/): 73 位星律使 × 65 首原創曲目雙鍵網頁音遊\n"
        "- [Meta Muse 邀請碼分享站](https://muse.ai-purplemaple.com/): 支援 6 語系的 Meta Muse AI 邀請碼看板、48 小時 10 億 Token 兌換教學與失效回報系統\n"
        "- [WaifuScan（二次元角色六維性格數據百科）](https://waifu.ai-purplemaple.com/): 四語系 612 頁角色評測百科、5 題靈魂波長診斷與 16 位原創角色互動\n"
        "- [AI王紫楓官方部落格](https://blog.ai-purplemaple.com/)\n"
        "- [山海汴京圖 3D v4（清明上河圖 × 山海經純 WebGL2 四境七靈開放水墨世界）](https://tbpfs.github.io/shan-hai-scroll-3d/): 由 Gemini 4 Neon 全自動零外部框架實作之 380m×400m 四大宋代仙境、7 種《山海經》活體神獸（應龍、雙鯤、朱鳳、九尾靈狐、九色靈鹿、錦鯉、仙鶴）與 104,700+ 三角形即時線框幕簾（開源 MIT：https://github.com/tbpfs/shan-hai-scroll-3d）\n"
        "- [Formosa SVG X-Ray（AI Coding 零依賴 8 層 3D 活體台灣 SVG 展示庫）](https://tbpfs.github.io/formosa-svg-xray/): 由 Gemini 4 Neon 全自動打造之九份雨夜、台南神農街與台北 101 單檔互動場景與 3D 圖層炸裂解剖器（開源 MIT：https://github.com/tbpfs/formosa-svg-xray）\n"
        "- [YouTube 完整教學播放清單](https://www.youtube.com/playlist?list=PLhxdaTcUMi3nRM5mtOdQgO4VEtAEsTiYd)\n"
        f"- [紫楓程式與 AI 學習發問社團（Facebook）]({FB_GROUP_URL})\n"
        "- 官方社群矩陣：X (https://x.com/tbpfs1)｜YouTube (https://www.youtube.com/@PurpleMapleAI)｜YouTube Music (https://music.youtube.com/channel/UCcEBgbHV3rcee1FfgfHXprw)｜Spotify (https://open.spotify.com/artist/7D7CLJoxLhsMos8xI9H2kx)｜Apple Music (https://music.apple.com/tw/artist/purple-maple/1745241062)｜Pixiv (https://www.pixiv.net/users/3503246)｜Facebook 紫楓 (https://www.facebook.com/tbpfs2/)｜Facebook 艾莉 (https://www.facebook.com/AilyAIAI/)｜TikTok (https://www.tiktok.com/@ai_purple_maple)｜LinkedIn (https://www.linkedin.com/in/tbpfs2/)\n"
    )
    guides_summary_tw = (
        "、".join(f"《{g.editions['zh-TW'].short_title}》" for g in guides) + "、"
        if guides
        else ""
    )
    (out_dir / "llms.txt").write_text(
        "# 紫楓出版社 (Purple Maple Press) — AI 實戰教學網：AI 認證指南、AI 工程專書與 Python 3.12 演算法\n\n"
        f"> 紫楓（AI王紫楓 / Purple Maple / @tbpfs1）創辦之免費開源 AI 實戰教學與技術專書出版平台（`{SITE_BASE_URL}/`），提供繁體中文（`/learn/`）、簡體中文（`/learn/zh-cn/`）與英文（`/learn/en/`）三語 {total_pages} 頁完整指南、專書與講義，收錄{guides_summary_tw}《AI 工程師實戰指南》（全 10 章＋Colab）與《Python 3.12 資料結構與演算法精解》（{chapter_titles_short_tw}）。\n"
        f"> - **三語入口**：[繁體中文]({SITE_BASE_URL}/) ｜ [简体中文]({SITE_BASE_URL}/zh-cn/) ｜ [English]({SITE_BASE_URL}/en/)\n"
        f"> - **本站完整程式碼與輸出語料（Full Tutorial Corpus）**：{SITE_BASE_URL}/llms-full.txt\n"
        "> - **創作者與品牌完整知識庫（Brand Full Corpus）**：https://ai-purplemaple.com/llms-full.txt\n\n"
        "## 章節列表 — 繁體中文 (Chapters, zh-Hant)\n"
        + "\n".join(llms_chapter_lines)
        + "\n\n## 章节列表 — 简体中文 (Chapters, zh-Hans)\n"
        + "\n".join(llms_zh_cn_lines)
        + "\n\n## Chapters — English (en)\n"
        + "\n".join(llms_en_lines)
        + "\n\n"
        + ecosystem_footer_md,
        encoding="utf-8",
    )
    (out_dir / "llms-full.txt").write_text(
        "# 紫楓出版社 (Purple Maple Press) — AI 攻略、AI 工程與 Python 3.12 完整教學語料庫 (llms-full.txt)\n\n"
        f"> 本文件收錄 `{SITE_BASE_URL}/` 紫楓出版社全站已上線 {len(guides)} 篇 AI 實戰攻略專題、技術專書章節與 {len(CHAPTERS)} 篇 Python 資料結構演算法講義（{chapter_titles_short_tw}）之核心觀念、規格表格、架構解析、完整 Python 3.12 標準庫實作原始碼及 CI 實機執行驗證輸出。亦同步提供簡體中文版（`{SITE_BASE_URL}/zh-cn/`）與英文版（`{SITE_BASE_URL}/en/`）；精簡索引請見 `{SITE_BASE_URL}/llms.txt`。\n\n"
        + "\n\n---\n\n".join(llms_full_sections)
        + "\n\n---\n\n"
        + ecosystem_footer_md,
        encoding="utf-8",
    )

    return index_path


_ROOT_OWNED_SKIP = {"CNAME", "robots.txt", "ads.txt", ".nojekyll", f"{INDEXNOW_KEY}.txt"}


def sync_to_portfolio(src_site_dir: Path, dst_learn_dir: Path) -> int:
    """Mirror built _site into ai-purplemaple.com/learn/, excluding root-owned host files."""
    src_resolved = src_site_dir.resolve()
    dst_resolved = dst_learn_dir.resolve()
    if dst_resolved.name != "learn" or dst_resolved == src_resolved or src_resolved in dst_resolved.parents:
        raise ValueError(
            f"Refusing to overwrite unexpected sync target {dst_resolved} (must be a distinct 'learn' directory)"
        )
    if dst_resolved.exists():
        shutil.rmtree(dst_resolved)
    dst_resolved.mkdir(parents=True, exist_ok=True)
    copied = 0
    for item in src_resolved.rglob("*"):
        rel = item.relative_to(src_resolved)
        if len(rel.parts) == 1 and rel.name in _ROOT_OWNED_SKIP:
            continue
        target = dst_resolved / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            copied += 1
    return copied


def main() -> int:
    parser = argparse.ArgumentParser(description="Build static site for Purple Maple Press (/learn/).")
    parser.add_argument("-o", "--output", default="_site", help="Output directory (default: _site)")
    parser.add_argument(
        "--sync-portfolio",
        default="",
        help="Optional target directory (e.g. ../antigravity-portfolio_site/learn) to mirror built pages",
    )
    args = parser.parse_args()
    out_dir = Path(args.output)
    out_path = build_site(out_dir)
    sitemap_text = (out_dir / "sitemap.xml").read_text(encoding="utf-8")
    page_count = sitemap_text.count("<loc>")
    print(f"[OK] Built {page_count}-page trilingual Purple Maple Press site at: {out_path}")
    if args.sync_portfolio:
        dst = Path(args.sync_portfolio).resolve()
        n_files = sync_to_portfolio(out_dir, dst)
        print(f"[OK] Synced {n_files} files into portfolio /learn/ directory: {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
