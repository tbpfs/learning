# 紫楓 AI 實戰教學網轉型與三語攻略架構技術設計書

> **文件狀態**：✅ Goldfish-Resolved（已完成 EGM Stages 5–9 零上下文金魚審查，5 🔴 Blocker / 6 🟡 Major / 5 🟢 Nit 全數落地修訂）  
> **目標系統**：`tbpfs/learning`（建置輸出 `_site/`，永久 301 收斂並鏡像部署至 `https://ai-purplemaple.com/learn/`）  
> **設計日期**：2026-12-03  
> **變更分級**：Tier A（既有出版站首頁定位升級 ＋ 新增可擴充三語 `guides/` 內容模型 ＋ 主站合併 Sitemap 同步）

---

## 1. Overview, Problem Statement & Goals / Non-Goals

### 1.1 背景與問題陳述
`https://ai-purplemaple.com/learn/`（底層倉庫 `tbpfs/learning`）原以 2020 年 IT 鐵人賽「Python 3.12 資料結構與演算法（7 章）」為首頁門面，後續雖於 `books/ai-engineering/` 完成全 10 章《AI 工程師實戰聖經》及 Google Colab 練習本，但存在兩大結構瓶頸：
1. **首頁定位滯後**：三語首頁 `<title>`、`<h1>`、Hero CTA 與首屏下方 7 格舊 Python 章節導覽（`<nav class="toc">`）仍將流量與爬蟲權重集中於傳統演算法，無法承接「紫楓教學網主打 AI」的新定位與高時效 AI 認證／實戰流量。
2. **缺乏輕量可擴充的「專題攻略（Guides）」內容管線**：既有 `books/<book_id>/` 模型強制綁定 4 篇 × 10 章長篇專書與每章獨立 Python 範例檔（`example_file`），不適合發布具高時效性、單頁完整涵蓋考綱對照、排程矩陣、原生圖解與多科模擬自測的 AI 專題（例如首發主題《2026 一個月集齊 Claude 五張官方證照攻略》，涵蓋 2026/12/07 改版差異與 `CCAO-F`／`CCDV-F`／`CCAR-F`／`CCAR-P`／`CCDV-P` 五科）。

### 1.2 核心目標（Goals）
- **G1｜真正可擴充的三語攻略內容模型（`guides/<slug>/`）**：嚴格分離「平台共用 UI 預設文案」與「單篇專題標題／導覽覆寫」，在 `book_models.py` 建立零外部依賴資料契約、三語原子發布閘門與完整輸出安全白名單。
- **G2｜首發打頭陣專題上線**：推出三語《2026 一個月集齊 Claude 五張官方證照攻略》（`/learn/guides/claude-certifications-30-day-guide.html` 及 `/zh-cn/`、`/en/`），涵蓋資格真相、2026/12/07 改版差異、五科考綱與難度矩陣、30 天四週排程、原生安全 SVG 路線圖、4 大考場避雷、5 題跨科本機互動自測、5 題 `FAQPage` 與非合作夥伴替代路徑。
- **G3｜零傷既有 SEO 的首頁 AI 主打升級與安全降級**：更新三語首頁 Hero（動態綁定 `guides[0]`，無攻略時自動升格 `cta_ai_book` 為唯一 `.btn-primary`）、置頂 `#ai-guides`、`Course` JSON-LD `hasPart` 與 `breadcrumb_home_name`；將 Python 7 章 `<nav class="toc">` 下移至 `#python-dsa-fundamentals` 正下方，完整保留既有 7 章與 Book 1 全 10 章 URL 與歷史 `lastmod` 日期（不刷舊文日期），且無攻略時零 404 斷鏈。
- **G4｜雙倉庫順序防競態與全生態閉環**：全站頁數由 57 頁擴展至 60 頁，明定「先部署主站 `portfolio` 確認 HTTP 200 ➔ 再推送 `learning` 觸發 GitHub Pages／IndexNow」順序，同步三語 RSS、合併 `sitemap.xml`、`llms*.txt` 與 `projects.json`。

### 1.3 非目標（Non-Goals）
- **NG1**：不更換既有紫楓出版社 Read 模式視覺設計系統或引入第三方前端框架／CJK 網路字體。
- **NG2**：不建立後端動態留言區或公開 UGC；攻略頁五科互動自測純於瀏覽器本機執行，滿意度按鈕採 `data-fb-mode="local"` 寫入 `localStorage`（並於點擊新票時觸發匿名 GA4 `chapter_feedback` 統計事件，同票連點自動去重）。
- **NG3**：不冒充作者本人親考或照搬網路社群短文；所有考綱、定價、改版日期與重考規定皆依官方公開規格撰寫，並標註社群實戰參考屬性與非贊助聲明。

