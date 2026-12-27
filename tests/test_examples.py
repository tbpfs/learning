#!/usr/bin/env python3
"""Unit tests for learning repository examples (Ch.01 - Ch.07), SEO/GEO invariants, and README links."""

import json
import re
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "examples"))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ch01_array_linked_list import SinglyLinkedList  # noqa: E402
from ch02_stack_queue import Queue, Stack, is_balanced_brackets  # noqa: E402
from ch03_search_sort import binary_search, merge_sort  # noqa: E402
from ch04_hash_bst import BinarySearchTree, ChainingHashTable, two_sum  # noqa: E402
from ch05_graph_oop import Graph  # noqa: E402
from ch06_dynamic_programming import climb_stairs_dp, knapsack_01, length_of_lis  # noqa: E402
from ch07_heap_priority_queue import MinHeap, merge_k_sorted_lists, top_k_largest  # noqa: E402


class TestLearningExamples(unittest.TestCase):
    def test_readme_youtube_playlist_link_starts_at_beginning(self):
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("PLhxdaTcUMi3nRM5mtOdQgO4VEtAEsTiYd", readme)
        self.assertNotIn("index=2", readme)
        self.assertNotIn("&t=1s", readme)
        self.assertIn("ch06_dynamic_programming.py", readme)
        self.assertIn("ch07_heap_priority_queue.py", readme)

    def test_singly_linked_list_operations(self):
        sll = SinglyLinkedList([1, 2, 3])
        self.assertEqual(len(sll), 3)
        sll.prepend(0)
        self.assertEqual(sll.to_list(), [0, 1, 2, 3])
        self.assertEqual(sll.find(2), 2)
        self.assertEqual(sll.find(99), -1)

        self.assertTrue(sll.remove(2))
        self.assertFalse(sll.remove(99))
        self.assertEqual(sll.to_list(), [0, 1, 3])

        sll.reverse()
        self.assertEqual(sll.to_list(), [3, 1, 0])

    def test_stack_and_queue_and_brackets(self):
        stack: Stack[int] = Stack()
        self.assertTrue(stack.is_empty())
        stack.push(10)
        stack.push(20)
        self.assertEqual(stack.peek(), 20)
        self.assertEqual(stack.pop(), 20)
        self.assertEqual(stack.pop(), 10)
        with self.assertRaises(IndexError):
            stack.pop()

        queue: Queue[str] = Queue()
        queue.enqueue("a")
        queue.enqueue("b")
        self.assertEqual(queue.peek(), "a")
        self.assertEqual(queue.dequeue(), "a")
        self.assertEqual(queue.dequeue(), "b")
        with self.assertRaises(IndexError):
            queue.dequeue()

        self.assertTrue(is_balanced_brackets("([{}])"))
        self.assertTrue(is_balanced_brackets(""))
        self.assertFalse(is_balanced_brackets("([)]"))
        self.assertFalse(is_balanced_brackets("((("))

    def test_binary_search_and_merge_sort(self):
        unsorted = [64, 34, 25, 12, 22, 11, 90, -5, 25]
        sorted_arr = merge_sort(unsorted)
        self.assertEqual(sorted_arr, sorted(unsorted))
        self.assertEqual(merge_sort([]), [])
        self.assertEqual(merge_sort([42]), [42])

        self.assertEqual(binary_search(sorted_arr, -5), 0)
        self.assertEqual(binary_search(sorted_arr, 90), len(sorted_arr) - 1)
        self.assertEqual(binary_search(sorted_arr, 100), -1)

    def test_hash_table_two_sum_and_bst(self):
        ht: ChainingHashTable[str, int] = ChainingHashTable(bucket_count=4)
        ht.put("aily", 1)
        ht.put("maple", 2)
        ht.put("aily", 99)
        self.assertEqual(len(ht), 2)
        self.assertEqual(ht.get("aily"), 99)
        self.assertIsNone(ht.get("missing"))
        self.assertTrue(ht.remove("maple"))
        self.assertFalse(ht.remove("maple"))
        self.assertEqual(len(ht), 1)

        self.assertEqual(two_sum([2, 7, 11, 15], 9), (0, 1))
        self.assertIsNone(two_sum([1, 2, 3], 100))

        bst = BinarySearchTree([50, 30, 70, 20, 40, 60, 80, 30])
        self.assertEqual(bst.inorder(), [20, 30, 40, 50, 60, 70, 80])
        self.assertTrue(bst.contains(60))
        self.assertFalse(bst.contains(99))

    def test_graph_bfs_dfs_and_shortest_path(self):
        g: Graph[str] = Graph()
        for u, v in [("A", "B"), ("A", "C"), ("B", "D"), ("C", "E"), ("D", "F"), ("E", "F")]:
            g.add_edge(u, v)
        self.assertEqual(g.bfs("A"), ["A", "B", "C", "D", "E", "F"])
        self.assertEqual(g.dfs("A"), ["A", "B", "D", "F", "E", "C"])
        self.assertEqual(g.shortest_path_bfs("A", "F"), ["A", "B", "D", "F"])
        self.assertIsNone(g.shortest_path_bfs("A", "Z"))

    def test_dynamic_programming_ch06(self):
        self.assertEqual(climb_stairs_dp(0), 1)
        self.assertEqual(climb_stairs_dp(1), 1)
        self.assertEqual(climb_stairs_dp(10), 89)
        with self.assertRaises(ValueError):
            climb_stairs_dp(-1)

        self.assertEqual(knapsack_01([10, 20, 30], [60, 100, 120], 50), 220)
        self.assertEqual(knapsack_01([10, 20], [60, 100], 0), 0)
        with self.assertRaises(ValueError):
            knapsack_01([10], [60], -5)

        self.assertEqual(length_of_lis([10, 9, 2, 5, 3, 7, 101, 18]), 4)
        self.assertEqual(length_of_lis([]), 0)
        self.assertEqual(length_of_lis([7, 7, 7, 7]), 1)

    def test_heap_priority_queue_ch07(self):
        heap: MinHeap[int] = MinHeap([5, 1, 8, 3, 2])
        self.assertEqual(len(heap), 5)
        self.assertFalse(heap.is_empty())
        self.assertEqual(heap.peek(), 1)
        popped = [heap.pop() for _ in range(len(heap))]
        self.assertEqual(popped, [1, 2, 3, 5, 8])
        self.assertTrue(heap.is_empty())
        with self.assertRaises(IndexError):
            heap.pop()
        with self.assertRaises(IndexError):
            heap.peek()

        self.assertEqual(top_k_largest([64, 34, 25, 12, 22, 11, 90], 3), [90, 64, 34])
        self.assertEqual(top_k_largest([], 3), [])
        self.assertEqual(top_k_largest([1, 2], 0), [])

        self.assertEqual(
            merge_k_sorted_lists([[1, 4, 5], [1, 3, 4], [2, 6], []]),
            [1, 1, 2, 3, 4, 4, 5, 6],
        )
        self.assertEqual(merge_k_sorted_lists([]), [])

    def test_build_site_generates_valid_html(self):
        from build_site import CHAPTERS, ENABLE_MANUAL_AD_SLOTS, SITE_LASTMOD, build_site

        with tempfile.TemporaryDirectory() as tmpdir:
            index_path = build_site(Path(tmpdir))
            self.assertTrue(index_path.is_file())
            self.assertTrue((Path(tmpdir) / ".nojekyll").is_file())
            ads_txt = (Path(tmpdir) / "ads.txt").read_text(encoding="utf-8").strip()
            self.assertEqual(
                ads_txt,
                "google.com, pub-6485917848711473, DIRECT, f08c47fec0942fa0",
            )
            html_text = index_path.read_text(encoding="utf-8")
            self.assertIn("<!DOCTYPE html>", html_text)
            self.assertIn("從零開始寫程式，輕鬆搞懂資料結構，演算法", html_text)
            self.assertNotIn('id="fbBox"', html_text)
            self.assertIn("匿名滿意度回饋", html_text)
            self.assertIn("https://www.facebook.com/share/g/19jsJ8crsC/", html_text)
            self.assertNotIn("914880435669061", html_text)
            self.assertIn('id="ai-guides"', html_text)
            self.assertIn("guides/ai-coding-algorithm-traps.html", html_text)
            self.assertIn("guides/llm-rag-agent-system-design-interview.html", html_text)
            self.assertIn("guides/code-review-ai-debugging-interview.html", html_text)
            self.assertIn("guides/big-tech-swe-interview-roadmap.html", html_text)
            self.assertIn("guides/claude-certifications-30-day-guide.html", html_text)
            self.assertIn('id="purple-maple-press"', html_text)
            self.assertIn("/learn/assets/cover-ai-engineering.webp", html_text)
            self.assertIn("/learn/assets/cover-python-dsa.webp", html_text)
            for marker in (
                "Ch.01 SinglyLinkedList 範例結果:",
                "Ch.02 括號平衡檢查",
                "Ch.03 Merge Sort 結果:",
                "Ch.04 Two Sum 索引:",
                "Ch.05 BFS 走訪:",
                "Ch.06 DP 爬樓梯(n=10): 89",
                "Ch.07 MinHeap 依序彈出: [1, 3, 5, 8]",
            ):
                self.assertIn(marker, html_text)

            self.assertIn("ca-pub-6485917848711473", html_text)
            self.assertIn("G-B24GXZ32MW", html_text)
            self.assertIn("GTM-WNSFQT5V", html_text)
            expected_idx_ads = len(CHAPTERS) if ENABLE_MANUAL_AD_SLOTS else 0
            self.assertEqual(html_text.count('class="ad-slot-card"'), expected_idx_ads)
            self.assertEqual(html_text.count('data-ad-slot="1673180799"'), expected_idx_ads)
            self.assertEqual(html_text.count('<details class="output-preview"'), len(CHAPTERS))
            self.assertEqual(html_text.count('<details class="output-preview" open>'), 1)
            self.assertEqual(html_text.count('<details class="deep-dive-callout">'), len(CHAPTERS))
            self.assertIn('<details class="study-guide-accordion">', html_text)
            self.assertIn("Privacy Policy", html_text)

            # Validate index.html JSON-LD syntax
            idx_ld_match = re.search(
                r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>',
                html_text,
                re.DOTALL,
            )
            self.assertIsNotNone(idx_ld_match)
            idx_ld = json.loads(idx_ld_match.group(1))
            self.assertEqual(idx_ld["@type"], "Course")
            self.assertEqual(len(idx_ld["hasPart"]), 12)
            self.assertEqual(idx_ld["speakable"]["@type"], "SpeakableSpecification")
            self.assertIn('class="aeo-capsule"', html_text)
            self.assertIn(':has(ins[data-ad-status="unfilled"])', html_text)
            self.assertIn("https://ai-purplemaple.com/about.html", html_text)
            self.assertIn("https://ai-purplemaple.com/contact.html", html_text)
            self.assertIn("https://ai-purplemaple.com/privacy.html", html_text)
            self.assertIn("https://ai-purplemaple.com/terms.html", html_text)
            self.assertIn("https://www.youtube.com/@PurpleMapleAI", html_text)
            self.assertIn("折疊面板", html_text)
            for forbidden_tok in ("核心速答：", "本章速答", "grok_note", "chapter-badge", "折疊面版", "@purplemaple_tb", "tbpfs1.blogspot.com"):
                self.assertNotIn(forbidden_tok, html_text, f"index.html leaked forbidden string: {forbidden_tok}")
            self.assertIn("https://www.books.com.tw/exep/assp.php/tbpfs1/search.books.com.tw/search/query/key/", html_text)
            self.assertNotIn("exep/prod_search.php", html_text)
            self.assertIn('rel="sponsored noopener noreferrer"', html_text)
            self.assertIn("affiliate_click", html_text)

            for ch_id in ("ch01", "ch02", "ch03", "ch04", "ch05", "ch06", "ch07"):
                ch_file = Path(tmpdir) / f"{ch_id}.html"
                self.assertTrue(ch_file.is_file(), f"Missing standalone chapter page {ch_id}.html")
                ch_html = ch_file.read_text(encoding="utf-8")
                self.assertIn(f"https://ai-purplemaple.com/learn/{ch_id}.html", ch_html)
                self.assertIn(f"Python 3.12 互動圖解教學（Ch.0{ch_id[-1]}）</title>", ch_html)
                self.assertIn("附免費互動視覺化與面試問答。", ch_html)
                self.assertNotIn('type="text/markdown"', ch_html)
                self.assertNotIn('rel="llms-txt"', ch_html)
                self.assertNotIn('href="index.html"', ch_html)
                self.assertIn('href="/learn/"', ch_html)

                # Verify de-duplication & RWD comparison table on standalone pages
                self.assertNotIn('id="study-guide"', ch_html)
                self.assertNotIn('id="cms-tutorials-container"', ch_html)
                self.assertNotIn('href="#ch02"', ch_html)
                self.assertIn('class="table-responsive"', ch_html)
                self.assertIn('<table class="comparison-table">', ch_html)
                expected_ch_ads = 2 if ENABLE_MANUAL_AD_SLOTS else 0
                self.assertEqual(ch_html.count('data-ad-slot="1673180799"'), expected_ch_ads)
                self.assertIn("ca-pub-6485917848711473", ch_html)
                for fb_tok in (
                    f'data-chapter="{ch_id}"',
                    'data-fb-mode="api"',
                    'id="fbBox"',
                    'aria-pressed="false"',
                    'id="communityQa"',
                    'https://www.facebook.com/share/g/19jsJ8crsC/',
                    'qa-copy-btn',
                    'https://ai-purplemaple.com',
                    "postJson('learn-feedback'",
                ):
                    self.assertIn(fb_tok, ch_html, f"Missing {fb_tok} in {ch_id}.html")
                for removed_tok in ('class="fb-ask"', 'id="askForm"', '/api/v1/learn-question', "'/api/v1/learn-feedback'"):
                    self.assertNotIn(removed_tok, ch_html, f"Deprecated or crawl-prone token {removed_tok} still in {ch_id}.html")

                class _DomCount(HTMLParser):
                    def __init__(self):
                        super().__init__()
                        self.n = 0
                    def handle_starttag(self, tag, attrs):
                        self.n += 1
                _dc = _DomCount()
                _dc.feed(ch_html)
                self.assertLess(_dc.n, 1500, f"{ch_id}.html DOM element count {_dc.n} >= 1500")

                # Verify pure Chinese prose count >= 1,200 chars (excluding style, script, pre)
                stripped = re.sub(r"<style\b[^>]*>.*?</style>", "", ch_html, flags=re.DOTALL)
                stripped = re.sub(r"<script\b[^>]*>.*?</script>", "", stripped, flags=re.DOTALL)
                stripped = re.sub(r"<pre\b[^>]*>.*?</pre>", "", stripped, flags=re.DOTALL)
                stripped = re.sub(r"<[^>]+>", "", stripped)
                cjk_chars = re.findall(r"[\u4e00-\u9fff]", stripped)
                self.assertGreaterEqual(
                    len(cjk_chars),
                    1200,
                    f"{ch_id}.html prose Chinese char count ({len(cjk_chars)}) is below 1200 threshold!",
                )

                # Verify per-chapter JSON-LD @graph (TechArticle + VideoObject + FAQPage + BreadcrumbList)
                ch_ld_match = re.search(
                    r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>',
                    ch_html,
                    re.DOTALL,
                )
                self.assertIsNotNone(ch_ld_match, f"Missing JSON-LD in {ch_id}.html")
                ch_ld = json.loads(ch_ld_match.group(1))
                self.assertIn("@graph", ch_ld)
                graph_types = {node["@type"]: node for node in ch_ld["@graph"]}
                self.assertIn("TechArticle", graph_types)
                self.assertIn("VideoObject", graph_types)
                self.assertIn("FAQPage", graph_types)
                self.assertIn("BreadcrumbList", graph_types)
                self.assertIn("headline", graph_types["TechArticle"])
                self.assertIn("author", graph_types["TechArticle"])
                self.assertIn("dateModified", graph_types["TechArticle"])
                self.assertEqual(graph_types["TechArticle"]["speakable"]["@type"], "SpeakableSpecification")
                self.assertIn('class="aeo-capsule"', ch_html)
                self.assertIn("https://www.books.com.tw/exep/assp.php/tbpfs1/search.books.com.tw/search/query/key/", ch_html)
                self.assertNotIn("exep/prod_search.php", ch_html)
                self.assertIn('rel="sponsored noopener noreferrer"', ch_html)
                self.assertIn("embedUrl", graph_types["VideoObject"])
                self.assertIn("https://www.youtube.com/embed/", ch_html)
                self.assertGreaterEqual(len(graph_types["FAQPage"]["mainEntity"]), 3)

            # Root GEO links, JSON-LD, llms.txt, llms-full.txt, and IndexNow key
            self.assertIn('rel="alternate" type="text/markdown" href="https://ai-purplemaple.com/learn/llms.txt"', html_text)
            self.assertIn('rel="alternate" type="text/markdown" href="https://ai-purplemaple.com/learn/llms-full.txt"', html_text)
            self.assertNotIn('rel="llms-txt"', html_text)
            self.assertIn("https://ai-purplemaple.com/#website", html_text)
            self.assertIn("Ch.07 堆積、優先佇列與 Top-K 演算法", html_text)

            key_text = (Path(tmpdir) / "7f4e9c2a8b1d6035e4a92c7f1b8d3e60.txt").read_text(encoding="utf-8").strip()
            self.assertEqual(key_text, "7f4e9c2a8b1d6035e4a92c7f1b8d3e60")

            llms_txt = (Path(tmpdir) / "llms.txt").read_text(encoding="utf-8")
            self.assertIn("https://ai-purplemaple.com/learn/llms-full.txt", llms_txt)
            self.assertIn("https://ai-purplemaple.com/llms-full.txt", llms_txt)
            self.assertIn("https://ai-purplemaple.com/learn/ch06.html", llms_txt)
            self.assertIn("https://ai-purplemaple.com/learn/ch07.html", llms_txt)
            self.assertNotIn("肉球おみくじ", llms_txt)
            self.assertNotIn("64 位繆思", llms_txt)
            self.assertNotIn("muse.ai-purplemaple.com", llms_txt)

            llms_full = (Path(tmpdir) / "llms-full.txt").read_text(encoding="utf-8")
            for marker in (
                "Ch.01 SinglyLinkedList 範例結果:",
                "Ch.02 括號平衡檢查",
                "Ch.03 Merge Sort 結果:",
                "Ch.04 Two Sum 索引:",
                "Ch.05 BFS 走訪:",
                "Ch.06 DP 爬樓梯(n=10): 89",
                "Ch.07 MinHeap 依序彈出: [1, 3, 5, 8]",
            ):
                self.assertIn(marker, llms_full)

            sitemap_text = (Path(tmpdir) / "sitemap.xml").read_text(encoding="utf-8")
            self.assertIn("https://ai-purplemaple.com/learn/ch01.html", sitemap_text)
            self.assertIn("https://ai-purplemaple.com/learn/ch05.html", sitemap_text)
            self.assertIn("https://ai-purplemaple.com/learn/ch06.html", sitemap_text)
            self.assertIn("https://ai-purplemaple.com/learn/ch07.html", sitemap_text)
            self.assertNotIn("https://ai-purplemaple.com/learn/llms-full.txt", sitemap_text)
            self.assertNotIn("https://ai-purplemaple.com/learn/llms.txt", sitemap_text)
            self.assertIn(f"<lastmod>{SITE_LASTMOD}</lastmod>", sitemap_text)

            robots_text = (Path(tmpdir) / "robots.txt").read_text(encoding="utf-8")
            self.assertIn("Disallow: /api/", robots_text)
            self.assertIn("Disallow: /cdn-cgi/", robots_text)
            for bot in ("Twitterbot", "GrokBot", "xAI-Bot", "xAI-SearchBot", "Bravebot"):
                self.assertIn(f"User-agent: {bot}", robots_text)

            self.assertIn('name="twitter:creator" content="@tbpfs1"', html_text)
            self.assertIn('name="twitter:image" content="https://ai-purplemaple.com/assets/gallery/aily_03.jpg"', html_text)
            ch07_html = (Path(tmpdir) / "ch07.html").read_text(encoding="utf-8")
            self.assertIn('name="twitter:title" content="堆積、優先佇列與 Top-K 演算法｜Python 3.12 互動圖解教學（Ch.07）"', ch07_html)
            self.assertIn('name="twitter:description" content="深入理解完全二元樹陣列映射與 Sift-Up / Sift-Down 機制，手寫泛型 MinHeap 並實作海量資料 Top-K 與多路合併演算法。 附免費互動視覺化與面試問答。"', ch07_html)
            self.assertIn('>王紫楓（紫楓 / Purple Maple）官方作品集（AI 音樂 ＆ 白瀬アイリ Aily）</a>', html_text)
            self.assertIn('>王紫楓（紫楓 / Purple Maple）</a>', html_text)
            self.assertIn('>王紫楓（紫楓 / Purple Maple）官方作品集</a>', ch07_html)
            self.assertIn('>王紫楓（紫楓 / Purple Maple）</a>', ch07_html)

    def test_trilingual_30_pages_press_hreflang_and_mechanical_qa(self):
        from book_models import (
            FB_GROUP_URL,
            GITHUB_ISSUES_URL,
            ZH_CN_BANNED_TERMS,
            ZH_CN_BANNED_TRAD_CHARS,
        )
        from build_site import build_site

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            build_site(root)

            # 0) Cover WebP assets copied & < 100 KB each
            for asset_name in ("cover-ai-engineering.webp", "cover-python-dsa.webp"):
                ap = root / "assets" / asset_name
                self.assertTrue(ap.is_file(), f"Missing copied asset {asset_name}")
                self.assertLess(ap.stat().st_size, 100_000, f"Asset {asset_name} exceeds 100 KB")

            # 1) Exact 87 canonical HTML URLs in sitemap.xml (24 legacy + 15 guides + 15 GitHub track + 3 Book 1 covers + 30 Book 1 Ch.01-10)
            sitemap = (root / "sitemap.xml").read_text(encoding="utf-8")
            locs = re.findall(r"<loc>(.*?)</loc>", sitemap)
            self.assertEqual(len(locs), 87, f"Expected 87 URLs in sitemap.xml, got {len(locs)}")
            self.assertEqual(len(set(locs)), 87)

            ch_ids = ("ch01", "ch02", "ch03", "ch04", "ch05", "ch06", "ch07")
            all_pages: tuple[str | None, ...] = (
                None,
                "github/",
                "github/ai-agent-playbook.html",
                "github/gemini-demolab.html",
                "github/meta-deformer.html",
                "github/agent-sprite-forge.html",
                "guides/ai-coding-algorithm-traps.html",
                "guides/llm-rag-agent-system-design-interview.html",
                "guides/code-review-ai-debugging-interview.html",
                "guides/big-tech-swe-interview-roadmap.html",
                "guides/claude-certifications-30-day-guide.html",
                *(f"{cid}.html" for cid in ch_ids),
                "books/ai-engineering/",
                "books/ai-engineering/ch01.html",
                "books/ai-engineering/ch02.html",
                "books/ai-engineering/ch03.html",
                "books/ai-engineering/ch04.html",
                "books/ai-engineering/ch05.html",
                "books/ai-engineering/ch06.html",
                "books/ai-engineering/ch07.html",
                "books/ai-engineering/ch08.html",
                "books/ai-engineering/ch09.html",
                "books/ai-engineering/ch10.html",
            )

            class _DomCounter(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.n = 0

                def handle_starttag(self, tag, attrs):
                    self.n += 1

            def _page_disk_path(base_dir: Path, rel_page: str | None) -> Path:
                if rel_page is None:
                    return base_dir / "index.html"
                if rel_page.endswith("/"):
                    return base_dir / rel_page / "index.html"
                return base_dir / rel_page

            # 2) Verify all 30 pages: All-to-All bidirectional hreflang, canonical, og:locale, DOM < 1500, no visible /ads.txt footer link
            for page_fn in all_pages:
                tw_url = f"https://ai-purplemaple.com/learn/{page_fn or ''}"
                cn_url = f"https://ai-purplemaple.com/learn/zh-cn/{page_fn or ''}"
                en_url = f"https://ai-purplemaple.com/learn/en/{page_fn or ''}"

                locale_specs = (
                    ("zh-TW", "zh-Hant", "zh_TW", _page_disk_path(root, page_fn), tw_url),
                    ("zh-CN", "zh-Hans", "zh_CN", _page_disk_path(root / "zh-cn", page_fn), cn_url),
                    ("en", "en", "en_US", _page_disk_path(root / "en", page_fn), en_url),
                )
                for loc_code, hlang, og_loc, fpath, canon in locale_specs:
                    self.assertTrue(fpath.is_file(), f"Missing generated file {fpath}")
                    raw_html = fpath.read_text(encoding="utf-8")
                    self.assertIn(f'<html lang="{hlang}">', raw_html)
                    self.assertIn(f'<link rel="canonical" href="{canon}">', raw_html)
                    self.assertIn(f'<link rel="alternate" hreflang="zh-Hant" href="{tw_url}">', raw_html)
                    self.assertIn(f'<link rel="alternate" hreflang="zh-Hans" href="{cn_url}">', raw_html)
                    self.assertIn(f'<link rel="alternate" hreflang="en" href="{en_url}">', raw_html)
                    self.assertIn(f'<link rel="alternate" hreflang="x-default" href="{tw_url}">', raw_html)
                    self.assertIn(f'<meta property="og:locale" content="{og_loc}">', raw_html)
                    self.assertNotIn('href="/ads.txt"', raw_html)
                    self.assertNotIn('href="index.html"', raw_html)
                    self.assertNotIn('id="askForm"', raw_html)
                    self.assertNotIn("/api/v1/learn-question", raw_html)
                    self.assertIn("GTM-WNSFQT5V", raw_html)
                    self.assertIn("G-B24GXZ32MW", raw_html)
                    self.assertIn("ca-pub-6485917848711473", raw_html)

                    dc = _DomCounter()
                    dc.feed(raw_html)
                    self.assertLess(dc.n, 1500, f"{loc_code}/{page_fn or 'index.html'} DOM={dc.n} >= 1500")

                    # Standalone Guide invariants (all guides under guides/)
                    if page_fn and page_fn.startswith("guides/"):
                        self.assertIn('data-fb-mode="local"', raw_html)
                        self.assertIn('id="readProgressBar"', raw_html)
                        self.assertIn('class="diagram-figure"', raw_html)
                        self.assertIn("<svg ", raw_html)
                        self.assertEqual(raw_html.count('class="quiz-card"'), 5)
                        if page_fn == "guides/claude-certifications-30-day-guide.html":
                            for code_tok in ("CCAO-F", "CCDV-F", "CCAR-F", "CCAR-P", "CCDV-P"):
                                self.assertIn(code_tok, raw_html)
                        ld_m = re.search(
                            r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>',
                            raw_html,
                            re.DOTALL,
                        )
                        self.assertIsNotNone(ld_m)
                        g_types = {n["@type"]: n for n in json.loads(ld_m.group(1))["@graph"]}
                        self.assertIn("TechArticle", g_types)
                        self.assertIn("FAQPage", g_types)
                        self.assertEqual(len(g_types["FAQPage"]["mainEntity"]), 5)
                        self.assertEqual(len(g_types["BreadcrumbList"]["itemListElement"]), 3)
                        if loc_code == "en":
                            self.assertIn("<strong>Target Audience: </strong>", raw_html)
                            self.assertIn("<strong>Common Failure Symptom: </strong>", raw_html)
                            self.assertIn("<strong>Root Cause &amp; Winning Strategy: </strong>", raw_html)
                        m_gt = re.search(r"<title>(.*?)</title>", raw_html, re.S)
                        m_gd = re.search(r'<meta name="description" content="([^"]*)"', raw_html)
                        self.assertIsNotNone(m_gt)
                        self.assertIsNotNone(m_gd)
                        max_gt = 60 if loc_code == "en" else 36
                        max_gd = 155 if loc_code == "en" else 120
                        self.assertLessEqual(len(m_gt.group(1).strip()), max_gt)
                        self.assertLessEqual(len(m_gd.group(1).strip()), max_gd)

                    # Book 1 Cover Page invariants
                    if page_fn == "books/ai-engineering/":
                        self.assertIn("https://ai-purplemaple.com/learn/assets/cover-ai-engineering.webp", raw_html)
                        self.assertIn('href="ch01.html"', raw_html)
                        self.assertIn('href="ch02.html"', raw_html)
                        self.assertIn('href="ch03.html"', raw_html)
                        self.assertIn('href="ch04.html"', raw_html)
                        self.assertIn('href="ch05.html"', raw_html)
                        self.assertIn('href="ch06.html"', raw_html)
                        self.assertIn('href="ch07.html"', raw_html)
                        self.assertIn('href="ch08.html"', raw_html)
                        self.assertIn('href="ch09.html"', raw_html)
                        self.assertIn('href="ch10.html"', raw_html)
                        ld_m = re.search(
                            r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>',
                            raw_html,
                            re.DOTALL,
                        )
                        self.assertIsNotNone(ld_m)
                        g_types = {n["@type"]: n for n in json.loads(ld_m.group(1))["@graph"]}
                        self.assertIn("Book", g_types)
                        self.assertIn("Course", g_types)
                        self.assertIn("BreadcrumbList", g_types)
                        self.assertIn("FAQPage", g_types)
                        self.assertEqual(len(g_types["FAQPage"]["mainEntity"]), 4)
                        self.assertEqual(len(g_types["Book"]["hasPart"]), 10)
                        self.assertIn('id="ai-engineer-roadmap"', raw_html)
                        self.assertIn('id="book-faq"', raw_html)
                        self.assertIn('href="ch10.html#interview-faq"', raw_html)
                        self.assertNotIn("連載中", raw_html)
                        self.assertNotIn("连载中", raw_html)
                        self.assertNotIn("Serializing", raw_html)

                    # Book 1 published chapter invariants (Ch.01 - Ch.10 COMPLETE)
                    if page_fn in (
                        "books/ai-engineering/ch01.html",
                        "books/ai-engineering/ch02.html",
                        "books/ai-engineering/ch03.html",
                        "books/ai-engineering/ch04.html",
                        "books/ai-engineering/ch05.html",
                        "books/ai-engineering/ch06.html",
                        "books/ai-engineering/ch07.html",
                        "books/ai-engineering/ch08.html",
                        "books/ai-engineering/ch09.html",
                        "books/ai-engineering/ch10.html",
                    ):
                        self.assertIn('data-fb-mode="local"', raw_html)
                        self.assertIn('id="readProgressBar"', raw_html)
                        self.assertIn('class="diagram-figure"', raw_html)
                        self.assertIn("<svg ", raw_html)
                        self.assertEqual(raw_html.count('class="quiz-card"'), 3)
                        if loc_code in ("zh-TW", "zh-CN"):
                            self.assertIn(FB_GROUP_URL, raw_html)
                        else:
                            self.assertIn(GITHUB_ISSUES_URL, raw_html)
                        ld_m = re.search(
                            r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>',
                            raw_html,
                            re.DOTALL,
                        )
                        self.assertIsNotNone(ld_m)
                        g_types = {n["@type"]: n for n in json.loads(ld_m.group(1))["@graph"]}
                        self.assertIn("TechArticle", g_types)
                        self.assertIn("FAQPage", g_types)
                        self.assertEqual(len(g_types["BreadcrumbList"]["itemListElement"]), 3)

                    # Strip ONLY the language switcher <nav> for full-document localization QA
                    no_switcher = re.sub(
                        r'<nav class="lang-switcher"[^>]*>.*?</nav>',
                        "",
                        raw_html,
                        flags=re.DOTALL,
                    )

                    if loc_code == "en":
                        cjk_leaks = re.findall(r"[\u4e00-\u9fff]", no_switcher)
                        self.assertEqual(
                            cjk_leaks,
                            [],
                            f"English page {page_fn or 'index.html'} leaked CJK chars: {cjk_leaks[:10]}",
                        )
                        self.assertNotIn("books.com.tw", raw_html)
                        self.assertNotIn("cms-tutorials-container", raw_html)
                        if page_fn is not None and not page_fn.endswith("/"):
                            self.assertIn(GITHUB_ISSUES_URL, raw_html)
                            self.assertNotIn('rel="sponsored', raw_html)
                            prose = re.sub(r"<style\b[^>]*>.*?</style>", "", no_switcher, flags=re.DOTALL)
                            prose = re.sub(r"<script\b[^>]*>.*?</script>", "", prose, flags=re.DOTALL)
                            prose = re.sub(r"<pre\b[^>]*>.*?</pre>", "", prose, flags=re.DOTALL)
                            prose = re.sub(r"<svg\b[^>]*>.*?</svg>", "", prose, flags=re.DOTALL)
                            prose = re.sub(r"<[^>]+>", " ", prose)
                            en_words = re.findall(r"[A-Za-z][A-Za-z0-9'-]*", prose)
                            min_words = 1200 if (page_fn.startswith("books/") or page_fn.startswith("guides/") or page_fn.startswith("github/")) else 600
                            self.assertGreaterEqual(
                                len(en_words),
                                min_words,
                                f"en/{page_fn} prose word count {len(en_words)} < {min_words}",
                            )
                            if not page_fn.startswith("books/") and not page_fn.startswith("guides/") and not page_fn.startswith("github/"):
                                self.assertIn('href="/learn/en/"', raw_html)
                                ld_m = re.search(
                                    r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>',
                                    raw_html,
                                    re.DOTALL,
                                )
                                self.assertIsNotNone(ld_m)
                                g_nodes = {n["@type"]: n for n in json.loads(ld_m.group(1))["@graph"]}
                                self.assertEqual(g_nodes["TechArticle"]["inLanguage"], "en")
                                self.assertEqual(g_nodes["VideoObject"]["inLanguage"], "zh-Hant")
                                self.assertEqual(g_nodes["TechArticle"]["isPartOf"]["@id"], "https://ai-purplemaple.com/learn/en/#course")

                    elif loc_code == "zh-CN":
                        self.assertNotIn("books.com.tw", raw_html)
                        self.assertNotIn("cms-tutorials-container", raw_html)
                        self.assertIn(FB_GROUP_URL, raw_html)
                        for bad_term in ZH_CN_BANNED_TERMS:
                            self.assertNotIn(
                                bad_term,
                                no_switcher,
                                f"zh-cn/{page_fn or 'index.html'} leaked Taiwan term '{bad_term}'",
                            )
                        no_style = re.sub(r"<style\b[^>]*>.*?</style>", "", no_switcher, flags=re.DOTALL)
                        found_trad = sorted({ch for ch in no_style if ch in ZH_CN_BANNED_TRAD_CHARS})
                        self.assertEqual(
                            found_trad,
                            [],
                            f"zh-cn/{page_fn or 'index.html'} leaked Traditional chars: {found_trad}",
                        )
                        if page_fn is not None and not page_fn.endswith("/"):
                            self.assertNotIn('rel="sponsored', raw_html)
                            prose = re.sub(r"<style\b[^>]*>.*?</style>", "", no_switcher, flags=re.DOTALL)
                            prose = re.sub(r"<script\b[^>]*>.*?</script>", "", prose, flags=re.DOTALL)
                            prose = re.sub(r"<pre\b[^>]*>.*?</pre>", "", prose, flags=re.DOTALL)
                            prose = re.sub(r"<svg\b[^>]*>.*?</svg>", "", prose, flags=re.DOTALL)
                            prose = re.sub(r"<[^>]+>", "", prose)
                            cjk_cnt = len(re.findall(r"[\u4e00-\u9fff]", prose))
                            min_cjk = 2500 if (page_fn.startswith("books/") or page_fn.startswith("guides/") or page_fn.startswith("github/")) else 1200
                            self.assertGreaterEqual(
                                cjk_cnt,
                                min_cjk,
                                f"zh-cn/{page_fn} prose CJK char count {cjk_cnt} < {min_cjk}",
                            )

                    elif loc_code == "zh-TW" and page_fn and (
                        page_fn.startswith("guides/")
                        or (page_fn.startswith("github/") and page_fn.endswith(".html"))
                        or page_fn in (
                            "books/ai-engineering/ch01.html",
                            "books/ai-engineering/ch02.html",
                            "books/ai-engineering/ch03.html",
                            "books/ai-engineering/ch04.html",
                            "books/ai-engineering/ch05.html",
                            "books/ai-engineering/ch06.html",
                            "books/ai-engineering/ch07.html",
                            "books/ai-engineering/ch08.html",
                            "books/ai-engineering/ch09.html",
                            "books/ai-engineering/ch10.html",
                        )
                    ):
                        prose = re.sub(r"<style\b[^>]*>.*?</style>", "", no_switcher, flags=re.DOTALL)
                        prose = re.sub(r"<script\b[^>]*>.*?</script>", "", prose, flags=re.DOTALL)
                        prose = re.sub(r"<pre\b[^>]*>.*?</pre>", "", prose, flags=re.DOTALL)
                        prose = re.sub(r"<svg\b[^>]*>.*?</svg>", "", prose, flags=re.DOTALL)
                        prose = re.sub(r"<[^>]+>", "", prose)
                        cjk_cnt = len(re.findall(r"[\u4e00-\u9fff]", prose))
                        self.assertGreaterEqual(cjk_cnt, 2500, f"zh-TW {page_fn} CJK {cjk_cnt} < 2500")

            # 3) Verify llms.txt references all 3 language editions + Guides + Book 1 Ch.01-10
            llms_txt = (root / "llms.txt").read_text(encoding="utf-8")
            for url_marker in (
                "https://ai-purplemaple.com/learn/zh-cn/",
                "https://ai-purplemaple.com/learn/en/",
                "https://ai-purplemaple.com/learn/github/",
                "https://ai-purplemaple.com/learn/zh-cn/github/",
                "https://ai-purplemaple.com/learn/en/github/",
                "https://ai-purplemaple.com/learn/github/ai-agent-playbook.html",
                "https://ai-purplemaple.com/learn/zh-cn/github/ai-agent-playbook.html",
                "https://ai-purplemaple.com/learn/en/github/ai-agent-playbook.html",
                "https://ai-purplemaple.com/learn/guides/ai-coding-algorithm-traps.html",
                "https://ai-purplemaple.com/learn/zh-cn/guides/ai-coding-algorithm-traps.html",
                "https://ai-purplemaple.com/learn/en/guides/ai-coding-algorithm-traps.html",
                "https://ai-purplemaple.com/learn/guides/llm-rag-agent-system-design-interview.html",
                "https://ai-purplemaple.com/learn/zh-cn/guides/llm-rag-agent-system-design-interview.html",
                "https://ai-purplemaple.com/learn/en/guides/llm-rag-agent-system-design-interview.html",
                "https://ai-purplemaple.com/learn/guides/code-review-ai-debugging-interview.html",
                "https://ai-purplemaple.com/learn/zh-cn/guides/code-review-ai-debugging-interview.html",
                "https://ai-purplemaple.com/learn/en/guides/code-review-ai-debugging-interview.html",
                "https://ai-purplemaple.com/learn/guides/big-tech-swe-interview-roadmap.html",
                "https://ai-purplemaple.com/learn/zh-cn/guides/big-tech-swe-interview-roadmap.html",
                "https://ai-purplemaple.com/learn/en/guides/big-tech-swe-interview-roadmap.html",
                "https://ai-purplemaple.com/learn/guides/claude-certifications-30-day-guide.html",
                "https://ai-purplemaple.com/learn/zh-cn/guides/claude-certifications-30-day-guide.html",
                "https://ai-purplemaple.com/learn/en/guides/claude-certifications-30-day-guide.html",
                "https://ai-purplemaple.com/learn/books/ai-engineering/",
                "https://ai-purplemaple.com/learn/books/ai-engineering/ch01.html",
                "https://ai-purplemaple.com/learn/books/ai-engineering/ch02.html",
                "https://ai-purplemaple.com/learn/books/ai-engineering/ch03.html",
                "https://ai-purplemaple.com/learn/books/ai-engineering/ch04.html",
                "https://ai-purplemaple.com/learn/books/ai-engineering/ch05.html",
                "https://ai-purplemaple.com/learn/books/ai-engineering/ch06.html",
                "https://ai-purplemaple.com/learn/books/ai-engineering/ch07.html",
                "https://ai-purplemaple.com/learn/books/ai-engineering/ch08.html",
                "https://ai-purplemaple.com/learn/books/ai-engineering/ch09.html",
                "https://ai-purplemaple.com/learn/books/ai-engineering/ch10.html",
                "https://ai-purplemaple.com/learn/zh-cn/books/ai-engineering/ch10.html",
                "https://ai-purplemaple.com/learn/en/books/ai-engineering/ch10.html",
            ):
                self.assertIn(url_marker, llms_txt)

            # 4) Verify .github/workflows/pages.yml IndexNow JSON payload matches sitemap.xml EXACTLY (87 HTML URLs)
            wf_text = (REPO_ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
            m_json = re.search(r"-d\s*'(\{.*?\})'", wf_text, flags=re.DOTALL)
            self.assertIsNotNone(m_json, "IndexNow JSON payload missing in pages.yml")
            idx_payload = json.loads(m_json.group(1))
            self.assertEqual(len(idx_payload["urlList"]), 87)
            self.assertEqual(set(idx_payload["urlList"]), set(locs))


            # 5) Verify trilingual summary RSS feeds & visible <time> date alignment
            import xml.etree.ElementTree as ET

            for rel_rss, self_url, expected_lang in (
                ("rss.xml", "https://ai-purplemaple.com/learn/rss.xml", "zh-Hant"),
                ("zh-cn/rss.xml", "https://ai-purplemaple.com/learn/zh-cn/rss.xml", "zh-Hans"),
                ("en/rss.xml", "https://ai-purplemaple.com/learn/en/rss.xml", "en"),
            ):
                rss_file = root / rel_rss
                self.assertTrue(rss_file.is_file(), f"Missing RSS feed {rel_rss}")
                rss_raw = rss_file.read_text(encoding="utf-8")
                self.assertNotIn("<content:encoded>", rss_raw)
                self.assertIn(f'href="{self_url}" rel="self" type="application/rss+xml"', rss_raw)
                tree = ET.fromstring(rss_raw)
                channel = tree.find("channel")
                self.assertIsNotNone(channel)
                self.assertEqual(channel.findtext("language"), expected_lang)
                items = channel.findall("item")
                self.assertGreaterEqual(len(items), 12)
                for it in items:
                    desc = (it.findtext("description") or "").strip()
                    self.assertGreaterEqual(len(desc), 20)
                    self.assertLessEqual(len(desc), 260)
                    self.assertTrue((it.findtext("pubDate") or "").strip())

            for rel_page, expected_rss, expected_pub in (
                ("index.html", "https://ai-purplemaple.com/learn/rss.xml", None),
                ("guides/ai-coding-algorithm-traps.html", "https://ai-purplemaple.com/learn/rss.xml", "2026-12-07"),
                ("zh-cn/guides/ai-coding-algorithm-traps.html", "https://ai-purplemaple.com/learn/zh-cn/rss.xml", "2026-12-07"),
                ("en/guides/ai-coding-algorithm-traps.html", "https://ai-purplemaple.com/learn/en/rss.xml", "2026-12-07"),
                ("guides/llm-rag-agent-system-design-interview.html", "https://ai-purplemaple.com/learn/rss.xml", "2026-12-04"),
                ("zh-cn/guides/llm-rag-agent-system-design-interview.html", "https://ai-purplemaple.com/learn/zh-cn/rss.xml", "2026-12-04"),
                ("en/guides/llm-rag-agent-system-design-interview.html", "https://ai-purplemaple.com/learn/en/rss.xml", "2026-12-04"),
                ("guides/code-review-ai-debugging-interview.html", "https://ai-purplemaple.com/learn/rss.xml", "2026-12-04"),
                ("zh-cn/guides/code-review-ai-debugging-interview.html", "https://ai-purplemaple.com/learn/zh-cn/rss.xml", "2026-12-04"),
                ("en/guides/code-review-ai-debugging-interview.html", "https://ai-purplemaple.com/learn/en/rss.xml", "2026-12-04"),
                ("guides/big-tech-swe-interview-roadmap.html", "https://ai-purplemaple.com/learn/rss.xml", "2026-12-04"),
                ("zh-cn/guides/big-tech-swe-interview-roadmap.html", "https://ai-purplemaple.com/learn/zh-cn/rss.xml", "2026-12-04"),
                ("en/guides/big-tech-swe-interview-roadmap.html", "https://ai-purplemaple.com/learn/en/rss.xml", "2026-12-04"),
                ("guides/claude-certifications-30-day-guide.html", "https://ai-purplemaple.com/learn/rss.xml", "2026-12-03"),
                ("zh-cn/guides/claude-certifications-30-day-guide.html", "https://ai-purplemaple.com/learn/zh-cn/rss.xml", "2026-12-03"),
                ("en/guides/claude-certifications-30-day-guide.html", "https://ai-purplemaple.com/learn/en/rss.xml", "2026-12-03"),
                ("ch01.html", "https://ai-purplemaple.com/learn/rss.xml", "2026-03-01"),
                ("books/ai-engineering/ch01.html", "https://ai-purplemaple.com/learn/rss.xml", "2026-11-25"),
                ("zh-cn/books/ai-engineering/ch01.html", "https://ai-purplemaple.com/learn/zh-cn/rss.xml", "2026-11-25"),
                ("en/books/ai-engineering/ch01.html", "https://ai-purplemaple.com/learn/en/rss.xml", "2026-11-25"),
            ):
                page_html = (root / rel_page).read_text(encoding="utf-8")
                self.assertIn(f'type="application/rss+xml" href="{expected_rss}"', page_html)
                if expected_pub:
                    self.assertIn(f'<time datetime="{expected_pub}">{expected_pub}</time>', page_html)
                if "books/ai-engineering/ch01.html" in rel_page:
                    self.assertIn(
                        "https://colab.research.google.com/github/tbpfs/learning/blob/main/notebooks/ai-engineering/ai-engineer-ch01-bpe-tokenizer-attention.ipynb",
                        page_html,
                    )

            for cover_rel in (
                "books/ai-engineering/index.html",
                "zh-cn/books/ai-engineering/index.html",
                "en/books/ai-engineering/index.html",
            ):
                cover_html = (root / cover_rel).read_text(encoding="utf-8")
                self.assertIn(
                    "https://colab.research.google.com/github/tbpfs/learning/blob/main/notebooks/ai-engineering/ai-engineer-ch01-bpe-tokenizer-attention.ipynb",
                    cover_html,
                )

            # 6) Verify Dual License (Code MIT / Book Prose All Rights Reserved) & footer/JSON-LD copyright
            lic_text = (Path(__file__).resolve().parent.parent / "LICENSE").read_text(encoding="utf-8")
            self.assertIn("MIT License", lic_text)
            self.assertIn("All Rights Reserved", lic_text)
            self.assertIn("https://ai-purplemaple.com/privacy.html#copyright", lic_text)
            for rel_page, marker in (
                ("index.html", "範例程式碼採 MIT 授權"),
                ("zh-cn/index.html", "示例代码采用 MIT 许可"),
                ("en/index.html", "Standalone code examples are MIT-licensed"),
                ("books/ai-engineering/ch01.html", "https://ai-purplemaple.com/privacy.html#copyright"),
            ):
                p_html = (root / rel_page).read_text(encoding="utf-8")
                self.assertIn(marker, p_html)
                self.assertIn("https://ai-purplemaple.com/privacy.html#copyright", p_html)
                self.assertIn('"copyrightHolder"', p_html)

            # 7) Verify WCAG / Anti-Hex-Alt / Skip-Link / SERP CTR regression guards
            for html_file in root.rglob("*.html"):
                raw = html_file.read_text(encoding="utf-8")
                self.assertIn('class="skip-link"', raw, f"Missing skip-link in {html_file.name}")
                self.assertIn('id="main-content"', raw, f"Missing #main-content in {html_file.name}")
                for attr_m in re.finditer(r'(?:alt|og:image:alt|twitter:image:alt)["\']?\s*(?:=|content=)\s*"([^"]*)"', raw, re.I):
                    val = attr_m.group(1)
                    self.assertNotRegex(val, r"#(?:fb7185|38bdf8)", f"Hex leaked in alt in {html_file.name}: {val}")
            for home_rel, max_t, max_d in (
                ("index.html", 36, 120),
                ("zh-cn/index.html", 36, 120),
                ("en/index.html", 60, 155),
            ):
                home_html = (root / home_rel).read_text(encoding="utf-8")
                m_t = re.search(r"<title>(.*?)</title>", home_html, re.S)
                m_d = re.search(r'<meta name="description" content="([^"]*)"', home_html)
                self.assertIsNotNone(m_t)
                self.assertIsNotNone(m_d)
                self.assertLessEqual(len(m_t.group(1).strip()), max_t, f"{home_rel} title too long: {m_t.group(1)}")
                self.assertLessEqual(len(m_d.group(1).strip()), max_d, f"{home_rel} desc too long: {m_d.group(1)}")
                self.assertIn("white-space: nowrap;", home_html)

            # Verify guide internal further-reading link stays in-tab while external opens new tab
            tw_guide_html = (root / "guides" / "claude-certifications-30-day-guide.html").read_text(encoding="utf-8")
            self.assertIn('href="https://ai-purplemaple.com/learn/books/ai-engineering/">', tw_guide_html)
            self.assertIn('href="https://anthropic.skilljar.com/" target="_blank" rel="noopener noreferrer">', tw_guide_html)
            llms_full_txt = (root / "llms-full.txt").read_text(encoding="utf-8")
            self.assertIn("### 核心規格對照表", llms_full_txt)
            self.assertIn("### 實戰排程表", llms_full_txt)
            self.assertIn("### 高頻踩坑與對策", llms_full_txt)

    def test_books_ap_search_url_sanitization(self) -> None:
        from affiliate_config import build_books_ap_search_url

        u = build_books_ap_search_url("資料結構 演算法 Python 面試")
        self.assertTrue(
            u.startswith("https://www.books.com.tw/exep/assp.php/tbpfs1/search.books.com.tw/search/query/key/"),
            u,
        )
        self.assertIn("/cat/all?utm_source=tbpfs1&utm_medium=ap-books", u)
        self.assertNotIn("exep/prod_search.php", u)
        self.assertNotIn("https://search.books.com.tw", u)

        # Path-breaking delimiters such as `/` must be neutralized to spaces (raw %2F causes /web/404)
        u_slash = build_books_ap_search_url("Python/C++ & AI? #1")
        self.assertNotIn("%2F", u_slash)
        self.assertNotIn("%3F", u_slash)
        self.assertNotIn("%23", u_slash)
        self.assertIn("/key/Python%20C%20AI%201/cat/all?", u_slash)

        # Empty or delimiter-only input degrades cleanly to AP homepage
        u_empty = build_books_ap_search_url("///")
        self.assertTrue(u_empty.startswith("https://www.books.com.tw/exep/assp.php/tbpfs1/?utm_source="))

    def test_algo_lab_interactive_visualizers_all_7_chapters_trilingual(self) -> None:
        import json
        import subprocess
        from build_site import build_site

        repo_root = Path(__file__).resolve().parent.parent
        js_path = repo_root / "assets" / "algo-lab.js"
        self.assertTrue(js_path.is_file(), "Missing assets/algo-lab.js")
        chk = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True)
        self.assertEqual(chk.returncode, 0, f"JS syntax error in algo-lab.js:\n{chk.stderr}")

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            build_site(root)
            self.assertTrue((root / "assets" / "algo-lab.js").is_file(), "algo-lab.js not copied into _site/assets/")

            for locale, subdir in (("zh-TW", ""), ("zh-CN", "zh-cn"), ("en", "en")):
                for i in range(1, 8):
                    ch_id = f"ch{i:02d}"
                    page = (root / subdir / f"{ch_id}.html") if subdir else (root / f"{ch_id}.html")
                    raw = page.read_text(encoding="utf-8")
                    self.assertIn('id="algo-lab"', raw)
                    self.assertIn('id="algoLabApp"', raw)
                    self.assertIn('/learn/assets/algo-lab.js?v=20261203-r1', raw)
                    m = re.search(r'<script type="application/json" id="algoLabData">(.*?)</script>', raw, re.S)
                    self.assertIsNotNone(m, f"Missing algoLabData JSON in {page}")
                    payload = json.loads(m.group(1))
                    self.assertEqual(payload["chapter"], ch_id)
                    self.assertEqual(payload["locale"], locale)
                    self.assertGreaterEqual(len(payload["presets"]), 2)
                    self.assertGreaterEqual(len(payload["code"]), 1)
                    self.assertGreaterEqual(len(payload["msg"]), 4)
                    if locale == "en":
                        self.assertFalse(re.search(r"[\u4e00-\u9fff]", m.group(1)), f"CJK leaked in en {ch_id} Algo Lab")

            # Book 1 pages should not unnecessarily load DSA algo-lab.js
            book1 = (root / "books" / "ai-engineering" / "ch01.html").read_text(encoding="utf-8")
            self.assertNotIn("algo-lab.js", book1)


class TestGuideModelsAndSafetyGates(unittest.TestCase):
    """Negative-path, security-boundary, and multi-guide scalability tests (EGM Goldfish Resolve)."""

    def _clone_valid_guide_raw(self, locale: str = "en") -> dict:
        p = REPO_ROOT / "guides" / "claude-certifications-30-day-guide" / f"{locale}.json"
        return json.loads(p.read_text(encoding="utf-8"))

    def test_svg_aeo_url_and_jsonld_security_gates(self) -> None:
        from book_models import (
            audit_guide_quality,
            parse_guide_json,
            validate_aeo_capsule_safe,
            validate_safe_url,
            validate_svg_safe,
        )
        from build_site import UI_ZH_TW, render_guide_page, render_json_ld_script

        # SVG allowlist blocks style, entity-obfuscated JS, data URI, external url(), and dual-root smuggling
        for bad_svg in (
            '<svg viewBox="0 0 10 10" role="img" aria-label="x"><style>body{display:none}</style></svg>',
            '<svg viewBox="0 0 10 10" role="img" aria-label="x"><a href="&#x6a;avascript:alert(1)"><rect/></a></svg>',
            '<svg viewBox="0 0 10 10" role="img" aria-label="x"><a href="data:text/html;base64,PHNjcmlwdD4="><rect/></a></svg>',
            '<svg viewBox="0 0 10 10" role="img" aria-label="x"><rect fill="url(https://evil.example/a.svg#x)"/></svg>',
            '<svg viewBox="0 0 10 10" role="img" aria-label="x"></svg><div>hijack</div><svg></svg>',
        ):
            self.assertTrue(validate_svg_safe(bad_svg), f"SVG gate failed to block: {bad_svg}")
        self.assertEqual(
            validate_svg_safe('<svg viewBox="0 0 10 10" role="img" aria-label="ok"><line marker-end="url(#arrow)"/></svg>'),
            [],
        )

        # aeo_capsule HTMLParser validator blocks tags, attrs, unclosed/orphan tags; allows -> and >=
        for bad_aeo in (
            "<img src=x onerror=alert(1)>",
            "<strong>unclosed",
            "orphan</strong>",
            '<strong class="x">attr</strong>',
            "raw < char",
        ):
            self.assertTrue(validate_aeo_capsule_safe(bad_aeo), f"AEO gate failed to block: {bad_aeo}")
        self.assertEqual(
            validate_aeo_capsule_safe("CCAO-F -> CCDV-F >= 720 via <strong>Claude</strong> & <code>720</code>."),
            [],
        )

        # URL validator blocks javascript: and data:, allows https:// and /learn/
        self.assertFalse(validate_safe_url("javascript:alert(1)"))
        self.assertFalse(validate_safe_url("data:text/html,evil"))
        self.assertFalse(validate_safe_url("https://example.com/has space"))
        self.assertTrue(validate_safe_url("https://anthropic.skilljar.com/"))
        self.assertTrue(validate_safe_url("/learn/books/ai-engineering/"))

        # JSON-LD escapes </script> and HTML comment markers
        ld_html = render_json_ld_script({"headline": "</script><script>alert(1)</script><!--x"})
        self.assertNotIn("</script><script>", ld_html)
        self.assertIn("<\\/script>", ld_html)
        self.assertIn("<\\!--", ld_html)

        # audit_guide_quality + render_guide_page defense-in-depth reject unsafe URL & capsule
        bad_raw = self._clone_valid_guide_raw("zh-TW")
        bad_raw["further_reading"][0]["url"] = "javascript:alert(1)"
        bad_gd = parse_guide_json(bad_raw)
        self.assertTrue(any("unsafe or invalid URL" in e for e in audit_guide_quality(bad_gd)))
        with self.assertRaises(ValueError):
            render_guide_page("zh-TW", UI_ZH_TW, bad_gd)

        bad_aeo_raw = self._clone_valid_guide_raw("zh-TW")
        bad_aeo_raw["aeo_capsule"] = "<img src=x onerror=alert(1)>"
        with self.assertRaises(ValueError):
            render_guide_page("zh-TW", UI_ZH_TW, parse_guide_json(bad_aeo_raw))

    def test_guide_atomic_publication_invariants_and_multiguide_sorting(self) -> None:
        from book_models import audit_guide_quality, discover_guides, load_guide, parse_guide_json

        with tempfile.TemporaryDirectory() as tmpdir:
            groot = Path(tmpdir) / "guides"
            self.assertEqual(discover_guides(groot), [])

            # Missing zh-TW.json while en.json is published MUST fail Trilingual Atomic Gate
            partial_dir = groot / "partial-guide"
            partial_dir.mkdir(parents=True)
            en_raw = self._clone_valid_guide_raw("en")
            en_raw["slug"] = "partial-guide"
            (partial_dir / "en.json").write_text(json.dumps(en_raw), encoding="utf-8")
            with self.assertRaises(ValueError):
                discover_guides(groot)

            # All draft -> cleanly skipped (returns None / [])
            en_raw["status"] = "draft"
            (partial_dir / "en.json").write_text(json.dumps(en_raw), encoding="utf-8")
            self.assertIsNone(load_guide(groot, "partial-guide"))

            # Typo in status fails fast instead of silently vanishing
            en_raw["status"] = "publsihed"
            (partial_dir / "en.json").write_text(json.dumps(en_raw), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_guide(groot, "partial-guide")

        # Structural invariants: bad date, date_modified < date_published, reserved section id, mismatched table cols, EN slop
        raw = self._clone_valid_guide_raw("en")
        raw["date_published"] = "2026-12-10"
        raw["date_modified"] = "2026-12-03"
        raw["sections"][0]["id"] = "quiz"
        raw["comparison_table"]["rows"][0] = ["only-one-col"]
        raw["summary"] = raw["summary"] + " This is a game-changing revolution."
        errs = audit_guide_quality(parse_guide_json(raw))
        self.assertTrue(any("date_modified" in e for e in errs))
        self.assertTrue(any("reserved page anchor" in e for e in errs))
        self.assertTrue(any("comparison_table.rows[0]" in e for e in errs))
        self.assertTrue(any("anti-slop" in e for e in errs))

    def test_rss_excerpt_mixed_cjk_english_empty_guides_and_sync_guard(self) -> None:
        from build_site import _rss_excerpt, build_site, sync_to_portfolio

        # Mixed CJK + trailing English token must NOT truncate back to first space
        mixed = "Anthropic 官方" + ("測" * 226) + "CCDV-P 考綱改版說明與實戰建議"
        ex = _rss_excerpt(mixed, max_len=240)
        self.assertGreaterEqual(len(ex), 220, f"Mixed CJK/EN excerpt over-truncated: {ex!r}")
        self.assertTrue(ex.endswith("…"))

        # English sentence truncates cleanly on word boundary
        en_long = "word " * 60
        en_ex = _rss_excerpt(en_long, max_len=40)
        self.assertLessEqual(len(en_ex), 40)
        self.assertTrue(en_ex.endswith("word…"))

        # Empty guides_dir builds cleanly with 72 pages (57 base + 15 GitHub track), zero broken Book 1 guide links, primary CTA preserved, stale guides purged
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "_site"
            stale_file = out / "guides" / "stale-old-guide.html"
            stale_file.parent.mkdir(parents=True)
            stale_file.write_text("stale", encoding="utf-8")

            empty_guides = Path(tmpdir) / "no_guides"
            empty_guides.mkdir()
            build_site(out, guides_dir=empty_guides)
            self.assertFalse(stale_file.exists(), "Stale orphan guide HTML was not cleaned on rebuild")
            sm = (out / "sitemap.xml").read_text(encoding="utf-8")
            self.assertEqual(sm.count("<loc>"), 72)
            home_html = (out / "index.html").read_text(encoding="utf-8")
            self.assertNotIn('id="ai-guides"', home_html)
            self.assertIn('class="btn btn-primary"', home_html)
            for cover in (
                out / "books" / "ai-engineering" / "index.html",
                out / "zh-cn" / "books" / "ai-engineering" / "index.html",
                out / "en" / "books" / "ai-engineering" / "index.html",
            ):
                self.assertNotIn("claude-certifications-30-day-guide.html", cover.read_text(encoding="utf-8"))

            # sync_to_portfolio refuses non-'learn' directory
            with self.assertRaises(ValueError):
                sync_to_portfolio(out, Path(tmpdir) / "dangerous-dir")

    def test_focus_bgm_widget_trilingual_purity(self):
        from build_site import LEARN_BGM_URL, build_site

        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "_site"
            build_site(out)
            tw = (out / "index.html").read_text(encoding="utf-8")
            cn = (out / "zh-cn" / "index.html").read_text(encoding="utf-8")
            en = (out / "en" / "index.html").read_text(encoding="utf-8")
            for page in (tw, cn, en):
                self.assertIn(LEARN_BGM_URL, page)
                self.assertIn("learn-bgm-pill", page)
            self.assertIn("專注配樂", tw)
            self.assertIn("专注配乐", cn)
            self.assertIn("Focus Lo-Fi", en)

    def test_big_tech_interview_guide_dekeywording_and_multiguide_pager(self):
        from build_site import build_site

        interview_slugs = (
            "llm-rag-agent-system-design-interview",
            "code-review-ai-debugging-interview",
            "big-tech-swe-interview-roadmap",
        )
        dekeyword_patterns = (
            r"google",
            r"googler",
            r"谷歌",
            r"alphabet",
            r"pixel",
            r"android",
            r"chill\.vic",
            r"chillvic",
            r"大大帶我飛",
            r"大大带我飞",
            r"threads\.com",
            r"threads\.net",
            r"mohammad",
            r"\bL[3-7]\b",
            r"colab\.research\.google\.com",
        )
        tw_banned_mainland = (
            "内存",
            "內存",
            "线程池",
            "線程池",
            "异步",
            "異步",
            "简历",
            "簡歷",
            "代码",
            "代碼",
            "并发",
            "数组",
            "链表",
            "鏈表",
            "缓存",
            "緩存",
            "视频",
            "視頻",
            "默认",
            "默認",
            "调用",
            "調用",
            "响应",
            "響應",
            "创建",
            "創建",
            "信息",
        )

        # (A) Scan all visible fields across all 3 interview series guides (9 JSONs) + internal further_reading locale prefixes
        for slug in interview_slugs:
            for loc in ("zh-TW", "zh-CN", "en"):
                jpath = REPO_ROOT / "guides" / slug / f"{loc}.json"
                raw_json = jpath.read_text(encoding="utf-8")
                parsed = json.loads(raw_json)
                for pat in dekeyword_patterns:
                    self.assertIsNone(
                        re.search(pat, raw_json, re.I),
                        f"{slug}/{loc}.json leaked de-identified keyword pattern {pat!r}",
                    )
                if loc == "zh-TW":
                    for bad in tw_banned_mainland:
                        self.assertNotIn(bad, raw_json, f"{slug}/zh-TW.json leaked Mainland term {bad!r}")
                    self.assertIsNone(
                        re.search(r"(?<!演)算法", raw_json),
                        f"{slug}/zh-TW.json leaked standalone '算法'",
                    )
                    self.assertIsNone(
                        re.search(r"(?<!計)數組", raw_json),
                        f"{slug}/zh-TW.json leaked Mainland term '數組'",
                    )
                for fr in parsed.get("further_reading", []):
                    u = fr.get("url", "")
                    if u.startswith("https://ai-purplemaple.com/learn/"):
                        if loc == "zh-TW":
                            self.assertFalse(
                                u.startswith("https://ai-purplemaple.com/learn/zh-cn/")
                                or u.startswith("https://ai-purplemaple.com/learn/en/"),
                                f"{slug}/zh-TW further_reading points to wrong locale: {u}",
                            )
                        elif loc == "zh-CN":
                            self.assertTrue(
                                u.startswith("https://ai-purplemaple.com/learn/zh-cn/"),
                                f"{slug}/zh-CN further_reading missing /zh-cn/ prefix: {u}",
                            )
                        else:
                            self.assertTrue(
                                u.startswith("https://ai-purplemaple.com/learn/en/"),
                                f"{slug}/en further_reading missing /en/ prefix: {u}",
                            )

        def _extract_pager_hrefs(page_html: str) -> list[str]:
            nav_m = re.search(r'<nav class="chapter-pager"[^>]*>.*?</nav>', page_html, re.S)
            self.assertIsNotNone(nav_m, "Missing <nav class='chapter-pager'>")
            return re.findall(r'href="([^"]+)"', nav_m.group(0))

        # (B) Scan generated HTML (<header class="hero"> + <main id="main-content"> + JSON-LD) & verify exact 4-guide pager chain
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            build_site(root)
            locale_specs = (
                ("zh-TW", ""),
                ("zh-CN", "zh-cn"),
                ("en", "en"),
            )
            for loc, subdir in locale_specs:
                prefix = f"/learn/{subdir}/" if subdir else "/learn/"
                guide_base = (root / subdir / "guides") if subdir else (root / "guides")

                for slug in interview_slugs:
                    page_html = (guide_base / f"{slug}.html").read_text(encoding="utf-8")
                    hero_m = re.search(r'<header class="hero">.*?</header>', page_html, re.S)
                    main_m = re.search(r'<main id="main-content">.*?</main>', page_html, re.S)
                    ld_m = re.search(r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', page_html, re.S)
                    self.assertIsNotNone(hero_m)
                    self.assertIsNotNone(main_m)
                    self.assertIsNotNone(ld_m)
                    audited_surface = "\n".join((hero_m.group(0), main_m.group(0), ld_m.group(1)))
                    for pat in dekeyword_patterns:
                        self.assertIsNone(
                            re.search(pat, audited_surface, re.I),
                            f"Rendered {loc} {slug} leaked de-identified keyword pattern {pat!r}",
                        )
                    if loc == "zh-TW":
                        self.assertIn("公開", audited_surface)
                        self.assertIn("去識別化", audited_surface)
                    elif loc == "zh-CN":
                        self.assertIn("公开", audited_surface)
                        self.assertIn("去识别化", audited_surface)
                    else:
                        low = audited_surface.lower()
                        self.assertIn("public", low)
                        self.assertTrue("anonymized" in low or "de-identified" in low)

                    # Verify bidirectional YouTube VideoObject JSON-LD & lazy-loaded <iframe>
                    ld_obj = json.loads(ld_m.group(1))
                    graph_by_type = {n.get("@type"): n for n in ld_obj["@graph"]}
                    self.assertIn("VideoObject", graph_by_type, f"{loc}/{slug} missing VideoObject in JSON-LD")
                    vid_node = graph_by_type["VideoObject"]
                    art_node = graph_by_type["TechArticle"]
                    self.assertEqual(vid_node["embedUrl"], "https://www.youtube.com/embed/Sw0Qz5KUwjY")
                    self.assertEqual(vid_node["contentUrl"], "https://www.youtube.com/watch?v=Sw0Qz5KUwjY")
                    self.assertEqual(vid_node["duration"], "PT2M25S")
                    self.assertEqual(art_node.get("video"), {"@id": vid_node["@id"]})
                    self.assertIn('id="video-lecture"', page_html)
                    self.assertIn('src="https://www.youtube.com/embed/Sw0Qz5KUwjY"', page_html)
                    self.assertIn('loading="lazy"', page_html)
                    self.assertIn("https://www.youtube.com/playlist?list=PLX1pSRfTeb3Q", page_html)

                # Exact ordered 5-guide .chapter-pager chain:
                # AlgoTraps (guides[0]) -> EP.02 (guides[1]) -> EP.03 (guides[2]) -> EP.01 (guides[3]) -> Claude (guides[4]) -> Book 1
                algo_html = (guide_base / "ai-coding-algorithm-traps.html").read_text(encoding="utf-8")
                ep02_html = (guide_base / "llm-rag-agent-system-design-interview.html").read_text(encoding="utf-8")
                ep03_html = (guide_base / "code-review-ai-debugging-interview.html").read_text(encoding="utf-8")
                ep01_html = (guide_base / "big-tech-swe-interview-roadmap.html").read_text(encoding="utf-8")
                claude_html = (guide_base / "claude-certifications-30-day-guide.html").read_text(encoding="utf-8")
                self.assertNotIn('id="video-lecture"', claude_html)
                self.assertNotIn('"VideoObject"', claude_html)

                self.assertEqual(
                    _extract_pager_hrefs(algo_html),
                    [prefix, f"{prefix}guides/llm-rag-agent-system-design-interview.html"],
                )
                self.assertEqual(
                    _extract_pager_hrefs(ep02_html),
                    [
                        f"{prefix}guides/ai-coding-algorithm-traps.html",
                        prefix,
                        f"{prefix}guides/code-review-ai-debugging-interview.html",
                    ],
                )
                self.assertEqual(
                    _extract_pager_hrefs(ep03_html),
                    [
                        f"{prefix}guides/llm-rag-agent-system-design-interview.html",
                        prefix,
                        f"{prefix}guides/big-tech-swe-interview-roadmap.html",
                    ],
                )
                self.assertEqual(
                    _extract_pager_hrefs(ep01_html),
                    [
                        f"{prefix}guides/code-review-ai-debugging-interview.html",
                        prefix,
                        f"{prefix}guides/claude-certifications-30-day-guide.html",
                    ],
                )
                self.assertEqual(
                    _extract_pager_hrefs(claude_html),
                    [
                        f"{prefix}guides/big-tech-swe-interview-roadmap.html",
                        prefix,
                        f"{prefix}books/ai-engineering/",
                    ],
                )

                # Homepage Hero primary CTA dynamically features newest guide[0] (ai-coding-algorithm-traps)
                home_html = ((root / subdir / "index.html") if subdir else (root / "index.html")).read_text(encoding="utf-8")
                self.assertIn(
                    f'class="btn btn-primary" href="{prefix}guides/ai-coding-algorithm-traps.html"',
                    home_html,
                )
                if loc == "en":
                    self.assertNotIn("5-Exam Drills ->", home_html)

    def test_algorithm_traps_guide_software_source_code_and_security_gates(self):
        from dataclasses import replace

        from book_models import GuideSoftwareTool, GuideVideoEmbed, audit_guide_quality, parse_guide_json
        from build_site import UI_ZH_TW, build_guide_json_ld, build_site, render_guide_page

        tw_banned_mainland = (
            "内存", "內存", "线程池", "線程池", "异步", "異步", "简历", "簡歷",
            "代码", "代碼", "并发", "数组", "链表", "鏈表", "缓存", "緩存",
            "视频", "視頻", "默认", "默認", "调用", "調用", "响应", "響應",
            "创建", "創建", "信息",
        )
        tw_path = REPO_ROOT / "guides" / "ai-coding-algorithm-traps" / "zh-TW.json"
        tw_raw = tw_path.read_text(encoding="utf-8")
        for bad in tw_banned_mainland:
            self.assertNotIn(bad, tw_raw, f"ai-coding-algorithm-traps/zh-TW.json leaked Mainland term {bad!r}")
        self.assertIsNone(re.search(r"(?<!演)算法", tw_raw), "zh-TW.json leaked standalone '算法'")
        self.assertIsNone(re.search(r"(?<!計)數組", tw_raw), "zh-TW.json leaked Mainland '數組'")

        # 1) Reject unsafe/empty GuideSoftwareTool in both audit_guide_quality() and render_guide_page()
        base_guide = parse_guide_json(json.loads(tw_raw))
        tw_ui = UI_ZH_TW
        for bad_repo, bad_lic, desc in (
            ("http://github.com/tbpfs/algo-complexity-guard", "https://opensource.org/licenses/MIT", "http:// repo"),
            ("javascript:alert(1)", "https://opensource.org/licenses/MIT", "javascript: repo"),
            ("https://github.com/tbpfs/algo-complexity-guard", "http://opensource.org/licenses/MIT", "http:// license"),
            ("https://github.com/tbpfs/algo-complexity-guard", "javascript:void(0)", "javascript: license"),
        ):
            bad_tool = replace(base_guide.software_tool, code_repository=bad_repo, license_url=bad_lic)
            bad_guide = replace(base_guide, software_tool=bad_tool)
            qa = audit_guide_quality(bad_guide)
            self.assertTrue(any("software_tool" in item for item in qa), f"audit_guide_quality missed {desc}: {qa}")
            with self.assertRaises(ValueError, msg=f"render_guide_page did not reject {desc}"):
                render_guide_page("zh-TW", tw_ui, bad_guide)

        empty_heading_tool = replace(base_guide.software_tool, heading="   ")
        qa_empty = audit_guide_quality(replace(base_guide, software_tool=empty_heading_tool))
        self.assertTrue(any("heading and cta_label" in item for item in qa_empty))

        # 2) Build full site and verify companion-tool + SoftwareSourceCode only on ai-coding-algorithm-traps
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            build_site(root)
            for subdir in ("", "zh-cn", "en"):
                gbase = (root / subdir / "guides") if subdir else (root / "guides")
                algo_html = (gbase / "ai-coding-algorithm-traps.html").read_text(encoding="utf-8")
                self.assertIn('id="companion-tool"', algo_html)
                self.assertIn("https://github.com/tbpfs/algo-complexity-guard", algo_html)
                ld_m = re.search(r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', algo_html, re.S)
                self.assertIsNotNone(ld_m)
                graph = json.loads(ld_m.group(1))["@graph"]
                ids = [n["@id"] for n in graph if "@id" in n]
                self.assertEqual(len(ids), len(set(ids)), f"Duplicate @id values in @graph: {ids}")
                by_type = {n.get("@type"): n for n in graph}
                self.assertIn("SoftwareSourceCode", by_type)
                sw_node = by_type["SoftwareSourceCode"]
                self.assertEqual(sw_node["codeRepository"], "https://github.com/tbpfs/algo-complexity-guard")
                self.assertEqual(sw_node["programmingLanguage"], "Python")
                self.assertEqual(sw_node["license"], "https://opensource.org/licenses/MIT")
                self.assertEqual(by_type["TechArticle"].get("mentions"), [{"@id": sw_node["@id"]}])

                for other in (
                    "llm-rag-agent-system-design-interview.html",
                    "code-review-ai-debugging-interview.html",
                    "big-tech-swe-interview-roadmap.html",
                    "claude-certifications-30-day-guide.html",
                ):
                    other_html = (gbase / other).read_text(encoding="utf-8")
                    self.assertNotIn('id="companion-tool"', other_html)
                    self.assertNotIn('"SoftwareSourceCode"', other_html)

            llms_full = (root / "llms-full.txt").read_text(encoding="utf-8")
            self.assertIn("algo-complexity-guard (https://github.com/tbpfs/algo-complexity-guard)", llms_full)

        # 3) Coexistence of youtube_video + software_tool produces both VideoObject and SoftwareSourceCode with distinct @ids
        dual_video = GuideVideoEmbed(
            video_id="dQw4w9WgXcQ",
            title="Synthetic Walkthrough",
            description="Synthetic coexistence check",
            upload_date="2026-12-07T09:00:00+08:00",
            duration="PT2M00S",
        )
        dual_guide = replace(base_guide, youtube_video=dual_video)
        dual_ld = build_guide_json_ld("zh-TW", tw_ui, dual_guide)
        dual_graph = dual_ld["@graph"]
        dual_ids = [n["@id"] for n in dual_graph if "@id" in n]
        self.assertEqual(len(dual_ids), len(set(dual_ids)))
        dual_by_type = {n.get("@type"): n for n in dual_graph}
        self.assertIn("VideoObject", dual_by_type)
        self.assertIn("SoftwareSourceCode", dual_by_type)
        self.assertNotEqual(dual_by_type["VideoObject"]["@id"], dual_by_type["SoftwareSourceCode"]["@id"])

    def test_single_article_eeat_and_cross_site_links_all_pages(self) -> None:
        from html.parser import HTMLParser
        from build_site import LEARN_TO_PORTFOLIO_ARTICLE_LINKS, build_site

        class _ArticleMetricsParser(HTMLParser):
            def __init__(self) -> None:
                super().__init__(convert_charrefs=True)
                self.in_main = 0
                self.in_article = 0
                self.in_skip = 0
                self.article_count = 0
                self.main_buf: list[str] = []
                self.art_buf: list[str] = []
                self.art_hrefs: list[str] = []

            def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
                t = tag.lower()
                if t in ("script", "style", "noscript", "svg", "template"):
                    self.in_skip += 1
                    return
                if t == "main":
                    self.in_main += 1
                elif t == "article":
                    self.in_article += 1
                    self.article_count += 1
                elif t == "a" and self.in_article > 0:
                    href = dict(attrs).get("href") or ""
                    if href:
                        self.art_hrefs.append(href)

            def handle_endtag(self, tag: str) -> None:
                t = tag.lower()
                if t in ("script", "style", "noscript", "svg", "template"):
                    if self.in_skip > 0:
                        self.in_skip -= 1
                    return
                if t == "main" and self.in_main > 0:
                    self.in_main -= 1
                elif t == "article" and self.in_article > 0:
                    self.in_article -= 1

            def handle_data(self, data: str) -> None:
                if self.in_skip > 0:
                    return
                if self.in_main > 0:
                    self.main_buf.append(data)
                if self.in_article > 0:
                    self.art_buf.append(data)

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            build_site(out_dir)

            prefixes = ("", "zh-cn/", "en/")
            guide_slugs = (
                "ai-coding-algorithm-traps",
                "big-tech-swe-interview-roadmap",
                "claude-certifications-30-day-guide",
                "code-review-ai-debugging-interview",
                "llm-rag-agent-system-design-interview",
            )
            single_article_rels: list[str] = []
            for pfx in prefixes:
                for n in range(1, 8):
                    single_article_rels.append(f"{pfx}ch{n:02d}.html")
                for n in range(1, 11):
                    single_article_rels.append(f"{pfx}books/ai-engineering/ch{n:02d}.html")
                for g in guide_slugs:
                    single_article_rels.append(f"{pfx}guides/{g}.html")
                single_article_rels.append(f"{pfx}github/ai-agent-playbook.html")
                single_article_rels.append(f"{pfx}github/gemini-demolab.html")
                single_article_rels.append(f"{pfx}github/meta-deformer.html")
                single_article_rels.append(f"{pfx}github/agent-sprite-forge.html")

            self.assertEqual(len(single_article_rels), 78)
            for rel in single_article_rels:
                raw_html = (out_dir / rel).read_text(encoding="utf-8")
                parser = _ArticleMetricsParser()
                parser.feed(raw_html)
                parser.close()
                self.assertEqual(parser.article_count, 1, f"{rel} expected 1 <article>, got {parser.article_count}")
                main_len = len(re.sub(r"\s+", " ", "".join(parser.main_buf)).strip())
                art_len = len(re.sub(r"\s+", " ", "".join(parser.art_buf)).strip())
                self.assertGreater(main_len, 0, rel)
                ratio = art_len / main_len
                self.assertGreaterEqual(ratio, 0.75, f"{rel} <article>/<main> ratio {ratio:.3f} < 0.75")
                self.assertIn("https://ai-purplemaple.com/about.html", parser.art_hrefs, f"{rel} missing /about.html in <article>")
                self.assertIn("https://ai-purplemaple.com/contact.html", parser.art_hrefs, f"{rel} missing /contact.html in <article>")
                for key, expected_items in LEARN_TO_PORTFOLIO_ARTICLE_LINKS.items():
                    if "/" in key:
                        matched = rel.endswith(f"books/{key}.html") or rel.endswith(f"{key}.html")
                    elif key.startswith("ch") and len(key) == 4:
                        matched = rel in (f"{key}.html", f"zh-cn/{key}.html", f"en/{key}.html")
                    else:
                        matched = rel.endswith(f"guides/{key}.html")
                    if matched:
                        for item in expected_items:
                            self.assertIn(item["url"], parser.art_hrefs, f"{rel} missing cross-link {item['url']}")

            hub_rels = (
                [f"{pfx}index.html" for pfx in prefixes]
                + [f"{pfx}books/ai-engineering/index.html" for pfx in prefixes]
                + [f"{pfx}github/index.html" for pfx in prefixes]
            )
            self.assertEqual(len(hub_rels), 9)
            for rel in hub_rels:
                raw_html = (out_dir / rel).read_text(encoding="utf-8")
                parser = _ArticleMetricsParser()
                parser.feed(raw_html)
                parser.close()
                self.assertEqual(parser.article_count, 0, f"Hub page {rel} must have 0 <article>, got {parser.article_count}")

    def test_github_workbench_track_hub_playbook_and_skill_gates(self) -> None:
        from book_models import ZH_TW_BANNED_MAINLAND_TERMS
        from build_site import build_site, sync_to_portfolio

        skill_url = "https://github.com/tbpfs/learning/tree/main/skills/github-ai-workbench"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "site"
            build_site(root)

            # 1) Hub pages across all 3 locales
            for subdir in ("", "zh-cn", "en"):
                hub_path = (root / subdir / "github" / "index.html") if subdir else (root / "github" / "index.html")
                hub_html = hub_path.read_text(encoding="utf-8")
                self.assertEqual(hub_html.count('class="track-pillar-card"'), 3)
                self.assertEqual(hub_html.count('class="prompt-card"'), 6)
                self.assertGreaterEqual(hub_html.count('class="copy-btn"'), 9)
                self.assertIn('id="companion-skill"', hub_html)
                self.assertIn(skill_url, hub_html)
                self.assertNotIn("<article", hub_html)
                m_ld = re.search(r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', hub_html, re.S)
                self.assertIsNotNone(m_ld)
                graph = json.loads(m_ld.group(1))["@graph"]
                ids = [n["@id"] for n in graph if "@id" in n]
                self.assertEqual(len(ids), len(set(ids)))
                by_type = {n.get("@type"): n for n in graph}
                self.assertIn("CollectionPage", by_type)
                self.assertIn("SoftwareSourceCode", by_type)
                self.assertIn("FAQPage", by_type)
                self.assertIn("BreadcrumbList", by_type)
                self.assertEqual(by_type["SoftwareSourceCode"]["codeRepository"], skill_url)

                # Playbook pages across all 3 locales
                playbook_specs = (
                    ("ai-agent-playbook.html", skill_url),
                    ("gemini-demolab.html", "https://github.com/google-gemini/demolab"),
                    ("meta-deformer.html", "https://github.com/facebookresearch/DeFormer"),
                    ("agent-sprite-forge.html", "https://github.com/0x0funky/agent-sprite-forge"),
                )
                max_t = 60 if subdir == "en" else 36
                max_d = 155 if subdir == "en" else 120
                docs_to_cap: list[tuple[str, str]] = [("hub", hub_html)]
                for pb_fn, expected_repo in playbook_specs:
                    pb_path = (root / subdir / "github" / pb_fn) if subdir else (root / "github" / pb_fn)
                    pb_html = pb_path.read_text(encoding="utf-8")
                    self.assertIn('id="companion-tool"', pb_html)
                    self.assertIn(expected_repo, pb_html)
                    self.assertEqual(pb_html.count('class="quiz-card"'), 5)
                    self.assertIn("<svg ", pb_html)
                    m_pb_ld = re.search(r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', pb_html, re.S)
                    self.assertIsNotNone(m_pb_ld)
                    pb_graph = json.loads(m_pb_ld.group(1))["@graph"]
                    pb_by_type = {n.get("@type"): n for n in pb_graph}
                    self.assertIn("TechArticle", pb_by_type)
                    self.assertIn("SoftwareSourceCode", pb_by_type)
                    self.assertEqual(pb_by_type["SoftwareSourceCode"]["codeRepository"], expected_repo)
                    docs_to_cap.append((pb_fn, pb_html))

                # Strict title & description caps on Hub & all Playbooks
                for page_lbl, doc in docs_to_cap:
                    mt = re.search(r"<title>(.*?)</title>", doc, re.S)
                    md = re.search(r'<meta name="description" content="([^"]*)"', doc)
                    self.assertIsNotNone(mt)
                    self.assertIsNotNone(md)
                    self.assertLessEqual(len(mt.group(1).strip()), max_t, f"{subdir}/{page_lbl} title too long")
                    self.assertLessEqual(len(md.group(1).strip()), max_d, f"{subdir}/{page_lbl} desc too long")

            # 2) Strict zh-TW lexical purity on generated Hub and Playbooks
            for rel in ("github/index.html", "github/ai-agent-playbook.html", "github/gemini-demolab.html", "github/meta-deformer.html", "github/agent-sprite-forge.html"):
                raw_tw = (root / rel).read_text(encoding="utf-8")
                no_sw = re.sub(r'<nav class="lang-switcher"[^>]*>.*?</nav>', "", raw_tw, flags=re.S)
                for bad in ZH_TW_BANNED_MAINLAND_TERMS:
                    self.assertNotIn(bad, no_sw, f"{rel} leaked Mainland term {bad!r}")
                self.assertIsNone(re.search(r"(?<!演)算法", no_sw), f"{rel} leaked standalone '算法'")
                self.assertIsNone(re.search(r"(?<!計)數組", no_sw), f"{rel} leaked Mainland '數組'")

            # 3) Zero raw .py / .md / skills/ leak into _site/ or portfolio/learn/
            self.assertFalse((root / "skills").exists())
            self.assertEqual(list(root.rglob("*.py")), [])
            self.assertEqual(list(root.rglob("*.md")), [])
            dst_learn = Path(td) / "portfolio" / "learn"
            sync_to_portfolio(root, dst_learn)
            self.assertFalse((dst_learn / "skills").exists())
            self.assertEqual(list(dst_learn.rglob("*.py")), [])
            self.assertEqual(list(dst_learn.rglob("*.md")), [])


if __name__ == "__main__":
    unittest.main()
