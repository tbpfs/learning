# 科技大廠 SWE 面試實戰系列與多攻略擴充技術設計書

> **文件狀態**：✅ Goldfish-Resolved（已完成 EGM Stages 5–9 零上下文金魚審查，4 🔴 Blocker / 7 🟡 Major / 5 🟢 Nit 全數落地修訂）  
> **目標系統**：`tbpfs/learning`（建置輸出 `_site/`，永久 301 收斂並鏡像部署至 `https://ai-purplemaple.com/learn/`）＋ `tbpfs/antigravity-portfolio_site` ＋ `tbpfs/antigravity-backup`  
> **設計日期**：2026-12-04  
> **變更分級**：Tier A（新增跨國大廠 SWE 面試實戰系列 EP.01 三語攻略 ＋ 雙重去識別化與來源透明閘門 ＋ 63 頁雙倉同步）

---

## 1. Overview, Problem Statement & Goals / Non-Goals

### 1.1 背景與問題陳述
`https://ai-purplemaple.com/learn/` 已具備零依賴、可擴充的三語 `guides/<slug>/` 攻略架構（首發《2026 一個月集齊 Claude 五張官方證照攻略》）。軟體工程師準備跨國一線科技大廠（Big Tech）面試時，常面臨三項痛點：
1. **網路心得碎片化且高度綁定特定公司與個人背景**：社群貼文散落各處，直接照搬單一公司名稱、內部特定職等或原作者帳號存在著作權與去識別化風險。
2. **傳統刷題指南與 AI 時代面試脫節**：舊教材僅談演算法，未整合近年大廠普遍導入的 **AI 協作除錯（AI Debug）**、**AI 系統設計**、**STAR 決策型行為面試（BQ）**、**團隊媒合（Team Match）作品集**，以及純應用層工程師跨足底層系統團隊所需的 **現代 C++ 與 Linux Kernel 核心觀念**。
3. **既有 `guides/` 共用文案尚殘留單篇認證用語**：例如 `i18n/en.py` 的 `ai_guide_cta_read` 寫死 `5-Exam Drills`、`guide_pitfalls_heading` 含 `& Exam`，`build_site.py:5551` 的 `llms.txt` 寫死 `AI 攻略：`；若未同步中性化，擴充面試系列會造成語意錯置。

### 1.2 核心目標（Goals）
- **G1｜啟動「科技大廠 SWE 面試實戰系列」並推出三語 EP.01**：於 `guides/big-tech-swe-interview-roadmap/{zh-TW,zh-CN,en}.json` 推出首集全攻略，完整涵蓋三階段演算法準備與四步溝通 SOP、BQ 決策脈絡與 AI 協作除錯（含交易長鎖 → 非同步／Thread Pool → `epoll` Reactor → Transactional Outbox Pattern 深度拆解）、去語言標籤履歷與內推流程、多關卡心態與 Team Match 防加面策略，以及現代 C++（RAII／Ownership／Move Semantics）與 Linux Kernel（`epoll`／`cgroups`／`mmap`／`sendfile`）補強路線。
- **G2｜嚴格去識別化（De-keywording）與透明來源標註**：全三語 JSON 與生成內容禁止出現特定單一企業名、內部特定職等代號（`L3`–`L7`）、原作者帳號／化名或特定第三方社群／導師平台品牌名；明確標註本系列「取材自網路公開工程師社群實戰經驗蒐集與去識別化整理，並由紫楓補充底層系統架構分析與原創自測題」，並於單元測試實作「JSON 全可見欄位 AND 生成 HTML（`<header>`+`<main>`+JSON-LD）」雙重敏感詞與繁體純淨度攔截。
- **G3｜全面中性化多攻略共用 UI 並保持首頁 SERP 穩定**：微調三語首頁 `hero_intro_html`／`index_aeo_capsule` 與多攻略共用鍵（含修正 `en.py` `5-Exam`／`& Exam` 與 `build_site.py:5551` 前綴），同時凍結三語首頁 `<title>` 並嚴守歷史舊章節與 Claude 攻略 `2026-12-03` 日期不變（零假更新）。
- **G4｜維持 63 頁雙倉契約與正確上線順序**：全站由 60 頁擴充至 63 頁（IndexNow 65 筆），先提交並同步 `antigravity-backup/projects.json` ➔ 先上架主站 `portfolio`（Cloud Run 實測 HTTP 200 ＋清快取）➔ 再推送 `learning`（GitHub Pages CI ＋ 65 筆 IndexNow）。