---

## 2. Technical Plan (Data Model, Component Boundaries, Contracts & Signatures)

### 2.1 高層架構、安全邊界與雙倉上線時序（Mermaid）

```mermaid
flowchart LR
  GJSON["guides/<slug>/{zh-TW,zh-CN,en}.json"] --> LOADER["book_models.discover_guides()"]
  LOADER --> GATE{"三語原子發布＋\naudit_guide_quality()\n(XML白名單SVG/HTMLParser AEO/URL協定)"}
  GATE -- 失敗 --> FAIL["Raise ValueError\n阻斷建置與 CI"]
  GATE -- 通過 --> BUILD["build_site.py build_site()\n(先清舊 guides/ 防孤兒檔)"]
  BOOKS["books/ai-engineering/*"] --> BUILD
  DSA["chapter_content.py + examples/"] --> BUILD
  BUILD --> SITE["_site/ (60 HTML + 3 RSS + sitemap + llms*)"]
  SITE --> SYNC["sync_to_portfolio()\n(強制目標名為 'learn' 防呆)"]
  SYNC --> PORT["portfolio/learn/"]
  PORT --> ART["scripts/build_articles.py --build"]
  ART --> SHIPP["Step A: pm.py ship portfolio\n(Cloud Run 200 OK + 清快取 + IndexNow)"]
  SHIPP --> SHIPL["Step B: pm.py ship learn\n(GitHub Pages + CI IndexNow 零 404 競態)"]
```

### 2.2 完整資料契約與安全質檢簽章（`book_models.py`）

#### 2.2.1 `GuideData` 與巢狀物件完整 JSON Schema
- **外層必填欄位**：
  - 識別與發布：`slug`（必符 `^[a-z0-9]+(?:-[a-z0-9]+)*$`）、`locale`（`"zh-TW" | "zh-CN" | "en"`）、`status`（`"draft" | "published"`，非法值立即拋 `ValueError`）、`date_published`、`date_modified`（均必為有效 ISO `YYYY-MM-DD`，且 `date_modified >= date_published`，三語 `date_published` 必須完全一致）。
  - 標題與 SEO：`badge`、`category_label`、`seo_title`（CJK `<= 36` / EN `<= 60`）、`title`、`short_title`、`description`（CJK `<= 120` / EN `<= 155`）、`summary`、`aeo_capsule`（僅允許配對且無屬性之 `<strong>`/`<code>`/`<em>`，純文字 `<` 須寫 `&lt;`）、`reading_minutes` (`int`)、`audience`、`keywords` (`list[str]`)、`takeaways` (`list[str]`)。
  - 主內容：`sections`（非空 `list[BookSection]`）、`diagram_caption`、`diagram_svg`、`comparison_table`（`BookComparisonTable`）、`roadmap_table`（`BookComparisonTable`）、`pitfalls`（`>= 3` 筆 `BookPitfall`）、`quiz`（`>= 3` 筆 `QuizQuestion`）、`faqs`（`>= 3` 筆 `BookFAQ`）、`further_reading`（`list[FurtherReading]`）。
- **外層選填欄位（支援多篇擴充覆寫，未填時自動退回平台通用預設值）**：
  - `og_image: str = ""`（若填寫須為 `/` 開頭且非 `.svg` 之點陣圖；空字串預設 `/assets/cover-ai-engineering.webp`）
  - `quiz_intro: str = ""`（覆寫自測區塊副標）
  - `section_headings: dict[str, str]`（可覆寫鍵：`takeaways`, `diagram`, `comparison`, `roadmap`, `pitfalls`, `quiz`, `faq`）
  - `nav_labels: dict[str, str]`（可覆寫鍵：`takeaways`, `diagram`, `matrix`, `roadmap`, `pitfalls`, `quiz`, `faq`）
