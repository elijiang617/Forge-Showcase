import test from "node:test"; import assert from "node:assert/strict"; import * as P from "../src/plan.ts";
const D = (more = {}) => ({ title: "Read", subject: "History", due: "2027-03-10", priority: "normal", ...more });
const plan = (...drafts) => drafts.reduce((p, d, i) => P.add(p, D(d), "t" + i), { now: [], before: [] });

test("only real days are days", () => {
  for (const good of ["2027-02-28", "2028-02-29", "2027-12-31"]) assert.ok(P.isDay(good), good);
  for (const bad of ["", "2027-02-29", "2027-02-30", "2027-13-01", "2027-00-10", "27-01-01", "2027-1-1", "tomorrow", "0001-01-01", "2027-03-10T00:00"]) assert.ok(!P.isDay(bad), bad);
});
test("days are counted right over a clock change and a year", () => {
  assert.equal(P.daysBetween("2027-03-13", "2027-03-15"), 2); assert.equal(P.daysBetween("2027-10-30", "2027-11-08"), 9);
  assert.equal(P.daysBetween("2026-12-31", "2027-01-01"), 1); assert.equal(P.daysBetween("2027-03-10", "2027-03-01"), -9);
  assert.equal(P.today(new Date(2027, 0, 5, 23, 59)), "2027-01-05");
});
test("a draft with faults is not saved, and each fault has its field", () => {
  const empty = { now: [], before: [] };
  assert.deepEqual(Object.keys(P.faults(D({ title: "  ", subject: "", due: "2027-02-30" }), [])), ["title", "subject", "due"]);
  assert.equal(P.add(empty, D({ due: "" }), "a"), empty); assert.ok(P.faults(D({ title: "x".repeat(121) }), []).title);
});
test("the same open task cannot be there twice", () => {
  const p = plan({}); assert.ok(P.faults(D({ title: " read ", subject: "history" }), p.now).title);
  assert.equal(P.add(p, D(), "b"), p); assert.equal(P.add(p, D({ title: "Other" }), "t0"), p);
  assert.equal(P.add(p, D({ due: "2027-03-11" }), "b").now.length, 2);
  assert.equal(P.add(P.toggle(p, "t0"), D(), "b").now.length, 2); // finished once, planned again
});
test("a finished task cannot be opened again next to the same open one", () => {
  const p = P.add(P.toggle(plan({}), "t0"), D(), "b"); assert.equal(P.canToggle(p, "t0"), false); assert.equal(P.toggle(p, "t0"), p); assert.ok(P.canToggle(p, "b")); assert.equal(P.toggle(P.remove(p, "b"), "t0").now[0].done, false); assert.equal(P.canToggle(p, "no"), false);
});
test("one subject keeps one spelling", () => assert.deepEqual(P.subjects(plan({}, { title: "Write", subject: "HISTORY" }).now), ["History"]));
test("undo takes back every kind of step, one at a time", () => {
  const start = plan({}, { title: "Write" });
  for (const change of [(p) => P.toggle(p, "t0"), (p) => P.remove(p, "t1"), (p) => P.add(p, D({ title: "New" }), "n")]) assert.deepEqual(P.undo(change(start)).now, start.now);
  const cleared = P.clearDone(P.toggle(start, "t0")); assert.equal(cleared.now.length, 1);
  assert.deepEqual(P.undo(P.undo(cleared)).now, start.now); const empty = { now: [], before: [] }; assert.equal(P.undo(empty), empty);
});
test("one undo takes back all examples, and they never mix with a plan", () => {
  const empty = { now: [], before: [] }, full = P.fill(empty, "2027-03-10"); assert.equal(full.now.length, 6); assert.deepEqual(P.undo(full), empty); const p = plan({}); assert.equal(P.fill(p, "2027-03-10"), p);
});
test("steps that change nothing leave no step to undo", () => {
  const p = plan({}); for (const q of [P.toggle(p, "no"), P.remove(p, "no"), P.clearDone(p)]) assert.equal(q, p);
});
test("the memory for undo has an end", () => { let p = plan({}); for (let i = 0; i < 99; i++) p = P.toggle(p, "t0"); assert.equal(p.before.length, 30); });
test("filters work together, and the order is by day, then priority", () => {
  const p = P.toggle(plan({ title: "B", due: "2027-03-10", priority: "low" }, { title: "A", due: "2027-03-10", priority: "high" }, { title: "C", subject: "Art", due: "2027-03-01" }), "t2");
  const names = (f) => P.visible(p.now, { show: "all", subject: "", words: "", ...f }).map((t) => t.title);
  assert.deepEqual(names(), ["C", "A", "B"]); assert.deepEqual(names({ show: "open" }), ["A", "B"]); assert.deepEqual(names({ show: "done", subject: "Art" }), ["C"]);
  assert.deepEqual(names({ words: " HIST " }), ["A", "B"]); assert.deepEqual(names({ show: "done", subject: "History" }), []);
});
test("groups by day, with the borders in the right place", () => {
  const p = plan(...["2027-03-09", "2027-03-10", "2027-03-11", "2027-03-17", "2027-03-18"].map((due, i) => ({ title: "T" + i, due })));
  assert.deepEqual(P.groups(p.now, "2027-03-10").map((g) => [g.name, g.tasks.length]), [["Late", 1], ["Today", 1], ["Next 7 days", 2], ["Later", 1]]);
});
test("saved and read again is the same, and damage costs only the damaged entry", () => {
  const p = plan({}, { title: "Ünï “quotes” 🎒" }); assert.deepEqual(P.read(P.write(p.now)), { tasks: p.now, lost: 0 }); assert.deepEqual(P.read(null), { tasks: [], lost: 0 });
  for (const bad of ["", "{", "[]", "null", '{"tasks":5}']) assert.deepEqual(P.read(bad), { tasks: [], lost: 1 }, bad);
  const good = p.now[0], mixed = P.read(JSON.stringify({ version: 1, tasks: [good, { ...good, id: "x", due: "2027-02-30" }, good, null, { ...good, id: "y", priority: "urgent" }] }));
  assert.deepEqual(mixed, { tasks: [good], lost: 4 });
});
test("the examples are valid on any day", () => { for (const day of ["2027-01-01", "2028-02-29", "2026-12-31"]) assert.equal(P.read(P.write(P.samples(day).map((s, i) => ({ ...s, id: "s" + i })))).lost, 0); });
