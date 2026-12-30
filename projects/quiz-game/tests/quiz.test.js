const test = require("node:test"), assert = require("node:assert/strict");
const Quiz = require("../quiz.js"), QUESTIONS = require("../questions.js");

function seeded(seed) { return () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; }; }

test("all questions are complete, and the right answers are spread", () => {
  assert.equal(Quiz.check(QUESTIONS).length, 20);
  for (let p = 0; p < 4; p++) assert.equal(QUESTIONS.filter((q) => q.right === p).length, 5);
});
test("bad questions are named, not shown", () => {
  const good = QUESTIONS[0];
  for (const bad of [{ right: 9 }, { answers: ["a"] }, { answers: ["a", "a"], right: 0 }, { why: "" }, { id: "" }]) assert.throws(() => Quiz.round([{ ...good, ...bad }]), /Question/);
  assert.throws(() => Quiz.round([good, good]), /repeated id/);
  assert.throws(() => Quiz.round([]), /no questions/);
});
test("a round has ten different cards, and shuffling keeps the right answer right", () => {
  for (let seed = 1; seed < 300; seed++) {
    const g = Quiz.round(QUESTIONS, 10, seeded(seed));
    assert.equal(new Set(g.cards.map((c) => c.id)).size, 10);
    for (const c of g.cards) { const q = QUESTIONS.find((x) => x.id === c.id); assert.equal(c.answers[c.right], q.answers[q.right]); assert.deepEqual([...c.answers].sort(), [...q.answers].sort()); }
  }
});
test("the order changes, and every question and position comes up", () => {
  const first = new Set(), places = [0, 0, 0, 0];
  for (let seed = 1; seed <= 2000; seed++) { const g = Quiz.round(QUESTIONS, 10, seeded(seed * 7919)); first.add(g.cards[0].id); places[g.cards[0].right]++; }
  assert.equal(first.size, 20);
  for (const n of places) assert.ok(n > 400 && n < 600, String(places));
});
test("a second answer to one card counts nothing", () => {
  const g = Quiz.round(QUESTIONS, 3, seeded(4));
  assert.equal(g.answer((g.card.right + 1) % 4), true);
  assert.equal(g.answer(g.card.right), false);
  assert.equal(g.score, 0);
});
test("no card can be skipped, and nonsense is refused", () => {
  const g = Quiz.round(QUESTIONS, 3, seeded(4));
  assert.equal(g.next(), false);
  for (const bad of [-1, 4, 1.5, NaN, "0", undefined]) assert.equal(g.answer(bad), false);
  assert.equal(g.at, 0);
});
test("the last card ends the round, and nothing happens after it", () => {
  const g = Quiz.round(QUESTIONS, 3, seeded(9));
  for (let i = 0; i < 3; i++) { assert.equal(g.done, false); g.answer(g.card.right); g.next(); }
  assert.equal(g.done, true); assert.equal(g.score, 3); assert.equal(g.card, null);
  assert.equal(g.answer(0), false); assert.equal(g.next(), false); assert.equal(g.score, 3);
});
test("streak, topics and missed cards add up", () => {
  const g = Quiz.round(QUESTIONS, 10, seeded(3));
  g.answer(g.card.right); g.next(); g.answer(g.card.right); assert.equal(g.streak, 2); g.next();
  g.answer((g.card.right + 1) % 4); assert.equal(g.streak, 0); g.next();
  while (!g.done) { g.answer(g.card.right); g.next(); }
  assert.equal(g.score, 9); assert.equal(g.missed().length, 1);
  assert.equal(g.topics().reduce((n, t) => n + t.all, 0), 10);
  assert.equal(g.topics().reduce((n, t) => n + t.right, 0), 9);
});
test("a round larger than the list uses each question once", () => { const { cards } = Quiz.round(QUESTIONS, 99); assert.equal(cards.length, 20); assert.equal(new Set(cards.map((c) => c.id)).size, 20); });