### 1.3 非目標（Non-Goals）
- **NG1**：不更動 `book_models.py` 既有 `GuideData` JSON Schema 欄位與 CSS 設計系統。
- **NG2**：不在本次對 Book 1 封面或 DSA 7 章注入動態回鏈至面試攻略（保留既定 `claude-certifications-30-day-guide` 條件回鏈；EP.01 與首頁及 Claude 攻略構成雙向互連，對 Book 1 與 DSA 7 章採單向延伸閱讀導流）。
- **NG3**：本次僅發布 EP.01（文末以純文字預告 EP.02–EP.05 系列方向，嚴禁放置指向未上線頁面的死鏈）。

---

## 2. Technical Plan (Data Contracts, De-keywording Guardrails & Sync Flow)

### 2.1 系統資料流與統一雙倉發布順序（Mermaid）

```mermaid
flowchart LR
  G1["guides/big-tech-swe-interview-roadmap/\n{zh-TW,zh-CN,en}.json"] --> LOADER["book_models.discover_guides()\n(依 date_published, slug 降冪)"]
  G0["guides/claude-certifications-30-day-guide/\n{zh-TW,zh-CN,en}.json"] --> LOADER
  LOADER --> QA{"三語原子發布＋audit_guide_quality()\n(字數/SERP/SVG白名單/AEO/純淨度)"}
  QA -- 異常 --> ABORT["Raise ValueError 阻斷建置"]
  QA -- 通過 --> BUILD["build_site.py build_site()\n(63 HTML + 3 RSS + sitemap + llms*)"]
  BUILD --> SYNC["sync_to_portfolio()\n(--sync-portfolio ../antigravity-portfolio_site/learn)"]
  SYNC --> PORT["portfolio: build_articles.py --build\n(合併 63 頁 /learn/ sitemap)"]
  PORT --> CFG["Step 1: 提交推送 antigravity-backup/projects.json\n並執行 pm.py sync 載入新 3 語路徑"]
  CFG --> SHIP1["Step 2: pm.py ship portfolio\n(Cloud Run 200 OK + Cloudflare 清快取 + 冒煙)"]
  SHIP1 --> SHIP2["Step 3: pm.py ship learn\n(GitHub Pages + CI IndexNow 65 筆零 404 競態)"]
```

### 2.2 EP.01 三語攻略精確 Metadata 與內容規格（`guides/big-tech-swe-interview-roadmap/{zh-TW,zh-CN,en}.json`）
- **共用固定欄位**：
  - `slug`: `"big-tech-swe-interview-roadmap"`
  - `status`: `"published"`（三語原子一致）
  - `date_published`: `"2026-12-04"`（三語一致；依 `(date_published, slug)` 降冪排序後，EP.01 為 `guides[0]`、Claude 攻略為 `guides[1]`；`.chapter-pager` 方向明確為：EP.01 有 `next_guide` → Claude 攻略〔無 `prev`〕；Claude 攻略有 `prev_guide` → EP.01 且 `next` 回退為 `cta_ai_book`）
  - `date_modified`: `"2026-12-04"`、`reading_minutes`: `18`、`og_image`: `""`