- **巢狀子結構確切鍵名**：
  - `BookSection`：`id`（必符 slug 正則、組內不重複、不可撞保留錨點 `GUIDE_RESERVED_IDS`：`main-content`, `readProgressBar`, `takeaways`, `diagram`, `matrix`, `roadmap`, `pitfalls`, `quiz`, `faq`, `further-reading`, `fbBox`, `communityQa`, `privacy`）、`heading`、`paragraphs` (`list[str]`)、選填 `bullets` (`list[str]`)、`callout_title`、`callout_body`。
  - `BookComparisonTable`：`caption`、`headers`（非空 `list[str]`）、`rows`（非空 `list[list[str]]`，每列長度必等於 `len(headers)`）。
  - `BookPitfall`：`title`、`symptom`、`root_cause_and_fix`。
  - `QuizQuestion`：`question`、`options`（`>= 3` 項）、`answer_index`（0-based，必落於 `[0, len(options)-1]`）、`explanation`。
  - `BookFAQ`：`question`、`answer`。
  - `FurtherReading`：`title`、`url`（必過 `validate_safe_url()`：僅允許 `https://`、`http://` 或 `/learn/` 開頭，禁空白／控制字元／`javascript:`／`data:`）、`note`。

#### 2.2.2 公開函式與安全閘門簽章
- `validate_safe_url(url: str) -> bool`
- `validate_svg_safe(svg: str, *, max_elements: int = 80) -> list[str]`：採 `xml.etree.ElementTree.fromstring()` 解析單一根節點 `<svg>`，禁止 `<!DOCTYPE>`/`<!ENTITY>`，以嚴格元素白名單（`svg, rect, circle, ellipse, line, polyline, polygon, path, text, tspan, g, defs, marker, lineargradient, stop, title, desc`）封殺 `style`/`a`/`script`/`foreignObject`/`image`/`use`，禁止 `on*`/`href`/`style` 屬性與任何非本地片段 `url(...)`（僅允許 `url(#local-id)`）。
- `validate_aeo_capsule_safe(capsule: str) -> list[str]`：採 `HTMLParser` 堆疊驗證無屬性且成對閉合的 `<strong>`/`<code>`/`<em>`，允許合法純文字 `->` 與 `>=`，拒絕註解／宣告／未閉合／殘留 `<`。
- `_parse_table(table_raw: dict[str, Any]) -> BookComparisonTable`
- `parse_guide_json(raw: dict[str, Any]) -> GuideData`
- `count_prose_from_guide(guide: GuideData) -> int`（先剝離 `aeo_capsule` HTML 標籤再計數）
- `audit_guide_quality(guide: GuideData) -> list[str]`（全欄位含 `badge`、`category_label`、`section_headings`、`nav_labels`、`quiz_intro` 掃描 `GUIDE_ANTISLOP_TERMS`〔含中英文禁詞〕、`en` 零 CJK、`zh-CN` 零台灣詞與零繁體獨有字）
- `load_guide(guides_dir: Path, slug: str) -> LoadedGuide | None`
- `discover_guides(guides_dir: Path) -> list[LoadedGuide]`（掃描任何含 `*.json` 子夾並依 `(zh-TW.date_published, slug)` 降冪排序）

### 2.3 靜態渲染、UI 多語鍵表、前端 DOM/JS Hook 與語料契約（`build_site.py` + `i18n/`）

