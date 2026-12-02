# 紫楓 AI 實戰教學網轉型與三語攻略架構技術設計書

> **文件狀態**：Draft（待執行 EGM Stages 5–9 零上下文金魚審查與 `egm-resolve`）  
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
- **G1｜可擴充三語攻略內容模型（`guides/<slug>/`）**：在 `book_models.py` 建立零外部依賴資料契約與嚴格三語原子發布閘門（`zh-TW`、`zh-CN`、`en` 必須全數為 `"published"` 且通過機械質檢始得出站）。
- **G2｜首發打頭陣專題上線**：推出三語《2026 一個月集齊 Claude 五張官方證照攻略》（`/learn/guides/claude-certifications-30-day-guide.html` 及 `/zh-cn/`、`/en/`），涵蓋資格真相、2026/12/07 改版差異、五科考綱與難度矩陣、30 天四週排程、原生安全 SVG 路線圖、4 大考場避雷、5 題跨科本機互動自測、5 題 `FAQPage` 與非合作夥伴替代路徑。
- **G3｜零傷既有 SEO 的首頁 AI 主打升級**：更新三語首頁 Hero、主 CTA、置頂 `#ai-guides` 焦點專區、`Course` JSON-LD `hasPart` 與 `breadcrumb_home_name`；將原 Python 7 章 `<nav class="toc">` 下移至 `#python-dsa-fundamentals` 正下方，完整保留既有 7 章與 Book 1 全 10 章 URL 與歷史 `lastmod` 日期（不刷舊文日期）。
- **G4｜雙倉庫與全生態閉環**：全站頁數由 57 頁擴展至 60 頁，同步更新三語 RSS（英文依單字邊界裁切摘要）、`sitemap.xml`、`llms*.txt`、`.github/workflows/pages.yml` IndexNow 清單（62 URLs）、主站 `portfolio` `/learn/` 鏡像與合併 `sitemap.xml`（`scripts/build_articles.py` 斷言升級至 60）、以及 `antigravity-backup/projects.json`。

### 1.3 非目標（Non-Goals）
- **NG1**：不更換既有紫楓出版社 Read 模式視覺設計系統或引入第三方前端框架／CJK 網路字體。
- **NG2**：不建立後端動態問答或公開留言區；攻略頁回饋與五科互動自測一律於瀏覽器本機執行（`data-fb-mode="local"`）。
- **NG3**：不冒充作者本人親考或照搬網路社群短文；所有考綱、定價、改版日期與重考規定皆依官方公開規格撰寫，並標註社群實戰參考屬性與非贊助聲明。

---

## 2. Technical Plan (Data Model, Component Boundaries & Signatures)

### 2.1 高層架構與資料流（Mermaid）

```mermaid
flowchart LR
  GJSON["guides/<slug>/{zh-TW,zh-CN,en}.json"] --> LOADER["book_models.discover_guides()"]
  LOADER --> GATE{"三語原子發布＋\naudit_guide_quality()"}
  GATE -- 失敗 --> FAIL["Raise ValueError\n阻斷建置與 CI"]
  GATE -- 通過 --> BUILD["build_site.py build_site()"]
  BOOKS["books/ai-engineering/*"] --> BUILD
  DSA["chapter_content.py + examples/"] --> BUILD
  BUILD --> SITE["_site/ (60 HTML + 3 RSS + sitemap + llms*)"]
  SITE --> SYNC["build_site.py --sync-portfolio"]
  SYNC --> PORT["antigravity-portfolio_site/learn/"]
  PORT --> ART["scripts/build_articles.py --build"]
  ART --> MERGED["主站合併 sitemap.xml (含 60 /learn/ URL)"]
```

### 2.2 資料模型與安全質檢契約（`book_models.py`）
- **新增不可變資料結構（Frozen Dataclasses）**：
  - `GuideData`：欄位包含 `slug`, `locale`, `status`, `badge`, `category_label`, `seo_title`, `title`, `short_title`, `description`, `summary`, `aeo_capsule`, `date_published`, `date_modified`, `reading_minutes`, `audience`, `keywords`, `takeaways`, `sections` (`tuple[BookSection, ...]`), `diagram_caption`, `diagram_svg`, `comparison_table` (`BookComparisonTable`), `roadmap_table` (`BookComparisonTable`), `pitfalls` (`tuple[BookPitfall, ...]`), `quiz` (`tuple[QuizQuestion, ...]`), `faqs` (`tuple[BookFAQ, ...]`), `further_reading` (`tuple[FurtherReading, ...]`)。
  - `LoadedGuide`：欄位包含 `slug: str` 與 `editions: dict[str, GuideData]`（三語字典鍵固定為 `zh-TW`、`zh-CN`、`en`）。