- **三語 Metadata 確切設計與 SERP 長度鎖定**：
  - `zh-TW`：`badge: "大廠面試實戰 01"`、`category_label: "科技大廠 SWE 面試系列"`、`seo_title`: `<= 36` 字（如 `"2026 科技大廠 SWE 面試全攻略｜刷題、AI 除錯與底層補強"`，32 字）、`short_title`: `"科技大廠 SWE 面試全攻略（EP.01）"`、`description <= 120` 字、正文目標 `3,800–4,800` 字（門檻 `>= 2,500`）。
  - `zh-CN`：`badge: "大厂面试实战 01"`、`category_label: "科技大厂 SWE 面试系列"`、`seo_title`: `<= 36` 字（如 `"2026 科技大厂 SWE 面试全攻略｜刷题、AI 调试与底层补强"`，32 字）、`short_title`: `"科技大厂 SWE 面试全攻略（EP.01）"`、`description <= 120` 字、正文目標 `3,800–4,800` 字、零 `ZH_CN_BANNED_TERMS`／`ZH_CN_BANNED_TRAD_CHARS`。
  - `en`：`badge: "BIG TECH INTERVIEW 01"`、`category_label: "Big Tech SWE Interview Series"`、`seo_title`: `<= 60` 字元（如 `"Big Tech SWE Interview Roadmap (DSA, AI Debug & Systems)"`，56 字元）、`short_title`: `"Big Tech SWE Interview Roadmap (EP.01)"`、`description <= 155` 字元、正文目標 `2,000–2,600` 詞（門檻 `>= 1,200`）、零 CJK 字元。
- **單篇覆寫鍵（`section_headings` / `nav_labels` / `quiz_intro`）**：三語皆明確提供 `diagram`、`comparison`、`roadmap`、`pitfalls`、`quiz`、`faq` 標題與 `nav_labels` 對應面試主題。
- **5 節深度正文與防錯規範**：
  1. `sec1-source-and-mindset`：明確揭露本系列**取材自網路公開工程社群實戰心得蒐集與去識別化整理**，剖析非本科／非大廠工作數年者切入一線科技大廠的現實定位與時間複利策略。
  2. `sec2-three-stage-dsa`：在職早起三階段演算法訓練（打底 75–150 核心題單 → 二刷盲寫 pseudo code 與細粒度題型分類＋關鍵字直覺判斷〔枚舉全部可能用回溯、計數組合數用 DP〕→ 近三個月大廠高頻中等題＋Mock）與四步白板溝通 SOP（Clarify → Pseudo code & 複雜度確認 → Coding → Dry run & 邊界查核）。
  3. `sec3-bq-and-ai-interviews`：BQ 行為面試 STAR 決策脈絡（拆解假設、數據與資深工程師評審佐證、主動優化團隊工作流）＋ AI 協作面試兩大題型：
     - **AI Debug 深度拆解**：交易內夾帶外部網路呼叫（`BEGIN → UPDATE → send_email → COMMIT`）引發長鎖與連線池枯竭 → 移出交易非同步化 → 突發流量下的 Thread Pool 保護 → `epoll` Reactor Pattern → **Transactional Outbox Pattern ＋ 冪等鍵**解決資料庫與外部通知最終一致性。
     - **AI System Design**：記憶體模擬檔案系統模組（先定義 Functional／Non-Functional Requirements 再選定資料結構與演算法）。
  4. `sec4-resume-referral-and-flow`：去語言標籤履歷（統一標註 `Software Engineer`）、請具大廠背景評審對照目標 JD 健檢、透過職涯社群與導師網路爭取內推（多缺鎖定主力 JD）、HR 約面準備期控制（約 1 個月＋主動爭取非計分模擬面試）、多關卡流程（技術＋行為 → Team Match → Hiring Committee）、Team Match 針對性 Side Project（寫清 README 並吃透細節）與維持刷題防 HC 加面、高壓面試暴力解保底心法。
  5. `sec5-systems-cpp-and-series`：純 Web／App 應用工程師跨足偏硬體／底層基礎設施大廠團隊的補強清單——初階著重問題思路與 **現代 C++（RAII、Ownership／`unique_ptr`／Move Semantics、多執行緒、Template、編譯器優化）** 及 Rust 趨勢；中階補強 **Linux Kernel 系統呼叫通用概念（`epoll`、`netfilter`/`iptables`、`namespace`/`cgroups`、`mmap`/`sendfile`）**；純文字預告系列後續規劃（EP.02–EP.05，不掛死鏈）。