#### 2.3.1 渲染函式簽章與防禦不變量
- `_rss_excerpt(text: str, max_len: int = 240) -> str`：僅當切點前後皆為 ASCII 字母數字且最後空白距離切點 `<= 28` 字元時才退回空白邊界，徹底避免中英混排被攔腰截斷。
- `render_json_ld_script(payload: dict[str, Any]) -> str`：序列化後強制轉義 `</` ➔ `<\/` 與 `<!--` ➔ `<\!--`。
- `_render_book_table_html(tbl: BookComparisonTable) -> str`
- `render_ai_guides_section(locale_code: str, ui: dict[str, Any], guides: Sequence[LoadedGuide]) -> str`
- `build_guide_json_ld(locale_code: str, ui: dict[str, Any], guide: GuideData) -> dict[str, Any]`：`@graph` 含 `TechArticle`（完整 `isPartOf: {"@type": "Course", "@id", "name", "url"}`、`copyrightHolder: #creator`、`speakable`；註：`learn` 依 `seo-geo-standard` 維持 `SpeakableSpecification`，與主站 `/articles/` 獨立契約分治）、`FAQPage`、`BreadcrumbList`（3 層）。
- `render_guide_page(locale_code: str, ui: dict[str, Any], guide: GuideData, *, prev_guide: GuideData | None = None, next_guide: GuideData | None = None) -> str`：渲染前執行 Defense-in-Depth（重驗 `validate_svg_safe`、`validate_aeo_capsule_safe`、`validate_safe_url`）；`further_reading` 凡以 `SITE_BASE_URL + "/"` 或 `"/learn/"` 開頭視為站內連結同分頁開啟；多篇攻略於底部 `.chapter-pager` 自動串聯上／下篇；回饋區呼叫 `render_feedback_section(f"guide-{guide.slug}", ..., fb_mode="local", is_guide=True)`。
- `render_book_index_page(locale_code, ui, book, guides=())` & `render_ai_engineer_roadmap_and_faq(locale_code, book, guides=())`：僅當目標攻略存在於已發布 `guides` 時渲染交叉導流段落（空攻略零 404）。
- `render_index_page(..., books=(), guides=())`：有攻略時以 `cta_featured_guide_tpl.format(short_title=...)` 作唯一 `.btn-primary`，無攻略時自動升格 `cta_ai_book` 為 `.btn-primary`；Python 7 章 `<nav class="toc">` 置於 `#python-dsa-fundamentals` 正下方。
- `build_site(out_dir: Path, *, guides_dir: Path | None = None) -> Path`：建置前先清理三語 `guides/` 舊產物防孤兒頁；三語統一順序 `guides -> DSA -> books`；`llms.txt` 動態組裝已發布攻略清單；`llms-full.txt` 完整輸出攻略 `takeaways`、`sections`（含 `bullets`/`callout`）、兩張 Markdown 表格（`format_markdown_table()`）、`pitfalls` 與 `faqs`。
- `sync_to_portfolio(src_site_dir: Path, dst_learn_dir: Path) -> int`：強制檢查 `dst_learn_dir.name == "learn"` 且非同目錄或子目錄，防止誤刪任意路徑。

#### 2.3.2 三語 UI 字典必要鍵表（`UI_ZH_TW` / `UI_ZH_CN` / `UI_EN`）
- **Hero 與區塊通用鍵（主題中性）**：`cta_featured_guide`、`cta_featured_guide_tpl`（必含 `{short_title}`）、`cta_ai_book`、`ai_guides_heading`、`ai_guides_intro`、`ai_guide_cta_read`、`dsa_section_heading`、`dsa_section_intro`、`breadcrumb_home_name`。
- **攻略頁預設鍵（主題中性，可由單篇 JSON 覆寫）**：`guide_breadcrumb_group`、`guide_back_to_hub`、`guide_takeaways_heading`、`guide_diagram_heading`、`guide_comparison_heading`、`guide_roadmap_heading`、`guide_pitfalls_heading`、`guide_pitfall_symptom_label`、`guide_pitfall_fix_label`、`guide_quiz_heading`、`guide_quiz_intro`、`guide_faq_heading`、`guide_nav_takeaways`、`guide_nav_diagram`、`guide_nav_matrix`、`guide_nav_roadmap`、`guide_nav_pitfalls`、`guide_nav_quiz`、`guide_nav_faq`、`guide_subnav_label`、`guide_pager_aria`、`guide_pager_prev_tpl`、`guide_pager_next_tpl`、`guide_fb_question`、`guide_qa_heading`、`guide_qa_body`。
- **英文（`i18n/en.py`）強制尾端半形空格鍵**：`book_audience_label` (`"Target Audience: "`)、`guide_pitfall_symptom_label` (`"Common Failure Symptom: "`)、`guide_pitfall_fix_label` (`"Root Cause & Winning Strategy: "`)、`guide_subnav_label` (`"Jump to section: "`)。
- **語系特例回退**：`og_title` 僅 `UI_ZH_TW` 顯式設定，其餘語系以 `ui.get("og_title", ui["page_title"])` 回退；`cta_fb_group` 僅 `zh-TW`/`zh-CN` 渲染，英文版社群發問改導向 `GITHUB_ISSUES_URL`。

