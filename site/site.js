"use strict";
{ // Filters. The choice is kept in the address, so that Back and a copied link work.
  const $ = id => document.getElementById(id), list = [...document.querySelectorAll(".card,.pair,.release")], pick = ["find", "does", "made", "state", "kind"].map($).filter(Boolean), word = document.querySelector(".pair") ? "pair" : document.querySelector(".release") ? "version" : "program";
  const show = () => {
    const v = Object.fromEntries(pick.map(p => [p.id, p.value.trim()])), words = (v.find || "").toLowerCase().split(/\s+/).filter(Boolean); let n = 0;
    for (const c of list) {
      const d = c.dataset, fits = (!v.does || d.does.split(" ").includes(v.does)) && (!v.made || d.made.split("|").includes(v.made)) && (!v.state || d.state === v.state) && (!v.kind || d.kind === v.kind) && words.every(w => d.words.includes(w));
      c.hidden = !fits; n += fits;
    }
    if ($("shown")) $("shown").textContent = `${n} ${word}${n === 1 ? "" : "s"}`;
    if ($("none")) $("none").hidden = n > 0;
    const q = new URLSearchParams(Object.entries(v).filter(([, x]) => x)).toString();
    try { history.replaceState(null, "", (q ? "?" + q : location.pathname) + location.hash); } catch { /* a page opened as a file */ }
  };
  if (pick.length) {
    const had = new URLSearchParams(location.search);
    for (const p of pick) { if (had.has(p.id)) { p.value = had.get(p.id); if (p.selectedIndex === -1) p.value = ""; } p.addEventListener("input", show); }
    if ($("clear")) $("clear").onclick = () => { for (const p of pick) p.value = ""; show(); pick[0].focus(); };
    if (had.size) show();
  }
}
