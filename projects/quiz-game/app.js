(() => {
  "use strict";
  const SIZE = 10, $ = (id) => document.getElementById(id), stage = $("stage");
  let game = null;

  function make(tag, text, more = {}) {
    const el = Object.assign(document.createElement(tag), more);
    if (text !== undefined) el.textContent = text;
    return el;
  }

  function start() {
    try { game = Quiz.round(QUESTIONS, SIZE); show(true); }
    catch (e) { stage.replaceChildren(make("p", "The questions could not be loaded. " + e.message, { className: "fault" })); }
  }

  function frame() {
    $("score").textContent = `${game.score} right` + (game.streak > 1 ? `, ${game.streak} in a row` : "");
    $("track").replaceChildren(...game.cards.map((c, i) => {
      const state = c.chosen === null ? (i === game.at ? "now" : "") : c.chosen === c.right ? "right" : "wrong";
      const li = make("li", undefined, { className: state });
      li.setAttribute("aria-label", `Card ${i + 1}: ${{ now: "current", right: "right", wrong: "wrong" }[state] || "to come"}`);
      return li;
    }));
    $("keys").textContent = game.done ? "R plays again" : game.card.chosen === null ? `1 to ${game.card.answers.length} to answer` : "Enter for the next card";
  }

  function show(fresh) {
    frame();
    stage.classList.toggle("fresh", !!fresh);
    if (game.done) return results();
    const card = game.card, answered = card.chosen !== null;
    const list = make("div", undefined, { className: "answers" });
    card.answers.forEach((text, i) => {
      const b = make("button", undefined, { type: "button", disabled: answered });
      b.append(make("b", String(i + 1)), make("span", text));
      if (answered && i === card.right) { b.className = "right"; b.append(make("i", "✓ Right answer")); }
      else if (answered && i === card.chosen) { b.className = "wrong"; b.append(make("i", "✗ Your answer")); }
      b.addEventListener("click", () => pick(i));
      list.append(b);
    });
    const parts = [make("p", `${card.topic}, card ${game.at + 1} of ${game.cards.length}`, { className: "topic" }), make("h2", card.text), list];
    if (answered) {
      const why = make("p", undefined, { className: "why" });
      why.setAttribute("role", "status");
      why.append(make("strong", card.chosen === card.right ? "Right." : `Not quite. It is: ${card.answers[card.right]}`), card.why);
      const go = make("button", game.at + 1 === game.cards.length ? "See the result" : "Next card", { type: "button", className: "go", id: "next" });
      go.addEventListener("click", next);
      parts.push(why, go);
    }
    stage.replaceChildren(...parts);
    if (answered) $("next").focus({ preventScroll: false }); else if (!fresh || document.activeElement !== document.body) stage.focus({ preventScroll: true });
  }

  function results() {
    const all = game.cards.length, table = make("table"), missed = game.missed();
    for (const t of game.topics()) { const row = table.insertRow(); row.insertCell().textContent = t.topic; row.insertCell().textContent = `${t.right} of ${t.all}`; }
    const again = make("button", "Play again", { type: "button", className: "go", id: "again" });
    again.addEventListener("click", start);
    const parts = [make("p", "Your result", { className: "topic" }), make("p", `${game.score} of ${all}`, { className: "big" }), table];
    if (missed.length) {
      const ul = make("ul", undefined, { className: "missed" });
      for (const c of missed) { const li = make("li"); li.append(make("strong", c.text), make("br"), `${c.answers[c.right]}. ${c.why}`); ul.append(li); }
      parts.push(make("h2", "Worth remembering"), ul);
    } else parts.push(make("h2", "Every card right."));
    stage.replaceChildren(...parts, again);
    again.focus({ preventScroll: true });
  }

  function pick(i) { if (game && game.answer(i)) show(false); }
  function next() { if (game && game.next()) show(true); }

  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.repeat || !game) return;
    if (/^[1-9]$/.test(e.key)) pick(Number(e.key) - 1);
    else if (e.key.toLowerCase() === "r") start();
    else if (e.key === "Enter" && !(document.activeElement && document.activeElement.tagName === "BUTTON")) next();
  });
  $("restart").addEventListener("click", start);
  start();
})();