#### 2.3.3 前端互動 DOM 與 JS Hook 契約（`render_copy_script`）
- **閱讀進度條**：`<div class="read-progress-bar" id="readProgressBar">` 監聽 `window.scroll`（`passive: true`）以 `transform: scaleX(...)` 更新。
- **本機互動自測**：`<fieldset class="quiz-card" data-answer-idx="N">` 內含 `<button class="quiz-opt" data-opt-idx="i" aria-pressed="false">` 與 `<p class="quiz-feedback" data-explanation="..." hidden aria-live="polite">`；點擊後以 `UI_MSG.quizCorrect.trim()`／`UI_MSG.quizWrong.trim() + ' ' + exp` 寫入 `textContent`。
- **本機滿意度回饋**：`<section id="fbBox" data-chapter="guide-<slug>" data-fb-mode="local">` 內含 `[data-fb-vote="1"|"-1"]` 與 `#fbStatus`；狀態存入 `localStorage['learnFb:' + chId]`（外包 `try/catch`）；同票連點直接 `return` 防重複計數，新票顯示 `UI_MSG.fbLocalThanks` 並於 `window.gtag` 存在時送出 `gtag('event', 'chapter_feedback', { chapter_id, vote })`。

### 2.4 跨倉庫端到端同步與上線順序（防 IndexNow 404 競態）
1. **建置與鏡像**：`python build_site.py -o _site --sync-portfolio ../antigravity-portfolio_site/learn`
2. **驗證 `learning`**：`python "$HOME\.gemini\bin\pm.py" verify learn`
3. **更新主站與合併 Sitemap**：於 `antigravity-portfolio_site` 執行 `python scripts/build_articles.py --build` 與 `pm.py verify portfolio`
4. **先部署主站 `portfolio`（承載正式網域 `https://ai-purplemaple.com/learn/*`）**：`pm.py ship portfolio` ➔ 確認三語攻略實測 `HTTP 200`（`projects.json` `portfolio.smoke_paths` 涵蓋三語攻略、`purge_paths` 涵蓋 `/learn/` 全套 HTML/RSS/`llms*.txt`/三語 Book 1 封面；`learn.smoke_paths` 因 `learn.ai-purplemaple.com` 永久 301 重導而維持 `[]`）。
5. **再推送 `learning`**：`pm.py ship learn`（此時 `pages.yml` 觸發對 `ai-purplemaple.com` 的 IndexNow 推送時，所有新 URL 皆已為正式 `HTTP 200`）。

---

## 3. Alternatives Considered

| 候選方案 | 技術與營運評估 | 採納與否及拒絕理由 |
| :--- | :--- | :--- |
| **方案 A：直接塞進既有 `books/` 模型當成 Book 2 第 1 章** | 既有 `BookChapterData` 強制要求每章綁定可執行 `example_file`（`examples/*.py`）、`code_walkthrough` 與 `outlines.json` 分篇結構。 | **拒絕**：認證考綱攻略屬於高時效、跨章節統整型的單頁專題，硬造無意義假範例檔或開一整本未完連載書會製造薄內容與維護負擔。 |
| **方案 B：放在主站 `/articles/` 單語深度專欄** | 主站 `/articles/` 目前為純繁中單語架構，缺少三語對稱 `hreflang`、閱讀進度條與本機互動測驗 `quiz-card` 元件。 | **拒絕**：使用者明確要求「紫楓教學網開始主打 AI」；放在 `/learn/guides/` 可天然繼承三語國際流量（繁中／簡中／英文）、5 題考場自測元件與 Book 1 雙向內鏈權重叢集。 |
| **方案 C（採納）：於 `learning` 新增三語 `guides/<slug>/` 資料層＋首頁 AI 主打升級，並鏡像至 `/learn/`** | 複用既有 CSS Token、安全白名單閘門、三語原子發布閘門與互動 JS；不新增框架、不改動舊 URL、不破壞既定測試契約。 | **採納**：兼顧長期 AI 專題擴充性、零傷舊 SEO 與單一真相源（SSOT）維護成本。 |

---

## 4. Detailed Implementation Plan

### 4.1 `tbpfs/learning` 倉庫異動清冊

