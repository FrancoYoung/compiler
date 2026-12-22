/* Minimalist 4-Member × Textbook Theory Graphviz Controller */
(function () {
  let CATALOG = null;
  let THEORY = null;
  let IO_LAST = null;
  let IO_EXPECT = null;
  let M1_FLOW_GV = null;
  let M1_TRACE_GV = null;
  let M1_TOKENS = [];
  let M2_LAST = null;
  let M3_LAST = null;
  let M3_DFS_STEP = -1; // -1 = show all actions
  let M3_DFS_TIMER = null;
  let M4_TRACE = null;
  let M4_LOADED = false;

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  async function apiCompile(source, stage) {
    return fetch("/api/compile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source, stage }),
    }).then((r) => r.json());
  }

  function switchMember(id) {
    document.querySelectorAll(".member-tab").forEach((b) => b.classList.toggle("active", b.dataset.member === id));
    document.querySelectorAll(".member-panel").forEach((p) => p.classList.toggle("active", p.id === `panel-${id}`));
    if (id === "m1") requestAnimationFrame(mountM1Active);
    if (id === "m2") requestAnimationFrame(mountM2Active);
    if (id === "m3") requestAnimationFrame(mountM3Active);
    if (id === "m4") {
      if (!M4_LOADED) { M4_LOADED = true; loadMember4(5); }
      else if (M4_TRACE) requestAnimationFrame(mountM4Graphs);
    }
  }

  // ============================================================
  // Module 0: Direct Compiler Input & Output Showcase
  // ============================================================

  function setIoNode(step, cls, text) {
    const el = document.querySelector(`#io-pipe-strip .io-node[data-step="${step}"]`);
    if (!el) return;
    el.className = `io-node ${["lex", "ast", "sema", "ir"].includes(step) ? "clickable " : ""}${cls}`;
    el.querySelector("span").textContent = text;
  }

  function renderIoOutPane() {
    const active = document.querySelector("#io-out-tabs .v-tab.active")?.dataset.out || "ir";
    const cliMap = { ir: "--ir", lex: "--lex", ast: "--ast", sema: "--sema", dot: "--ast-dot" };
    $("io-cli-cmd").textContent = `python compiler/src/main.py ${cliMap[active] || "--ir"} input.sy`;
    const pre = $("io-out-pre");
    if (!IO_LAST) { pre.textContent = ""; return; }

    if (active === "ir") {
      pre.innerHTML = highlightIr(IO_LAST.stage44?.ir_text || "");
    } else if (active === "lex") {
      pre.textContent = IO_LAST.stage42?.formatted || "(无词法输出)";
    } else if (active === "ast") {
      pre.textContent = IO_LAST.stage43?.ast_text || "(语法/词法阶段报错，未构造 AST)";
    } else if (active === "sema") {
      pre.textContent = IO_LAST.stage44?.symbol_table_text || "(语义阶段未完成，无符号表输出)";
    } else if (active === "dot") {
      pre.textContent = IO_LAST.stage43?.ast_dot || "(语法/词法阶段报错，无 DOT 输出)";
    }
  }

  function initIoModule() {
    const s6 = CATALOG.task41.student6;
    const findS = (n) => s6.find((x) => x.name === n);
    const presets = [
      { label: "my_01 递归GCD(有输入)", ...findS("my_01_gcd_rec"), is_error: false },
      { label: "my_06 冒泡排序(数组I/O)", ...findS("my_06_array_io_sort"), is_error: false },
      { label: "my_04 浮点转换(有输入)", ...findS("my_04_float_conv"), is_error: false },
      { label: "my_05 短路+块遮蔽", ...findS("my_05_short_circuit_scope"), is_error: false },
      { label: "my_03 多维矩阵补零", ...findS("my_03_matrix_param"), is_error: false },
      { label: "词法错A (L1 非法~)", code: CATALOG.task42.presets[7].code, stdin: "", expected_stdout: null, expected_exit: 1, is_error: true },
      { label: "语法错B (L3 缺分号)", code: CATALOG.task43.presets[8].code, stdin: "", expected_stdout: null, expected_exit: 1, is_error: true },
      { label: "语义错7 (小数下标)", code: CATALOG.task44.semantic_errors[6].example, stdin: "", expected_stdout: null, expected_exit: 1, is_error: true },
    ];

    const host = $("io-presets");
    host.innerHTML = presets.map((p, i) => `
      <button type="button" class="chip ${p.is_error ? "err-chip" : ""} ${i === 0 ? "active" : ""}" data-i="${i}">
        ${esc(p.label)}
      </button>
    `).join("");

    function selectPreset(i) {
      const p = presets[i];
      host.querySelectorAll(".chip").forEach((x, idx) => x.classList.toggle("active", idx === i));
      $("io-code").value = p.code;
      $("io-stdin").value = (p.stdin || "").trim();
      IO_EXPECT = p.is_error ? null : { stdout: p.expected_stdout, exit: p.expected_exit };
      $("io-expect-tag").textContent = p.is_error
        ? "反例：预期编译报错 (exit=1)"
        : `预期 stdout=${JSON.stringify(p.expected_stdout)} exit=${p.expected_exit}`;
      runIoCompile();
    }

    host.querySelectorAll(".chip").forEach((b) => {
      b.onclick = () => selectPreset(Number(b.dataset.i));
    });

    $("io-out-tabs").querySelectorAll(".v-tab").forEach((t) => {
      t.onclick = () => {
        $("io-out-tabs").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x === t));
        renderIoOutPane();
      };
    });

    // Clicking pipeline nodes jumps straight to that stage's CLI output tab
    document.querySelectorAll("#io-pipe-strip .io-node.clickable").forEach((n) => {
      n.onclick = () => {
        const s = n.dataset.step;
        $("io-out-tabs").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x.dataset.out === s));
        renderIoOutPane();
      };
    });

    $("io-compile-btn").onclick = runIoCompile;
    $("io-run-btn").onclick = runIoExecute;
    $("io-copy-out").onclick = async () => {
      try {
        await navigator.clipboard.writeText($("io-out-pre").textContent || "");
        $("io-copy-out").textContent = "已复制 ✓";
        setTimeout(() => { $("io-copy-out").textContent = "复制当前输出"; }, 1400);
      } catch {}
    };

    selectPreset(0);
  }

  async function runIoCompile() {
    const res = await apiCompile($("io-code").value, "all");
    IO_LAST = res;

    setIoNode("lex", res.stage42.ok ? "ok" : "err", res.stage42.ok ? `${res.stage42.token_count} 词` : "错误 A");
    if (!res.stage42.ok) {
      setIoNode("ast", "skip", "阻断");
      setIoNode("sema", "skip", "阻断");
      setIoNode("ir", "skip", "阻断");
      setIoNode("run", "skip", "禁止运行");
    } else if (!res.stage43?.ok) {
      setIoNode("ast", "err", "错误 B");
      setIoNode("sema", "skip", "阻断");
      setIoNode("ir", "skip", "阻断");
      setIoNode("run", "skip", "禁止运行");
    } else if (!res.stage44?.ok) {
      setIoNode("ast", "ok", "AST ✓");
      setIoNode("sema", "err", `错误 ${res.stage44.triggered_error_codes.join(",")}`);
      setIoNode("ir", "skip", "阻断");
      setIoNode("run", "skip", "禁止运行");
    } else {
      setIoNode("ast", "ok", "AST ✓");
      setIoNode("sema", "ok", `${res.stage44.symbols.length} 符号`);
      setIoNode("ir", "ok", `${res.stage44.ir_line_count} 行`);
      setIoNode("run", "", "待运行");
    }

    const card = $("io-result-card");
    if (res.ok) {
      card.className = "io-result-card ok";
      card.innerHTML = `
        <div class="io-res-row">
          <span class="pill ok">✅ 编译通过</span>
          <span class="pill">编译器退出码: <code>0</code></span>
          <span class="pill">生成 <code>${res.stage44.ir_line_count}</code> 行 LLVM IR</span>
          <span class="muted" style="margin-left:auto;">耗时 ${res.elapsed_ms} ms</span>
        </div>
        <div class="muted">点击左侧「⚡ 编译并执行」即可用 WSL LLVM 21.1.8 + sylib-mini.c 实时运行并显示程序 <code>stdout</code> 与退出码。</div>
      `;
    } else {
      const errs = (res.stage44?.errors?.length ? res.stage44.errors : (res.stage43?.errors?.length ? res.stage43.errors : res.stage42.errors)) || [];
      card.className = "io-result-card err";
      card.innerHTML = `
        <div class="io-res-row">
          <span class="pill err">❌ 编译失败（阶段 ${esc(res.failed_stage)} 拦截）</span>
          <span class="pill err">编译器退出码: <code>1</code></span>
          <span class="pill warn">已按规范抑制正常 IR 产物输出</span>
        </div>
        <div><strong>标准错误输出 (<code>stderr</code>)：</strong></div>
        <pre class="io-stderr-box">${esc(errs.map((e) => e.formatted).join("\n"))}</pre>
      `;
    }
    renderIoOutPane();
  }

  async function runIoExecute() {
    await runIoCompile();
    if (!IO_LAST?.ok) return;

    const btn = $("io-run-btn");
    const card = $("io-result-card");
    btn.disabled = true;
    btn.textContent = "⏳ 编译链接运行中...";
    setIoNode("run", "", "运行中...");
    card.className = "io-result-card";
    card.innerHTML = '<div class="muted">正在调用 WSL <code>llvm-as</code> → <code>opt -passes=verify</code> → <code>clang -O0 + sylib-mini.c</code> 运行程序...</div>';

    try {
      const r = await fetch("/api/execute", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source: $("io-code").value, stdin: $("io-stdin").value + "\n" }),
      }).then((x) => x.json());

      if (!r.ok) {
        setIoNode("run", "err", "失败");
        card.className = "io-result-card err";
        card.innerHTML = `<pre class="io-stderr-box">${esc(r.error || "校验或运行失败")}</pre>`;
        return;
      }

      setIoNode("run", "ok", `exit=${r.exit_code}`);
      let cmpPill = "";
      if (IO_EXPECT) {
        const matched = r.stdout === IO_EXPECT.stdout && r.exit_code === IO_EXPECT.exit;
        cmpPill = matched
          ? '<span class="pill ok">🎯 与预期结果逐字节一致</span>'
          : '<span class="pill warn">已按当前输入运行（与预设预期不同）</span>';
      }
      card.className = "io-result-card ok";
      card.innerHTML = `
        <div class="io-res-row">
          <span class="pill ok">llvm-as ✓</span>
          <span class="pill ok">opt verify ✓</span>
          <span class="pill ok">clang + sylib-mini ✓</span>
          <span class="pill">程序退出码: <code>${r.exit_code}</code></span>
          ${cmpPill}
          <span class="muted" style="margin-left:auto;">${r.elapsed_ms} ms</span>
        </div>
        <div><strong>程序标准输出 (<code>stdout</code>)：</strong></div>
        <pre class="io-stdout-box">${esc(r.stdout === "" ? "(无标准输出)" : r.stdout)}</pre>
      `;
    } finally {
      btn.disabled = false;
      btn.textContent = "⚡ 编译并执行（LLVM 校验 + 输出结果）";
    }
  }

  // ============================================================
  // Member 1: Thompson NFA -> DFA + Live Character DFA Trace
  // ============================================================

  function switchM1View(v) {
    $("m1-views").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x.dataset.v === v));
    ["dfa", "trace", "flow"].forEach((k) => $(`m1-pane-${k}`).classList.toggle("active", k === v));
    mountM1Active();
  }

  function mountM1Active() {
    const v = document.querySelector("#m1-views .v-tab.active")?.dataset.v || "dfa";
    if (v === "dfa" && THEORY) {
      const rule = document.querySelector("#m1-dfa-rules .chip.active")?.dataset.rule || "number";
      const gv = THEORY[`nfa_dfa_${rule}`] || THEORY.lexer_dfa;
      window.GvViewer.mount($("m1-gv-dfa"), gv, `member1-nfa-dfa-${rule}`);
    }
    if (v === "trace" && M1_TRACE_GV) {
      window.GvViewer.mount($("m1-gv-trace"), M1_TRACE_GV, "member1-dfa-trace");
    }
    if (v === "flow" && M1_FLOW_GV) {
      window.GvViewer.mount($("m1-gv-flow"), M1_FLOW_GV, "member1-tokens");
    }
  }

  function initMember1() {
    const picks = [
      { label: "表6 T1 最小程序", ...CATALOG.task42.presets[0] },
      { label: "表6 T5 递归/<=", ...CATALOG.task42.presets[4] },
      { label: "表6 T6 浮点进制", ...CATALOG.task42.presets[5] },
      { label: "表6 T7 八/十六进制", ...CATALOG.task42.presets[6] },
      { label: "L1 非法字符 ~", ...CATALOG.task42.presets[7] },
      { label: "多错误恢复 (4错)", ...CATALOG.task42.presets[8] },
    ];
    const host = $("m1-presets");
    host.innerHTML = picks.map((p, i) => `
      <button type="button" class="chip ${p.is_error ? "err-chip" : ""} ${i === 2 ? "active" : ""}" data-i="${i}">
        ${esc(p.label)}
      </button>
    `).join("");

    host.querySelectorAll(".chip").forEach((b) => {
      b.onclick = () => {
        host.querySelectorAll(".chip").forEach((x) => x.classList.toggle("active", x === b));
        $("m1-code").value = picks[Number(b.dataset.i)].code;
        runMember1();
      };
    });

    $("m1-views").querySelectorAll(".v-tab").forEach((t) => {
      t.onclick = () => switchM1View(t.dataset.v);
    });

    $("m1-dfa-rules").querySelectorAll(".chip").forEach((c) => {
      c.onclick = () => {
        $("m1-dfa-rules").querySelectorAll(".chip").forEach((x) => x.classList.toggle("active", x === c));
        mountM1Active();
      };
    });

    $("m1-run").onclick = () => { switchM1View("trace"); runMember1(); };
    $("m1-code").value = picks[2].code;
    runMember1();
  }

  async function runMember1() {
    const src = $("m1-code").value;
    const res = await apiCompile(src, "lex");
    const s42 = res.stage42;
    M1_TOKENS = s42.tokens || [];

    const st = $("m1-status");
    st.className = `pill right ${s42.ok ? "ok" : "err"}`;
    st.textContent = s42.ok ? `识别成功 · ${s42.token_count} 个单词` : `词法错误 A (${s42.errors.length}处)`;

    const lines = src.split("\n");
    const offs = [0];
    for (let i = 0; i < lines.length; i++) offs.push(offs[i] + lines[i].length + 1);
    let html = "", cur = 0;
    for (let idx = 0; idx < s42.tokens.length; idx++) {
      const t = s42.tokens[idx];
      const s = (offs[t.line - 1] ?? 0) + (t.column - 1);
      const e = s + t.length;
      if (s < cur || s > src.length) continue;
      if (s > cur) html += esc(src.slice(cur, s));
      html += `<span class="tok ${t.category}" data-tidx="${idx}" style="cursor:pointer;" title="点击查看 ${t.text} 的 DFA 识别路径">${esc(src.slice(s, e))}</span>`;
      cur = e;
    }
    if (cur < src.length) html += esc(src.slice(cur));
    const colBox = $("m1-colored");
    colBox.innerHTML = html;
    colBox.querySelectorAll(".tok[data-tidx]").forEach((sp) => {
      sp.onclick = async () => {
        const tok = M1_TOKENS[Number(sp.dataset.tidx)];
        if (!tok) return;
        $("m1-trace-bar").innerHTML = `<strong>当前 DFA 逐字符追踪单词：</strong><code>${esc(tok.text)}</code>（类别：<code>${esc(tok.kind)}</code> · 第 ${tok.line} 行第 ${tok.column} 列）`;
        M1_TRACE_GV = await fetch("/api/dfa-trace", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ lexeme: tok.text, kind: tok.kind, value: tok.value, base: tok.base }),
        }).then((r) => r.json());
        switchM1View("trace");
      };
    });

    const names = { keyword: "关键字", ident: "标识符", int: "整数", float: "浮点", operator: "运算符", delim: "分界符" };
    $("m1-bars").innerHTML = Object.entries(s42.category_counts)
      .map(([k, v]) => `<span class="m-bar">${names[k] || k}: ${v}</span>`).join("");

    M1_FLOW_GV = s42.graphviz;
    M1_TRACE_GV = s42.dfa_trace_graphviz;
    if (s42.default_trace_lexeme) {
      $("m1-trace-bar").innerHTML = `<strong>当前 DFA 逐字符追踪单词：</strong><code>${esc(s42.default_trace_lexeme)}</code>（可点击左侧源码中任意高亮单词切换）`;
    }
    mountM1Active();
  }

  // ============================================================
  // Member 2: Parse Tree (分析树) vs Syntax Tree (语法树 / AST)
  // ============================================================

  function mountM2Active() {
    const v = document.querySelector("#m2-views .v-tab.active")?.dataset.v || "compare";
    if (v === "compare" && M2_LAST?.compare_graphviz) window.GvViewer.mount($("m2-gv-compare"), M2_LAST.compare_graphviz, "member2-cst-vs-ast");
    if (v === "cst" && M2_LAST?.parse_tree_graphviz) window.GvViewer.mount($("m2-gv-cst"), M2_LAST.parse_tree_graphviz, "member2-parse-tree");
    if (v === "ast" && M2_LAST?.graphviz) window.GvViewer.mount($("m2-gv-ast"), M2_LAST.graphviz, "member2-syntax-tree-ast");
    if (v === "theory" && THEORY?.parser_theory) window.GvViewer.mount($("m2-gv-theory"), THEORY.parser_theory, "member2-lr-vs-allstar");
  }

  function initMember2() {
    const picks = [
      { label: "书本经典 1+2*3", code: "int main() {\n    return 1 + 2 * 3;\n}\n", is_error: false },
      { label: "表8 T3 悬空else", ...CATALOG.task43.presets[2] },
      { label: "表8 T4 while", ...CATALOG.task43.presets[3] },
      { label: "表8 T5 递归fact", ...CATALOG.task43.presets[4] },
      { label: "表8 T6 多维浮点", ...CATALOG.task43.presets[5] },
      { label: "L2 缺右方括号", ...CATALOG.task43.presets[7] },
      { label: "L3 缺分号", ...CATALOG.task43.presets[8] },
      { label: "Exp/Cond 隔离", ...CATALOG.task43.presets[9] },
    ];
    const host = $("m2-presets");
    host.innerHTML = picks.map((p, i) => `
      <button type="button" class="chip ${p.is_error ? "err-chip" : ""} ${i === 0 ? "active" : ""}" data-i="${i}">
        ${esc(p.label)}
      </button>
    `).join("");

    host.querySelectorAll(".chip").forEach((b) => {
      b.onclick = () => {
        host.querySelectorAll(".chip").forEach((x) => x.classList.toggle("active", x === b));
        $("m2-code").value = picks[Number(b.dataset.i)].code;
        if (document.querySelector("#m2-views .v-tab.active")?.dataset.v === "theory") {
          $("m2-views").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x.dataset.v === "compare"));
          ["compare", "cst", "ast", "theory"].forEach((v) => $(`m2-pane-${v}`).classList.toggle("active", v === "compare"));
        }
        runMember2();
      };
    });

    $("m2-views").querySelectorAll(".v-tab").forEach((t) => {
      t.onclick = () => {
        $("m2-views").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x === t));
        ["compare", "cst", "ast", "theory"].forEach((v) => $(`m2-pane-${v}`).classList.toggle("active", v === t.dataset.v));
        mountM2Active();
      };
    });

    $("m2-run").onclick = runMember2;
    $("m2-code").value = picks[0].code;
    runMember2();
  }

  async function runMember2() {
    const res = await apiCompile($("m2-code").value, "ast");
    const ok = res.stage43 && res.stage43.ok;
    const st = $("m2-status");
    st.className = `pill right ${ok ? "ok" : "err"}`;
    if (ok) {
      const c = res.stage43.cst_node_count || 0;
      const a = res.stage43.ast_node_count || 0;
      const pct = c > 0 ? Math.round((1 - a / c) * 100) : 0;
      st.textContent = `分析树 ${c} 节点 ➔ 语法树 ${a} 节点 (精简 ${pct}%)`;
    } else {
      st.textContent = `语法错误 B · exit=1`;
    }

    const errs = (res.stage43?.errors?.length ? res.stage43.errors : res.stage42?.errors) || [];
    const eb = $("m2-err-box");
    if (errs.length) {
      eb.classList.remove("hidden");
      eb.innerHTML = errs.map((e) => esc(e.formatted)).join("<br>");
    } else {
      eb.classList.add("hidden");
    }

    M2_LAST = res.stage43;
    mountM2Active();
  }

  // ============================================================
  // Member 3: SDT Annotated Tree, CFG, Scope Stack & LLVM IR
  // ============================================================

  function highlightIr(txt) {
    if (!txt) return '<span class="ir-cmt">; 存在语义错误，按规范已阻断 LLVM IR 生成</span>';
    return txt.split("\n").map((line) => {
      const e = esc(line);
      if (e.trim().startsWith(";")) return `<span class="ir-cmt">${e}</span>`;
      if (/^[A-Za-z0-9_$.]+:/.test(e.trim())) return `<span class="ir-lbl">${e}</span>`;
      return e
        .replace(/\b(define|declare|ret|br|alloca|load|store|getelementptr|call|icmp|fcmp|add|sub|mul|sdiv|srem|fadd|fsub|fmul|fdiv|fneg|sitofp|fptosi|zext|xor|global|constant|inbounds|label|to|zeroinitializer)\b/g, '<span class="ir-kw">$1</span>')
        .replace(/\b(i32|i1|i8|float|void|ptr)\b/g, '<span class="ir-ty">$1</span>')
        .replace(/([@%][A-Za-z0-9_$.]+)/g, '<span class="ir-sym">$1</span>');
    }).join("\n");
  }

  function switchM3View(v) {
    $("m3-views").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x.dataset.v === v));
    ["sdt", "cfg", "scope", "ir"].forEach((k) => $(`m3-pane-${k}`).classList.toggle("active", k === v));
    mountM3Active();
  }

  function stopM3DfsPlay() {
    if (M3_DFS_TIMER) {
      clearInterval(M3_DFS_TIMER);
      M3_DFS_TIMER = null;
      const b = $("m3-dfs-play");
      if (b) b.textContent = "▶ 自动DFS";
    }
  }

  function applyM3DfsState() {
    const plan = M3_LAST?.stage44?.sdt_plan;
    const trace = plan?.dfs_trace || [];
    const total = trace.length;
    const host = $("m3-gv-sdt");
    const counter = $("m3-dfs-counter");
    const explain = $("m3-dfs-explain");
    const irBox = $("m3-dfs-ir");

    // Clear previous SVG DFS highlight classes
    host.querySelectorAll("g[id^='sdt_act_']").forEach((g) => {
      g.classList.remove("dfs-active", "dfs-done", "dfs-future");
    });

    if (total === 0) {
      counter.textContent = "无语义动作";
      explain.textContent = "当前代码未生成语义动作（可能存在前端错误）。";
      irBox.innerHTML = '<span class="ir-cmt">; 无中间代码发射</span>';
      return;
    }

    const showAll = M3_DFS_STEP < 0 || M3_DFS_STEP >= total;
    if (showAll) {
      counter.textContent = `全部 ${total} 个语义动作 (DFS 序 #1→#${total})`;
      explain.innerHTML = `<strong>深度优先遍历 (DFS) 全览：</strong>按从左到右先序执行 <span class="sl-pill l">↓L-继承</span>、后序执行 <span class="sl-pill s">↑S-综合</span> 与 <b>⚡IR发射</b>；点击「▶ 自动DFS」或「下一步」可逐步演示。`;
    } else {
      const cur = trace[M3_DFS_STEP];
      counter.textContent = `DFS 第 ${cur.step} / ${total} 步 · ${cur.attr_kind}`;
      explain.innerHTML = `<strong>${esc(cur.title)}：</strong>${esc(cur.detail)}`;
      trace.forEach((item, idx) => {
        const g = host.querySelector(`#${CSS.escape(item.node_id)}`);
        if (!g) return;
        if (idx < M3_DFS_STEP) g.classList.add("dfs-done");
        else if (idx === M3_DFS_STEP) g.classList.add("dfs-active");
        else g.classList.add("dfs-future");
      });
    }

    // Build progressive emitted LLVM IR list up to current DFS step
    const upto = showAll ? total - 1 : M3_DFS_STEP;
    const chunks = [];
    for (let i = 0; i <= upto; i++) {
      const it = trace[i];
      if (!it.emitted_ir) continue;
      const isCur = !showAll && i === M3_DFS_STEP;
      chunks.push(
        `<div class="dfs-ir-chunk ${isCur ? "active" : ""}">` +
        `<div class="dfs-ir-tag">; { #${it.action_no} ${esc(it.attr_kind)} }</div>` +
        `${highlightIr(it.emitted_ir)}` +
        `</div>`
      );
    }
    irBox.innerHTML = chunks.length
      ? chunks.join("")
      : '<span class="ir-cmt">; 当前 DFS 步骤仅更新属性/符号表，尚未发射 IR 指令</span>';
    if (!showAll) irBox.scrollTop = irBox.scrollHeight;
  }

  function renderM3SlVerdict() {
    const plan = M3_LAST?.stage44?.sdt_plan;
    const box = $("m3-sl-box");
    if (!plan) { box.innerHTML = ""; return; }
    const clsBadge = plan.is_l_attributed
      ? `<span class="pill c1">① 文法判定：${esc(plan.grammar_class)}</span>`
      : `<span class="pill ok">① 文法判定：${esc(plan.grammar_class)}</span>`;
    box.innerHTML = `
      <div class="sl-head">
        ${clsBadge}
        <span class="muted">${esc(plan.reason)}</span>
      </div>
      <div class="sl-pills">
        ${(plan.l_attrs || []).map((a) => `<span class="sl-pill l">↓ L-继承: ${esc(a)}</span>`).join("")}
        ${(plan.s_attrs || []).map((a) => `<span class="sl-pill s">↑ S-综合: ${esc(a)}</span>`).join("")}
      </div>
    `;
  }

  function mountM3Active() {
    if (!M3_LAST?.stage44) return;
    const active = document.querySelector("#m3-views .v-tab.active")?.dataset.v || "sdt";
    if (active === "sdt") {
      renderM3SlVerdict();
      window.GvViewer.mount($("m3-gv-sdt"), M3_LAST.stage44.sdt_graphviz, "member3-sdt-action-tree");
      setTimeout(applyM3DfsState, 60);
    }
    if (active === "cfg") window.GvViewer.mount($("m3-gv-cfg"), M3_LAST.stage44.cfg_graphviz, "member3-cfg");
    if (active === "scope") window.GvViewer.mount($("m3-gv-scope"), M3_LAST.stage44.scope_graphviz, "member3-scope");
  }

  function initMember3() {
    const s6 = CATALOG.task41.student6;
    const findS = (n) => s6.find((x) => x.name === n);
    // Start with T6 implicit float conversion — SUPER intuitive for SDT Annotated Tree!
    const picks = [
      { label: "表12 T6 隐式类型转换", code: CATALOG.task44.presets[5].code },
      { label: "my_05 短路+块遮蔽", code: findS("my_05_short_circuit_scope").code },
      { label: "my_03 多维数组补零", code: findS("my_03_matrix_param").code },
      { label: "my_04 浮点与转换", code: findS("my_04_float_conv").code },
      { label: "my_01 递归 GCD", code: findS("my_01_gcd_rec").code },
      { label: "表12 T5 if-else", code: CATALOG.task44.presets[4].code },
    ];

    const host = $("m3-presets");
    host.innerHTML = picks.map((p, i) => `
      <button type="button" class="chip ${i === 0 ? "active" : ""}" data-i="${i}">${esc(p.label)}</button>
    `).join("");
    host.querySelectorAll(".chip").forEach((b) => {
      b.onclick = () => {
        host.querySelectorAll(".chip").forEach((x) => x.classList.toggle("active", x === b));
        $("m3-err-chips").querySelectorAll(".e-pill").forEach((x) => x.classList.remove("active"));
        $("m3-code").value = picks[Number(b.dataset.i)].code;
        runMember3();
      };
    });

    const errs13 = CATALOG.task44.semantic_errors;
    $("m3-err-chips").innerHTML = errs13.map((e) => `
      <button type="button" class="e-pill" data-code="${e.code}" title="错误类型 ${e.code}: ${esc(e.name)}">E${e.code}</button>
    `).join("");
    $("m3-err-chips").querySelectorAll(".e-pill").forEach((b) => {
      b.onclick = () => {
        const item = errs13.find((x) => x.code === Number(b.dataset.code));
        host.querySelectorAll(".chip").forEach((x) => x.classList.remove("active"));
        switchM3View("cfg"); // Auto-show semantic error blocking diagram
        $("m3-code").value = item.example;
        runMember3();
      };
    });

    $("m3-views").querySelectorAll(".v-tab").forEach((t) => {
      t.onclick = () => switchM3View(t.dataset.v);
    });

    // DFS Stepper Controls
    $("m3-dfs-reset").onclick = () => { stopM3DfsPlay(); M3_DFS_STEP = 0; applyM3DfsState(); };
    $("m3-dfs-all").onclick = () => { stopM3DfsPlay(); M3_DFS_STEP = -1; applyM3DfsState(); };
    $("m3-dfs-prev").onclick = () => {
      stopM3DfsPlay();
      const total = M3_LAST?.stage44?.sdt_plan?.dfs_trace?.length || 0;
      if (!total) return;
      M3_DFS_STEP = M3_DFS_STEP <= 0 ? 0 : M3_DFS_STEP - 1;
      applyM3DfsState();
    };
    $("m3-dfs-next").onclick = () => {
      stopM3DfsPlay();
      const total = M3_LAST?.stage44?.sdt_plan?.dfs_trace?.length || 0;
      if (!total) return;
      M3_DFS_STEP = M3_DFS_STEP < 0 ? 0 : Math.min(M3_DFS_STEP + 1, total - 1);
      applyM3DfsState();
    };
    $("m3-dfs-play").onclick = () => {
      const total = M3_LAST?.stage44?.sdt_plan?.dfs_trace?.length || 0;
      if (!total) return;
      if (M3_DFS_TIMER) { stopM3DfsPlay(); return; }
      if (M3_DFS_STEP < 0 || M3_DFS_STEP >= total - 1) M3_DFS_STEP = 0;
      applyM3DfsState();
      $("m3-dfs-play").textContent = "⏸ 暂停";
      M3_DFS_TIMER = setInterval(() => {
        if (M3_DFS_STEP >= total - 1) { stopM3DfsPlay(); return; }
        M3_DFS_STEP += 1;
        applyM3DfsState();
      }, 1050);
    };

    $("m3-run").onclick = runMember3;
    $("m3-code").value = picks[0].code;
    runMember3();
  }

  async function runMember3() {
    stopM3DfsPlay();
    M3_DFS_STEP = -1;
    const res = await apiCompile($("m3-code").value, "all");
    M3_LAST = res;

    const st = $("m3-status");
    st.className = `pill right ${res.ok ? "ok" : "err"}`;
    st.textContent = res.ok
      ? `语义通过 · ${res.stage44.ir_line_count} 行 IR`
      : `语义拦截 · 错误类型 ${res.stage44?.triggered_error_codes?.join(",") || res.failed_stage}`;

    const errs = (res.stage44?.errors?.length ? res.stage44.errors : (res.stage43?.errors?.length ? res.stage43.errors : res.stage42?.errors)) || [];
    const eb = $("m3-err-box");
    if (errs.length) {
      eb.classList.remove("hidden");
      eb.innerHTML = errs.map((e) => esc(e.formatted)).join("<br>");
    } else {
      eb.classList.add("hidden");
    }

    const hit = new Set(res.stage44?.triggered_error_codes || []);
    $("m3-err-chips").querySelectorAll(".e-pill").forEach((b) => b.classList.toggle("active", hit.has(Number(b.dataset.code))));

    $("m3-ir-pre").innerHTML = highlightIr(res.stage44?.ir_text || "");
    mountM3Active();
  }

  // ============================================================
  // Member 4: Integration, Error Handling & 4.5 Stack/Opt
  // ============================================================

  function mountM4Graphs() {
    if (!M4_TRACE) return;
    window.GvViewer.mount($("m4-gv-pipe"), M4_TRACE.pipeline_graphviz, "member4-pipeline");
    window.GvViewer.mount($("m4-gv-rv64"), M4_TRACE.rv64_graphviz, `member4-rv64-x${M4_TRACE.x}`);
    const ceMode = document.querySelector("#m4-ce-tabs .v-tab.active")?.dataset.ce || "peephole";
    window.GvViewer.mount(
      $("m4-gv-ce"),
      ceMode === "float" ? M4_TRACE.float_graphviz : M4_TRACE.peephole_graphviz,
      `member4-counterexample-${ceMode}`
    );
  }

  async function loadMember4(xVal) {
    M4_TRACE = await fetch(`/api/trace45?x=${encodeURIComponent(xVal)}`).then((r) => r.json());
    $("m4-ret-kpi").innerHTML = `
      <div class="big">f(${M4_TRACE.x}) = ${M4_TRACE.return_value}</div>
      <div class="small">a0 传参/返回 · 叶函数不保存 ra · 16B 对齐</div>
    `;
    $("m4-opt-bars").innerHTML = M4_TRACE.metrics_compare.map((m) => {
      const pct = m.before > 0 ? Math.max(Math.round((m.after / m.before) * 100), 16) : 0;
      return `
        <div>
          <div class="ob-head"><span>${esc(m.metric)}</span><span class="ob-delta">${esc(m.delta)}</span></div>
          <div class="ob-track"><div class="ob-fill b" style="width:100%">优化前: ${m.before}${m.unit}</div></div>
          <div class="ob-track"><div class="ob-fill a" style="width:${pct}%">优化后: ${m.after}${m.unit}</div></div>
        </div>
      `;
    }).join("");
    mountM4Graphs();
  }

  function initMember4Controls() {
    const s6 = CATALOG.task41.student6;
    const sel = $("m4-sample-sel");
    sel.innerHTML = s6.map((s, i) => `<option value="${i}">${esc(s.name)}.sy</option>`).join("");

    $("m4-run-ut").onclick = async () => {
      const btn = $("m4-run-ut");
      const out = $("m4-live-out");
      btn.disabled = true;
      btn.textContent = "⏳ 运行中...";
      out.classList.remove("hidden");
      out.innerHTML = '<span class="muted">正在运行 57 项单元测试...</span>';
      try {
        const r = await fetch("/api/run-tests", { method: "POST" }).then((x) => x.json());
        out.innerHTML = `
          <span class="pill ${r.ok ? "ok" : "err"}">${r.ok ? "✅ 全部通过" : "❌ 失败"}</span>
          <strong>${r.passed} / ${r.total} 项单元测试通过</strong>
          <span class="muted">(${r.elapsed_ms} ms) · 词法18 + 语法17 + 语义/IR 22</span>
        `;
      } finally {
        btn.disabled = false;
        btn.textContent = "▶ 实跑 57 项单测";
      }
    };

    $("m4-run-wsl").onclick = async () => {
      const btn = $("m4-run-wsl");
      const out = $("m4-live-out");
      const s = s6[Number(sel.value)];
      btn.disabled = true;
      btn.textContent = "⏳ WSL 验证中...";
      out.classList.remove("hidden");
      out.innerHTML = `<span class="muted">正在 WSL 调用 llvm-as + opt -passes=verify + clang 运行 ${esc(s.name)}.sy ...</span>`;
      try {
        const r = await fetch("/api/execute", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ source: s.code, stdin: s.stdin }),
        }).then((x) => x.json());
        const match = r.ok && r.stdout === s.expected_stdout && r.exit_code === s.expected_exit;
        out.innerHTML = `
          <span class="pill ${r.llvm_as ? "ok" : "err"}">llvm-as 静态校验</span>
          <span class="pill ${r.opt_verify ? "ok" : "err"}">opt verify</span>
          <span class="pill ${r.clang_link ? "ok" : "err"}">clang + 运行库</span>
          <span class="pill ${match ? "ok" : "warn"}">${match ? "🎯 与预期逐字节一致" : "运行完成"}</span>
          <pre>stdout=${JSON.stringify(r.stdout || "")}  exit=${r.exit_code}</pre>
          <span class="muted">${r.elapsed_ms}ms</span>
        `;
      } finally {
        btn.disabled = false;
        btn.textContent = "⚡ WSL LLVM 实跑验证";
      }
    };

    document.querySelectorAll(".m4-x").forEach((b) => {
      b.onclick = () => {
        document.querySelectorAll(".m4-x").forEach((x) => x.classList.toggle("active", x === b));
        $("m4-x-input").value = b.dataset.x;
        loadMember4(Number(b.dataset.x));
      };
    });
    $("m4-x-go").onclick = () => {
      const val = Number($("m4-x-input").value);
      document.querySelectorAll(".m4-x").forEach((x) => x.classList.toggle("active", Number(x.dataset.x) === val));
      loadMember4(val);
    };

    $("m4-ce-tabs").querySelectorAll(".v-tab").forEach((t) => {
      t.onclick = () => {
        $("m4-ce-tabs").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x === t));
        mountM4Graphs();
      };
    });
  }

  async function boot() {
    document.querySelectorAll(".member-tab").forEach((b) => {
      b.onclick = () => switchMember(b.dataset.member);
    });
    $("theme-btn").onclick = (e) => {
      const dark = document.body.classList.toggle("dark");
      e.target.textContent = dark ? "🌙 深色模式" : "☀️ 投影浅色";
    };

    const [cat, theory] = await Promise.all([
      fetch("/api/catalog").then((r) => r.json()),
      fetch("/api/theory").then((r) => r.json()),
    ]);
    CATALOG = cat;
    THEORY = theory;
    initIoModule();
    initMember1();
    initMember2();
    initMember3();
    initMember4Controls();
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
