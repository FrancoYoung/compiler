/* Lightweight interactive Pan / Zoom / Fit / Export wrapper for real Graphviz dot -Tsvg output */
window.GvViewer = (function () {
  function mount(container, gvResult, filenamePrefix = "diagram") {
    container.innerHTML = "";
    if (!gvResult || !gvResult.ok || !gvResult.svg) {
      const msg = gvResult?.error || "暂无可展示的 Graphviz 图像";
      container.innerHTML = `<div class="gv-empty">${msg}</div>`;
      return;
    }

    const stage = document.createElement("div");
    stage.className = "gv-stage";
    stage.innerHTML = gvResult.svg;
    const svg = stage.querySelector("svg");
    if (!svg) {
      container.innerHTML = '<div class="gv-empty">SVG 解析失败</div>';
      return;
    }

    // Parse natural SVG dimensions from viewBox
    const vbAttr = svg.getAttribute("viewBox");
    let natW = 800, natH = 500;
    if (vbAttr) {
      const parts = vbAttr.trim().split(/[\s,]+/).map(Number);
      if (parts.length === 4 && parts[2] > 0 && parts[3] > 0) {
        natW = parts[2];
        natH = parts[3];
      }
    }
    svg.removeAttribute("width");
    svg.removeAttribute("height");
    svg.style.width = `${natW}px`;
    svg.style.height = `${natH}px`;
    svg.style.display = "block";
    svg.style.pointerEvents = "none";

    container.appendChild(stage);

    let scale = 1;
    let tx = 0;
    let ty = 0;
    let dragging = false;
    let sx = 0, sy = 0;

    function apply() {
      stage.style.transform = `translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) scale(${scale.toFixed(3)})`;
    }

    function fit() {
      const rect = container.getBoundingClientRect();
      const cw = Math.max(rect.width || 720, 300);
      const ch = Math.max(rect.height || 460, 240);
      const pad = 22;
      scale = Math.min((cw - pad * 2) / natW, (ch - pad * 2) / natH, 1.35);
      scale = Math.max(scale, 0.18);
      tx = (cw - natW * scale) / 2;
      ty = Math.max(pad, (ch - natH * scale) / 2);
      apply();
    }

    container.onwheel = (e) => {
      e.preventDefault();
      const rect = container.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      const factor = e.deltaY < 0 ? 1.14 : 0.88;
      const next = Math.min(Math.max(scale * factor, 0.14), 3.6);
      const ratio = next / scale;
      tx = mx - (mx - tx) * ratio;
      ty = my - (my - ty) * ratio;
      scale = next;
      apply();
    };

    container.onmousedown = (e) => {
      if (e.target.closest(".gv-toolbar")) return;
      dragging = true;
      sx = e.clientX - tx;
      sy = e.clientY - ty;
      container.style.cursor = "grabbing";
    };

    const onMove = (e) => {
      if (!dragging) return;
      tx = e.clientX - sx;
      ty = e.clientY - sy;
      apply();
    };
    const onUp = () => {
      if (!dragging) return;
      dragging = false;
      container.style.cursor = "grab";
    };

    // Cleanly bind single active drag handlers on window via container dataset
    if (container._gvMove) window.removeEventListener("mousemove", container._gvMove);
    if (container._gvUp) window.removeEventListener("mouseup", container._gvUp);
    container._gvMove = onMove;
    container._gvUp = onUp;
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);

    // Floating toolbar
    const bar = document.createElement("div");
    bar.className = "gv-toolbar";
    const mk = (txt, title, fn) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "gv-btn";
      b.textContent = txt;
      b.title = title;
      b.onclick = fn;
      return b;
    };
    bar.appendChild(mk("＋", "放大", () => { scale = Math.min(scale * 1.2, 3.6); apply(); }));
    bar.appendChild(mk("－", "缩小", () => { scale = Math.max(scale * 0.82, 0.14); apply(); }));
    bar.appendChild(mk("适配", "自适应居中", fit));
    bar.appendChild(mk("导出SVG", "下载 Graphviz 矢量 SVG", () => {
      const blob = new Blob([gvResult.svg], { type: "image/svg+xml;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${filenamePrefix}.svg`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }));
    bar.appendChild(mk("导出DOT", "下载 Graphviz .dot 源码", () => {
      const blob = new Blob([gvResult.dot || ""], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${filenamePrefix}.dot`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }));
    container.appendChild(bar);

    requestAnimationFrame(fit);
    setTimeout(fit, 40);
  }

  return { mount };
})();
