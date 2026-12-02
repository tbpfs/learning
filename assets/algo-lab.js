/* Purple Maple Press — Zero-Dependency Interactive Algorithm Visualizer (Ch.01–Ch.07) */
(() => {
  "use strict";

  const root = document.getElementById("algoLabApp");
  const dataEl = document.getElementById("algoLabData");
  if (!root || !dataEl) return;

  let cfg;
  try {
    cfg = JSON.parse(dataEl.textContent || "{}");
  } catch (_) {
    return;
  }

  const STORAGE_KEY = "pm_algo_lab_done_v1";
  const stageEl = root.querySelector("#algoLabStage");
  const codeEl = root.querySelector("#algoLabCode");
  const varsEl = root.querySelector("#algoLabVars");
  const noteEl = root.querySelector("#algoLabNote");
  const stepTextEl = root.querySelector("#algoLabStepText");
  const scrubEl = root.querySelector("#algoLabScrub");
  const presetBarEl = root.querySelector("#algoLabPresets");
  const progressEl = root.querySelector("#algoLabProgress");
  const btnReset = root.querySelector("#algoBtnReset");
  const btnPrev = root.querySelector("#algoBtnPrev");
  const btnPlay = root.querySelector("#algoBtnPlay");
  const btnNext = root.querySelector("#algoBtnNext");
  const speedEl = root.querySelector("#algoLabSpeed");

  function fmt(key, params) {
    let tpl = (cfg.msg && cfg.msg[key]) || key;
    if (!params) return tpl;
    return tpl.replace(/\{(\w+)\}/g, (_, k) =>
      Object.prototype.hasOwnProperty.call(params, k) ? String(params[k]) : "{" + k + "}"
    );
  }

  function escHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function loadDoneSet() {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      const arr = raw ? JSON.parse(raw) : [];
      return new Set(Array.isArray(arr) ? arr : []);
    } catch (_) {
      return new Set();
    }
  }

  function markChapterDone(chId) {
    const done = loadDoneSet();
    done.add(chId);
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(Array.from(done)));
    } catch (_) {}
    renderProgress(done);
  }

  function renderProgress(doneSet) {
    if (!progressEl) return;
    const done = doneSet || loadDoneSet();
    const base = (cfg.ui.label_progress || "{done}/7").replace("{done}", String(done.size));
    const isThisDone = done.has(cfg.chapter);
    progressEl.innerHTML =
      `<span>${escHtml(base)}</span>` +
      (isThisDone ? ` <span class="al-done-pill">${escHtml(cfg.ui.badge_done)}</span>` : "");
  }

  /* =========================================================================
     Trace Generators (100% Real Deterministic Algorithms, Ch.01–Ch.07)
     ========================================================================= */

  function traceCh01(presetId) {
    const vals = presetId === "long5" ? [1, 2, 3, 4, 5] : presetId === "single" ? [99] : [10, 20, 30, 40];
    const n = vals.length;
    const steps = [];
    // links[i] = target index (or -1 for None)
    const links = vals.map((_, i) => (i + 1 < n ? i + 1 : -1));
    const labelOf = (idx) => (idx === -1 ? "None" : String(vals[idx]));

    let prev = -1;
    let curr = 0;
    let nxt = -1;

    const snap = (line, msgKey, params, done) => {
      steps.push({
        codeKey: "ch01",
        line,
        msg: fmt(msgKey, params),
        vars: { prev: labelOf(prev), curr: labelOf(curr), nxt: labelOf(nxt) },
        state: { vals: vals.slice(), links: links.slice(), prev, curr, nxt, done: !!done },
      });
    };

    snap(2, "ch01_init", { head: vals[0] });
    while (curr !== -1) {
      nxt = links[curr];
      snap(4, "ch01_save", { nxt: labelOf(nxt) });
      links[curr] = prev;
      snap(5, "ch01_flip", { curr: labelOf(curr), prev: labelOf(prev) });
      prev = curr;
      snap(6, "ch01_adv_prev", { curr: labelOf(curr) });
      curr = nxt;
      snap(7, "ch01_adv_curr", { nxt: labelOf(nxt) });
    }
    snap(8, "ch01_done", { prev: labelOf(prev) }, true);
    return steps;
  }

  function traceCh02(presetId) {
    const s = presetId === "invalid_cross" ? "([)]" : presetId === "valid_seq" ? "()[]{}" : "({[]})";
    const pairs = { ")": "(", "]": "[", "}": "{" };
    const stack = [];
    const matched = new Array(s.length).fill(0); // 0=pending, 1=open-in-stack, 2=matched, -1=error
    const steps = [];

    const snap = (line, idx, msgKey, params, status) => {
      steps.push({
        codeKey: "ch02",
        line,
        msg: fmt(msgKey, params),
        vars: { i: idx < 0 ? "-" : idx, ch: idx >= 0 && idx < s.length ? s[idx] : "-", stack: "[" + stack.join("") + "]" },
        state: { s, idx, stack: stack.slice(), matched: matched.slice(), status: status || "run" },
      });
    };

    snap(3, -1, "ch02_init", { s });
    let failed = false;
    for (let i = 0; i < s.length; i++) {
      const ch = s[i];
      if (ch === "(" || ch === "[" || ch === "{") {
        stack.push(ch);
        matched[i] = 1;
        snap(6, i, "ch02_push", { ch, size: stack.length });
      } else {
        const need = pairs[ch];
        const top = stack.length ? stack[stack.length - 1] : "empty";
        if (!stack.length || top !== need) {
          matched[i] = -1;
          snap(8, i, "ch02_fail", { ch, top: top === "empty" ? "[]" : "'" + top + "'", need }, "fail");
          failed = true;
          break;
        }
        stack.pop();
        matched[i] = 2;
        for (let j = i - 1; j >= 0; j--) {
          if (matched[j] === 1 && s[j] === need) {
            matched[j] = 2;
            break;
          }
        }
        snap(10, i, "ch02_pop", { ch, top });
      }
    }
    if (!failed) {
      if (stack.length === 0) {
        snap(11, s.length - 1, "ch02_done_ok", {}, "ok");
      } else {
        snap(11, s.length - 1, "ch02_done_bad", {}, "fail");
      }
    }
    return steps;
  }

  function traceCh03(presetId) {
    if (presetId === "ms_demo") {
      const arr = [38, 27, 43, 3, 9, 82, 10];
      const steps = [];
      const snap = (line, msgKey, params, range, mergedRange, done) => {
        steps.push({
          codeKey: "ch03_ms",
          line,
          msg: fmt(msgKey, params),
          vars: range ? { l: range[0], r: range[1], size: range[1] - range[0] } : { n: arr.length },
          state: { mode: "ms", arr: arr.slice(), range, mergedRange, done: !!done },
        });
      };
      snap(1, "ch03_ms_init", { n: arr.length }, [0, arr.length], null);

      function sort(l, r) {
        if (r - l <= 1) return;
        const m = Math.floor((l + r) / 2);
        snap(3, "ch03_ms_split", { l, r: r - 1, m }, [l, r], null);
        sort(l, m);
        sort(m, r);
        const left = arr.slice(l, m);
        const right = arr.slice(m, r);
        const merged = [];
        let i = 0;
        let j = 0;
        while (i < left.length && j < right.length) {
          if (left[i] <= right[j]) merged.push(left[i++]);
          else merged.push(right[j++]);
        }
        while (i < left.length) merged.push(left[i++]);
        while (j < right.length) merged.push(right[j++]);
        for (let k = 0; k < merged.length; k++) arr[l + k] = merged[k];
        snap(7, "ch03_ms_merge", { l, m, r: r - 1, vals: merged.join(", ") }, [l, r], [l, r]);
      }

      sort(0, arr.length);
      snap(7, "ch03_ms_done", {}, [0, arr.length], [0, arr.length], true);
      return steps;
    }

    const nums = [2, 5, 8, 13, 17, 23, 31, 42, 56];
    const target = presetId === "bs_miss" ? 12 : 23;
    const steps = [];
    let left = 0;
    let right = nums.length - 1;
    let cmp = 0;

    const snap = (line, mid, msgKey, params, found) => {
      steps.push({
        codeKey: "ch03_bs",
        line,
        msg: fmt(msgKey, params),
        vars: { left, right, mid: mid === null ? "-" : mid, target, comparisons: cmp },
        state: { mode: "bs", nums: nums.slice(), left, right, mid, target, found: !!found },
      });
    };

    snap(2, null, "ch03_bs_init", { n: nums.length, r: right, t: target });
    while (left <= right) {
      const mid = Math.floor((left + right) / 2);
      cmp++;
      snap(4, mid, "ch03_bs_mid", { l: left, r: right, m: mid, val: nums[mid] });
      if (nums[mid] === target) {
        snap(6, mid, "ch03_bs_hit", { m: mid, t: target, cmp }, true);
        return steps;
      } else if (nums[mid] < target) {
        const nl = mid + 1;
        snap(8, mid, "ch03_bs_go_r", { m: mid, val: nums[mid], t: target, nl });
        left = nl;
      } else {
        const nr = mid - 1;
        snap(10, mid, "ch03_bs_go_l", { m: mid, val: nums[mid], t: target, end: nums.length - 1, nr });
        right = nr;
      }
    }
    snap(11, null, "ch03_bs_miss", { l: left, r: right, t: target }, false);
    return steps;
  }

  function traceCh04(presetId) {
    if (presetId === "bst_hit" || presetId === "bst_miss") {
      // Balanced 7-node BST with explicit layout coordinates
      const nodes = [
        { id: 0, val: 50, left: 1, right: 2, x: 240, y: 36 },
        { id: 1, val: 30, left: 3, right: 4, x: 125, y: 108 },
        { id: 2, val: 70, left: 5, right: 6, x: 355, y: 108 },
        { id: 3, val: 20, left: -1, right: -1, x: 68, y: 182 },
        { id: 4, val: 40, left: -1, right: -1, x: 182, y: 182 },
        { id: 5, val: 60, left: -1, right: -1, x: 298, y: 182 },
        { id: 6, val: 80, left: -1, right: -1, x: 412, y: 182 },
      ];
      const target = presetId === "bst_miss" ? 45 : 60;
      const steps = [];
      const path = [];
      let curr = 0;

      const snap = (line, msgKey, params, found, miss) => {
        steps.push({
          codeKey: "ch04_bst",
          line,
          msg: fmt(msgKey, params),
          vars: { target, node: curr === -1 ? "None" : nodes[curr].val, depth: path.length },
          state: { mode: "bst", nodes, curr, path: path.slice(), target, found: !!found, miss: !!miss },
        });
      };

      path.push(0);
      snap(2, "ch04_bst_init", { root: nodes[0].val, t: target });
      while (curr !== -1) {
        const nd = nodes[curr];
        if (target === nd.val) {
          snap(4, "ch04_bst_hit", { val: nd.val, t: target, d: path.length }, true);
          return steps;
        } else if (target < nd.val) {
          snap(6, "ch04_bst_left", { t: target, val: nd.val });
          curr = nd.left;
        } else {
          snap(8, "ch04_bst_right", { t: target, val: nd.val });
          curr = nd.right;
        }
        if (curr !== -1) path.push(curr);
      }
      snap(9, "ch04_bst_miss", { t: target }, false, true);
      return steps;
    }

    const nums = presetId === "ts_mid" ? [3, 2, 4, 8] : [2, 7, 11, 15];
    const target = presetId === "ts_mid" ? 10 : 9;
    const seen = {};
    const steps = [];
    const snap = (line, i, need, msgKey, params, hitPair) => {
      steps.push({
        codeKey: "ch04_twosum",
        line,
        msg: fmt(msgKey, params),
        vars: { target, i: i < 0 ? "-" : i, need: need === null ? "-" : need, seen_size: Object.keys(seen).length },
        state: { mode: "twosum", nums: nums.slice(), i, need, seen: Object.assign({}, seen), hitPair },
      });
    };

    snap(2, -1, null, "ch04_ts_init", { t: target }, null);
    for (let i = 0; i < nums.length; i++) {
      const val = nums[i];
      const need = target - val;
      snap(4, i, need, "ch04_ts_check", { i, val, t: target, need }, null);
      if (Object.prototype.hasOwnProperty.call(seen, String(need))) {
        const j = seen[String(need)];
        snap(6, i, need, "ch04_ts_hit", { need, j, i }, [j, i]);
        return steps;
      }
      seen[String(val)] = i;
      snap(7, i, need, "ch04_ts_put", { need, val, i }, null);
    }
    snap(8, -1, null, "ch04_ts_miss", {}, null);
    return steps;
  }

  function traceCh05(presetId) {
    const graph = {
      A: ["B", "C"],
      B: ["A", "D", "E"],
      C: ["A", "E"],
      D: ["B", "F"],
      E: ["B", "C", "F"],
      F: ["D", "E"],
    };
    const pos = {
      A: { x: 64, y: 112 },
      B: { x: 185, y: 46 },
      C: { x: 185, y: 178 },
      D: { x: 315, y: 46 },
      E: { x: 315, y: 178 },
      F: { x: 424, y: 112 },
    };
    const edges = [
      ["A", "B"],
      ["A", "C"],
      ["B", "D"],
      ["B", "E"],
      ["C", "E"],
      ["D", "F"],
      ["E", "F"],
    ];

    if (presetId === "dfs_a") {
      const start = "A";
      const stack = [start];
      const visited = [];
      const visSet = new Set();
      const steps = [];
      const snap = (line, curr, msgKey, params) => {
        steps.push({
          codeKey: "ch05_dfs",
          line,
          msg: fmt(msgKey, params),
          vars: { current: curr || "-", stack: "[" + stack.join(", ") + "]", visited: visited.length },
          state: { mode: "dfs", pos, edges, curr, frontier: stack.slice(), visited: visited.slice(), path: [] },
        });
      };
      snap(2, null, "ch05_dfs_init", { s: start });
      while (stack.length) {
        const u = stack.pop();
        if (visSet.has(u)) continue;
        visSet.add(u);
        visited.push(u);
        snap(7, u, "ch05_dfs_pop", { u, order: visited.join(" → ") });
        const nbrs = graph[u].filter((v) => !visSet.has(v));
        if (nbrs.length) {
          for (let k = nbrs.length - 1; k >= 0; k--) stack.push(nbrs[k]);
          snap(9, u, "ch05_dfs_push", { u, nbrs: nbrs.join(", ") });
        }
      }
      snap(4, null, "ch05_dfs_done", { order: visited.join(" → ") });
      return steps;
    }

    const start = presetId === "bfs_b" ? "B" : "A";
    const goal = presetId === "bfs_b" ? "E" : "F";
    const queue = [start];
    const dist = { [start]: 0 };
    const parent = { [start]: null };
    const visited = [start];
    const steps = [];

    const snap = (line, curr, msgKey, params, path) => {
      steps.push({
        codeKey: "ch05_bfs",
        line,
        msg: fmt(msgKey, params),
        vars: { current: curr || "-", queue: "[" + queue.join(", ") + "]", dist: curr ? dist[curr] : 0 },
        state: { mode: "bfs", pos, edges, curr, frontier: queue.slice(), visited: visited.slice(), dist: Object.assign({}, dist), path: path || [] },
      });
    };

    snap(2, start, "ch05_bfs_init", { s: start, g: goal });
    while (queue.length) {
      const u = queue.shift();
      snap(5, u, "ch05_bfs_pop", { u, dist: dist[u] });
      if (u === goal) {
        const path = [];
        let cur = goal;
        while (cur) {
          path.unshift(cur);
          cur = parent[cur];
        }
        snap(6, u, "ch05_bfs_hit", { g: goal, path: path.join(" → "), dist: dist[goal] }, path);
        return steps;
      }
      for (const v of graph[u]) {
        if (!Object.prototype.hasOwnProperty.call(dist, v)) {
          dist[v] = dist[u] + 1;
          parent[v] = u;
          visited.push(v);
          queue.push(v);
          snap(9, u, "ch05_bfs_push", { v, dist: dist[v] });
        }
      }
    }
    return steps;
  }

  function traceCh06(presetId) {
    if (presetId === "knapsack_5") {
      const items = [
        { name: "#1", wt: 2, val: 6 },
        { name: "#2", wt: 2, val: 10 },
        { name: "#3", wt: 3, val: 12 },
      ];
      const cap = 5;
      const dp = Array.from({ length: items.length + 1 }, () => new Array(cap + 1).fill(0));
      const steps = [];
      const copyGrid = () => dp.map((r) => r.slice());

      const snap = (line, curCell, refs, msgKey, params) => {
        steps.push({
          codeKey: "ch06_knapsack",
          line,
          msg: fmt(msgKey, params),
          vars: curCell ? { i: curCell[0], w: curCell[1], dp: dp[curCell[0]][curCell[1]] } : { capacity: cap, items: items.length },
          state: { mode: "knapsack", items, cap, dp: copyGrid(), curCell, refs: refs || [] },
        });
      };

      snap(2, null, [], "ch06_ks_init", { cap });
      for (let i = 1; i <= items.length; i++) {
        const it = items[i - 1];
        for (let w = 1; w <= cap; w++) {
          const skip = dp[i - 1][w];
          if (w < it.wt) {
            dp[i][w] = skip;
            snap(5, [i, w], [[i - 1, w]], "ch06_ks_skip", {
              item: it.name,
              wt: it.wt,
              val: it.val,
              w,
              r0: i - 1,
              res: skip,
            });
          } else {
            const rem = w - it.wt;
            const prev = dp[i - 1][rem];
            const take = prev + it.val;
            dp[i][w] = Math.max(skip, take);
            snap(7, [i, w], [[i - 1, w], [i - 1, rem]], "ch06_ks_take", {
              item: it.name,
              w,
              skip,
              val: it.val,
              r0: i - 1,
              rem,
              prev,
              take,
              res: dp[i][w],
            });
          }
        }
      }
      snap(8, [items.length, cap], [], "ch06_ks_done", { cap, res: dp[items.length][cap] });
      return steps;
    }

    const n = presetId === "stairs_8" ? 8 : 6;
    const dp = new Array(n + 1).fill(null);
    dp[0] = 1;
    dp[1] = 1;
    const steps = [];
    const snap = (line, idx, msgKey, params) => {
      steps.push({
        codeKey: "ch06_stairs",
        line,
        msg: fmt(msgKey, params),
        vars: { n, i: idx === null ? "-" : idx, "dp[i]": idx === null ? "-" : dp[idx] },
        state: { mode: "stairs", dp: dp.slice(), idx },
      });
    };

    snap(3, 1, "ch06_st_init", {});
    for (let i = 2; i <= n; i++) {
      dp[i] = dp[i - 1] + dp[i - 2];
      snap(5, i, "ch06_st_calc", { i, p1: i - 1, v1: dp[i - 1], p2: i - 2, v2: dp[i - 2], res: dp[i] });
    }
    snap(6, n, "ch06_st_done", { n, res: dp[n] });
    return steps;
  }

  function traceCh07(presetId) {
    if (presetId === "heap_pop") {
      const heap = [5, 7, 14, 25, 30, 19];
      const steps = [];
      const snap = (line, active, swapPair, msgKey, params) => {
        steps.push({
          codeKey: "ch07_pop",
          line,
          msg: fmt(msgKey, params),
          vars: { len: heap.length, "heap[0]": heap[0], i: active === null ? "-" : active },
          state: { heap: heap.slice(), active, swapPair: swapPair || [] },
        });
      };

      const top = heap[0];
      snap(2, 0, [], "ch07_pop_init", { top });
      const last = heap.pop();
      heap[0] = last;
      snap(3, 0, [], "ch07_pop_move", { last });
      let i = 0;
      while (2 * i + 1 < heap.length) {
        let c = 2 * i + 1;
        if (c + 1 < heap.length && heap[c + 1] < heap[c]) c = c + 1;
        if (heap[i] <= heap[c]) break;
        const pv = heap[i];
        const cv = heap[c];
        const tmp = heap[i];
        heap[i] = heap[c];
        heap[c] = tmp;
        snap(8, c, [i, c], "ch07_pop_swap", { i, pv, c, cv });
        i = c;
      }
      snap(9, 0, [], "ch07_pop_done", { top, new_top: heap[0] });
      return steps;
    }

    const inputs = [25, 14, 19, 7, 30, 5];
    const heap = [];
    const steps = [];
    const snap = (line, active, swapPair, msgKey, params) => {
      steps.push({
        codeKey: "ch07",
        line,
        msg: fmt(msgKey, params),
        vars: { len: heap.length, "heap[0]": heap.length ? heap[0] : "-", i: active === null ? "-" : active },
        state: { heap: heap.slice(), active, swapPair: swapPair || [] },
      });
    };

    snap(1, null, [], "ch07_push_init", {});
    for (const val of inputs) {
      heap.push(val);
      let i = heap.length - 1;
      snap(2, i, [], "ch07_push_add", { val, i });
      let swapped = false;
      while (i > 0) {
        const p = Math.floor((i - 1) / 2);
        if (heap[p] <= heap[i]) break;
        const pv = heap[p];
        const cv = heap[i];
        const tmp = heap[p];
        heap[p] = heap[i];
        heap[i] = tmp;
        swapped = true;
        snap(6, p, [p, i], "ch07_push_swap", { i, cv, p, pv });
        i = p;
      }
      if (swapped || i === 0) {
        snap(4, i, [], "ch07_push_ok", { val });
      }
    }
    snap(1, 0, [], "ch07_push_done", { top: heap[0] });
    return steps;
  }

  function buildSteps(chapterId, presetId) {
    switch (chapterId) {
      case "ch01": return traceCh01(presetId);
      case "ch02": return traceCh02(presetId);
      case "ch03": return traceCh03(presetId);
      case "ch04": return traceCh04(presetId);
      case "ch05": return traceCh05(presetId);
      case "ch06": return traceCh06(presetId);
      case "ch07": return traceCh07(presetId);
      default: return [];
    }
  }

  /* =========================================================================
     Visual Stage Renderers (Crisp Editorial SVG + Semantic HTML)
     ========================================================================= */

  function renderStageCh01(st) {
    const n = st.vals.length;
    const nodeW = 64;
    const gap = 46;
    const startX = Math.max(46, Math.floor((520 - (n * nodeW + (n - 1) * gap)) / 2));
    const cy = 98;
    const totalW = Math.max(520, startX * 2 + n * nodeW + (n - 1) * gap);

    let svg = `<svg class="al-svg" viewBox="0 0 ${totalW} 188" role="img" aria-label="Linked List Pointer State">`;
    svg += `<defs>
      <marker id="alArrFwd" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,1 L9,5 L0,9 z" fill="#57534e"/></marker>
      <marker id="alArrRev" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,1 L9,5 L0,9 z" fill="#146c35"/></marker>
    </defs>`;

    const nodeX = (i) => startX + i * (nodeW + gap);

    // Draw edges
    for (let i = 0; i < n; i++) {
      const target = st.links[i];
      const x = nodeX(i);
      if (target === i + 1) {
        svg += `<line x1="${x + nodeW}" y1="${cy}" x2="${nodeX(target) - 4}" y2="${cy}" stroke="#57534e" stroke-width="2.2" marker-end="url(#alArrFwd)"/>`;
      } else if (target === i - 1 && target >= 0) {
        svg += `<line x1="${x}" y1="${cy}" x2="${nodeX(target) + nodeW + 4}" y2="${cy}" stroke="#146c35" stroke-width="2.6" marker-end="url(#alArrRev)"/>`;
      } else if (target === -1 && i === 0 && st.prev >= 0) {
        svg += `<line x1="${x}" y1="${cy}" x2="${Math.max(12, x - 34)}" y2="${cy}" stroke="#146c35" stroke-width="2.2" stroke-dasharray="4 3" marker-end="url(#alArrRev)"/>`;
        svg += `<text x="${Math.max(8, x - 36)}" y="${cy - 8}" font-size="11" font-family="var(--font-mono)" fill="#57534e">None</text>`;
      } else if (target === -1 && i === n - 1) {
        svg += `<line x1="${x + nodeW}" y1="${cy}" x2="${x + nodeW + 28}" y2="${cy}" stroke="#9a9387" stroke-width="2" stroke-dasharray="4 3"/>`;
        svg += `<text x="${x + nodeW + 32}" y="${cy + 4}" font-size="11" font-family="var(--font-mono)" fill="#78716c">None</text>`;
      }
    }

    // Draw nodes & pointer badges
    for (let i = 0; i < n; i++) {
      const x = nodeX(i);
      const isCurr = st.curr === i;
      const isPrev = st.prev === i;
      const isNxt = st.nxt === i;
      const fill = isCurr ? "#eef8f1" : isPrev ? "#fef3c7" : "#ffffff";
      const stroke = isCurr ? "#146c35" : isPrev ? "#b45309" : isNxt ? "#0284c7" : "#1c1917";
      const sw = isCurr || isPrev ? 2.6 : 1.6;
      svg += `<rect x="${x}" y="${cy - 24}" width="${nodeW}" height="48" rx="8" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`;
      svg += `<text x="${x + nodeW / 2}" y="${cy + 6}" text-anchor="middle" font-size="16" font-weight="700" font-family="var(--font-mono)" fill="#1c1917">${st.vals[i]}</text>`;

      let badgeY = cy - 36;
      if (isCurr) {
        svg += `<text x="${x + nodeW / 2}" y="${badgeY}" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--font-mono)" fill="#146c35">curr</text>`;
        badgeY -= 15;
      }
      if (isPrev) {
        svg += `<text x="${x + nodeW / 2}" y="${badgeY}" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--font-mono)" fill="#b45309">prev</text>`;
        badgeY -= 15;
      }
      if (isNxt && !st.done) {
        svg += `<text x="${x + nodeW / 2}" y="${cy + 46}" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--font-mono)" fill="#0284c7">nxt</text>`;
      }
    }
    svg += `</svg>`;
    stageEl.innerHTML = svg;
  }

  function renderStageCh02(st) {
    const tape = st.s
      .split("")
      .map((ch, i) => {
        const cls =
          i === st.idx
            ? st.matched[i] === -1
              ? "al-cell al-err"
              : "al-cell al-active"
            : st.matched[i] === 2
              ? "al-cell al-done"
              : st.matched[i] === 1
                ? "al-cell al-warn"
                : "al-cell";
        return `<div class="${cls}"><span class="al-cell-idx">${i}</span><span class="al-cell-val">${escHtml(ch)}</span></div>`;
      })
      .join("");

    const stackItems = st.stack.length
      ? st.stack
          .slice()
          .reverse()
          .map((ch, k) => `<div class="al-stack-frame ${k === 0 ? "is-top" : ""}">${escHtml(ch)}</div>`)
          .join("")
      : `<div class="al-empty">${escHtml(cfg.ui.viz.empty)}</div>`;

    stageEl.innerHTML = `
      <div class="al-ch02-grid">
        <div>
          <div class="al-subhead">Input String</div>
          <div class="al-tape">${tape}</div>
        </div>
        <div>
          <div class="al-subhead">${escHtml(cfg.ui.viz.stack)}</div>
          <div class="al-stack-box">${stackItems}</div>
        </div>
      </div>`;
  }

  function renderStageCh03(st) {
    if (st.mode === "ms") {
      const maxV = Math.max.apply(null, st.arr);
      const bars = st.arr
        .map((v, i) => {
          const h = Math.max(24, Math.round((v / maxV) * 126));
          const inMerged = st.mergedRange && i >= st.mergedRange[0] && i < st.mergedRange[1];
          const inRange = st.range && i >= st.range[0] && i < st.range[1];
          const cls = st.done || inMerged ? "al-bar is-hit" : inRange ? "al-bar is-active" : "al-bar is-dim";
          return `<div class="al-bar-col"><div class="${cls}" style="height:${h}px">${v}</div><span class="al-bar-idx">${i}</span></div>`;
        })
        .join("");
      stageEl.innerHTML = `<div class="al-bars">${bars}</div>`;
      return;
    }

    const cells = st.nums
      .map((v, i) => {
        const out = i < st.left || i > st.right;
        const isMid = i === st.mid;
        const cls =
          isMid && st.found
            ? "al-cell al-done"
            : isMid
              ? "al-cell al-active"
              : out
                ? "al-cell al-dim"
                : "al-cell";
        const tags = [];
        if (i === st.left) tags.push("L");
        if (isMid) tags.push("M");
        if (i === st.right) tags.push("R");
        return `<div class="${cls}">
          <span class="al-cell-idx">${i}</span>
          <span class="al-cell-val">${v}</span>
          <span class="al-cell-tag">${tags.join("/")}</span>
        </div>`;
      })
      .join("");
    stageEl.innerHTML = `<div class="al-tape">${cells}</div>`;
  }

  function renderStageCh04(st) {
    if (st.mode === "bst") {
      let svg = `<svg class="al-svg" viewBox="0 0 480 220" role="img" aria-label="BST Search Path">`;
      for (const nd of st.nodes) {
        for (const childId of [nd.left, nd.right]) {
          if (childId === -1) continue;
          const ch = st.nodes[childId];
          const onPath = st.path.includes(nd.id) && st.path.includes(ch.id);
          svg += `<line x1="${nd.x}" y1="${nd.y}" x2="${ch.x}" y2="${ch.y}" stroke="${onPath ? "#146c35" : "#cfc7b8"}" stroke-width="${onPath ? 3 : 1.8}"/>`;
        }
      }
      for (const nd of st.nodes) {
        const isCurr = nd.id === st.curr;
        const inPath = st.path.includes(nd.id);
        const fill = isCurr && st.found ? "#146c35" : isCurr ? "#fef3c7" : inPath ? "#eef8f1" : "#ffffff";
        const textC = isCurr && st.found ? "#ffffff" : "#1c1917";
        const stroke = isCurr ? "#b45309" : inPath ? "#146c35" : "#1c1917";
        svg += `<circle cx="${nd.x}" cy="${nd.y}" r="22" fill="${fill}" stroke="${stroke}" stroke-width="${isCurr ? 3 : 1.8}"/>`;
        svg += `<text x="${nd.x}" y="${nd.y + 5}" text-anchor="middle" font-size="14" font-weight="700" font-family="var(--font-mono)" fill="${textC}">${nd.val}</text>`;
      }
      svg += `</svg>`;
      stageEl.innerHTML = svg;
      return;
    }

    const cells = st.nums
      .map((v, i) => {
        const isHit = st.hitPair && (i === st.hitPair[0] || i === st.hitPair[1]);
        const cls = isHit ? "al-cell al-done" : i === st.i ? "al-cell al-active" : "al-cell";
        return `<div class="${cls}"><span class="al-cell-idx">${i}</span><span class="al-cell-val">${v}</span></div>`;
      })
      .join("");
    const entries = Object.keys(st.seen);
    const mapHtml = entries.length
      ? entries
          .map((k) => {
            const hit = st.need !== null && String(st.need) === k && st.hitPair;
            return `<span class="al-kv ${hit ? "is-hit" : ""}">${escHtml(k)} → idx ${st.seen[k]}</span>`;
          })
          .join("")
      : `<span class="al-empty">${escHtml(cfg.ui.viz.empty)}</span>`;

    stageEl.innerHTML = `
      <div class="al-tape">${cells}</div>
      <div class="al-subhead" style="margin-top:0.85rem;">${escHtml(cfg.ui.viz.hashmap)}</div>
      <div class="al-kv-row">${mapHtml}</div>`;
  }

  function renderStageCh05(st) {
    const pathEdges = new Set();
    for (let k = 0; k < st.path.length - 1; k++) {
      pathEdges.add(st.path[k] + "-" + st.path[k + 1]);
      pathEdges.add(st.path[k + 1] + "-" + st.path[k]);
    }
    let svg = `<svg class="al-svg" viewBox="0 0 490 220" role="img" aria-label="Graph BFS DFS Traversal">`;
    for (const [u, v] of st.edges) {
      const isP = pathEdges.has(u + "-" + v);
      svg += `<line x1="${st.pos[u].x}" y1="${st.pos[u].y}" x2="${st.pos[v].x}" y2="${st.pos[v].y}" stroke="${isP ? "#146c35" : "#cfc7b8"}" stroke-width="${isP ? 3.5 : 2}"/>`;
    }
    for (const id of Object.keys(st.pos)) {
      const p = st.pos[id];
      const isCurr = st.curr === id;
      const inPath = st.path.includes(id);
      const inFront = st.frontier.includes(id);
      const isVis = st.visited.includes(id);
      const fill = inPath ? "#146c35" : isCurr ? "#fef3c7" : inFront ? "#e0f2fe" : isVis ? "#eef8f1" : "#ffffff";
      const textC = inPath ? "#ffffff" : "#1c1917";
      const stroke = isCurr ? "#b45309" : inPath || isVis ? "#146c35" : inFront ? "#0284c7" : "#1c1917";
      svg += `<circle cx="${p.x}" cy="${p.y}" r="22" fill="${fill}" stroke="${stroke}" stroke-width="${isCurr || inPath ? 3 : 1.8}"/>`;
      svg += `<text x="${p.x}" y="${p.y + 5}" text-anchor="middle" font-size="15" font-weight="700" font-family="var(--font-mono)" fill="${textC}">${id}</text>`;
      if (st.dist && Object.prototype.hasOwnProperty.call(st.dist, id)) {
        svg += `<text x="${p.x}" y="${p.y + 35}" text-anchor="middle" font-size="10.5" font-family="var(--font-mono)" fill="#57534e">d=${st.dist[id]}</text>`;
      }
    }
    svg += `</svg>`;

    const fLabel = st.mode === "dfs" ? cfg.ui.viz.stack : cfg.ui.viz.queue;
    const fItems = st.frontier.length
      ? st.frontier.map((x) => `<span class="al-kv">${x}</span>`).join("")
      : `<span class="al-empty">${escHtml(cfg.ui.viz.empty)}</span>`;
    const vItems = st.visited.map((x) => `<span class="al-kv is-hit">${x}</span>`).join("");

    stageEl.innerHTML = `${svg}
      <div class="al-graph-meta">
        <div><div class="al-subhead">${escHtml(fLabel)}</div><div class="al-kv-row">${fItems}</div></div>
        <div><div class="al-subhead">${escHtml(cfg.ui.viz.visited)}</div><div class="al-kv-row">${vItems}</div></div>
      </div>`;
  }

  function renderStageCh06(st) {
    if (st.mode === "knapsack") {
      const cap = st.cap;
      let tbl = `<div class="table-responsive"><table class="al-dp-table"><thead><tr><th>${escHtml(cfg.ui.viz.item_prefix)} \\ ${escHtml(cfg.ui.viz.cap_label)}</th>`;
      for (let w = 0; w <= cap; w++) tbl += `<th>${w}</th>`;
      tbl += `</tr></thead><tbody>`;
      for (let i = 0; i <= st.items.length; i++) {
        const lbl = i === 0 ? "0" : `${st.items[i - 1].name} (w${st.items[i - 1].wt}, v${st.items[i - 1].val})`;
        tbl += `<tr><th>${escHtml(lbl)}</th>`;
        for (let w = 0; w <= cap; w++) {
          const isCur = st.curCell && st.curCell[0] === i && st.curCell[1] === w;
          const isRef = st.refs.some((r) => r[0] === i && r[1] === w);
          const cls = isCur ? "is-cur" : isRef ? "is-ref" : "";
          tbl += `<td class="${cls}">${st.dp[i][w]}</td>`;
        }
        tbl += `</tr>`;
      }
      tbl += `</tbody></table></div>`;
      stageEl.innerHTML = tbl;
      return;
    }

    const cells = st.dp
      .map((val, i) => {
        const isCur = i === st.idx;
        const isDep = st.idx >= 2 && (i === st.idx - 1 || i === st.idx - 2);
        const cls = isCur ? "al-cell al-done" : isDep ? "al-cell al-warn" : val === null ? "al-cell al-dim" : "al-cell";
        return `<div class="${cls}">
          <span class="al-cell-idx">dp[${i}]</span>
          <span class="al-cell-val">${val === null ? "·" : val}</span>
        </div>`;
      })
      .join("");
    stageEl.innerHTML = `<div class="al-tape">${cells}</div>`;
  }

  function renderStageCh07(st) {
    const h = st.heap;
    const coords = [
      { x: 240, y: 34 },
      { x: 128, y: 98 },
      { x: 352, y: 98 },
      { x: 72, y: 164 },
      { x: 184, y: 164 },
      { x: 296, y: 164 },
      { x: 408, y: 164 },
    ];
    let svg = `<svg class="al-svg" viewBox="0 0 480 198" role="img" aria-label="Binary MinHeap Tree">`;
    for (let i = 1; i < h.length && i < coords.length; i++) {
      const p = Math.floor((i - 1) / 2);
      const swapped = st.swapPair.includes(i) && st.swapPair.includes(p);
      svg += `<line x1="${coords[p].x}" y1="${coords[p].y}" x2="${coords[i].x}" y2="${coords[i].y}" stroke="${swapped ? "#b45309" : "#cfc7b8"}" stroke-width="${swapped ? 3.2 : 1.8}"/>`;
    }
    for (let i = 0; i < h.length && i < coords.length; i++) {
      const c = coords[i];
      const isSwap = st.swapPair.includes(i);
      const isAct = st.active === i;
      const fill = isSwap ? "#fef3c7" : isAct ? "#eef8f1" : i === 0 ? "#146c35" : "#ffffff";
      const textC = !isSwap && !isAct && i === 0 ? "#ffffff" : "#1c1917";
      const stroke = isSwap ? "#b45309" : isAct || i === 0 ? "#146c35" : "#1c1917";
      svg += `<circle cx="${c.x}" cy="${c.y}" r="21" fill="${fill}" stroke="${stroke}" stroke-width="${isSwap || isAct ? 3 : 1.8}"/>`;
      svg += `<text x="${c.x}" y="${c.y + 5}" text-anchor="middle" font-size="14" font-weight="700" font-family="var(--font-mono)" fill="${textC}">${h[i]}</text>`;
      svg += `<text x="${c.x}" y="${c.y - 26}" text-anchor="middle" font-size="10" font-family="var(--font-mono)" fill="#78716c">[${i}]</text>`;
    }
    svg += `</svg>`;

    const arrCells = h.length
      ? h
          .map((v, i) => {
            const isSwap = st.swapPair.includes(i);
            const cls = isSwap ? "al-cell al-warn" : i === st.active ? "al-cell al-active" : i === 0 ? "al-cell al-done" : "al-cell";
            return `<div class="${cls}"><span class="al-cell-idx">${i}</span><span class="al-cell-val">${v}</span></div>`;
          })
          .join("")
      : `<div class="al-empty">${escHtml(cfg.ui.viz.empty)}</div>`;

    stageEl.innerHTML = `${svg}
      <div class="al-subhead" style="margin-top:0.4rem;">${escHtml(cfg.ui.viz.array)}</div>
      <div class="al-tape">${arrCells}</div>`;
  }

  /* =========================================================================
     Controller & Event Binding
     ========================================================================= */

  let activePreset = cfg.presets && cfg.presets.length ? cfg.presets[0].id : "default";
  let steps = [];
  let curIdx = 0;
  let timer = null;
  let speedMs = 900;
  let renderedCodeKey = "";

  function stopPlay() {
    if (timer) {
      clearInterval(timer);
      timer = null;
    }
    if (btnPlay) {
      btnPlay.textContent = "▶ " + cfg.ui.btn_play;
      btnPlay.setAttribute("aria-pressed", "false");
    }
  }

  function startPlay() {
    stopPlay();
    if (curIdx >= steps.length - 1) curIdx = 0;
    if (btnPlay) {
      btnPlay.textContent = "⏸ " + cfg.ui.btn_pause;
      btnPlay.setAttribute("aria-pressed", "true");
    }
    renderStep(curIdx);
    timer = setInterval(() => {
      if (curIdx < steps.length - 1) {
        curIdx++;
        renderStep(curIdx);
      } else {
        stopPlay();
      }
    }, speedMs);
  }

  function renderCode(codeKey, activeLine) {
    const lines = (cfg.code && cfg.code[codeKey]) || [];
    if (renderedCodeKey !== codeKey) {
      codeEl.innerHTML = lines
        .map(
          (ln, i) =>
            `<div class="al-code-line" data-ln="${i + 1}"><span class="al-ln">${i + 1}</span><span>${escHtml(ln)}</span></div>`
        )
        .join("");
      renderedCodeKey = codeKey;
    }
    codeEl.querySelectorAll(".al-code-line").forEach((el) => {
      el.classList.toggle("is-active", Number(el.dataset.ln) === activeLine);
    });
  }

  function renderStep(idx) {
    if (!steps.length) return;
    curIdx = Math.max(0, Math.min(steps.length - 1, idx));
    const step = steps[curIdx];

    switch (cfg.chapter) {
      case "ch01": renderStageCh01(step.state); break;
      case "ch02": renderStageCh02(step.state); break;
      case "ch03": renderStageCh03(step.state); break;
      case "ch04": renderStageCh04(step.state); break;
      case "ch05": renderStageCh05(step.state); break;
      case "ch06": renderStageCh06(step.state); break;
      case "ch07": renderStageCh07(step.state); break;
    }

    renderCode(step.codeKey, step.line);
    noteEl.textContent = step.msg;
    varsEl.innerHTML = Object.keys(step.vars || {})
      .map((k) => `<span class="al-var-pill"><strong>${escHtml(k)}</strong> = ${escHtml(step.vars[k])}</span>`)
      .join("");

    stepTextEl.textContent = cfg.ui.label_step
      .replace("{cur}", String(curIdx + 1))
      .replace("{tot}", String(steps.length));
    scrubEl.max = String(Math.max(0, steps.length - 1));
    scrubEl.value = String(curIdx);

    btnPrev.disabled = curIdx === 0;
    btnNext.disabled = curIdx === steps.length - 1;

    if (curIdx === steps.length - 1 && steps.length > 1) {
      markChapterDone(cfg.chapter);
    }
  }

  function loadPreset(presetId) {
    stopPlay();
    activePreset = presetId;
    steps = buildSteps(cfg.chapter, presetId);
    curIdx = 0;
    presetBarEl.querySelectorAll(".al-preset-btn").forEach((b) => {
      const on = b.dataset.preset === presetId;
      b.classList.toggle("is-active", on);
      b.setAttribute("aria-pressed", String(on));
    });
    renderStep(0);
  }

  // Render preset buttons
  presetBarEl.innerHTML = (cfg.presets || [])
    .map(
      (p) =>
        `<button type="button" class="al-preset-btn" data-preset="${escHtml(p.id)}" aria-pressed="false">${escHtml(p.label)}</button>`
    )
    .join("");
  presetBarEl.addEventListener("click", (e) => {
    const btn = e.target.closest(".al-preset-btn");
    if (btn && btn.dataset.preset) loadPreset(btn.dataset.preset);
  });

  btnReset.addEventListener("click", () => {
    stopPlay();
    renderStep(0);
  });
  btnPrev.addEventListener("click", () => {
    stopPlay();
    if (curIdx > 0) renderStep(curIdx - 1);
  });
  btnNext.addEventListener("click", () => {
    stopPlay();
    if (curIdx < steps.length - 1) renderStep(curIdx + 1);
  });
  btnPlay.addEventListener("click", () => {
    if (timer) stopPlay();
    else startPlay();
  });
  scrubEl.addEventListener("input", () => {
    stopPlay();
    renderStep(Number(scrubEl.value));
  });
  speedEl.addEventListener("change", () => {
    speedMs = Number(speedEl.value) || 900;
    if (timer) startPlay();
  });

  // Scoped keyboard shortcuts (never hijack page scrolling unless focused inside the lab)
  root.addEventListener("keydown", (e) => {
    if (e.target && (e.target.tagName === "INPUT" && e.target.type !== "range" || e.target.tagName === "TEXTAREA")) return;
    if (e.key === "ArrowRight") {
      e.preventDefault();
      stopPlay();
      if (curIdx < steps.length - 1) renderStep(curIdx + 1);
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      stopPlay();
      if (curIdx > 0) renderStep(curIdx - 1);
    } else if (e.key === " ") {
      e.preventDefault();
      if (timer) stopPlay();
      else startPlay();
    } else if (e.key === "r" || e.key === "R") {
      e.preventDefault();
      stopPlay();
      renderStep(0);
    }
  });

  renderProgress();
  loadPreset(activePreset);
})();