| 操作 | 檔案路徑（相對於 `learning/`） | 變更職責與具體契約 |
| :--- | :--- | :--- |
| Modified | `book_models.py` | 重構 `validate_svg_safe()` 為 XML 白名單解析；新增 `validate_safe_url()`、`validate_aeo_capsule_safe()`、`GUIDE_ANTISLOP_TERMS`（中英雙語）、`GUIDE_SLUG_RE`、`GUIDE_DATE_RE`、`VALID_GUIDE_STATUSES`、`GUIDE_RESERVED_IDS`、`GuideData`（含多篇覆寫選填欄）、`LoadedGuide`、`parse_guide_json()`、`count_prose_from_guide()`、`audit_guide_quality()`、`load_guide()`、`discover_guides()`。 |
| Created | `guides/claude-certifications-30-day-guide/{zh-TW,zh-CN,en}.json` | 三語首發攻略完整資料（5 節正文、安全 SVG 路線圖、五科矩陣表、30 天排程表、4 大避雷、5 科互動自測、5 題 FAQ、6 筆已測 HTTP 200 延伸閱讀、本篇專屬 `section_headings`/`nav_labels`/`quiz_intro`）。 |
| Modified | `build_site.py` | 更新 `SITE_LASTMOD = "2026-12-03"`、`UI_ZH_TW`（主題中性預設值＋動態 Hero CTA 模板＋攻略回饋文案）、`_rss_excerpt()` 中英混排修復、`render_json_ld_script()` 跳脫 `</`/`<!--`、`render_feedback_section(..., is_guide)`、`render_copy_script()` 去重與雙空白修正、`render_ai_guides_section()`、`build_guide_json_ld()`、`render_guide_page()`（渲染層安全防線＋上下篇互連）、`render_book_index_page()`/`render_ai_engineer_roadmap_and_faq()` 條件內鏈、`build_site()` 清舊攻略目錄與完整 `llms-full.txt` 表格、`sync_to_portfolio()` 路徑防呆。 |
| Modified | `i18n/zh_cn.py`, `i18n/en.py` | 同步主題中性攻略預設鍵、動態 `cta_featured_guide_tpl`、`breadcrumb_home_name`、攻略專屬回饋鍵與英文強制尾端半形空格。 |
| Modified | `.github/workflows/pages.yml` | IndexNow `urlList` 同步新增三語 `guides/claude-certifications-30-day-guide.html`（總數 59 ➔ 62）。 |
| Modified | `tests/test_examples.py` | 更新首頁 `hasPart` (8)、`sitemap.xml` (60)、IndexNow (62)、三語首頁 SERP 長度與攻略 RSS/`<time>` 斷言，並新增 `TestGuideModelsAndSafetyGates` 覆蓋全部安全、原子發布、中英混排截斷、空攻略降級與 `sync_to_portfolio` 防呆負面測試。 |
| Modified | `README.md` | 置頂首發三語 Claude 攻略導覽，並將舊 FB 社團 ID 連結更新為最新官方社團網址。 |
| Created / Modified | `docs/designs/紫楓AI實戰教學網轉型與三語攻略架構技術設計書.md`, `docs/designs/設計文件索引.md` | 正式 EGM 技術設計書、Resolution 紀錄與索引登記。 |

### 4.2 `tbpfs/antigravity-portfolio_site` 與 `tbpfs/antigravity-backup` 同步清冊

| 操作 | 倉庫與檔案路徑 | 變更職責與具體契約 |
| :--- | :--- | :--- |
| Synced | `portfolio: learn/**` | 透過 `build_site.py --sync-portfolio` 鏡像同步最新 60 頁三語靜態輸出。 |
| Modified | `portfolio: scripts/build_articles.py` | 更新 `learn/sitemap.xml` 斷言 `60`、`/` 與 `/projects.html` `lastmod` 為 `2026-12-03`、作者框與專欄索引 `60 頁` 文案，並於 `--check` 新增 `llms.txt` 禁殘留 `57 頁` 斷言。 |
| Modified | `portfolio: index.html`, `projects.html`, `llms.txt`, `llms-full.txt` | 全面同步 60 頁 AI 實戰教學網與 `AI GUIDE 01` 首發攻略卡片（補齊 `data-zh`/`data-ja` 雙語、`projects.html` JSON-LD `dateModified` 與 `llms.txt:99` 修正）。 |
| Modified | `hub: projects.json` | 於 `portfolio` 補齊三語攻略 `smoke_paths` 及 `/learn/` 全套 HTML/RSS/`llms*.txt`/三語 Book 1 封面之 `purge_paths`；於 `learn` 登記三語攻略 `purge_paths` 與 `indexnow_urls`（`smoke_paths` 因 301 維持 `[]`）。 |

---

## 5. EGM Goldfish Review & Resolution Log (`egm-resolve`)

於 2026-12-03 啟動全新零上下文金魚子代理完成 Stages 5–9 審查，回報 **5 🔴 Blocker / 6 🟡 Major / 5 🟢 Nit**，逐條分類處置如下：

