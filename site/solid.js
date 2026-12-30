"use strict";
{ // Shows the triangles of window.STAIRS. Without WebGL it says so, and the pictures below still show the stairs.
  const S = window.STAIRS, c = document.getElementById("solid"), says = document.getElementById("solidtext"), gl = c.getContext("webgl", { antialias: true }), a = S.asked;
  says.textContent = `${a.steps} steps, ${a.height.toFixed(2)} m high, ${a.length.toFixed(2)} m long and ${a.width.toFixed(2)} m wide. Made with Blender ${S.blender}.`;
  if (!gl) { c.hidden = true; says.textContent += " This browser cannot show 3D. The pictures below show the same stairs."; }
  else {
    const at = [], way = [], tint = [], low = [1e9, 1e9, 1e9], high = [-1e9, -1e9, -1e9], tone = v => v.map(x => Math.pow(x, 1 / 2.2));
    for (const p of S.parts) { const t = tone(p.wood ? S.looks.treads : S.looks.body); for (let i = 0; i < p.at.length; i += 3) { at.push(p.at[i], p.at[i + 1], p.at[i + 2]); way.push(p.way[i], p.way[i + 1], p.way[i + 2]); tint.push(...t); for (let k = 0; k < 3; k++) { low[k] = Math.min(low[k], p.at[i + k]); high[k] = Math.max(high[k], p.at[i + k]); } } }
    const shader = (kind, text) => { const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s); return s; }, prog = gl.createProgram();
    gl.attachShader(prog, shader(gl.VERTEX_SHADER, "attribute vec3 at,way,tint;uniform mat4 m;varying vec3 n,t;void main(){n=way;t=tint;gl_Position=m*vec4(at,1.);}"));
    gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, "precision mediump float;varying vec3 n,t;void main(){vec3 k=normalize(n);float l=.42+.5*max(0.,dot(k,normalize(vec3(-.6,-.5,.8))))+.16*max(0.,dot(k,normalize(vec3(.9,.2,.3))));gl_FragColor=vec4(t*l,1.);}"));
    gl.linkProgram(prog); gl.useProgram(prog);
    for (const [name, data] of [["at", at], ["way", way], ["tint", tint]]) { const b = gl.createBuffer(), i = gl.getAttribLocation(prog, name); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW); gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 3, gl.FLOAT, false, 0, 0); }
    gl.enable(gl.DEPTH_TEST); const m = gl.getUniformLocation(prog, "m"), mid = low.map((v, k) => (v + high[k]) / 2), size = Math.hypot(...low.map((v, k) => high[k] - v)); let turn = -.7, tilt = .35, far = 1.35;
    const draw = () => {
      const w = c.clientWidth * Math.min(2, devicePixelRatio), h = c.clientHeight * Math.min(2, devicePixelRatio); if (c.width !== Math.round(w) || c.height !== Math.round(h)) { c.width = w; c.height = h; } gl.viewport(0, 0, c.width, c.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      const d = size * far * Math.max(1, 1.25 * c.height / c.width), e = [Math.sin(turn) * Math.cos(tilt), -Math.cos(turn) * Math.cos(tilt), Math.sin(tilt)], z = e, x = [Math.cos(turn), Math.sin(turn), 0], y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]], f = 1 / Math.tan(.35), r = c.width / c.height, n = size / 20, q = size * 12, dot = v => v[0] * mid[0] + v[1] * mid[1] + v[2] * mid[2];
      const A = (q + n) / (n - q), B = 2 * q * n / (n - q), tz = -dot(z) - d; gl.uniformMatrix4fv(m, false, new Float32Array([0, 1, 2].flatMap(k => [f / r * x[k], f * y[k], A * z[k], -z[k]]).concat([-f / r * dot(x), -f * dot(y), A * tz + B, -tz]))); gl.drawArrays(gl.TRIANGLES, 0, at.length / 3);
    };
    const by = (a, b) => { turn += a; tilt = Math.min(1.4, Math.max(-.1, tilt + b)); draw(); }; c.addEventListener("pointerdown", e => c.setPointerCapture(e.pointerId)); c.addEventListener("pointermove", e => { if (e.buttons) by(-e.movementX / 160, e.movementY / 160); });
    c.addEventListener("keydown", e => { const k = { ArrowLeft: [-.12, 0], ArrowRight: [.12, 0], ArrowUp: [0, .1], ArrowDown: [0, -.1] }[e.key]; if (k) { e.preventDefault(); by(...k); } }); new ResizeObserver(draw).observe(c);
  }
}
