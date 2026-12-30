"use strict";
{ // Three step lines over time: planned in all, built, released.
  const S = window.STEPS.map(s => ({ ...s, t: Date.parse(s.when) })); S.forEach((s, i) => { for (const k of ["counted", "built", "released"]) if (i) s[k] = Math.max(s[k], S[i - 1][k]); }); // of branches worked on at once, the further one
  const box = document.getElementById("chart"), LINES = [["counted", "Planned in all", "--s2"], ["built", "Built", "--s1"], ["released", "Released", "--s3"]];
  const NS = "http://www.w3.org/2000/svg", el = (n, a, t) => { const x = document.createElementNS(NS, n); for (const k in a) x.setAttribute(k, a[k]); if (t !== undefined) x.textContent = t; return x; };
  const keys = document.createElement("div"); keys.className = "keys"; for (const [, name, c] of LINES) { const s = document.createElement("span"), i = document.createElement("i"); i.style.background = `var(${c})`; s.append(i, name); keys.append(s); }
  const svg = el("svg", { role: "img", "aria-label": `Features over time. Planned from ${S[0].counted} to ${S.at(-1).counted}, built from ${S[0].built} to ${S.at(-1).built}, released from ${S[0].released} to ${S.at(-1).released}.` }), tip = document.createElement("div"); tip.className = "tip"; tip.hidden = true; box.append(keys, svg, tip);
  const hour = t => new Date(t).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  let X, W; const H = 320, L = 34, R = 130, T = 10, B = 30, top = Math.ceil(Math.max(...S.map(s => s.counted)) / 20) * 20, Y = v => T + (H - T - B) * (1 - v / top);
  const draw = () => {
    W = box.clientWidth; const a = S[0].t, z = S.at(-1).t; X = t => L + (W - L - R) * (t - a) / (z - a); svg.replaceChildren();
    for (let v = 0; v <= top; v += 20) svg.append(el("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "var(--line)" }), el("text", { x: L - 8, y: Y(v) + 4, "text-anchor": "end" }, v));
    const n = W < 560 ? 2 : 4; for (let i = 0; i <= n; i++) { const t = a + (z - a) * i / n; svg.append(el("text", { x: X(t), y: H - 6, "text-anchor": i === 0 ? "start" : i === n ? "end" : "middle" }, new Date(t).toLocaleString("en-US", { weekday: "short", hour: "numeric" }))); }
    for (const [k, name, c] of LINES) {
      svg.append(el("path", { d: S.map((s, i) => (i ? `H${X(s.t)}V${Y(s[k])}` : `M${X(s.t)} ${Y(s[k])}`)).join(""), fill: "none", stroke: `var(${c})`, "stroke-width": 2, "stroke-linejoin": "round" }), el("circle", { cx: X(z), cy: Y(S.at(-1)[k]), r: 4, fill: `var(${c})`, stroke: "var(--bg)", "stroke-width": 2 }), el("text", { x: X(z) + 12, y: Y(S.at(-1)[k]) + 4, style: "fill:var(--ink)" }, `${S.at(-1)[k]} ${name.toLowerCase()}`));
    }
    svg.append(el("line", { id: "cross", y1: T, y2: H - B, stroke: "var(--dim)", visibility: "hidden" }));
  };
  svg.addEventListener("pointermove", e => {
    const x = e.clientX - svg.getBoundingClientRect().left, s = S.reduce((a, b) => X(b.t) <= x + 2 ? b : a, S[0]), c = svg.querySelector("#cross"); c.setAttribute("visibility", "visible"); c.setAttribute("x1", X(s.t)); c.setAttribute("x2", X(s.t));
    tip.hidden = false; tip.replaceChildren(...[hour(s.t), `${s.counted} planned in all`, `${s.built} built`, `${s.released} released`].map((t, i) => { const d = document.createElement(i ? "div" : "b"); d.textContent = t; return d; }));
    tip.style.left = `${Math.min(W - tip.offsetWidth, Math.max(0, X(s.t) + 12))}px`; tip.style.top = "60px";
  });
  svg.addEventListener("pointerleave", () => { tip.hidden = true; svg.querySelector("#cross").setAttribute("visibility", "hidden"); });
  const watch = new ResizeObserver(draw); watch.observe(box);
}
