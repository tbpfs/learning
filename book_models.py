#!/usr/bin/env python3
"""
book_models.py - Data models, shared localization/SVG QA gates, and Trilingual Atomic
Publication loader for Purple Maple Press (`learn.ai-purplemaple.com/books/<book_id>/`).

Zero external dependencies (Python 3.12 stdlib only). Imported by both `build_site.py`,
`scripts/book_forge.py`, and `tests/test_examples.py` as a single SSOT.
"""

from __future__ import annotations

from datetime import date as _date
import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

FB_GROUP_URL = "https://www.facebook.com/share/g/19jsJ8crsC/"
GITHUB_ISSUES_URL = "https://github.com/tbpfs/learning/issues"
SUPPORTED_BOOK_LOCALES: tuple[str, ...] = ("zh-TW", "zh-CN", "en")

ZH_CN_BANNED_TERMS: tuple[str, ...] = (
    # Existing DSA / UI terms
    "陣列", "鏈結串列", "堆疊", "佇列", "雜湊表", "堆積", "演算法", "物件導向",
    "遞迴", "變數", "迴圈", "程式碼", "連結", "試算", "視窗", "資訊", "記憶體",
    "講義", "預設", "紫楓", "點擊展開", "實機執行", "隱私權", "總目錄", "鐵人賽",
    "博客來", "資料結構", "二元搜尋樹", "合併排序", "走訪", "範例", "括號",
    # Book 1 AI Engineering & Community Q&A terms (Taiwan -> Mainland mapping)
    "詞元", "推論", "檢索", "微調", "幻覺", "社團", "卡關", "發問", "一鍵複製",
    "權重", "閘門", "雜訊", "排程", "餘弦", "語意", "切塊", "詞表", "串列",
    "智能體框架中預設", "書架", "專書", "撰寫中", "還原", "顯存預估",
)

