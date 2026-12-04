# LLM 系統設計與 AI 程式碼審查雙攻略擴充技術設計書（EP.02 ＋ EP.03）

> **文件狀態**：✅ Goldfish-Resolved（已完成 EGM Stages 5–9 零上下文金魚審查，0 🔴 Blocker / 6 🟡 Major / 3 🟢 Nit 全數落地修訂）  
> **目標系統**：`tbpfs/learning`（建置輸出 `_site/`，永久 301 收斂並鏡像部署至 `https://ai-purplemaple.com/learn/`）＋ `tbpfs/antigravity-portfolio_site` ＋ `tbpfs/antigravity-backup`  
> **設計日期**：2026-12-04  
> **變更分級**：Tier A（依實測 Serper Google SERP 弱競品數據，於「科技大廠 SWE 面試實戰系列」同步推出三語 EP.02 與 EP.03，全站由 63 頁擴充至 69 頁）

---

## 1. Overview, Problem Statement & Goals / Non-Goals

### 1.1 背景與實測選題依據
依 `pseo-demand-radar` 針對 30 組中英文軟體工程師 AI 導入面試關鍵字實測 Google 首頁前 10 名結果（`output/swe_ai_interview/Serper零成本弱競品戰報.md`）：
1. 通用英文詞 `ai-enabled coding interview` 已由 4–6 家付費面試平台（`hellointerview`、`algo.monster`、`igotanoffer`、`neetcode`）重兵進駐；反之，兩大高需求細分戰場在中英文 Google 首頁均呈顯著弱競品空窗：
   - **戰場 A（EP.02）**：`llm system design interview`（弱站 6/9 · 巨頭 0/9）、`ai agent system design interview`（6/10 · 1/10）、`rag system design interview`（4/8 · 1/8）、`AI 系統設計 面試`（0/8 巨頭）、`AI Agent 面試`（6/8 · 0/8）、`RAG 面試題`（6/9 · 1/9）。
   - **戰場 B（EP.03）**：`code review interview ai generated code`（弱站 3/9 · 巨頭 0/9）、`brownfield debugging interview software engineer`（4/9 · 1/9）、`Code Review 面試 軟體工程師`（4/9 · 1/9）、`AI 輔助 程式 面試`（3/9 · 0/9）。
2. 此兩大主題與本站現有 Book 1《AI 工程師實戰聖經》（全 10 章＋Colab）及 EP.01《科技大廠 SWE 面試全攻略》形成高度互補之內鏈叢集，並可透過 5 題情境自測對抗 Google AI Overview 零點擊截流。

### 1.2 核心目標（Goals）
- **G1｜一次連推三語 EP.02 與 EP.03（共 6 份 JSON / 6 個新 HTML 頁）**：
  - **EP.02（`guides/llm-rag-agent-system-design-interview/`）**：《LLM、RAG 與 AI Agent 系統設計面試實戰》，涵蓋 45–60 分鐘四步答題框架、企業權限過濾混合 RAG、有限狀態機＋冪等鍵 Agent 平台、多模型 LLM Gateway 與 KV Cache／PagedAttention／Token 容量估算。
  - **EP.03（`guides/code-review-ai-debugging-interview/`）**：《AI 生成程式碼 Code Review 與多檔除錯面試實戰》，涵蓋 5 步 Brownfield 除錯與審核 SOP、6 大 AI 生成 PR 隱性漏洞（並發鎖、IDOR/SQLi、N+1/洩漏、靜默吞錯與幻覺預設值、範圍膨脹、假綠測試）、4 級 AI 協作評分表與 5 題真實 PR 找碴互動自測。
