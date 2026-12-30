// The page in a real browser. The dice are decided by the test.
import test from "node:test"; import assert from "node:assert/strict"; import { open, shot } from "../../../tools/browser.mjs";
const URL_ = new URL("../index.html", import.meta.url).href;
/** The page takes its throws from here: 1 + floor(x * 6). */
const start = async (throws, size) => { const w = await open(URL_, size); await w.page.evaluate((list) => { Math.random = () => { if (!list.length) throw new Error("no more throws"); return (list.shift() - 0.5) / 6; }; }, throws); return w; };
const see = (page) => page.evaluate(() => ({ banked: [...document.querySelectorAll(".player b")].map((e) => +e.textContent), on: [...document.querySelectorAll(".player")].findIndex((e) => e.classList.contains("on")), turn: document.getElementById("turn").textContent, said: document.getElementById("said").textContent, die: document.getElementById("die").getAttribute("aria-label"), pips: document.querySelectorAll(".die i.on").length, focus: document.activeElement.id }));
const later = (page) => page.waitForTimeout(550);

test("a whole game with the keyboard, offline", async () => {
  const w = await start([4, 6, 1, 5, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6]), { page } = w;
  try {
    assert.deepEqual(await see(page), { banked: [0, 0], on: 0, turn: "This turn: 0", said: "Player 1 begins.", die: "The die has not been rolled", pips: 0, focus: "" });
    await shot(page, "1-start");
    await page.keyboard.press("Tab"); assert.equal((await see(page)).focus, "roll");
    assert.notEqual(await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle), "none");
    await page.keyboard.press("Enter"); await page.keyboard.press("Space");
    let s = await see(page); assert.deepEqual([s.turn, s.pips, s.die, s.said], ["This turn: 10", 6, "The die shows 6", "Player 1 rolled a 6. Roll again, or hold."]);
    await page.keyboard.press("Tab"); await page.keyboard.press("Enter");
    s = await see(page); assert.deepEqual([s.banked, s.on, s.said, s.focus], [[10, 0], 1, "Player 1 banked 10 points. Player 2, your turn.", "roll"]);
    await page.keyboard.press("Enter"); // at once: a key is never ignored
    s = await see(page); assert.deepEqual([s.banked, s.on, s.pips, s.said], [[10, 0], 0, 1, "Player 2 rolled a 1 and lost nothing. Player 1, your turn."]);
    await page.keyboard.press("Enter"); await page.keyboard.press("Enter"); await shot(page, "2-middle");
    for (let i = 0; i < 14; i++) await page.keyboard.press("Enter");
    s = await see(page); assert.equal(s.turn, "This turn: 95"); assert.equal(s.banked[0], 10); assert.equal(s.on, 0);
    await page.keyboard.press("Tab"); await page.keyboard.press("Space");
    s = await see(page); assert.deepEqual([s.banked, s.on, s.turn, s.said, s.focus], [[105, 0], 0, "The game is over", "Player 1 wins with 105 points.", "fresh"]);
    assert.ok(await page.isDisabled("#roll")); assert.ok(await page.isDisabled("#hold")); assert.equal(await page.textContent(".player.on small"), "Winner"); await shot(page, "3-end");
    await page.keyboard.press("Enter");
    s = await see(page); assert.deepEqual([s.banked, s.on, s.turn, s.said, s.pips], [[0, 0], 0, "This turn: 0", "Player 1 begins.", 0]); assert.ok(await page.isEnabled("#roll"));
    assert.deepEqual(w.faults, []); assert.deepEqual(w.requests, [URL_]);
  } finally { await w.close(); }
});
test("a double click never plays for the other player", async () => {
  const w = await start([6, 5, 1, 4, 3]), { page } = w;
  try {
    await page.dblclick("#roll"); assert.equal((await see(page)).turn, "This turn: 11"); // two throws of the same player are fine
    await page.dblclick("#hold"); let s = await see(page); assert.deepEqual([s.banked, s.on], [[11, 0], 1]);
    await later(page); await page.dblclick("#roll"); s = await see(page); assert.deepEqual([s.on, s.turn, s.pips], [0, "This turn: 0", 1]); // the 1 ended the turn, and the second click did nothing
    await later(page); await page.click("#roll"); assert.equal((await see(page)).turn, "This turn: 4"); assert.deepEqual(w.faults, []);
  } finally { await w.close(); }
});
test("a turn without points can be passed, also at the start", async () => {
  const w = await start([1]), { page } = w;
  try { assert.ok(await page.isEnabled("#hold")); await page.click("#hold"); const s = await see(page); assert.deepEqual([s.banked, s.on, s.said], [[0, 0], 1, "Player 1 passed without points. Player 2, your turn."]); assert.equal(await page.textContent(".player.on h2"), "Player 2"); } finally { await w.close(); }
});
test("a key that is held down rolls once", async () => {
  const w = await start([2, 3, 4, 5, 6]), { page } = w;
  try { await page.focus("#roll"); for (let i = 0; i < 4; i++) await page.keyboard.down("Enter"); await page.keyboard.up("Enter"); assert.equal((await see(page)).turn, "This turn: 2"); } finally { await w.close(); }
});
test("a new game in the middle of a turn starts from nothing", async () => {
  const w = await start([6, 6, 2]), { page } = w;
  try { await page.click("#roll"); assert.equal((await see(page)).turn, "This turn: 6"); await page.click("#fresh"); let s = await see(page); assert.deepEqual([s.banked, s.on, s.turn, s.said], [[0, 0], 0, "This turn: 0", "Player 1 begins."]); await page.click("#roll"); s = await see(page); assert.deepEqual([s.banked, s.on, s.turn], [[0, 0], 0, "This turn: 6"]); } finally { await w.close(); }
});
test("nothing is cut off on a small phone or a short window, light and dark", async () => {
  for (const size of [{ width: 320, height: 568 }, { width: 700, height: 360 }]) for (const colorScheme of ["light", "dark"]) {
    const w = await start([6, 1, ...Array(40).fill(6)], size), { page } = w;
    try {
      await page.emulateMedia({ colorScheme });
      const fits = () => page.evaluate(() => { const all = [...document.querySelectorAll("main *")].filter((e) => e.offsetParent); return document.documentElement.scrollWidth <= innerWidth && all.every((e) => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth + .5 && e.scrollWidth <= e.clientWidth + 1 || getComputedStyle(e).display === "inline"; }); });
      assert.ok(await fits()); await page.click("#roll"); await page.click("#roll"); assert.ok(await fits()); if (colorScheme === "dark" || size.width === 320) await shot(page, `small-${size.width}-${colorScheme}`);
      await later(page); for (let i = 0; i < 25; i++) await page.click("#roll"); assert.ok(await fits()); await page.click("#hold"); assert.ok(await fits());
      for (const id of ["#roll", "#hold", "#fresh"]) { await page.locator(id).scrollIntoViewIfNeeded(); assert.ok(await page.locator(id).isVisible()); }
    } finally { await w.close(); }
  }
});
test("words and numbers stand out enough in both themes", async () => {
  const w = await start([6]), { page } = w;
  try {
    for (const colorScheme of ["light", "dark"]) {
      await page.emulateMedia({ colorScheme });
      const worst = await page.evaluate(() => {
        const rgb = (c) => c.match(/[\d.]+/g).map(Number), light = (c) => { const [r, g, b] = c.map((v) => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
        const behind = (e) => { for (; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c.length < 4 || c[3] === 1) return c; } return [255, 255, 255]; };
        return [...document.querySelectorAll("h1, header p, h2, .player b, .player.on small, #turn, #said, #roll, #fresh, footer p")].map((e) => { const a = light(rgb(getComputedStyle(e).color)), b = light(behind(e)); return [(Math.max(a, b) + .05) / (Math.min(a, b) + .05), e.tagName + "." + e.className + "#" + e.id]; }).sort((a, b) => a[0] - b[0])[0];
      });
      assert.ok(worst[0] >= 4.5, `${colorScheme}: ${worst}`);
    }
  } finally { await w.close(); }
});