| 編號 | 級別 | 審查發現摘要 | 處置分類 | 實際修補與驗證結果 |
| :--- | :---: | :--- | :---: | :--- |
| **B1** | 🔴 | `portfolio/llms.txt:99` 仍寫 `57 頁` 與舊書名，與第 11/98 行自相矛盾 | `PROPOSE FIX` | 已修正 `portfolio/llms.txt:99` 並在 `scripts/build_articles.py --check` 新增反迴歸斷言 |
| **B2** | 🔴 | `further_reading.url` 未驗協定可注入 `javascript:`；`render_json_ld_script()` 未跳脫 `</script>` | `PROPOSE FIX` | 新增 `validate_safe_url()` 於 QA 與渲染雙層強制攔截；JSON-LD 轉義 `</` 與 `<!--` |
| **B3** | 🔴 | `validate_svg_safe()` 正則黑名單可被 `<style>`/Entity/`data:`/雙根繞過；`render_guide_page()` 裸注 `aeo_capsule` 且未驗配對 | `PROPOSE FIX` | `validate_svg_safe()` 改 XML 單根＋白名單（允本地 `url(#id)`）；`validate_aeo_capsule_safe()` 改 `HTMLParser` 堆疊驗證並於渲染層雙重強制呼叫 |
| **B4** | 🔴 | Hero 主按鈕與共用 `render_guide_page()` 標題寫死「Claude 五證照／12/07」，第 2 篇即崩壞 | `PROPOSE FIX` | Hero 改動態 `cta_featured_guide_tpl`；共用字典全面去主題化，單篇以選填 `section_headings`/`nav_labels`/`quiz_intro` 覆寫 |
| **B5** | 🔴 | 無 `guides/` 時 Book 1 封面產生 3 條 404 死鏈且首頁無 `.btn-primary`；`projects.json` 缺簡英 `smoke_paths` | `PROPOSE FIX` | Book 1 封面傳入 `guides` 條件渲染、無攻略自動升格 `cta_ai_book`、動態組裝 `llms.txt`；`projects.json` 補齊三語 `smoke_paths` |
| **M1** | 🟡 | 負面路徑單元測試覆蓋率 0%，漏測簡英首頁 SERP 與攻略 RSS/`<time>` | `PROPOSE FIX` | 新增 `TestGuideModelsAndSafetyGates` 完整負面測試類並補齊三語首頁與攻略斷言 |
| **M2** | 🟡 | `_rss_excerpt()` 遇中英混排切點為英文時攔腰砍剩 10 字 | `PROPOSE FIX` | 限制僅於 `space_idx >= max_len - 28` 且兩側 ASCII 詞字元時回退空白並加入測試 |
| **M3** | 🟡 | 先推 `learning` 再發 `portfolio` 造成 IndexNow 404 競態；增量建置留孤兒檔；`sync_to_portfolio` 缺防呆 | `PROPOSE FIX` | 設計書 §2.4 明定先發 `portfolio` 再推 `learning`；`build_site()` 清舊 `guides/`；`sync_to_portfolio()` 強制驗證 `learn` 目標名 |
| **M4** | 🟡 | 漏驗 `slug` 正則、合法 `status`、日期格式與三語一致、表格欄數、`sec.id` 撞保留錨點 | `PROPOSE FIX` | 全面補入 `book_models.py` 並在負面測試覆蓋 |
| **M5** | 🟡 | `portfolio/index.html:270` 漏日文屬性；`projects.html` 舊日期／舊名；`purge_paths` 缺 `/learn/` RSS 與語料 | `PROPOSE FIX` | 補齊繁日雙語、`projects.html` JSON-LD、`build_articles.py` `lastmod` 與 7 條 `purge_paths` |
| **M6** | 🟡 | `llms-full.txt` 攻略缺表格／要點／避雷；`isPartOf` 過簡；`local` 回饋重複觸發 GA4；`SpeakableSpecification` 跨站差異 | `PROPOSE FIX` + `CONTEST/CLARIFY` | 補全 `llms-full.txt` 雙表／避雷、補全 `isPartOf`、加入 `vote === prevVote` 去重與攻略專屬回饋文案；`SpeakableSpecification` 依 `seo-geo-standard` 維持 `/learn/` 既定契約並於 §2.3 明確記錄 |
| **N1–N5** | 🟢 | 測驗雙空白、三語順序一致、`/learn/` 站內判斷、過期註解與舊 FB ID、`og_image` 選填、英文禁詞、剝標籤計數 | `PROPOSE FIX` | 全部 5 項皆已於本輪一次修正到位 |