- **G2｜零改動引擎之自然排序與雙向內鏈**：在 `book_models.discover_guides()` 既有 `(date_published, slug)` 降冪排序規則下，透過精準 Slug 命名使 `2026-12-04` 同日三篇排序呈現 `llm-rag-agent-system-design-interview`（`guides[0]`，EP.02 主打）➔ `code-review-ai-debugging-interview`（`guides[1]`，EP.03）➔ `big-tech-swe-interview-roadmap`（`guides[2]`，EP.01）➔ `claude-certifications-30-day-guide`（`guides[3]`，`2026-12-03`），零改動 `book_models.py` 與 `build_site.py` 核心排序邏輯。
- **G3｜全系列統一去識別化與純淨度測試覆蓋**：將 `tests/test_examples.py` 之去識別化、繁中防大陸用語、來源透明揭露與多篇 `.chapter-pager` 驗證泛化至全部 3 篇面試系列攻略（EP.01、EP.02、EP.03），確保任一集皆零單一公司／個資外洩（註：EP.02/EP.03 評分階級一律採「第 1–4 級／Tier 1–4 / Level 1–4」，嚴禁出現 `L3`–`L7` 字樣；提及 Colab 一律寫 `Colab`，嚴禁 `Google Colab`）。
- **G4｜維持 69 頁三語雙倉一致與零競態上線**：同步 `learning`（69 頁、IndexNow 71 筆、`hasPart == 11`）、`portfolio`（69 頁鏡像與合併 Sitemap、主站 `#publications` 3×2 六卡網格、`projects.html`、`llms*.txt`、`build_articles.py` 禁殘留 `57/60/63 頁`）與 `antigravity-backup/projects.json`，嚴守「`hub projects.json` + `pm.py sync` ➔ `portfolio` Cloud Run 200 OK ➔ `learn` GitHub Pages & CI IndexNow ➔ GSC Sitemap 提交」順序。

### 1.3 非目標（Non-Goals）
- **NG1**：不修改 `book_models.py` schema、`build_site.py` 模板樣式、既有首頁 `<title>`，亦不觸動既有 `ch01`–`ch07`、Book 1 與 Claude 攻略（`2026-12-03`）之內容與歷史日期；**例外**：為消除跨頁系列編號矛盾（M1），同步修正同日發布（`2026-12-04`）之 EP.01 三語文末與 FAQ 兩處系列預告文字以對齊 EP.02–EP.04 順序（維持原 `date_published`/`date_modified` 不變）。
- **NG2**：本次不產製 EP.04（Vibe Coding / AI 流利度行為面試），僅於文末以純文字預告，不掛死鏈。

---

## 2. Technical Plan (Metadata, Content Architecture & Test Contracts)

### 2.1 雙篇攻略精確 Metadata、SERP 鎖定與排序流（Mermaid）

```mermaid
flowchart LR
  EP2["guides/llm-rag-agent-system-design-interview/\n(date=2026-12-04, slug='l...')"] --> DISC["book_models.discover_guides()\n降冪排序: EP.02 -> EP.03 -> EP.01 -> Claude"]
  EP3["guides/code-review-ai-debugging-interview/\n(date=2026-12-04, slug='c...')"] --> DISC
  EP1["guides/big-tech-swe-interview-roadmap/\n(date=2026-12-04, slug='b...')"] --> DISC
  CLD["guides/claude-certifications-30-day-guide/\n(date=2026-12-03)"] --> DISC
  DISC --> BUILD["build_site.py (69 HTML + 3 RSS + sitemap + llms*)"]
  BUILD --> SYNC["sync_to_portfolio() -> portfolio/learn/"]
  SYNC --> PORT["portfolio: build_articles.py --build (69 merged URLs)"]
  PORT --> S1["Step 1: pm.py ship hub (projects.json) + pm.py sync"]
  S1 --> S2["Step 2: pm.py ship portfolio (Cloud Run 200 OK + Purge)"]
  S2 --> S3["Step 3: pm.py ship learn (GitHub Pages + CI IndexNow 71)"]
```