- **防解析報錯鐵則（XML / HTMLParser）**：
  - `aeo_capsule` 與 `diagram_svg` 嚴禁出現未轉義之 `<` 或 `&`（如 C++ 模板不可裸寫 `<T>`，改寫為純文字或轉義 `&lt;`/`&amp;`）；EP.01 全 JSON 內提及 Book 1 雲端實作一律寫 **`Colab`**（嚴禁出現 `Google Colab` 以免觸發去識別化攔截）。
- **雙表、原生安全 SVG、4 避雷、5 自測、5 FAQ、6 定案延伸閱讀**：
  - `comparison_table`（表 1）：大廠面試五大關卡完整對照（演算法 DSA / BQ 行為決策 / AI 協作除錯與設計 / 履歷內推與 Team Match / 現代 C++ 與 Linux Kernel 底層補強），欄位：關卡維度、考察核心、高頻失分陷阱、必備準備產出、本站對應教材。
  - `roadmap_table`（表 2）：12 個月在職衝刺大廠 SWE 四階段作戰排程（M1–M2 打底期 / M3–M5 精刷分類期 / M6–M11 考古＋AI Debug＋Mock 期 / M12+ 內推應試＋Team Match 期），欄位：階段時程、核心目標、每週關鍵動作、進階檢核門檻。
  - `diagram_svg`：`viewBox="0 0 760 295"`、`role="img"`、對應語系 `aria-label`、約 50 個元素（`< 80`）、零禁標籤／禁屬性。
  - `pitfalls`（4 筆）、`quiz`（5 題：DSA 直覺與 SOP / AI Debug 長鎖與 Outbox Pattern / BQ 決策脈絡 / 履歷與 Team Match 防加面 / C++ RAII 與 Linux Kernel）、`faqs`（5 題，首題明確揭露來源網路蒐集與去識別化整理）。
  - `further_reading`（定案 6 條，全數使用完整 Canonical URL）：
    - 3 條已實測 HTTP 200 權威外部文件：`https://en.cppreference.com/w/cpp/language/raii`、`https://man7.org/linux/man-pages/man7/epoll.7.html`、`https://microservices.io/patterns/data/transactional-outbox.html`
    - 3 條對應語系站內連結：`/learn/`（或 `/learn/zh-cn/`、`/learn/en/`）Python DSA 7 章、`/learn/books/ai-engineering/`（對應語系）Book 1、`/learn/guides/claude-certifications-30-day-guide.html`（對應語系）Claude 認證攻略。

### 2.3 雙重去識別化與繁體純淨度自動化測試契約（`tests/test_examples.py`）
新增 `test_big_tech_interview_guide_dekeywording_and_multiguide_pager`，同時檢查 **(A) EP.01 三語 JSON 全可見欄位** AND **(B) 生成 HTML 之 `<header class="hero">` ＋ `<main id="main-content">` ＋ JSON-LD**：
- **禁止單一公司／個人／來源平台敏感詞（不分大小寫／詞邊界）**：`google`、`googler`、`谷歌`、`alphabet`、`pixel`、`chill.vic`、`chillvic`、`大大帶我飛`、`大大带我飞`、`threads.com`、`\bthreads\b`、`mohammad`、`\bL[3-7]\b`。
- **繁體版（`zh-TW`）反向大陸技術詞護欄**：針對 EP.01 `zh-TW` JSON 全可見欄位攔截 `内存`、`线程池`、`异步`、`简历`、`代码`、`并发`、`数组`、`链表`、`缓存`、`视频`、`默认`、`调用`、`响应`、`创建`、`信息` 與獨立 `算法`（排除 `演算法`）。
- **來源透明揭露驗證**：斷言三語頁面明確含「網路公開」「去識別化」／「网络公开」「去识别化」／「public」「anonymized」（或 `de-identified`）來源說明。
- **多攻略 `.chapter-pager` 雙向驗證**：驗證 EP.01 底部含連向 `claude-certifications-30-day-guide.html` 的「下一篇」，Claude 攻略底部含連向 `big-tech-swe-interview-roadmap.html` 的「上一篇」與 `books/ai-engineering/`。

### 2.4 三語 UI 共用鍵與首頁導言確切修訂表

