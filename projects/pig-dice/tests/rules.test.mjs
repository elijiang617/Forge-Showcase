// The rules alone, with dice that the test decides.
import test from "node:test"; import assert from "node:assert/strict"; import { readFileSync } from "node:fs"; import vm from "node:vm";
const page = readFileSync(new URL("../index.html", import.meta.url), "utf8"), source = page.match(/<script id="rules">([\s\S]*?)<\/script>/)[1];
const pig = vm.runInThisContext(`(() => { ${source}; return pig; })()`);
const dice = (...throws) => () => { assert.ok(throws.length, "more throws than the test has"); return throws.shift(); };
const seeded = (seed) => () => { seed = (seed * 1103515245 + 12345) % 2147483648; return 1 + Math.floor(seed / 2147483648 * 6); };
const state = (g) => ({ banked: [...g.banked], active: g.active, turn: g.turn, last: g.last, winner: g.winner });

test("a new game: player 1 begins and everything is zero", () => assert.deepEqual(state(pig()), { banked: [0, 0], active: 0, turn: 0, last: null, winner: null }));
test("2 to 6 add up, and one player can roll without a limit", () => {
  const g = pig(dice(2, 3, 4, 5, 6)); let sum = 0;
  for (const n of [2, 3, 4, 5, 6]) { g.roll(); sum += n; assert.deepEqual([g.turn, g.last, g.active], [sum, n, 0]); }
  const long = pig(() => 6); for (let i = 0; i < 500; i++) assert.ok(long.roll()); assert.deepEqual(state(long), { banked: [0, 0], active: 0, turn: 3000, last: 6, winner: null });
});
test("a 1 loses this turn only, and passes it on", () => {
  const g = pig(dice(5, 6, 4, 6, 6, 1)); g.roll(); g.roll(); g.hold(); g.roll(); g.hold(); g.roll(); g.roll(); g.roll();
  assert.deepEqual(state(g), { banked: [11, 4], active: 1, turn: 0, last: 1, winner: null }); assert.deepEqual(g.happened, { what: "lost", by: 0, points: 12 });
});
test("a 1 as the first throw loses nothing", () => { const g = pig(dice(1)); g.roll(); assert.deepEqual(state(g), { banked: [0, 0], active: 1, turn: 0, last: 1, winner: null }); });
test("hold banks everything once, and a turn without points can be passed on", () => {
  const g = pig(dice(3, 4)); g.roll(); g.roll(); assert.equal(g.hold(), true); assert.deepEqual(state(g), { banked: [7, 0], active: 1, turn: 0, last: 4, winner: null });
  assert.equal(g.hold(), true); assert.deepEqual([g.active, g.banked, g.happened.points], [0, [7, 0], 0]);
});
test("only banked points win: not 99, but 100 and more", () => {
  const upTo = (n) => { const list = Array(Math.floor(n / 6) - 1).fill(6), left = n - list.length * 6; return left > 6 ? [...list, left - 5, 5] : [...list, left]; };
  for (const [n, wins] of [[98, false], [99, false], [100, true], [101, true], [104, true]]) {
    const all = upTo(n), g = pig(dice(...all)); assert.equal(all.reduce((a, b) => a + b), n); assert.ok(all.every((x) => x > 1 && x < 7), String(all));
    while (g.turn < n) { g.roll(); assert.equal(g.winner, null); } g.hold(); assert.equal(g.winner, wins ? 0 : null, `${n}`); assert.equal(g.banked[0], n);
  }
});
test("player 2 can win too, and after the end nothing changes until a new game", () => {
  let next = 1; const g = pig(() => next); g.roll(); next = 5; for (let i = 0; i < 20; i++) g.roll(); g.hold();
  const end = state(g); assert.deepEqual([end.winner, end.banked], [1, [0, 100]]);
  assert.equal(g.roll(), false); assert.equal(g.hold(), false); assert.deepEqual(state(g), end);
  g.restart(); assert.deepEqual(state(g), state(pig())); assert.equal(g.happened, null);
});
test("two games do not share points", () => { const a = pig(() => 6), b = pig(() => 6); a.roll(); a.hold(); a.restart(); b.roll(); b.hold(); assert.deepEqual([a.banked, b.banked], [[0, 0], [6, 0]]); });
test("a faulty die is refused and changes nothing", () => { for (const bad of [0, 7, 2.5, NaN, "3", undefined]) { const g = pig(() => bad); assert.throws(() => g.roll(), /cannot show/); assert.deepEqual(state(g), state(pig())); } });
test("the real die is fair: 60,000 throws", () => {
  const seen = Array(7).fill(0), g = pig(); for (let i = 0; i < 60000; i++) { g.roll(); seen[g.last]++; }
  assert.equal(seen[0], 0); const off = seen.slice(1).reduce((sum, n) => sum + (n - 10000) ** 2 / 10000, 0); assert.ok(off < 35, `${seen}`); // a fair die exceeds 35 about once in 700,000 runs
});
test("3,000 whole games: no point appears or vanishes", () => {
  for (let seed = 1; seed <= 3000; seed++) {
    const g = pig(seeded(seed * 7919)), stop = 10 + seed % 25, own = [0, 0]; let turn = 0, throws = 0;
    while (g.winner === null) {
      const by = g.active; assert.ok(++throws < 5000);
      if (turn >= stop) { g.hold(); own[by] += turn; turn = 0; } else { g.roll(); turn = g.last === 1 ? 0 : turn + g.last; assert.equal(g.active, g.last === 1 ? 1 - by : by); }
      assert.equal(g.turn, turn); assert.deepEqual([...g.banked], own);
    }
    assert.ok(g.banked[g.winner] >= 100 && g.banked[1 - g.winner] < 100);
  }
});