#### EP.02 精確規格：`llm-rag-agent-system-design-interview`
- **日期與狀態**：`status: "published"`、`date_published: "2026-12-04"`、`date_modified: "2026-12-04"`、`reading_minutes: 20`、`og_image: ""`
- **三語 Metadata（嚴守 SERP 上限 `<= 36` / `<= 120`；英文 `<= 60` / `<= 155`）**：
  - `zh-TW`：`badge: "大廠面試實戰 02"`、`category_label: "科技大廠 SWE 面試系列"`、`seo_title: "2026 LLM、RAG 與 AI Agent 系統設計面試實戰"`（32 字）、`short_title: "LLM 與 Agent 系統設計面試（EP.02）"`（21 字）
  - `zh-CN`：`badge: "大厂面试实战 02"`、`category_label: "科技大厂 SWE 面试系列"`、`seo_title: "2026 LLM、RAG 与 AI 智能体系统设计面试实战"`（29 字）、`short_title: "LLM 与智能体系统设计面试（EP.02）"`（20 字）
  - `en`：`badge: "BIG TECH INTERVIEW 02"`、`category_label: "Big Tech SWE Interview Series"`、`seo_title: "LLM, RAG & AI Agent System Design Interview Guide (2026)"`（56 字元）、`short_title: "LLM & Agent System Design (EP.02)"`（33 字元）
- **5 節核心結構（無保留錨點衝突）**：
  1. `sec1-ai-sd-framework`：來源透明聲明（彙整公開 AI 系統架構論文與跨國工程社群面試題庫並去識別化）＋ 45–60 分鐘四段式 AI 系統設計答題節奏（需求與延遲 SLA → 高層資料流 → 瓶頸深挖 → 故障降級、成本與評測）。
  2. `sec2-enterprise-rag-design`：企業級權限感知 RAG 設計（多格式入庫與新鮮度同步、Semantic／Parent-Child 切塊、BM25＋向量混合檢索與 Cross-Encoder Rerank、查詢期 ACL 權限過濾防跨租戶洩漏、三元評測指標 Context Precision / Faithfulness / Answer Relevance）。
  3. `sec3-agent-platform-design`：生產級 AI Agent 平台（以電商退換貨／維運副駕為例）：為何純開放式 ReAct 容易失控 → 有限狀態機（FSM）＋確定性 DAG 編排、嚴格 JSON Schema／MCP 工具邊界、針對金流／退款之**冪等鍵（Idempotency Key）**防重試扣款、步數與費用熔斷器、防 Prompt Injection 與 PII 輸出護欄。
  4. `sec4-llm-gateway-capacity`：高吞吐多模型 LLM Gateway 與容量／成本速算（KV Cache 記憶體佔用與碎片問題、PagedAttention 與 Continuous Batching、Speculative Decoding、靜態前綴 Prompt Caching、語意快取、分層模型路由與 SSE 串流降級、由 DAU 與平均輸入輸出 Token 估算併發與 GPU 需求公式）。
  5. `sec5-evals-and-book-bridge`：持續自動化評測管線（LLM-as-a-Judge 回歸基準與線上漂移監控）、面試高頻追問清單與本站 Book 1《AI 工程師實戰聖經》全 10 章實作對應指南。
- **SVG、雙表、4 避雷、5 自測、5 FAQ、6 定案延伸閱讀（皆已實測 HTTP 200）**：
  - `diagram_svg`：`viewBox="0 0 760 295"`、`role="img"`、元素數 `< 80`，呈現端到端生產級 AI 系統設計資料流（Gateway/Guardrails → Hybrid RAG+ACL & FSM Agent+Idempotent Tools → Multi-Model Router/KV Cache → Evals）。
  - `comparison_table`（4 大考題型矩陣：企業 RAG / 交易型 AI Agent / 多模型 LLM Gateway / 持續評測與護欄）；`roadmap_table`（4 週 AI 系統設計衝刺排程）。
  - 3 條外部已測 HTTP 200 連結：`https://arxiv.org/abs/2309.06180`（vLLM PagedAttention 論文）、`https://docs.vllm.ai/en/latest/`（vLLM 官方文件）、`https://modelcontextprotocol.io/`（MCP 規範）。
  - 3 條站內對應語系連結：`/learn/books/ai-engineering/`、`/learn/books/ai-engineering/ch10.html`、`/learn/guides/code-review-ai-debugging-interview.html`（與 EP.03 雙向互連）。