| 鍵名 | `UI_ZH_TW` (`build_site.py`) | `UI_ZH_CN` (`i18n/zh_cn.py`) | `UI_EN` (`i18n/en.py`) |
| :--- | :--- | :--- | :--- |
| `hero_intro_html` | 同步點名「科技大廠 SWE 面試實戰系列、30 天 Claude 五張證照攻略、全 10 章《AI 工程師實戰聖經》與 7 章 Python 3.12 演算法」 | 同左（純大陸簡體無繁字／台灣詞） | Mentions Big Tech SWE Interview Series, 30-day Claude 5-cert guide, 10-chapter AI monograph & 7 Python DSA chapters |
| `index_aeo_capsule` | 同步涵蓋大廠面試攻略系列與 Claude 認證攻略 | 同左（純大陸簡體） | Mentions Big Tech SWE Interview Series alongside Claude 5-cert playbook |
| `ai_guides_heading` | `AI 實戰攻略與大廠面試專題系列` | `AI 实战攻略与大厂面试专题系列` | `Featured AI & Big Tech Interview Playbooks` |
| `ai_guides_intro` | `涵蓋跨國科技大廠 SWE 面試實戰系列（社群經驗彙整＋底層工程拆解）與 AI 官方認證考綱攻略：每篇附路線圖解、對照矩陣、排程表、高頻避雷與本機互動情境自測。` | `涵盖跨国科技大厂 SWE 面试实战系列（社区经验汇总＋底层工程拆解）与 AI 官方认证考纲攻略：每篇附路线图解、对比矩阵、排期表、高频避坑与本地互动情景自测。` | `Actionable playbooks spanning our Big Tech SWE Interview Series (distilled from public engineering reports) and AI certification blueprints—complete with diagrams, matrices, schedules, pitfalls, and interactive drills.` |
| `ai_guide_cta_read` | 維持不變（`閱讀完整攻略與情境自測 →`） | 維持不變（`阅读完整攻略与情景自测 →`） | `Read Full Playbook & Scenario Drills ->` |
| `guide_breadcrumb_group` | `實戰攻略與面試專題` | `实战攻略与面试专题` | `AI & Tech Interview Playbooks` |
| `guide_pitfalls_heading` | 維持不變（`實戰高頻踩坑與避雷對策`） | 維持不變（`实战高频避坑与对策`） | `High-Frequency Pitfalls & Winning Defenses` |
| `guide_fb_question` | `這篇實戰攻略對你有幫助嗎？` | `这篇实战攻略对你有帮助吗？` | `Was this playbook helpful?` |
| `guide_qa_heading` | `對本攻略重點或實戰細節有疑問？到紫楓 FB 學習社團交流` | `对本攻略重点或实战细节有疑问？前往紫枫 Facebook 学习群交流` | `Questions or Errata on This Playbook? Open a GitHub Issue` |
| `cta_featured_guide` | 移除未使用死鍵 | 移除未使用死鍵 | 移除未使用死鍵 |
| `llms.txt` 攻略行（`build_site.py:5551`） | 改為 `- [{gd.badge}：{gd.title}]({g_url}): ...` | 已為 `{gd.badge} {gd.title}`（不變） | 已為 `{gd.badge} {gd.title}`（不變） |

---

## 3. Alternatives Considered

| 候選方案 | 技術與營運評估 | 採納與否及理由 |
| :--- | :--- | :--- |
| **方案 A：建立全新 `interviews/` 子路徑與資料模型** | 需重複撰寫載入器、HTML 模板、JSON-LD、RSS、Hreflang、Sitemap 邏輯與整套負面測試，維護成本倍增。 | **拒絕**：既有 `guides/<slug>/` 已內建完整三語原子發布、安全白名單、雙表、避雷、互動自測、FAQ 與上下篇 `.chapter-pager`，直接複用零技術債。 |
| **方案 B：放入主站 `/articles/` 單語專欄** | 主站 `/articles/` 僅有繁中單語且無本機互動測驗元件，不符合使用者「加到 learn 網站做一系列」需求。 | **拒絕**：違背使用者明確要求與三語 SEO 擴張策略。 |
| **方案 C（採納）：以 `guides/big-tech-swe-interview-roadmap/` 作為系列 EP.01，中性化多攻略共用文案** | 零架構重複、天然支援未來 EP.02–EP.05 無縫擴充，與首頁及既有 Claude 攻略形成雙向互連，並向 Book 1 與 DSA 7 章單向導流。 | **採納**：最簡潔、安全、可擴充且零技術債。 |