- **核心公開函式簽章**：
  - `parse_guide_json(raw: dict[str, Any]) -> GuideData`
  - `count_prose_from_guide(guide: GuideData) -> int`
  - `_validate_aeo_capsule_safe(capsule: str) -> list[str]`：僅放行 `<strong>`、`<code>`、`<em>` 標籤，封鎖 `<script>`、`on*=`、`javascript:` 與其他任意 HTML 標籤。
  - `audit_guide_quality(guide: GuideData) -> list[str]`：強制驗證下列不變量：
    1. 正文深度：`zh-TW`／`zh-CN` `>= 2,500` 中文字、`en` `>= 1,200` 英文詞。
    2. SERP 長度紅線：`seo_title` CJK `<= 36` / EN `<= 60`；`description` CJK `<= 120` / EN `<= 155`。
    3. 安全性：`validate_svg_safe(guide.diagram_svg)`（`viewBox`、`role="img"`、`aria-label`、元素 `< 80`、零危險標籤/事件）與 `_validate_aeo_capsule_safe(guide.aeo_capsule)`。
    4. 結構完整度：`pitfalls >= 3`、`quiz >= 3`（每題選項 `>= 3` 且 `answer_index` 合法）、`faqs >= 3`。
    5. 反 AI 味與三語純淨度（含 `badge`、`category_label` 在內全欄位序列化掃描）：封殺 `GUIDE_ANTISLOP_TERMS`；`en` 零 CJK；`zh-CN` 零 `ZH_CN_BANNED_TERMS` 與 `ZH_CN_BANNED_TRAD_CHARS`。
  - `load_guide(guides_dir: Path, slug: str) -> LoadedGuide | None`：若三語中僅部分為 `"published"` 立即拋出 `ValueError`（Trilingual Atomic Publication Gate）；全數非 `"published"` 則回傳 `None`；全數 `"published"` 則逐語執行 `audit_guide_quality()`，任何違規即 fail-fast 中止建置。
  - `discover_guides(guides_dir: Path) -> list[LoadedGuide]`：掃描目錄內任何含 `*.json` 之子夾（防漏檢缺 `zh-TW.json` 的原子性違規），並依 `(date_published, slug)` 由新到舊排序。

### 2.3 靜態渲染、SEO/GEO 與前端互動契約（`build_site.py` + `i18n/`）
- **新增渲染與輔助函式簽章**：
  - `_rss_excerpt(text: str, max_len: int = 240) -> str`：ASCII 英文遇切點位於字母／數字內部時退回最後空白字元邊界再補 `…`，避免切斷單字。
  - `render_ai_guides_section(locale_code: str, ui: dict[str, Any], guides: Sequence[LoadedGuide]) -> str`：輸出於首頁 `<main>` 最上方（`.aeo-capsule` 正下方、`#purple-maple-press` 之前），採 1px 細線分隔列表（`.guide-feature-list`／`.guide-feature-item`），零巢狀卡片與零裝飾 Emoji。
  - `build_guide_json_ld(locale_code: str, ui: dict[str, Any], guide: GuideData) -> dict[str, Any]`：輸出 `@graph` 含 `TechArticle`（`author`/`publisher`/`copyrightHolder` 指向 `https://ai-purplemaple.com/#creator`、`isPartOf` 指向當語系首頁 `#course`、`speakable` 鎖定 `.aeo-capsule` 與 `header.hero h1`）、`FAQPage`（5 題）、`BreadcrumbList`（3 層：首頁 ➔ AI 攻略專題 ➔ 本文）。
  - `render_guide_page(locale_code: str, ui: dict[str, Any], guide: GuideData) -> str`：復用全站 `render_shared_styles()` 與 `render_copy_script(..., include_cms_fetch=False)`，提供閱讀進度條 `#readProgressBar`、`.section-subnav` 頁內跳轉、兩張響應式表格（五科矩陣＋30 天排程）、原生 SVG 圖解、4 張避雷卡、5 張本機互動 `quiz-card`、5 題摺疊 FAQ、`further_reading`（站內 `/learn/` 連結同分頁開啟、外部連結加 `target="_blank" rel="noopener noreferrer"`）與本機滿意度回饋（`data-fb-mode="local"`）。