#### EP.03 精確規格：`code-review-ai-debugging-interview`
- **日期與狀態**：`status: "published"`、`date_published: "2026-12-04"`、`date_modified: "2026-12-04"`、`reading_minutes: 18`、`og_image: ""`
- **三語 Metadata（嚴守 SERP 上限）**：
  - `zh-TW`：`badge: "大廠面試實戰 03"`、`category_label: "科技大廠 SWE 面試系列"`、`seo_title: "2026 AI 程式碼審查與多檔除錯面試實戰攻略"`（24 字）、`short_title: "AI 程式碼審查與多檔除錯面試（EP.03）"`
  - `zh-CN`：`badge: "大厂面试实战 03"`、`category_label: "科技大厂 SWE 面试系列"`、`seo_title: "2026 AI 代码审查与多文件调试面试实战攻略"`（24 字）、`short_title: "AI 代码审查与多文件调试面试（EP.03）"`
  - `en`：`badge: "BIG TECH INTERVIEW 03"`、`category_label: "Big Tech SWE Interview Series"`、`seo_title: "AI Code Review & Brownfield Debugging Interview (2026)"`（54 字元）、`short_title: "AI Code Review & Debugging Interview (EP.03)"`
- **5 節核心結構（無保留錨點衝突）**：
  1. `sec1-shift-to-review-and-debug`：來源透明聲明（彙整公開工程社群與現代技術面試實務並去識別化）＋ 為何 2026 面試從空白白板轉向多檔遺留專案（Brownfield Debugging）與 AI 生成 PR 審查，以及面試官如何用「反盲信訊號（Anti-Trust Signal）」區分工程主導者與複製貼上者。
  2. `sec2-five-step-debug-sop`：五步多檔除錯與 AI 協作審核 SOP（先寫失敗重現測試隔離現象 → 快速建立跨檔資料流心智圖 → 先提工程假設再精準限定上下文發問 → 逐行審核 AI Diff 並口播質疑點 → 補鎖定回歸測試驗證邊界）。
  3. `sec3-six-hidden-ai-bugs`：AI 生成 PR 最常出現的六大隱性漏洞深挖（1. 共享狀態與並發鎖競爭、2. 物件級越權 IDOR 與 SQL 注入、3. N+1 查詢與無界記憶體快取洩漏、4. 靜默吞例外與幻覺設定預設值、5. 越界重構破壞既有契約、6. 過度 Mock 造成的「假綠」單元測試）。
  4. `sec4-four-tier-scorecard`：四級 AI 協作面試評分表（Tier 1 被動複製貼上〔No Hire〕→ Tier 2 反應式工具使用者〔Junior〕→ Tier 3 具懷疑精神的編排者〔Strong Hire〕→ Tier 4 系統邊界與團隊護欄設計者〔Staff〕，嚴禁使用 `L3`–`L7` 字樣）與高分口播話術範例。
  5. `sec5-drill-plan-and-series`：如何用開源專案練習多檔導航與 PR 審查、防踩坑檢核清單、本站 Book 1 品質閘門／安全護欄章節對照與系列 EP.04（Vibe Coding 與 AI 流利度行為面試）純文字預告。
- **SVG、雙表、4 避雷、5 題真實 AI PR 找碴自測、5 FAQ、6 定案延伸閱讀（皆已實測 HTTP 200）**：
  - `diagram_svg`：`viewBox="0 0 760 295"`、`role="img"`、元素數 `< 80`，呈現「5 步 Brownfield 除錯審核迴圈 ＋ 6 大 AI PR 隱性漏洞雷達」。
  - `comparison_table`（6 大 AI 生成 PR 隱性漏洞對照表：漏洞類型 / 為何肉眼易漏看 / 線上爆炸半徑 / 快速定位手法 / 正確工程修復）；`roadmap_table`（4 週 Code Review 與遺留除錯實戰訓練表）。
  - 5 題互動自測皆設計為**真實 AI 生成 PR 找碴題**（Q1 共享全域快取與並發競爭 / Q2 缺物件所有權檢核之 IDOR 與動態 SQL / Q3 迴圈內 N+1 查詢與無上限快取記憶體洩漏 / Q4 吞例外與幻覺參數靜默退回不安全預設 / Q5 過度 Mock 導致 CI 全綠卻線上崩潰）。
  - 3 條外部已測 HTTP 200 連結：`https://owasp.org/API-Security/`、`https://cheatsheetseries.owasp.org/`、`https://martinfowler.com/articles/practical-test-pyramid.html`。
  - 3 條站內對應語系連結：`/learn/guides/llm-rag-agent-system-design-interview.html`（EP.02）、`/learn/guides/big-tech-swe-interview-roadmap.html`（EP.01）、`/learn/books/ai-engineering/ch09.html`（Book 1 Ch.09 規格品質閘門）。