# Strictly Traditional-only characters (never shared with Simplified Chinese)
ZH_CN_BANNED_TRAD_CHARS: str = (
    "楓網學實複雜資結構時間點製輸驗證隱權饋幫進選錯誤這還觀關長審閱補總錄鐵賽單書課較維護對蹤層題難試問碼導場義廣頁"
    "詞論檢調覺團發鍵視閘訊餘語塊體計畫圖設備驅動規範編譯寫讀號評測確認線節類標準響應優歷緩衝檔衛鎖鏈轉換產業務連"
)

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_EN_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9'-]*")
_SVG_DANGEROUS_RE = re.compile(
    r"<\s*(script|foreignObject|image|use|iframe|object|embed)\b"
    r"|<!ENTITY"
    r"|javascript\s*:"
    r"|\bon[a-z]+\s*=",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class BookPart:
    id: str
    title: dict[str, str]
    chapters: tuple[str, ...]


@dataclass(frozen=True)
class BookChapterOutline:
    id: str
    badge: str
    part: str
    example_file: str
    title: dict[str, str]
    short_title: dict[str, str]
    summary: dict[str, str]
    learning_objectives: tuple[str, ...]
    key_topics: tuple[str, ...]
    youtube_references: tuple[str, ...]


@dataclass(frozen=True)
class BookMeta:
    id: str
    cover_image: str
    cover_width: int
    cover_height: int
    status: str
    date_published: str
    date_modified: str
    audience: dict[str, str]
    title: dict[str, str]
    subtitle: dict[str, str]
    eyebrow: dict[str, str]
    description: dict[str, str]
    aeo_capsule: dict[str, str]
    cover_alt: dict[str, str]
    keywords: dict[str, str]
    parts: tuple[BookPart, ...]


@dataclass(frozen=True)
class BookSection:
    id: str
    heading: str
    paragraphs: tuple[str, ...]
    bullets: tuple[str, ...] = ()
    callout_title: str = ""
    callout_body: str = ""
    code_title: str = ""
    code_snippet: str = ""
    code_output: str = ""


@dataclass(frozen=True)
class BookComparisonTable:
    caption: str
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class BookPitfall:
    title: str
    symptom: str
    root_cause_and_fix: str


@dataclass(frozen=True)
class QuizQuestion:
    question: str
    options: tuple[str, ...]
    answer_index: int
    explanation: str


@dataclass(frozen=True)
class BookFAQ:
    question: str
    answer: str


@dataclass(frozen=True)
class FurtherReading:
    title: str
    url: str
    note: str


@dataclass(frozen=True)
class BookChapterData:
    book_id: str
    chapter_id: str
    locale: str
    status: str
    badge: str
    part_id: str
    title: str
    short_title: str
    summary: str
    aeo_capsule: str
    reading_minutes: int
    lastmod: str
    example_file: str
    keywords: tuple[str, ...]
    learning_objectives: tuple[str, ...]
    sections: tuple[BookSection, ...]
    diagram_caption: str
    diagram_svg: str
    comparison_table: BookComparisonTable
    code_walkthrough: tuple[str, ...]
    pitfalls: tuple[BookPitfall, ...]
    quiz: tuple[QuizQuestion, ...]
    interview_faqs: tuple[BookFAQ, ...]
    further_reading: tuple[FurtherReading, ...]
    code_replacements: tuple[tuple[str, str], ...] = ()
    output_replacements: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class LoadedBook:
    meta: BookMeta
    outlines: tuple[BookChapterOutline, ...]
    outlines_by_id: dict[str, BookChapterOutline]
    published_chapter_ids: tuple[str, ...]
    chapters_by_locale: dict[str, dict[str, BookChapterData]]


_SVG_ALLOWED_TAGS: frozenset[str] = frozenset(
    {
        "svg",
        "rect",
        "circle",
        "ellipse",
        "line",
        "polyline",
        "polygon",
        "path",
        "text",
        "tspan",
        "g",
        "defs",
        "marker",
        "lineargradient",
        "stop",
        "title",
        "desc",
    }
)
_SVG_URI_DANGEROUS_RE = re.compile(
    r"(?:javascript|vbscript|data)\s*:|url\s*\(\s*(?!#[A-Za-z0-9_-]+\s*\))|expression\s*\(",
    re.IGNORECASE,
)


def _xml_local_name(name: str) -> str:
    if "}" in name:
        return name.rsplit("}", 1)[1]
    return name


def validate_svg_safe(svg: str, *, max_elements: int = 80) -> list[str]:
    """Validate inline SVG via XML parsing and strict element/attribute allowlists."""
    errors: list[str] = []
    stripped = svg.strip()
    if not stripped.startswith("<svg") or not stripped.endswith("</svg>"):
        errors.append("diagram_svg must be a single <svg ...>...</svg> element")
        return errors
    if "<!DOCTYPE" in stripped.upper() or "<!ENTITY" in stripped.upper():
        errors.append("diagram_svg must not contain XML DOCTYPE or ENTITY declarations")
        return errors
    try:
        root = ET.fromstring(stripped)
    except ET.ParseError as exc:
        errors.append(f"diagram_svg is not well-formed single-root XML: {exc}")
        return errors

    if _xml_local_name(root.tag).lower() != "svg":
        errors.append("diagram_svg root element must be <svg>")
        return errors

    root_attrs = {_xml_local_name(k): v for k, v in root.attrib.items()}
    if not root_attrs.get("viewBox"):
        errors.append("diagram_svg missing viewBox attribute")
    if root_attrs.get("role") != "img":
        errors.append('diagram_svg missing role="img" attribute')
    if not root_attrs.get("aria-label"):
        errors.append("diagram_svg missing aria-label attribute")

    elem_count = 0
    for elem in root.iter():
        elem_count += 1
        tag = _xml_local_name(elem.tag).lower()
        if tag not in _SVG_ALLOWED_TAGS:
            errors.append(f"diagram_svg contains disallowed element <{tag}>")
        for raw_attr, val in elem.attrib.items():
            attr = _xml_local_name(raw_attr).lower()
            if attr.startswith("on") or attr in ("href", "style"):
                errors.append(f"diagram_svg contains forbidden attribute '{attr}'")
            if _SVG_URI_DANGEROUS_RE.search(val or ""):
                errors.append(f"diagram_svg attribute '{attr}' contains forbidden URI or CSS function")

    if elem_count >= max_elements:
        errors.append(f"diagram_svg element count ({elem_count}) >= {max_elements} budget")
    return errors


def count_prose_from_chapter(ch: BookChapterData, locale_code: str) -> int:
    """Count prose length (CJK chars for zh-TW/zh-CN, English words for en) across substantive text."""
    parts: list[str] = [ch.summary, ch.aeo_capsule]
    parts.extend(ch.learning_objectives)
    for sec in ch.sections:
        parts.append(sec.heading)
        parts.extend(sec.paragraphs)
        parts.extend(sec.bullets)
        if sec.callout_title:
            parts.append(sec.callout_title)
        if sec.callout_body:
            parts.append(sec.callout_body)
    parts.extend(ch.code_walkthrough)
    for pf in ch.pitfalls:
        parts.extend((pf.title, pf.symptom, pf.root_cause_and_fix))
    for q in ch.quiz:
        parts.append(q.question)
        parts.extend(q.options)
        parts.append(q.explanation)
    for faq in ch.interview_faqs:
        parts.extend((faq.question, faq.answer))
    joined = "\n".join(parts)
    if locale_code == "en":
        return len(_EN_WORD_RE.findall(joined))
    return len(_CJK_RE.findall(joined))


def audit_chapter_quality(ch: BookChapterData) -> list[str]:
    """Run mechanical QA gates (prose depth, SVG safety, quiz integrity, locale purity)."""
    issues: list[str] = []
    min_prose = 1200 if ch.locale == "en" else 2500
    prose_len = count_prose_from_chapter(ch, ch.locale)
    if prose_len < min_prose:
        unit = "words" if ch.locale == "en" else "CJK chars"
        issues.append(f"prose length {prose_len} {unit} < {min_prose} minimum")

    issues.extend(validate_svg_safe(ch.diagram_svg))

    if len(ch.pitfalls) < 3:
        issues.append(f"pitfalls count {len(ch.pitfalls)} < 3")
    if len(ch.quiz) < 3:
        issues.append(f"quiz count {len(ch.quiz)} < 3")
    for idx, q in enumerate(ch.quiz):
        if len(q.options) < 3:
            issues.append(f"quiz[{idx}] must have >= 3 options")
        if not (0 <= q.answer_index < len(q.options)):
            issues.append(f"quiz[{idx}] answer_index {q.answer_index} out of range")
    if len(ch.interview_faqs) < 3:
        issues.append(f"interview_faqs count {len(ch.interview_faqs)} < 3")

    # Serialize all text fields (excluding code_replacements keys which intentionally contain zh-TW)
    all_visible = json.dumps(
        {
            "title": ch.title,
            "short_title": ch.short_title,
            "summary": ch.summary,
            "aeo_capsule": ch.aeo_capsule,
            "keywords": ch.keywords,
            "learning_objectives": ch.learning_objectives,
            "sections": [
                {
                    "heading": s.heading,
                    "paragraphs": s.paragraphs,
                    "bullets": s.bullets,
                    "callout_title": s.callout_title,
                    "callout_body": s.callout_body,
                }
                for s in ch.sections
            ],
            "diagram_caption": ch.diagram_caption,
            "diagram_svg": ch.diagram_svg,
            "table": {
                "caption": ch.comparison_table.caption,
                "headers": ch.comparison_table.headers,
                "rows": ch.comparison_table.rows,
            },
            "code_walkthrough": ch.code_walkthrough,
            "pitfalls": [
                (p.title, p.symptom, p.root_cause_and_fix) for p in ch.pitfalls
            ],
            "quiz": [(q.question, q.options, q.explanation) for q in ch.quiz],
            "faqs": [(f.question, f.answer) for f in ch.interview_faqs],
            "further_reading": [(r.title, r.note) for r in ch.further_reading],
        },
        ensure_ascii=False,
    )

    if ch.locale == "en":
        leaks = _CJK_RE.findall(all_visible)
        if leaks:
            issues.append(f"English chapter leaked CJK chars: {leaks[:8]}")
    elif ch.locale == "zh-CN":
        for bad in ZH_CN_BANNED_TERMS:
            if bad in all_visible:
                issues.append(f"zh-CN chapter leaked Taiwan term: {bad!r}")
        trad = sorted({c for c in all_visible if c in ZH_CN_BANNED_TRAD_CHARS})
        if trad:
            issues.append(f"zh-CN chapter leaked Traditional chars: {trad[:10]}")

    return issues


def parse_chapter_json(raw: dict[str, Any]) -> BookChapterData:
    """Parse and validate a single chapter JSON object into a frozen BookChapterData."""
    table_raw = raw["comparison_table"]
    table = BookComparisonTable(
        caption=str(table_raw["caption"]),
        headers=tuple(str(h) for h in table_raw["headers"]),
        rows=tuple(tuple(str(c) for c in row) for row in table_raw["rows"]),
    )
    sections = tuple(
        BookSection(
            id=str(s["id"]),
            heading=str(s["heading"]),
            paragraphs=tuple(str(p) for p in s["paragraphs"]),
            bullets=tuple(str(b) for b in s.get("bullets", ())),
            callout_title=str(s.get("callout_title", "")),
            callout_body=str(s.get("callout_body", "")),
            code_title=str(s.get("code_title", "")),
            code_snippet=str(s.get("code_snippet", "")),
            code_output=str(s.get("code_output", "")),
        )
        for s in raw["sections"]
    )
    pitfalls = tuple(
        BookPitfall(
            title=str(p["title"]),
            symptom=str(p["symptom"]),
            root_cause_and_fix=str(p["root_cause_and_fix"]),
        )
        for p in raw["pitfalls"]
    )
    quiz = tuple(
        QuizQuestion(
            question=str(q["question"]),
            options=tuple(str(o) for o in q["options"]),
            answer_index=int(q["answer_index"]),
            explanation=str(q["explanation"]),
        )
        for q in raw["quiz"]
    )
    faqs = tuple(
        BookFAQ(question=str(f["question"]), answer=str(f["answer"]))
        for f in raw["interview_faqs"]
    )
    further = tuple(
        FurtherReading(title=str(r["title"]), url=str(r["url"]), note=str(r["note"]))
        for r in raw.get("further_reading", ())
    )
    code_rep = tuple((str(pair[0]), str(pair[1])) for pair in raw.get("code_replacements", ()))
    out_rep = tuple((str(pair[0]), str(pair[1])) for pair in raw.get("output_replacements", ()))
    return BookChapterData(
        book_id=str(raw["book_id"]),
        chapter_id=str(raw["chapter_id"]),
        locale=str(raw["locale"]),
        status=str(raw["status"]),
        badge=str(raw["badge"]),
        part_id=str(raw["part_id"]),
        title=str(raw["title"]),
        short_title=str(raw["short_title"]),
        summary=str(raw["summary"]),
        aeo_capsule=str(raw["aeo_capsule"]),
        reading_minutes=int(raw["reading_minutes"]),
        lastmod=str(raw["lastmod"]),
        example_file=str(raw["example_file"]),
        keywords=tuple(str(k) for k in raw["keywords"]),
        learning_objectives=tuple(str(obj) for obj in raw["learning_objectives"]),
        sections=sections,
        diagram_caption=str(raw["diagram_caption"]),
        diagram_svg=str(raw["diagram_svg"]),
        comparison_table=table,
        code_walkthrough=tuple(str(w) for w in raw["code_walkthrough"]),
        pitfalls=pitfalls,
        quiz=quiz,
        interview_faqs=faqs,
        further_reading=further,
        code_replacements=code_rep,
        output_replacements=out_rep,
    )


def load_book(books_dir: Path, book_id: str) -> LoadedBook:
    """
    Load book metadata, outlines, and chapters under strict Trilingual Atomic Publication Gate:
    A chapter is published ONLY when all 3 locale files exist with status == "published".
    If any chapter has status == "published" in some locales but not all 3, raise ValueError.
    """
    book_dir = books_dir / book_id
    meta_raw = json.loads((book_dir / "book.json").read_text(encoding="utf-8"))
    outlines_raw = json.loads((book_dir / "outlines.json").read_text(encoding="utf-8"))

    parts = tuple(
        BookPart(
            id=str(p["id"]),
            title=dict(p["title"]),
            chapters=tuple(str(c) for c in p["chapters"]),
        )
        for p in meta_raw["parts"]
    )
    meta = BookMeta(
        id=str(meta_raw["id"]),
        cover_image=str(meta_raw["cover_image"]),
        cover_width=int(meta_raw["cover_width"]),
        cover_height=int(meta_raw["cover_height"]),
        status=str(meta_raw["status"]),
        date_published=str(meta_raw["date_published"]),
        date_modified=str(meta_raw["date_modified"]),
        audience=dict(meta_raw["audience"]),
        title=dict(meta_raw["title"]),
        subtitle=dict(meta_raw["subtitle"]),
        eyebrow=dict(meta_raw["eyebrow"]),
        description=dict(meta_raw["description"]),
        aeo_capsule=dict(meta_raw["aeo_capsule"]),
        cover_alt=dict(meta_raw["cover_alt"]),
        keywords=dict(meta_raw["keywords"]),
        parts=parts,
    )

    outlines = tuple(
        BookChapterOutline(
            id=str(o["id"]),
            badge=str(o["badge"]),
            part=str(o["part"]),
            example_file=str(o["example_file"]),
            title=dict(o["title"]),
            short_title=dict(o["short_title"]),
            summary=dict(o["summary"]),
            learning_objectives=tuple(str(x) for x in o["learning_objectives"]),
            key_topics=tuple(str(x) for x in o["key_topics"]),
            youtube_references=tuple(str(x) for x in o.get("youtube_references", ())),
        )
        for o in outlines_raw["chapters"]
    )
    outlines_by_id = {o.id: o for o in outlines}

    chapters_by_locale: dict[str, dict[str, BookChapterData]] = {
        loc: {} for loc in SUPPORTED_BOOK_LOCALES
    }
    published_ids: list[str] = []

    for outline in outlines:
        statuses: dict[str, str | None] = {}
        loaded_per_loc: dict[str, BookChapterData] = {}
        for loc in SUPPORTED_BOOK_LOCALES:
            ch_path = book_dir / "chapters" / loc / f"{outline.id}.json"
            if not ch_path.is_file():
                statuses[loc] = None
                continue
            ch_data = parse_chapter_json(json.loads(ch_path.read_text(encoding="utf-8")))
            if ch_data.book_id != book_id or ch_data.chapter_id != outline.id or ch_data.locale != loc:
                raise ValueError(
                    f"Metadata mismatch in {ch_path}: got ({ch_data.book_id}, {ch_data.chapter_id}, {ch_data.locale})"
                )
            statuses[loc] = ch_data.status
            loaded_per_loc[loc] = ch_data

        pub_locales = [loc for loc, st in statuses.items() if st == "published"]
        if 0 < len(pub_locales) < len(SUPPORTED_BOOK_LOCALES):
            raise ValueError(
                f"Trilingual Atomic Publication Gate violation for {book_id}/{outline.id}: "
                f"statuses={statuses}. All 3 locales must be 'published' before shipping."
            )
        if len(pub_locales) == len(SUPPORTED_BOOK_LOCALES):
            published_ids.append(outline.id)
            for loc in SUPPORTED_BOOK_LOCALES:
                chapters_by_locale[loc][outline.id] = loaded_per_loc[loc]

    return LoadedBook(
        meta=meta,
        outlines=outlines,
        outlines_by_id=outlines_by_id,
        published_chapter_ids=tuple(published_ids),
        chapters_by_locale=chapters_by_locale,
    )


def discover_books(books_dir: Path) -> list[LoadedBook]:
    """Discover and load all books under books_dir sorted by directory name."""
    if not books_dir.is_dir():
        return []
    result: list[LoadedBook] = []
    for child in sorted(books_dir.iterdir()):
        if child.is_dir() and (child / "book.json").is_file():
            result.append(load_book(books_dir, child.name))
    return result


GUIDE_ANTISLOP_TERMS: tuple[str, ...] = (
    "在當今快速發展的時代",
    "随着人工智能的蓬勃发展",
    "隨著人工智慧的蓬勃發展",
    "總而言之",
    "总而言之",
    "綜上所述",
    "综上所述",
    "不言而喻",
    "顯而易見",
    "显而易见",
    "毫無疑問",
    "毫无疑問",
    "毫无疑问",
    "揭開神秘面紗",
    "揭开神秘面纱",
    "深度賦能",
    "深度赋能",
    "降本增效",
    "核心速答：",
    "核心速答",
    "一文讀懂",
    "一文读懂",
    "顛覆性變革",
    "颠覆性变革",
    "in today's fast-paced digital era",
    "delve into the mysteries",
    "game-changing revolution",
    "seamless synergy",
)

GUIDE_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
GUIDE_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
YOUTUBE_PLAYLIST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,64}$")
ISO_DURATION_RE = re.compile(r"^PT(?:\d+H)?(?:\d+M)?(?:\d+S)?$")
ISO_DATETIME_TZ_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$")
VALID_GUIDE_STATUSES: frozenset[str] = frozenset({"draft", "published"})
GUIDE_RESERVED_IDS: frozenset[str] = frozenset(
    {
        "main-content",
        "readProgressBar",
        "takeaways",
        "video-lecture",
        "diagram",
        "matrix",
        "roadmap",
        "pitfalls",
        "quiz",
        "faq",
        "companion-tool",
        "further-reading",
        "fbBox",
        "communityQa",
        "privacy",
    }
)
_HTML_TAG_STRIP_RE = re.compile(r"<[^>]+>")