- **既有函式介面更新**：
  - `build_index_json_ld(..., guides: Sequence[LoadedGuide] = ())`：將所有已上線攻略加入首頁 `Course.hasPart`（與 7 章 Python DSA 合計 8 筆）。
  - `render_index_page(..., guides: Sequence[LoadedGuide] = ())`：Hero 唯一主按鈕（`.btn-primary`）直連最新主打攻略，次按鈕連至《AI 工程師實戰聖經》；將既有 7 章 `<nav class="toc">` 下移至 `#python-dsa-fundamentals` 標題正下方。
  - `render_ai_engineer_roadmap_and_faq(...)`：於 Book 1 封面頁學習路線表下方新增三語雙向內鏈至 Claude 五證照攻略。
  - `build_site(out_dir: Path)`：更新 `SITE_LASTMOD = "2026-12-03"`（僅套用於三語首頁，不刷任何舊章節 `lastmod`），三語分別輸出 `guides/<slug>.html`、寫入 `sitemap.xml`（`priority=0.95`）、寫入三語 `rss.xml`（`sort_key="3-guide-<slug>"` 排置頂），並納入 `llms.txt` 與 `llms-full.txt`。
- **使用者端互動與錯誤／邊界行為**：
  - 點擊 `.quiz-opt` 由既定 inline script 於本機比對 `fieldset[data-answer-idx]` 並將 `data-explanation` 渲染至 `.quiz-feedback[aria-live="polite"]`，零網路請求、零個資傳輸。
  - 點擊滿意度按鈕在 `data-fb-mode="local"` 下寫入 `localStorage`（外包 `try/catch`，若遭無痕模式或策略阻擋仍正常切換 UI 狀態並顯示感謝文案，不拋未捕捉例外）。
  - 若 `guides/` 目錄不存在或無已發布攻略，`discover_guides()` 回傳空串列，首頁優雅略過 `#ai-guides` 與首發主按鈕，其餘 57 頁不受影響。

### 2.4 跨倉庫鏡像與合併 Sitemap 邊界（`learning` ➔ `portfolio` ➔ `hub`）
1. `learning/build_site.py --sync-portfolio ../antigravity-portfolio_site/learn` 以 `_ROOT_OWNED_SKIP`（排除 `CNAME`, `robots.txt`, `ads.txt`, `.nojekyll`, IndexNow key）整份鏡像 `_site/` 至主站 `learn/`。
2. `antigravity-portfolio_site/scripts/build_articles.py --build` 讀取 `learn/sitemap.xml`（斷言精準等於 60 筆 `/learn/` URL）合併產出主站 `sitemap.xml` 與 `/articles/` 靜態頁。
3. `antigravity-backup/projects.json` 同步登記三語攻略路徑於 `portfolio` 與 `learn` 的 `purge_paths`、`smoke_paths`、`indexnow_urls`，確保 `pm.py ship` 自動精準清快取、冒煙測試與推送 IndexNow。

---

## 3. Alternatives Considered

| 候選方案 | 技術與營運評估 | 採納與否及拒絕理由 |
| :--- | :--- | :--- |
| **方案 A：直接塞進既有 `books/` 模型當成 Book 2 第 1 章** | 既有 `BookChapterData` 強制要求每章綁定可執行 `example_file`（`examples/*.py`）、`code_walkthrough` 與 `outlines.json` 分篇結構。 | **拒絕**：認證考綱攻略屬於高時效、跨章節統整型的單頁專題，硬造無意義假範例檔或開一整本未完連載書會製造薄內容與維護負擔。 |
| **方案 B：放在主站 `/articles/` 單語深度專欄** | 主站 `/articles/` 目前為純繁中單語架構，缺少三語對稱 `hreflang`、閱讀進度條與本機互動測驗 `quiz-card` 元件。 | **拒絕**：使用者明確要求「紫楓教學網開始主打 AI」；放在 `/learn/guides/` 可天然繼承三語國際流量（繁中／簡中／英文）、5 題考場自測元件與 Book 1 雙向內鏈權重叢集。 |
| **方案 C（採納）：於 `learning` 新增三語 `guides/<slug>/` 資料層＋首頁 AI 主打升級，並鏡像至 `/learn/`** | 複用既有 CSS Token、SVG 閘門、三語原子發布閘門與互動 JS；不新增框架、不改動舊 URL、不破壞既定測試契約。 | **採納**：兼顧長期 AI 專題擴充性、零傷舊 SEO 與單一真相源（SSOT）維護成本。 |

---

## 4. Detailed Implementation Plan

### 4.1 `tbpfs/learning` 倉庫異動清冊