### 2.2 全系列泛化自動化測試契約（`tests/test_examples.py`）
- `idx_ld["hasPart"]` 數量：`9 -> 11`（4 篇攻略 + 7 章 DSA）。
- `sitemap.xml` URL 總數：`63 -> 69`；`pages.yml` IndexNow 清單：`65 -> 71`。
- `all_pages` 補入 `"guides/llm-rag-agent-system-design-interview.html"` 與 `"guides/code-review-ai-debugging-interview.html"`（自動繼承已泛化之 `page_fn.startswith("guides/")` 完整 JSON-LD、5 題 `quiz-card`、SERP 長度、DOM `< 1500` 與三語純淨度／字數檢查）。
- 將 `test_big_tech_interview_guide_dekeywording_and_multiguide_pager` 擴充為遍歷全部 3 篇面試系列（EP.01、EP.02、EP.03）：
  - 全數通過雙重去識別化掃描（三語 JSON 全可見欄位 AND 渲染後 `<header>`+`<main>`+JSON-LD 零特定單一企業名／`L3–L7`／個人識別詞）。
  - 全數通過 `zh-TW` 反向大陸用語攔截（含 `内存`/`线程池`/`异步`/`简历`/`代码`/`并发`/`数组`/`链表`/`缓存`/`视频`/`默认`/`调用`/`响应`/`创建`/`信息`/獨立 `算法`，並排除合理專有名詞外全面檢查）。
  - 全數通過來源透明揭露字眼檢查（`zh-TW`: `網路公開`或`公開`＋`去識別化`；`zh-CN`: `公开`＋`去识别化`；`en`: `public`＋`anonymized`或`de-identified`）。
  - 驗證 4 篇攻略完整 `.chapter-pager` 鏈結順序：`EP.02 (guides[0], next->EP.03) -> EP.03 (prev->EP.02, next->EP.01) -> EP.01 (prev->EP.03, next->Claude) -> Claude (prev->EP.01, next->Book 1)`，且首頁主 CTA 指向 `guides[0]`（EP.02）。

---

## 3. Alternatives Considered

| 候選方案 | 評估 | 採納與否 |
| :--- | :--- | :--- |
| **方案 A：先出單篇 EP.02，隔日再發 EP.03** | 需跑兩次完整雙倉上線、兩次 Cloud Build 與兩輪 `portfolio` 頁數更新（`63 -> 66 -> 69`），成本翻倍且 EP.02 與 EP.03 無法首日互鏈。 | **拒絕** |
| **方案 B：強攻英文 `ai-enabled coding interview` 主詞** | 實測 Google 首頁已有 4–6 家付費面試巨頭（`hellointerview`、`algo.monster`、`igotanoffer`、`neetcode`）卡位，新頁短期難進首頁。 | **拒絕** |
| **方案 C（採納）：一次原子連推 EP.02（LLM/RAG/Agent 系統設計）＋ EP.03（AI Code Review 與多檔除錯）** | 直擊實測中英文 0–1 巨頭黃金破口，一次雙倉部署直達 69 頁，首日即構成 `EP.02 ⇄ EP.03 ⇄ EP.01 ➔ Book 1` 完整權重叢集。 | **採納** |

---

## 4. Detailed Implementation Plan

### 4.1 `tbpfs/learning` 變更清單