def validate_safe_url(url: str) -> bool:
    """Allow only https://, http://, or site-internal /learn/ URLs with zero whitespace/control chars."""
    if not url or any(ch.isspace() or ord(ch) < 32 for ch in url):
        return False
    lower = url.lower()
    if lower.startswith(("https://", "http://")):
        return len(url) > 8
    return url.startswith("/learn/")


class _AeoCapsuleValidator(HTMLParser):
    _ALLOWED = frozenset({"strong", "code", "em"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t not in self._ALLOWED:
            self.errors.append(f"aeo_capsule contains disallowed tag <{t}>")
            return
        if attrs:
            self.errors.append(f"aeo_capsule tag <{t}> must not carry attributes")
        self.stack.append(t)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.errors.append(f"aeo_capsule does not allow self-closing tag <{tag.lower()}/>")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t not in self._ALLOWED:
            self.errors.append(f"aeo_capsule contains disallowed closing tag </{t}>")
            return
        if not self.stack or self.stack[-1] != t:
            self.errors.append(f"aeo_capsule has mismatched closing tag </{t}>")
            return
        self.stack.pop()

    def handle_comment(self, data: str) -> None:
        self.errors.append("aeo_capsule must not contain HTML comments")

    def handle_decl(self, decl: str) -> None:
        self.errors.append("aeo_capsule must not contain HTML declarations")

    def handle_pi(self, data: str) -> None:
        self.errors.append("aeo_capsule must not contain processing instructions")


def validate_aeo_capsule_safe(capsule: str) -> list[str]:
    """Ensure raw HTML inside aeo_capsule only uses balanced, attribute-free <strong>/<code>/<em>."""
    errors: list[str] = []
    if not capsule.strip():
        return ["aeo_capsule must not be empty"]
    if _SVG_DANGEROUS_RE.search(capsule):
        errors.append("aeo_capsule contains forbidden script, event handler, or javascript: URI")
    parser = _AeoCapsuleValidator()
    parser.feed(capsule)
    parser.close()
    errors.extend(parser.errors)
    if parser.stack:
        errors.append(f"aeo_capsule has unclosed tag(s): {parser.stack}")
    if "<" in _HTML_TAG_STRIP_RE.sub("", capsule):
        errors.append("aeo_capsule contains stray raw '<' character; escape as &lt;")
    return errors


def _validate_iso_date(value: str) -> bool:
    if not GUIDE_DATE_RE.match(value):
        return False
    try:
        _date.fromisoformat(value)
        return True
    except ValueError:
        return False


def _validate_table_structure(label: str, tbl: BookComparisonTable) -> list[str]:
    issues: list[str] = []
    if not tbl.headers:
        issues.append(f"{label} must have at least 1 header column")
        return issues
    if not tbl.rows:
        issues.append(f"{label} must have at least 1 data row")
        return issues
    expected = len(tbl.headers)
    for idx, row in enumerate(tbl.rows):
        if len(row) != expected:
            issues.append(f"{label}.rows[{idx}] has {len(row)} cols != {expected} headers")
    return issues


@dataclass(frozen=True)
class GuideVideoEmbed:
    video_id: str
    title: str
    description: str
    upload_date: str
    duration: str
    in_language: str = "zh-Hant"
    playlist_id: str = ""
    heading: str = ""
    intro: str = ""
    watch_label: str = ""
    playlist_label: str = ""


@dataclass(frozen=True)
class GuideSoftwareTool:
    name: str
    description: str
    code_repository: str
    programming_language: str = "Python"
    license_url: str = "https://opensource.org/licenses/MIT"
    version: str = "0.1.0"
    install_command: str = ""
    heading: str = ""
    cta_label: str = ""


@dataclass(frozen=True)
class GuideData:
    slug: str
    locale: str
    status: str
    badge: str
    category_label: str
    seo_title: str
    title: str
    short_title: str
    description: str
    summary: str
    aeo_capsule: str
    date_published: str
    date_modified: str
    reading_minutes: int
    audience: str
    keywords: tuple[str, ...]
    takeaways: tuple[str, ...]
    sections: tuple[BookSection, ...]
    diagram_caption: str
    diagram_svg: str
    comparison_table: BookComparisonTable
    roadmap_table: BookComparisonTable
    pitfalls: tuple[BookPitfall, ...]
    quiz: tuple[QuizQuestion, ...]
    faqs: tuple[BookFAQ, ...]
    further_reading: tuple[FurtherReading, ...]
    og_image: str = ""
    quiz_intro: str = ""
    section_headings: dict[str, str] = field(default_factory=dict)
    nav_labels: dict[str, str] = field(default_factory=dict)
    youtube_video: GuideVideoEmbed | None = None
    software_tool: GuideSoftwareTool | None = None


@dataclass(frozen=True)
class LoadedGuide:
    slug: str
    editions: dict[str, GuideData]


def _parse_table(table_raw: dict[str, Any]) -> BookComparisonTable:
    return BookComparisonTable(
        caption=str(table_raw["caption"]),
        headers=tuple(str(h) for h in table_raw["headers"]),
        rows=tuple(tuple(str(c) for c in row) for row in table_raw["rows"]),
    )


def parse_guide_json(raw: dict[str, Any]) -> GuideData:
    """Parse a standalone trilingual AI guide JSON into a frozen GuideData."""
    sections = tuple(
        BookSection(
            id=str(s["id"]),
            heading=str(s["heading"]),
            paragraphs=tuple(str(p) for p in s["paragraphs"]),
            bullets=tuple(str(b) for b in s.get("bullets", ())),
            callout_title=str(s.get("callout_title", "")),
            callout_body=str(s.get("callout_body", "")),
            code_title=str(s.get("code_title", "")),
            code_snippet=str(s.get("code_snippet", "")),
            code_output=str(s.get("code_output", "")),
        )
        for s in raw["sections"]
    )
    pitfalls = tuple(
        BookPitfall(
            title=str(p["title"]),
            symptom=str(p["symptom"]),
            root_cause_and_fix=str(p["root_cause_and_fix"]),
        )
        for p in raw["pitfalls"]
    )
    quiz = tuple(
        QuizQuestion(
            question=str(q["question"]),
            options=tuple(str(o) for o in q["options"]),
            answer_index=int(q["answer_index"]),
            explanation=str(q["explanation"]),
        )
        for q in raw["quiz"]
    )
    faqs = tuple(
        BookFAQ(question=str(f["question"]), answer=str(f["answer"]))
        for f in raw["faqs"]
    )
    further = tuple(
        FurtherReading(title=str(r["title"]), url=str(r["url"]), note=str(r["note"]))
        for r in raw.get("further_reading", ())
    )
    raw_headings = raw.get("section_headings") or {}
    raw_navs = raw.get("nav_labels") or {}
    raw_vid = raw.get("youtube_video")
    yt_video = (
        GuideVideoEmbed(
            video_id=str(raw_vid["video_id"]),
            title=str(raw_vid["title"]),
            description=str(raw_vid["description"]),
            upload_date=str(raw_vid["upload_date"]),
            duration=str(raw_vid["duration"]),
            in_language=str(raw_vid.get("in_language", "zh-Hant")),
            playlist_id=str(raw_vid.get("playlist_id", "")),
            heading=str(raw_vid.get("heading", "")),
            intro=str(raw_vid.get("intro", "")),
            watch_label=str(raw_vid.get("watch_label", "")),
            playlist_label=str(raw_vid.get("playlist_label", "")),
        )
        if isinstance(raw_vid, dict)
        else None
    )
    raw_sw = raw.get("software_tool")
    sw_tool = (
        GuideSoftwareTool(
            name=str(raw_sw["name"]),
            description=str(raw_sw["description"]),
            code_repository=str(raw_sw["code_repository"]),
            programming_language=str(raw_sw.get("programming_language", "Python")),
            license_url=str(raw_sw.get("license_url", "https://opensource.org/licenses/MIT")),
            version=str(raw_sw.get("version", "0.1.0")),
            install_command=str(raw_sw.get("install_command", "")),
            heading=str(raw_sw.get("heading", "")),
            cta_label=str(raw_sw.get("cta_label", "")),
        )
        if isinstance(raw_sw, dict)
        else None
    )
    return GuideData(
        slug=str(raw["slug"]),
        locale=str(raw["locale"]),
        status=str(raw["status"]),
        badge=str(raw["badge"]),
        category_label=str(raw["category_label"]),
        seo_title=str(raw["seo_title"]),
        title=str(raw["title"]),
        short_title=str(raw["short_title"]),
        description=str(raw["description"]),
        summary=str(raw["summary"]),
        aeo_capsule=str(raw["aeo_capsule"]),
        date_published=str(raw["date_published"]),
        date_modified=str(raw["date_modified"]),
        reading_minutes=int(raw["reading_minutes"]),
        audience=str(raw["audience"]),
        keywords=tuple(str(k) for k in raw["keywords"]),
        takeaways=tuple(str(t) for t in raw["takeaways"]),
        sections=sections,
        diagram_caption=str(raw["diagram_caption"]),
        diagram_svg=str(raw["diagram_svg"]),
        comparison_table=_parse_table(raw["comparison_table"]),
        roadmap_table=_parse_table(raw["roadmap_table"]),
        pitfalls=pitfalls,
        quiz=quiz,
        faqs=faqs,
        further_reading=further,
        og_image=str(raw.get("og_image", "")),
        quiz_intro=str(raw.get("quiz_intro", "")),
        section_headings={str(k): str(v) for k, v in raw_headings.items()},
        nav_labels={str(k): str(v) for k, v in raw_navs.items()},
        youtube_video=yt_video,
        software_tool=sw_tool,
    )


def count_prose_from_guide(guide: GuideData) -> int:
    """Count substantive prose length (CJK chars for zh-TW/zh-CN, English words for en)."""
    parts: list[str] = [guide.summary, _HTML_TAG_STRIP_RE.sub(" ", guide.aeo_capsule)]
    parts.extend(guide.takeaways)
    for sec in guide.sections:
        parts.append(sec.heading)
        parts.extend(sec.paragraphs)
        parts.extend(sec.bullets)
        if sec.callout_title:
            parts.append(sec.callout_title)
        if sec.callout_body:
            parts.append(sec.callout_body)
    for pf in guide.pitfalls:
        parts.extend((pf.title, pf.symptom, pf.root_cause_and_fix))
    for q in guide.quiz:
        parts.append(q.question)
        parts.extend(q.options)
        parts.append(q.explanation)
    for faq in guide.faqs:
        parts.extend((faq.question, faq.answer))
    joined = "\n".join(parts)
    if guide.locale == "en":
        return len(_EN_WORD_RE.findall(joined))
    return len(_CJK_RE.findall(joined))


def audit_guide_quality(guide: GuideData) -> list[str]:
    """Run mechanical QA gates for standalone trilingual AI guides."""
    issues: list[str] = []
    if not GUIDE_SLUG_RE.match(guide.slug):
        issues.append(f"invalid guide slug format: {guide.slug!r}")
    if guide.status not in VALID_GUIDE_STATUSES:
        issues.append(f"invalid guide status: {guide.status!r} (expected one of {sorted(VALID_GUIDE_STATUSES)})")
    if not _validate_iso_date(guide.date_published):
        issues.append(f"invalid date_published: {guide.date_published!r}")
    if not _validate_iso_date(guide.date_modified):
        issues.append(f"invalid date_modified: {guide.date_modified!r}")
    elif _validate_iso_date(guide.date_published) and guide.date_modified < guide.date_published:
        issues.append(f"date_modified ({guide.date_modified}) < date_published ({guide.date_published})")
    if guide.og_image and (not guide.og_image.startswith("/") or guide.og_image.lower().endswith(".svg")):
        issues.append(f"og_image must be root-relative raster asset (no .svg): {guide.og_image!r}")

    min_prose = 1200 if guide.locale == "en" else 2500
    prose_len = count_prose_from_guide(guide)
    if prose_len < min_prose:
        unit = "words" if guide.locale == "en" else "CJK chars"
        issues.append(f"prose length {prose_len} {unit} < {min_prose} minimum")

    max_title = 60 if guide.locale == "en" else 36
    if len(guide.seo_title) > max_title:
        issues.append(f"seo_title length {len(guide.seo_title)} > {max_title} SERP cap")
    max_desc = 155 if guide.locale == "en" else 120
    if len(guide.description) > max_desc:
        issues.append(f"description length {len(guide.description)} > {max_desc} SERP cap")

    issues.extend(validate_aeo_capsule_safe(guide.aeo_capsule))
    issues.extend(validate_svg_safe(guide.diagram_svg))
    issues.extend(_validate_table_structure("comparison_table", guide.comparison_table))
    issues.extend(_validate_table_structure("roadmap_table", guide.roadmap_table))

    if not guide.sections:
        issues.append("sections must not be empty")
    seen_sec_ids: set[str] = set()
    for sec in guide.sections:
        if not sec.id or not GUIDE_SLUG_RE.match(sec.id):
            issues.append(f"invalid section id: {sec.id!r}")
        if sec.id in GUIDE_RESERVED_IDS:
            issues.append(f"section id {sec.id!r} collides with reserved page anchor")
        if sec.id in seen_sec_ids:
            issues.append(f"duplicate section id: {sec.id!r}")
        seen_sec_ids.add(sec.id)

    for idx, fr in enumerate(guide.further_reading):
        if not validate_safe_url(fr.url):
            issues.append(f"further_reading[{idx}] has unsafe or invalid URL: {fr.url!r}")

    if len(guide.pitfalls) < 3:
        issues.append(f"pitfalls count {len(guide.pitfalls)} < 3")
    if len(guide.quiz) < 3:
        issues.append(f"quiz count {len(guide.quiz)} < 3")
    for idx, q in enumerate(guide.quiz):
        if len(q.options) < 3:
            issues.append(f"quiz[{idx}] must have >= 3 options")
        if not (0 <= q.answer_index < len(q.options)):
            issues.append(f"quiz[{idx}] answer_index {q.answer_index} out of range")
    if len(guide.faqs) < 3:
        issues.append(f"faqs count {len(guide.faqs)} < 3")

    if guide.youtube_video is not None:
        yv = guide.youtube_video
        if not YOUTUBE_VIDEO_ID_RE.match(yv.video_id):
            issues.append(f"invalid youtube_video.video_id: {yv.video_id!r}")
        if not yv.title.strip() or not yv.description.strip():
            issues.append("youtube_video title and description must not be empty")
        if not ISO_DATETIME_TZ_RE.match(yv.upload_date):
            issues.append(f"invalid youtube_video.upload_date: {yv.upload_date!r}")
        if yv.duration == "PT" or not ISO_DURATION_RE.match(yv.duration):
            issues.append(f"invalid youtube_video.duration: {yv.duration!r}")
        if yv.playlist_id and not YOUTUBE_PLAYLIST_ID_RE.match(yv.playlist_id):
            issues.append(f"invalid youtube_video.playlist_id: {yv.playlist_id!r}")

    if guide.software_tool is not None:
        st = guide.software_tool
        if not st.name.strip() or not st.description.strip():
            issues.append("software_tool name and description must not be empty")
        if not st.heading.strip() or not st.cta_label.strip():
            issues.append("software_tool heading and cta_label must not be empty")
        if not st.code_repository.lower().startswith("https://") or not validate_safe_url(st.code_repository):
            issues.append(f"software_tool.code_repository must be valid https:// URL: {st.code_repository!r}")
        if not st.license_url.lower().startswith("https://") or not validate_safe_url(st.license_url):
            issues.append(f"software_tool.license_url must be valid https:// URL: {st.license_url!r}")

    all_visible = json.dumps(
        {
            "badge": guide.badge,
            "category_label": guide.category_label,
            "seo_title": guide.seo_title,
            "title": guide.title,
            "short_title": guide.short_title,
            "description": guide.description,
            "summary": guide.summary,
            "aeo_capsule": guide.aeo_capsule,
            "audience": guide.audience,
            "keywords": guide.keywords,
            "takeaways": guide.takeaways,
            "quiz_intro": guide.quiz_intro,
            "section_headings": guide.section_headings,
            "nav_labels": guide.nav_labels,
            "sections": [
                (s.heading, s.paragraphs, s.bullets, s.callout_title, s.callout_body)
                for s in guide.sections
            ],
            "diagram_caption": guide.diagram_caption,
            "diagram_svg": guide.diagram_svg,
            "comparison_table": (
                guide.comparison_table.caption,
                guide.comparison_table.headers,
                guide.comparison_table.rows,
            ),
            "roadmap_table": (
                guide.roadmap_table.caption,
                guide.roadmap_table.headers,
                guide.roadmap_table.rows,
            ),
            "pitfalls": [(p.title, p.symptom, p.root_cause_and_fix) for p in guide.pitfalls],
            "quiz": [(q.question, q.options, q.explanation) for q in guide.quiz],
            "faqs": [(f.question, f.answer) for f in guide.faqs],
            "further_reading": [(r.title, r.note) for r in guide.further_reading],
            "youtube_video": (
                (
                    guide.youtube_video.title,
                    guide.youtube_video.description,
                    guide.youtube_video.heading,
                    guide.youtube_video.intro,
                    guide.youtube_video.watch_label,
                    guide.youtube_video.playlist_label,
                )
                if guide.youtube_video is not None
                else ()
            ),
            "software_tool": (
                (
                    guide.software_tool.name,
                    guide.software_tool.description,
                    guide.software_tool.programming_language,
                    guide.software_tool.version,
                    guide.software_tool.install_command,
                    guide.software_tool.heading,
                    guide.software_tool.cta_label,
                )
                if guide.software_tool is not None
                else ()
            ),
        },
        ensure_ascii=False,
    )

    all_visible_lower = all_visible.lower()
    for slop in GUIDE_ANTISLOP_TERMS:
        if slop.lower() in all_visible_lower:
            issues.append(f"guide contains banned anti-slop phrase: {slop!r}")

    if guide.locale == "en":
        leaks = _CJK_RE.findall(all_visible)
        if leaks:
            issues.append(f"English guide leaked CJK chars: {leaks[:8]}")
    elif guide.locale == "zh-CN":
        for bad in ZH_CN_BANNED_TERMS:
            if bad in all_visible:
                issues.append(f"zh-CN guide leaked Taiwan term: {bad!r}")
        trad = sorted({c for c in all_visible if c in ZH_CN_BANNED_TRAD_CHARS})
        if trad:
            issues.append(f"zh-CN guide leaked Traditional chars: {trad[:10]}")

    return issues


def load_guide(guides_dir: Path, slug: str) -> LoadedGuide | None:
    """Load a trilingual guide under strict Trilingual Atomic Publication Gate."""
    if not GUIDE_SLUG_RE.match(slug):
        raise ValueError(f"Invalid guide directory slug: {slug!r}")
    gdir = guides_dir / slug
    editions: dict[str, GuideData] = {}
    statuses: dict[str, str | None] = {}
    for loc in SUPPORTED_BOOK_LOCALES:
        gpath = gdir / f"{loc}.json"
        if not gpath.is_file():
            statuses[loc] = None
            continue
        gd = parse_guide_json(json.loads(gpath.read_text(encoding="utf-8")))
        if gd.slug != slug or gd.locale != loc:
            raise ValueError(f"Guide metadata mismatch in {gpath}: got ({gd.slug}, {gd.locale})")
        if gd.status not in VALID_GUIDE_STATUSES:
            raise ValueError(f"Invalid guide status in {gpath}: {gd.status!r}")
        statuses[loc] = gd.status
        editions[loc] = gd

    pub_locales = [loc for loc, st in statuses.items() if st == "published"]
    if 0 < len(pub_locales) < len(SUPPORTED_BOOK_LOCALES):
        raise ValueError(
            f"Trilingual Atomic Publication Gate violation for guide/{slug}: "
            f"statuses={statuses}. All 3 locales must be 'published' before shipping."
        )
    if len(pub_locales) != len(SUPPORTED_BOOK_LOCALES):
        return None
    pub_dates = {editions[loc].date_published for loc in SUPPORTED_BOOK_LOCALES}
    if len(pub_dates) != 1:
        raise ValueError(
            f"Trilingual date_published mismatch for guide/{slug}: "
            f"{ {loc: editions[loc].date_published for loc in SUPPORTED_BOOK_LOCALES} }"
        )
    for loc in SUPPORTED_BOOK_LOCALES:
        qa_issues = audit_guide_quality(editions[loc])
        if qa_issues:
            raise ValueError(f"Guide QA failed for {slug}/{loc}: {qa_issues}")
    return LoadedGuide(slug=slug, editions=editions)


def discover_guides(guides_dir: Path) -> list[LoadedGuide]:
    """Discover and load all published trilingual guides sorted newest-first by date_published."""
    if not guides_dir.is_dir():
        return []
    result: list[LoadedGuide] = []
    for child in sorted(guides_dir.iterdir()):
        if child.is_dir() and any(child.glob("*.json")):
            loaded = load_guide(guides_dir, child.name)
            if loaded is not None:
                result.append(loaded)
    result.sort(key=lambda g: (g.editions["zh-TW"].date_published, g.slug), reverse=True)
    return result


# ---------------------------------------------------------------------------
# AI Workbench Tracks (`tracks/<track_id>/track.json` + `playbooks/<slug>/`)
# ---------------------------------------------------------------------------

TRACK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
RESERVED_TRACK_IDS: frozenset[str] = frozenset({"books", "guides", "assets", "zh-cn", "en"})
ZH_TW_BANNED_MAINLAND_TERMS: tuple[str, ...] = (
    "内存", "內存", "线程池", "線程池", "异步", "異步", "简历", "簡歷",
    "代码", "代碼", "并发", "数组", "链表", "鏈表", "缓存", "緩存",
    "视频", "視頻", "默认", "默認", "调用", "調用", "响应", "響應",
    "创建", "創建", "信息", "文件夹", "仓库", "倉庫",
)
_ZH_TW_STANDALONE_SUANFA_RE = re.compile(r"(?<!演)算法")
_ZH_TW_SHUZU_RE = re.compile(r"(?<!計)數組")


@dataclass(frozen=True)
class TrackPillar:
    step: str
    title: str
    subtitle: str
    description: str
    safety_note: str


@dataclass(frozen=True)
class TrackPromptCard:
    id: str
    badge: str
    title: str
    prompt: str
    expected_outcome: str


@dataclass(frozen=True)
class TrackSkillSpec:
    name: str
    version: str
    programming_language: str
    license_url: str
    repo_url: str
    summary: str
    install_prompts: tuple[tuple[str, str], ...]
    safety_diff_summary: str
    safety_diff_points: tuple[str, ...]


@dataclass(frozen=True)
class TrackHubEdition:
    track_id: str
    locale: str
    status: str
    badge: str
    seo_title: str
    title: str
    short_title: str
    description: str
    subtitle: str
    aeo_capsule: str
    date_published: str
    date_modified: str
    audience: str
    keywords: tuple[str, ...]
    pillars: tuple[TrackPillar, ...]
    prompt_cards: tuple[TrackPromptCard, ...]
    skill: TrackSkillSpec
    faqs: tuple[BookFAQ, ...]
    next_tracks_note: str


@dataclass(frozen=True)
class LoadedTrack:
    track_id: str
    hub_editions: dict[str, TrackHubEdition]
    playbooks: tuple[LoadedGuide, ...]


def parse_track_hub_json(track_id: str, locale: str, raw: dict[str, Any]) -> TrackHubEdition:
    """Parse one locale edition inside `tracks/<track_id>/track.json`."""
    pillars = tuple(
        TrackPillar(
            step=str(p["step"]),
            title=str(p["title"]),
            subtitle=str(p["subtitle"]),
            description=str(p["description"]),
            safety_note=str(p["safety_note"]),
        )
        for p in raw["pillars"]
    )
    prompt_cards = tuple(
        TrackPromptCard(
            id=str(c["id"]),
            badge=str(c["badge"]),
            title=str(c["title"]),
            prompt=str(c["prompt"]),
            expected_outcome=str(c["expected_outcome"]),
        )
        for c in raw["prompt_cards"]
    )
    sk = raw["skill"]
    install_prompts = tuple(
        (str(item["platform"]), str(item["prompt"]))
        for item in sk["install_prompts"]
    )
    skill = TrackSkillSpec(
        name=str(sk["name"]),
        version=str(sk["version"]),
        programming_language=str(sk["programming_language"]),
        license_url=str(sk["license_url"]),
        repo_url=str(sk["repo_url"]),
        summary=str(sk["summary"]),
        install_prompts=install_prompts,
        safety_diff_summary=str(sk["safety_diff_summary"]),
        safety_diff_points=tuple(str(pt) for pt in sk["safety_diff_points"]),
    )
    faqs = tuple(
        BookFAQ(question=str(f["question"]), answer=str(f["answer"]))
        for f in raw["faqs"]
    )
    return TrackHubEdition(
        track_id=track_id,
        locale=locale,
        status=str(raw["status"]),
        badge=str(raw["badge"]),
        seo_title=str(raw["seo_title"]),
        title=str(raw["title"]),
        short_title=str(raw["short_title"]),
        description=str(raw["description"]),
        subtitle=str(raw["subtitle"]),
        aeo_capsule=str(raw["aeo_capsule"]),
        date_published=str(raw["date_published"]),
        date_modified=str(raw["date_modified"]),
        audience=str(raw["audience"]),
        keywords=tuple(str(k) for k in raw["keywords"]),
        pillars=pillars,
        prompt_cards=prompt_cards,
        skill=skill,
        faqs=faqs,
        next_tracks_note=str(raw.get("next_tracks_note", "")),
    )


def audit_track_hub_quality(ed: TrackHubEdition) -> list[str]:
    """Run mechanical SEO, security, anti-slop, and lexical-purity QA on a Track Hub edition."""
    issues: list[str] = []
    if not TRACK_ID_RE.match(ed.track_id) or ed.track_id in RESERVED_TRACK_IDS:
        issues.append(f"invalid or reserved track_id: {ed.track_id!r}")
    if ed.status not in VALID_GUIDE_STATUSES:
        issues.append(f"invalid track status: {ed.status!r}")
    if not _validate_iso_date(ed.date_published):
        issues.append(f"invalid date_published: {ed.date_published!r}")
    if not _validate_iso_date(ed.date_modified):
        issues.append(f"invalid date_modified: {ed.date_modified!r}")
    elif _validate_iso_date(ed.date_published) and ed.date_modified < ed.date_published:
        issues.append(f"date_modified ({ed.date_modified}) < date_published ({ed.date_published})")

    max_title = 60 if ed.locale == "en" else 36
    if len(ed.seo_title) > max_title:
        issues.append(f"seo_title length {len(ed.seo_title)} > {max_title} SERP cap")
    max_desc = 155 if ed.locale == "en" else 120
    if len(ed.description) > max_desc:
        issues.append(f"description length {len(ed.description)} > {max_desc} SERP cap")

    issues.extend(validate_aeo_capsule_safe(ed.aeo_capsule))

    if len(ed.pillars) < 3:
        issues.append(f"pillars count {len(ed.pillars)} < 3")
    if len(ed.prompt_cards) < 4:
        issues.append(f"prompt_cards count {len(ed.prompt_cards)} < 4")
    if len(ed.faqs) < 3:
        issues.append(f"faqs count {len(ed.faqs)} < 3")

    seen_card_ids: set[str] = set()
    for card in ed.prompt_cards:
        if not GUIDE_SLUG_RE.match(card.id):
            issues.append(f"invalid prompt card id: {card.id!r}")
        if card.id in seen_card_ids:
            issues.append(f"duplicate prompt card id: {card.id!r}")
        seen_card_ids.add(card.id)
        if not card.prompt.strip() or not card.title.strip():
            issues.append(f"prompt card {card.id!r} missing title or prompt")

    sk = ed.skill
    if not sk.name.strip() or not sk.summary.strip():
        issues.append("skill name and summary must not be empty")
    if not sk.repo_url.lower().startswith("https://") or not validate_safe_url(sk.repo_url):
        issues.append(f"skill.repo_url must be valid https:// URL: {sk.repo_url!r}")
    if not sk.license_url.lower().startswith("https://") or not validate_safe_url(sk.license_url):
        issues.append(f"skill.license_url must be valid https:// URL: {sk.license_url!r}")
    if len(sk.install_prompts) < 1:
        issues.append("skill.install_prompts must not be empty")

    all_visible = json.dumps(
        {
            "badge": ed.badge,
            "seo_title": ed.seo_title,
            "title": ed.title,
            "short_title": ed.short_title,
            "description": ed.description,
            "subtitle": ed.subtitle,
            "aeo_capsule": ed.aeo_capsule,
            "audience": ed.audience,
            "keywords": ed.keywords,
            "pillars": [(p.step, p.title, p.subtitle, p.description, p.safety_note) for p in ed.pillars],
            "prompt_cards": [(c.badge, c.title, c.prompt, c.expected_outcome) for c in ed.prompt_cards],
            "skill": (
                sk.name,
                sk.version,
                sk.programming_language,
                sk.summary,
                sk.install_prompts,
                sk.safety_diff_summary,
                sk.safety_diff_points,
            ),
            "faqs": [(f.question, f.answer) for f in ed.faqs],
            "next_tracks_note": ed.next_tracks_note,
        },
        ensure_ascii=False,
    )
    all_visible_lower = all_visible.lower()
    for slop in GUIDE_ANTISLOP_TERMS:
        if slop.lower() in all_visible_lower:
            issues.append(f"track hub contains banned anti-slop phrase: {slop!r}")

    if ed.locale == "en":
        leaks = _CJK_RE.findall(all_visible)
        if leaks:
            issues.append(f"English track hub leaked CJK chars: {leaks[:8]}")
    elif ed.locale == "zh-CN":
        for bad in ZH_CN_BANNED_TERMS:
            if bad in all_visible:
                issues.append(f"zh-CN track hub leaked Taiwan term: {bad!r}")
        trad = sorted({c for c in all_visible if c in ZH_CN_BANNED_TRAD_CHARS})
        if trad:
            issues.append(f"zh-CN track hub leaked Traditional chars: {trad[:10]}")
    elif ed.locale == "zh-TW":
        for bad in ZH_TW_BANNED_MAINLAND_TERMS:
            if bad in all_visible:
                issues.append(f"zh-TW track hub leaked Mainland term: {bad!r}")
        if _ZH_TW_STANDALONE_SUANFA_RE.search(all_visible):
            issues.append("zh-TW track hub leaked standalone '算法'")
        if _ZH_TW_SHUZU_RE.search(all_visible):
            issues.append("zh-TW track hub leaked Mainland '數組'")

    return issues


def load_track(tracks_dir: Path, track_id: str) -> LoadedTrack | None:
    """Load one trilingual AI Workbench Track and its published playbooks atomically."""
    if not TRACK_ID_RE.match(track_id) or track_id in RESERVED_TRACK_IDS:
        raise ValueError(f"Invalid or reserved track directory id: {track_id!r}")
    tpath = tracks_dir / track_id / "track.json"
    if not tpath.is_file():
        return None
    raw = json.loads(tpath.read_text(encoding="utf-8"))
    if raw.get("track_id") != track_id:
        raise ValueError(f"Track id mismatch in {tpath}: expected {track_id!r}, got {raw.get('track_id')!r}")
    editions_raw = raw.get("editions")
    if not isinstance(editions_raw, dict):
        raise ValueError(f"Missing 'editions' mapping in {tpath}")

    editions: dict[str, TrackHubEdition] = {}
    statuses: dict[str, str | None] = {}
    for loc in SUPPORTED_BOOK_LOCALES:
        if loc not in editions_raw:
            statuses[loc] = None
            continue
        ed = parse_track_hub_json(track_id, loc, editions_raw[loc])
        statuses[loc] = ed.status
        editions[loc] = ed

    pub_locales = [loc for loc, st in statuses.items() if st == "published"]
    if 0 < len(pub_locales) < len(SUPPORTED_BOOK_LOCALES):
        raise ValueError(
            f"Trilingual Atomic Publication Gate violation for track/{track_id}: statuses={statuses}"
        )
    if len(pub_locales) != len(SUPPORTED_BOOK_LOCALES):
        return None

    pub_dates = {editions[loc].date_published for loc in SUPPORTED_BOOK_LOCALES}
    if len(pub_dates) != 1:
        raise ValueError(
            f"Trilingual date_published mismatch for track/{track_id}: "
            f"{ {loc: editions[loc].date_published for loc in SUPPORTED_BOOK_LOCALES} }"
        )
    for loc in SUPPORTED_BOOK_LOCALES:
        qa_issues = audit_track_hub_quality(editions[loc])
        if qa_issues:
            raise ValueError(f"Track hub QA failed for {track_id}/{loc}: {qa_issues}")

    playbooks = tuple(discover_guides(tracks_dir / track_id / "playbooks"))
    return LoadedTrack(track_id=track_id, hub_editions=editions, playbooks=playbooks)


def discover_tracks(tracks_dir: Path) -> list[LoadedTrack]:
    """Discover and load all published trilingual AI Workbench Tracks sorted newest-first."""
    if not tracks_dir.is_dir():
        return []
    result: list[LoadedTrack] = []
    for child in sorted(tracks_dir.iterdir()):
        if child.is_dir() and (child / "track.json").is_file():
            loaded = load_track(tracks_dir, child.name)
            if loaded is not None:
                result.append(loaded)
    result.sort(key=lambda t: (t.hub_editions["zh-TW"].date_published, t.track_id), reverse=True)
    return result
