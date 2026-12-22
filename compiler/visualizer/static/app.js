/* Minimalist 4-Member × Textbook Theory Graphviz Controller */
(function () {
  let CATALOG = null;
  let THEORY = null;
  let M1_FLOW_GV = null;
  let M2_AST_GV = null;
  let M3_LAST = null;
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
  // Member 1: Lexer Token Flow + Ch.3 NFA/DFA State Machine
  // ============================================================

  function mountM1Active() {
    const v = document.querySelector("#m1-views .v-tab.active")?.dataset.v || "flow";
    if (v === "flow" && M1_FLOW_GV) window.GvViewer.mount($("m1-gv-flow"), M1_FLOW_GV, "member1-tokens");
    if (v === "dfa" && THEORY?.lexer_dfa) window.GvViewer.mount($("m1-gv-dfa"), THEORY.lexer_dfa, "member1-dfa");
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
        // Switch back to flow tab when picking a code preset so user sees immediate effect
        $("m1-views").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x.dataset.v === "flow"));
        ["flow", "dfa"].forEach((v) => $(`m1-pane-${v}`).classList.toggle("active", v === "flow"));
        runMember1();
      };
    });

    $("m1-views").querySelectorAll(".v-tab").forEach((t) => {
      t.onclick = () => {
        $("m1-views").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x === t));
        ["flow", "dfa"].forEach((v) => $(`m1-pane-${v}`).classList.toggle("active", v === t.dataset.v));
        mountM1Active();
      };
    });

    $("m1-run").onclick = runMember1;
    $("m1-code").value = picks[2].code;
    runMember1();
  }

  async function runMember1() {
    const src = $("m1-code").value;
    const res = await apiCompile(src, "lex");
    const s42 = res.stage42;

    const st = $("m1-status");
    st.className = `pill right ${s42.ok ? "ok" : "err"}`;
    st.textContent = s42.ok ? `识别成功 · ${s42.token_count} 个单词` : `词法错误 A (${s42.errors.length}处)`;

    const lines = src.split("\n");
    const offs = [0];
    for (let i = 0; i < lines.length; i++) offs.push(offs[i] + lines[i].length + 1);
    let html = "", cur = 0;
    for (const t of s42.tokens) {
      const s = (offs[t.line - 1] ?? 0) + (t.column - 1);
      const e = s + t.length;
      if (s < cur || s > src.length) continue;
      if (s > cur) html += esc(src.slice(cur, s));
      html += `<span class="tok ${t.category}" title="${t.kind}">${esc(src.slice(s, e))}</span>`;
      cur = e;
    }
    if (cur < src.length) html += esc(src.slice(cur));
    $("m1-colored").innerHTML = html;

    const names = { keyword: "关键字", ident: "标识符", int: "整数", float: "浮点", operator: "运算符", delim: "分界符" };
    $("m1-bars").innerHTML = Object.entries(s42.category_counts)
      .map(([k, v]) => `<span class="m-bar">${names[k] || k}: ${v}</span>`).join("");

    M1_FLOW_GV = s42.graphviz;
    mountM1Active();
  }

  // ============================================================
  // Member 2: Plain-Chinese AST + Ch.4 LR(0)/SLR(1) vs ALL(*)
  // ============================================================

  function mountM2Active() {
    const v = document.querySelector("#m2-views .v-tab.active")?.dataset.v || "ast";
    if (v === "ast" && M2_AST_GV) window.GvViewer.mount($("m2-gv-ast"), M2_AST_GV, "member2-ast");
    if (v === "theory" && THEORY?.parser_theory) window.GvViewer.mount($("m2-gv-theory"), THEORY.parser_theory, "member2-lr-vs-allstar");
  }

  function initMember2() {
    const picks = [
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
        $("m2-views").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x.dataset.v === "ast"));
        ["ast", "theory"].forEach((v) => $(`m2-pane-${v}`).classList.toggle("active", v === "ast"));
        runMember2();
      };
    });

    $("m2-views").querySelectorAll(".v-tab").forEach((t) => {
      t.onclick = () => {
        $("m2-views").querySelectorAll(".v-tab").forEach((x) => x.classList.toggle("active", x === t));
        ["ast", "theory"].forEach((v) => $(`m2-pane-${v}`).classList.toggle("active", v === t.dataset.v));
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
    st.textContent = ok ? `建树成功 (${res.elapsed_ms}ms)` : `语法错误 B · exit=1`;

    const errs = (res.stage43?.errors?.length ? res.stage43.errors : res.stage42?.errors) || [];
    const eb = $("m2-err-box");
    if (errs.length) {
      eb.classList.remove("hidden");
      eb.innerHTML = errs.map((e) => esc(e.formatted)).join("<br>");
    } else {
      eb.classList.add("hidden");
    }

    M2_AST_GV = res.stage43?.graphviz;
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

  function mountM3Active() {
    if (!M3_LAST?.stage44) return;
    const active = document.querySelector("#m3-views .v-tab.active")?.dataset.v || "sdt";
    if (active === "sdt") window.GvViewer.mount($("m3-gv-sdt"), M3_LAST.stage44.sdt_graphviz, "member3-sdt-tree");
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

    $("m3-run").onclick = runMember3;
    $("m3-code").value = picks[0].code;
    runMember3();
  }

  async function runMember3() {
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
    initMember1();
    initMember2();
    initMember3();
    initMember4Controls();
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
