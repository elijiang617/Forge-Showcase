"use strict";
{ // Plays the recorded drives of window.CAR. It calculates nothing about the car.
  const C = window.CAR, $ = id => document.getElementById(id), road = $("road"), g = road.getContext("2d"), eye = $("eye"), v = eye.getContext("2d"), film = new Image(); film.src = "../camera.jpg"; v.imageSmoothingEnabled = false;
  const xs = C.road.map(p => p[0]), ys = C.road.map(p => p[1]), low = [Math.min(...xs) - 9, Math.min(...ys) - 9], span = [Math.max(...xs) + 9 - low[0], Math.max(...ys) + 9 - low[1]], scale = Math.min(road.width / span[0], road.height / span[1]);
  const X = x => (x - low[0]) * scale + (road.width - span[0] * scale) / 2, Y = y => road.height - (y - low[1]) * scale - (road.height - span[1] * scale) / 2;
  let drive = C.drives[0], at = 0, last = 0, runs = !matchMedia("(prefers-reduced-motion:reduce)").matches;
  const line = (points, color, wide, dash = []) => { g.strokeStyle = color; g.lineWidth = wide; g.setLineDash(dash); g.lineJoin = "round"; g.beginPath(); points.forEach((p, i) => i ? g.lineTo(X(p[0]), Y(p[1])) : g.moveTo(X(p[0]), Y(p[1]))); };
  const draw = () => {
    const P = drive.path, i = Math.min(P.length - 1, Math.floor(at / C.every)), p = P[i];
    g.fillStyle = "#3b7534"; g.fillRect(0, 0, road.width, road.height);
    for (const [c, w, d] of [["#f0f0ea", C.width * scale + 4, []], ["#5c5c62", C.width * scale, []], ["#d6b23c", 2, [10, 10]]]) { line(C.road, c, w, d); g.closePath(); g.stroke(); }
    line(P.slice(0, i + 1), "#9cd0ff", 3); g.stroke(); g.setLineDash([]);
    g.save(); g.translate(X(p[0]), Y(p[1])); g.rotate(-p[2]); g.fillStyle = "#f2662b"; g.fillRect(-2.2 * scale, -scale, 4.4 * scale, 2 * scale); g.fillStyle = "#1c2430"; g.fillRect(.3 * scale, -.8 * scale, 1.1 * scale, 1.6 * scale); g.restore();
    const f = drive.frames; eye.hidden = !f; $("eyetext").textContent = f ? "What its camera saw, 64 by 40 points, twice a second." : "This driver does not use the camera.";
    if (f && film.complete && film.naturalWidth) { const n = Math.min(f.count - 1, Math.floor(at / f.every)); v.drawImage(film, n % 10 * f.wide, Math.floor(n / 10) * f.high, f.wide, f.high, 0, 0, eye.width, eye.height); }
    $("when").value = at; const over = at >= drive.seconds; $("play").textContent = over ? "Watch again" : runs ? "Pause" : "Play";
    const says = over ? `It ${drive.end} after ${drive.seconds} s.` : `${drive.name}: ${p[3]} km/h`; if ($("told").textContent !== says && (over || Math.floor(at * 2) !== draw.said)) { $("told").textContent = says; draw.said = Math.floor(at * 2); }
  };
  const choose = d => { drive = d; at = 0; $("when").max = d.seconds; $("when").step = .1; for (const b of $("drivers").children) b.setAttribute("aria-pressed", b.textContent === d.name); draw(); };
  $("drivers").append(...C.drives.map(d => { const b = document.createElement("button"); b.type = "button"; b.textContent = d.name; b.onclick = () => { runs = true; choose(d); }; return b; }));
  $("when").oninput = e => { at = Number(e.target.value); runs = false; draw(); }; $("play").onclick = () => { if (at >= drive.seconds) { at = 0; runs = true; } else runs = !runs; draw(); }; film.onload = draw; choose(drive);
  const tick = now => { if (runs && at < drive.seconds) { at = Math.min(drive.seconds, at + Math.min(.1, (now - last) / 1000)); draw(); } last = now; requestAnimationFrame(tick); }; requestAnimationFrame(t => { last = t; tick(t); });
}
