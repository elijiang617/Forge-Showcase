// The rules of the quiz. No page and no clock here, so tests can run it alone.
(function (root, make) { const api = make(); if (typeof module === "object") module.exports = api; else root.Quiz = api; })(this, () => {
  "use strict";

  function shuffled(list, random) {
    const out = list.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(random() * (i + 1));
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  }

  function check(questions) {
    const seen = new Set();
    for (const q of questions) {
      const fault = !q.id || seen.has(q.id) ? "a missing or repeated id"
        : !q.text || !q.why ? "no text or explanation"
        : !Array.isArray(q.answers) || q.answers.length < 2 || new Set(q.answers).size !== q.answers.length ? "too few or repeated answers"
        : !Number.isInteger(q.right) || !(q.right in q.answers) ? "no right answer" : "";
      if (fault) throw new Error(`Question ${q.id || "?"} has ${fault}.`);
      seen.add(q.id);
    }
    return questions;
  }

  // One round. `answer` and `next` do nothing when they are not allowed, so a double click cannot count twice or skip.
  function round(questions, size = 10, random = Math.random) {
    check(questions);
    if (!questions.length) throw new Error("There are no questions.");
    const cards = shuffled(questions, random).slice(0, Math.max(1, size)).map((q) => {
      const order = shuffled(q.answers.map((_, i) => i), random);
      return { id: q.id, topic: q.topic, text: q.text, why: q.why, answers: order.map((i) => q.answers[i]), right: order.indexOf(q.right), chosen: null };
    });
    let at = 0;
    return {
      get cards() { return cards; },
      get at() { return at; },
      get card() { return cards[at] || null; },
      get done() { return at >= cards.length; },
      get score() { return cards.filter((c) => c.chosen === c.right).length; },
      get streak() { let n = 0; for (const c of cards) { if (c.chosen === null) break; n = c.chosen === c.right ? n + 1 : 0; } return n; },
      answer(i) {
        const card = cards[at];
        if (!card || card.chosen !== null || !Number.isInteger(i) || !(i in card.answers)) return false;
        card.chosen = i;
        return true;
      },
      next() {
        if (!cards[at] || cards[at].chosen === null) return false;
        at += 1;
        return true;
      },
      topics() {
        const found = new Map();
        for (const c of cards) {
          const t = found.get(c.topic) || { topic: c.topic, right: 0, all: 0 };
          t.all += 1; if (c.chosen === c.right) t.right += 1;
          found.set(c.topic, t);
        }
        return [...found.values()].sort((a, b) => a.topic.localeCompare(b.topic));
      },
      missed() { return cards.filter((c) => c.chosen !== null && c.chosen !== c.right); },
    };
  }

  return { round, shuffled, check };
});