---

## 4. Detailed Implementation Plan

### 4.1 `tbpfs/learning` 變更清單

| 操作 | 檔案路徑（相對於 `learning/`） | 具體變更內容 |
| :--- | :--- | :--- |
| Created | `guides/big-tech-swe-interview-roadmap/{zh-TW,zh-CN,en}.json` | 三語 EP.01 完整攻略 JSON（依 §2.2 全部規範，嚴禁 `Google Colab` 與任何單一公司／個資敏感詞，轉義 `<`/`&`）。 |
| Modified | `build_site.py` | `SITE_LASTMOD = "2026-12-04"`；依 §2.4 更新 `UI_ZH_TW` 鍵、移除未用 `cta_featured_guide`，並修改 `L5551` 為 `{gd.badge}：{gd.title}`。 |
| Modified | `i18n/zh_cn.py`, `i18n/en.py` | 依 §2.4 同步更新共用鍵、修正 `en.py:230, 239`（移除 `5-Exam`／`& Exam`）並移除未用 `cta_featured_guide`。 |
| Modified | `.github/workflows/pages.yml` | 於 `urlList` 補入三語 `guides/big-tech-swe-interview-roadmap.html`（總數 `62 -> 65`）。 |
| Modified | `tests/test_examples.py` | 更新 `L174`、`hasPart` (`8 -> 9`)、`sitemap.xml` (`60 -> 63`)、IndexNow (`62 -> 65`)、`all_pages` (`L393-408`)；**將 `L459` 泛化為 `if page_fn and page_fn.startswith("guides/"):`**（僅 `CCAO-F..CCDV-P` 留於 Claude 分支）；**將 `L634` 納入新攻略繁中字數檢核**；更新 `L657-677` (`llms.txt`) 與 `L717-726`（EP.01 `2026-12-04` ＋ 舊攻略維持 `2026-12-03`）；新增 `test_big_tech_interview_guide_dekeywording_and_multiguide_pager`（§2.3）。 |
| Modified | `README.md` | 於攻略區增列《科技大廠軟體工程師面試全攻略（系列 EP.01）》。 |
| Modified | `docs/designs/科技大廠SWE面試實戰系列與多攻略擴充設計書.md`, `docs/designs/設計文件索引.md` | 補完 EGM Resolution Log 並更新索引狀態為 `✅ Goldfish-Resolved`。 |

### 4.2 `tbpfs/antigravity-portfolio_site` 與 `tbpfs/antigravity-backup` 變更清單