| 操作 | 檔案路徑（相對於 `learning/`） | 變更職責與具體契約 |
| :--- | :--- | :--- |
| Modified | `book_models.py` | 新增 `GUIDE_ANTISLOP_TERMS`、`GuideData`、`LoadedGuide`、`parse_guide_json()`、`count_prose_from_guide()`、`_validate_aeo_capsule_safe()`、`audit_guide_quality()`、`load_guide()`、`discover_guides()`。 |
| Created | `guides/claude-certifications-30-day-guide/zh-TW.json` | 繁中首發攻略完整資料（5 節正文、原生路線圖 SVG、五科矩陣表、30 天排程表、4 大避雷、5 科互動自測、5 題 FAQ、6 筆已測 HTTP 200 延伸閱讀）。 |
| Created | `guides/claude-certifications-30-day-guide/zh-CN.json` | 大陸簡中對等版本（通過台灣詞與繁體獨有字零滲漏閘門，SVG 與全部表格完整在地化）。 |
| Created | `guides/claude-certifications-30-day-guide/en.json` | 國際英文對等版本（通過零 CJK 閘門，SERP `seo_title <= 60`、`description <= 155`，SVG 防裁切）。 |
| Modified | `build_site.py` | 更新 `SITE_LASTMOD = "2026-12-03"`、`UI_ZH_TW` 首頁 AI 主打文案與 `guide_*` 字典、`_rss_excerpt()` 英文單字邊界裁切、`.guide-feature-*`／`.dsa-section-header` CSS、`render_ai_guides_section()`、`build_guide_json_ld()`、`_render_book_table_html()`、`render_guide_page()`、更新 `build_index_json_ld()`、`render_ai_engineer_roadmap_and_faq()` 雙向內鏈、`render_index_page()` 首屏層級調整與 `build_site()` 三語攻略輸出。 |
| Modified | `i18n/zh_cn.py` | 更新 `UI_ZH_CN` 首頁 AI 主打文案、`breadcrumb_home_name` 與全套 `guide_*` / `ai_guides_*` / `dsa_section_*` 簡中鍵值。 |
| Modified | `i18n/en.py` | 更新 `UI_EN` 首頁 AI 主打文案、`breadcrumb_home_name`、`book_audience_label`／`guide_pitfall_*` 尾端空格與全套英文攻略鍵值。 |
| Modified | `.github/workflows/pages.yml` | IndexNow `urlList` 同步新增三語 `guides/claude-certifications-30-day-guide.html`（總數 59 ➔ 62）。 |
| Modified | `tests/test_examples.py` | 更新首頁 `hasPart` 斷言（7 ➔ 8）、`sitemap.xml` 頁數斷言（57 ➔ 60）、IndexNow 斷言（59 ➔ 62），並新增三語攻略頁 DOM、hreflang、JSON-LD、5 題 `quiz-card`、SERP 長度與英文空格回歸測試。 |
| Modified | `README.md` | 於醒目位置新增首發三語《2026 一個月集齊 Claude 五張官方證照攻略》導覽區塊。 |
| Created | `docs/designs/紫楓AI實戰教學網轉型與三語攻略架構技術設計書.md` | 本正式 EGM 技術設計書。 |
| Modified | `docs/designs/設計文件索引.md` | 登記本技術設計書於 EGM Design Sitemap。 |

### 4.2 `tbpfs/antigravity-portfolio_site` 與 `tbpfs/antigravity-backup` 同步清冊

| 操作 | 倉庫與檔案路徑 | 變更職責與具體契約 |
| :--- | :--- | :--- |
| Synced | `portfolio: learn/**` | 透過 `build_site.py --sync-portfolio` 鏡像同步最新 60 頁三語靜態輸出（70 個檔案）。 |
| Modified | `portfolio: scripts/build_articles.py` | 更新 `learn/sitemap.xml` 斷言 `57 -> 60` 與作者框／專欄索引之 `60 頁` 文案，重跑 `--build` 重建 `sitemap.xml` 與 `articles/*.html`。 |
| Modified | `portfolio: index.html`, `projects.html`, `llms.txt`, `llms-full.txt` | 將 `/learn/` 說明同步更新為 60 頁 AI 實戰教學網，並於首頁 `#publications` 新增 `AI GUIDE 01` 首發攻略導流卡（繁日雙語）。 |
| Modified | `hub: projects.json` | 於 `portfolio` 與 `learn` 區段註冊三語攻略路徑至 `purge_paths`、`smoke_paths` 與 `indexnow_urls`。 |