| 操作 | 檔案路徑（相對於 `learning/`） | 具體變更內容 |
| :--- | :--- | :--- |
| Created | `guides/llm-rag-agent-system-design-interview/{zh-TW,zh-CN,en}.json` | EP.02 三語完整攻略 JSON（5 節、原生安全 SVG、4 題型矩陣、4 週排程、4 避雷、5 自測、5 FAQ、6 定案延伸閱讀；嚴守 `<`/`&` 轉義、純語系與去識別化）。 |
| Created | `guides/code-review-ai-debugging-interview/{zh-TW,zh-CN,en}.json` | EP.03 三語完整攻略 JSON（5 節、原生安全 SVG、6 漏洞矩陣、4 週訓練排程、4 避雷、5 題 AI PR 找碴自測、5 FAQ、6 定案延伸閱讀；使用 Tier 1–4 避免 `L3–L7`）。 |
| Modified | `.github/workflows/pages.yml` | 於三語 `urlList` 補入 EP.02 與 EP.03 共 6 筆 URL（總數 `65 -> 71`）。 |
| Modified | `tests/test_examples.py` | 更新 `L174`、`hasPart` (`9 -> 11`)、`sitemap.xml` (`63 -> 69`)、IndexNow (`65 -> 71`)、`all_pages`、`llms.txt`、`rss`/`<time datetime="2026-12-04">`；擴充 `test_big_tech_interview_guide_dekeywording_and_multiguide_pager` 覆蓋 EP.01/02/03 全部三語去識別化、繁中純淨度、來源揭露與 4 篇 `.chapter-pager` 鏈。 |
| Modified | `README.md` | 於實戰攻略區增列 EP.02 與 EP.03 三語連結。 |
| Created / Modified | `docs/designs/LLM系統設計與AI程式碼審查雙攻略擴充設計書.md`, `docs/designs/設計文件索引.md` | 正式設計書、金魚審查處置紀錄與索引登記。 |

### 4.2 `tbpfs/antigravity-portfolio_site` 與 `tbpfs/antigravity-backup` 變更清單

| 操作 | 倉庫與檔案路徑 | 具體變更內容 |
| :--- | :--- | :--- |
| Synced | `portfolio: learn/**` | 執行 `python build_site.py -o _site --sync-portfolio ../antigravity-portfolio_site/learn` 鏡像同步 69 頁三語輸出。 |
| Modified | `portfolio: scripts/build_articles.py` | 更新 `L620`/`L744` `63 頁 -> 69 頁`；`run_check()` 斷言 `len(learn_entries) == 69` 與 `llms.txt` 禁殘留 `57 頁`／`60 頁`／`63 頁`；執行 `--build` 重建 `/articles/*.html`、`articles/index.html`、`sitemap.xml`（69 筆合併 `/learn/` URL）與 `rss*.xml`。 |
| Modified | `portfolio: index.html` | 精準更新 8 處 `63 頁 -> 69 頁`／`63ページ -> 69ページ`；於 `#publications` `.editorial-grid` 擴展為 6 卡對稱 3×2 網格（依序：`INTERVIEW 02`〔`is-crimson`〕、`INTERVIEW 03`、`INTERVIEW 01`、`AI GUIDE 01`〔`is-crimson`〕、`BOOK 01`〔`is-crimson`〕、`BOOK 02`），嚴守 `NEST_LINT`（`data-zh`/`data-ja` 僅掛葉節點）。 |
| Modified | `portfolio: projects.html` | 更新 `L81, 138, 140` 共 3 處 `63 頁 -> 69 頁`（並於 `L140` 雙語摘要涵蓋面試系列 EP.01–EP.03）。 |
| Modified | `portfolio: llms.txt`, `llms-full.txt` | `llms.txt`（`L11, 99, 100`）更新 `63 頁 -> 69 頁` 並補齊 EP.02／EP.03 網址；`llms-full.txt` **僅更新 `L135` `/learn/` 條目**為 `69 頁` 並增補 EP.02／EP.03（嚴禁觸動 `L169` `bgm.ai-purplemaple.com` 之 `60 頁`）。 |
| Modified | `portfolio: tests/test_portfolio.js` | 於 `sitemap` 與 `server.py` 冒煙清單補入 EP.02 與 EP.03 路徑驗證（含三語回傳 HTTP 200）。 |
| Modified | `antigravity-backup: projects.json` | `portfolio` 區段新增 EP.02／EP.03 三語 `/learn/guides/...` 至 `purge_paths`、`smoke_paths`、`indexnow_urls`；`learn` 區段新增三語 `/guides/...`（無 `/learn` 前綴）至 `purge_paths` 及完整 URL 至 `indexnow_urls`。 |

---

## 5. Verification & Deployment Sequence