| 操作 | 倉庫與檔案路徑 | 具體變更內容 |
| :--- | :--- | :--- |
| Synced | `portfolio: learn/**` | `python build_site.py -o _site --sync-portfolio ../antigravity-portfolio_site/learn` 鏡像同步 63 頁。 |
| Modified | `portfolio: scripts/build_articles.py` | `STATIC_ROOT_PAGES` 之 `/` 與 `/projects.html` `lastmod` 改為 `2026-12-04`；`L620`/`L744` 作者框與專欄索引 `60 頁 -> 63 頁`；`run_check()` 斷言 `len(learn_entries) == 63` 與 `llms.txt` 禁殘留 `57 頁`／`60 頁`。執行 `--build` 後將同步重產 `articles/index.html`、`articles/cloud-run-dockerignore-cloudflare-caching.html`、`articles/client-side-pkzip-ico-binary-encoder.html`、`articles/gcs-cas-lockless-state-concurrency.html`、`sitemap.xml`、`rss.xml`、`rss-ja.xml`。 |
| Modified | `portfolio: index.html` | 精準更新 8 處 `60 頁 -> 63 頁`／`60ページ -> 63ページ`（`L17, 30, 136, 186, 250, 252, 267, 521`；註：`index.html` JSON-LD 無 `dateModified` 鍵不需新增）；於 `#publications` `.editorial-grid` 置頂新增 `INTERVIEW 01` 繁日雙語卡片連向 `/learn/guides/big-tech-swe-interview-roadmap.html`（4 卡 2×2 對角 `is-crimson`：卡 1 `INTERVIEW 01` 與卡 4 `BOOK 02` 套 `is-crimson`，卡 2 `AI GUIDE 01` 與卡 3 `BOOK 01` 一般樣式）；**嚴守 `NEST_LINT`：`data-zh`/`data-ja` 僅掛葉節點 `<a>`/`<span>`/`<p>`，禁巢狀 `<a>`**。 |
| Modified | `portfolio: projects.html` | 更新 `L76` JSON-LD `dateModified: "2026-12-04"` 及 `L81, 138, 140` 共 3 處 `60 頁 -> 63 頁`（並於 `L140` 雙語摘要增列科技大廠 SWE 面試系列）。 |
| Modified | `portfolio: llms.txt`, `llms-full.txt` | `llms.txt`（`L11, 99, 100`）更新 `60 頁 -> 63 頁` 並新增 EP.01 連結；`llms-full.txt` **僅更新 `L135` `/learn/` 條目**為 `63 頁` 並增補 EP.01 摘要（**嚴禁改動 `L169` `bgm.ai-purplemaple.com` 的 `60 頁` 與其他子站頁數**）。 |
| Modified | `portfolio: tests/test_portfolio.js` | 於 `L437`/`L572`/`L620` 選擇性補入 `/learn/guides/big-tech-swe-interview-roadmap.html` 冒煙 200 與 sitemap 斷言。 |
| Modified | `antigravity-backup: projects.json` | `portfolio` 區段新增三語 `/learn/guides/big-tech-swe-interview-roadmap.html` 至 `purge_paths`、`smoke_paths`、`indexnow_urls`；`learn` 區段新增三語 `/guides/big-tech-swe-interview-roadmap.html`（**無 `/learn` 前綴**）至 `purge_paths` 與完整 URL 至 `indexnow_urls`。 |

---

## 5. Verification & Deployment Sequence（統一時序）

1. `learning/`：完成三語 JSON、UI、CI 與測試 ➔ `python build_site.py -o _site --sync-portfolio ../antigravity-portfolio_site/learn` ➔ `python "$HOME\.gemini\bin\pm.py" verify learn`。
2. `antigravity-portfolio_site/`：更新雙語頁面、`llms*.txt`、`build_articles.py` 與測試 ➔ `python scripts/build_articles.py --build` ➔ `python "$HOME\.gemini\bin\pm.py" verify portfolio`。
3. **Step 1（先同步設定）**：提交並推送 `antigravity-backup/projects.json`（不觸發 `hub` 容器重建），執行 `python "$HOME\.gemini\bin\pm.py" sync` 確認 `~/.gemini/projects.json` 已載入新 3 語路徑。
4. **Step 2（先上架主站）**：`python "$HOME\.gemini\bin\pm.py" ship portfolio -m "..." --handoff "..."` ➔ 驗證 Cloud Run 線上三語新攻略皆回傳 `HTTP 200` 且 Cloudflare 快取已清除。
5. **Step 3（再推送教學站）**：`python "$HOME\.gemini\bin\pm.py" ship learn -m "..." --handoff "..."` ➔ GitHub Pages CI 跑全套測試與 65 筆 IndexNow（零 404 競態）。
6. 執行 `google_cli.py gsc submit-sitemap` 通知 GSC 更新合併 Sitemap。

---

## 6. EGM Goldfish Review & Resolution Log (`egm-resolve`)

於 2026-12-04 啟動全新零上下文金魚子代理完成 Stages 5–9 審查，共檢出 **4 🔴 Blocker / 7 🟡 Major / 5 🟢 Nit**，全數採納 `PROPOSE FIX` 並落地修訂如下：

| 編號 | 級別 | 審查發現摘要 | 處置分類 | 修訂內容 |
| :--- | :---: | :--- | :---: | :--- |
| **B1** | 🔴 | 去識別化只掃 `<main>` 會漏 `<head>`/`<header>`，且詞表缺 `L3–L7`/`谷歌`/`\bthreads\b` 且 `Google Colab` 會自爆 | `PROPOSE FIX` | §2.3 改雙重掃描（三語 JSON 全可見欄位 AND HTML `<header>`+`<main>`+JSON-LD），補全詞表並規定 EP.01 改寫 `Colab` |
| **B2** | 🔴 | §2.1 Mermaid 與 §5 部署順序對 `projects.json` 矛盾，且未區分 `learn` vs `portfolio` `purge_paths` 前綴 | `PROPOSE FIX` | 統一 §2.1 與 §5 為「先提交推送 `projects.json` + `pm.py sync` ➔ `ship portfolio` ➔ `ship learn`」，並於 §4.2 明示前綴差異 |
| **B3** | 🔴 | `portfolio/index.html` 無 JSON-LD `dateModified`，且全域取代 `60 頁` 會誤傷 `llms-full.txt:169` BGM 站 | `PROPOSE FIX` | §4.2 改為僅更新 `projects.html:76` `dateModified` 及 `llms-full.txt:135` `/learn/` 條目，明禁改動 `L169` |
| **B4** | 🔴 | `tests/test_examples.py:459` 與 `L634` 寫死單一 Claude 攻略檔名，導致新攻略跳過 SERP／JSON-LD／字數斷言 | `PROPOSE FIX` | §4.1 明定 `L459` 泛化為 `page_fn.startswith("guides/")` 且 `L634` 納入新攻略 `zh-TW` 字數檢查 |
| **M1** | 🟡 | `en.py:239` 殘留 `& Exam`；`build_site.py:5551` 硬寫 `AI 攻略：` | `PROPOSE FIX` | §2.4 納入修正 `en.py:239` 並改 `L5551` 為 `{gd.badge}：{gd.title}` |
| **M2** | 🟡 | 首頁 `guides[0]` 切換為 EP.01 但 `hero_intro_html`/`index_aeo_capsule` 仍寫死 Claude 打頭陣 | `PROPOSE FIX` | §2.4 同步微調三語 `hero_intro_html` 與 `index_aeo_capsule`（同時凍結 `<title>` 保護 SERP） |
| **M3** | 🟡 | 未明示 `portfolio` `NEST_LINT`、8/3 處頁數位置及 4 卡 `is-crimson` 排版 | `PROPOSE FIX` | §4.2 逐行詳列更新點、2×2 對角紅框規則與 `NEST_LINT` 葉節點約束 |
| **M4** | 🟡 | `book_models.py` 未對 `zh-TW` 機械檢查大陸用語 | `PROPOSE FIX` | §2.3 於 EP.01 單元測試補設 `zh-TW` 反向大陸詞斷言 |
| **M5** | 🟡 | §3 誇大為自動與 Book 1/DSA 雙向互連 | `PROPOSE FIX` | §1.3 NG2 與 §3 更正為「首頁⇄EP.01⇄Claude 雙向；EP.01➔Book 1/DSA 單向」 |
| **M6** | 🟡 | `aeo_capsule`/`diagram_svg` 遇 C++ `<T>` 或 `&` 會觸發解析報錯 | `PROPOSE FIX` | §2.2 明文加入 XML/HTMLParser 轉義防呆規範 |
| **M7** | 🟡 | 未列出 `build_articles.py --build` 連帶改寫之 4 個 `/articles/` HTML 檔 | `PROPOSE FIX` | §4.2 補全所有生成檔案清單 |
| **N1–N5** | 🟢 | 固定 3 條外部 URL 與完整 Canonical 格式、註明 `.chapter-pager` 方向、移除死鍵 `cta_featured_guide`、`test_portfolio.js` 冒煙 | `PROPOSE FIX` | 全數 5 項皆已納入 §2.2、§2.4、§4.2 落地 |