1. `learning/`：完成 6 份三語 JSON、CI、README 與測試 ➔ `python build_site.py -o _site --sync-portfolio ../antigravity-portfolio_site/learn` ➔ `python "$HOME\.gemini\bin\pm.py" verify learn`。
2. `antigravity-portfolio_site/`：更新雙語頁面、`llms*.txt`、`build_articles.py` 與測試 ➔ `python scripts/build_articles.py --build` ➔ `python "$HOME\.gemini\bin\pm.py" verify portfolio`。
3. **Step 1**：`pm.py ship hub`（僅改 `projects.json` 自動略過容器重建）➔ `pm.py sync`。
4. **Step 2**：`pm.py ship portfolio`（Cloud Run 確認 EP.02 & EP.03 六個三語頁面全回傳 `HTTP 200` ＋清快取＋IndexNow）。
5. **Step 3**：`pm.py ship learn`（GitHub Pages CI 跑全套測試與 71 筆 IndexNow）➔ `google_cli.py gsc submit-sitemap` 提交更新後 `sitemap.xml` 與 `/learn/rss.xml`。

---

## 6. EGM Goldfish Review & Resolution Log (`egm-resolve`)

於 2026-12-04 啟動零上下文金魚子代理完成 Stages 5–9 審查，檢出 **0 🔴 Blocker / 6 🟡 Major / 3 🟢 Nit**，全數採納 `PROPOSE FIX` 並落地規格如下：

| 編號 | 級別 | 審查發現摘要 | 處置分類 | 修訂內容 |
| :--- | :---: | :--- | :---: | :--- |
| **M1** | 🟡 | 已上線 EP.01 內文與 FAQ 預告順序與本設計書 EP.02／EP.03／EP.04 顛倒 | `PROPOSE FIX` | 放寬 NG1 例外，同步修正同日（`2026-12-04`）發布之 EP.01 三語兩處系列預告以 100% 對齊（維持原日期） |
| **M2** | 🟡 | `tw_banned_mainland` 僅含簡體字形漏攔繁體化大陸詞，且直接加 `數組`/`並發` 會誤殺 EP.01 | `PROPOSE FIX` | 測試補入繁體化大陸詞（`內存`/`線程池`/`異步`/`簡歷`/`代碼`/`鏈表`/`緩存`/`視頻`/`默認`/`調用`/`響應`/`創建`）與 `(?<!計)數組`；繁中全文統一採 `並發` |
| **M3** | 🟡 | `dekeyword_patterns` 可能誤殺 `L4`/`L7`/`L3` 網路或快取術語與英文 `alphabet*` | `PROPOSE FIX` | 明定 EP.02/03 一律寫 `Layer 4`/`Layer 7`/`Level 3 cache`，英文避用 `alphabet*` 與 `colab.research.google.com` |
| **M4** | 🟡 | `.chapter-pager` 測試掃整頁易遭 `#further-reading` 假綠；Hero CTA 與來源聲明斷言需泛化 | `PROPOSE FIX` | 先擷取 `<nav class="chapter-pager">...</nav>` 斷言有序 `href` 清單；`en` 來源斷言支援 `anonymized` OR `de-identified`；Hero CTA 移出迴圈鎖定 `guides[0]`（EP.02） |
| **M5** | 🟡 | `render_guide_page()` 不重寫站內 `further_reading` 語系前綴 | `PROPOSE FIX` | 明定三語站內連結必含對應前綴（`/learn/`、`/learn/zh-cn/`、`/learn/en/`）並於 `test_examples.py` 補上跨語系前綴斷言 |
| **M6** | 🟡 | EP.02 `short_title` 過長拖垮 Hero 主按鈕換行，且 `seo_title` 字數標註失準 | `PROPOSE FIX` | 精簡 EP.02 三語 `short_title`（21 字 / 20 字 / 33 字元）並更正 `seo_title` 實測字數（32 字 / 29 字） |
| **N7–N9** | 🟢 | `portfolio/index.html` 8 行共 16 處防誤傷 `L164`/`L376`、2 欄×3 列棋盤表述、`zh-CN` 禁 `排程`、精確行號 | `PROPOSE FIX` | 全數納入實作清單與自動化驗證 |

