import test from "node:test"; import assert from "node:assert/strict"; import { open, shot } from "../../../tools/browser.mjs";
const URL_ = new URL("../index.html", import.meta.url).href;
const right = (page) => page.evaluate(() => { const t = document.querySelector("h2").textContent, q = QUESTIONS.find((x) => x.text === t), r = q.answers[q.right]; return [...document.querySelectorAll(".answers span")].findIndex((s) => s.textContent === r); });

test("a whole round with the keyboard, offline", async () => {
  const w = await open(URL_), { page } = w;
  try {
    await shot(page, "1-start");
    assert.match(await page.textContent(".topic"), /card 1 of 10/);
    for (let i = 0; i < 10; i++) {
      const r = await right(page), pick = i === 1 ? (r + 1) % 4 : r;
      await page.keyboard.press(String(pick + 1));
      await page.keyboard.press(String(r + 1)); // a second answer must not count
      if (i === 1) { assert.match(await page.textContent(".why"), /Not quite/); await shot(page, "2-wrong"); }
      assert.equal(await page.textContent("#next"), i === 9 ? "See the result" : "Next card");
      await page.keyboard.press("Enter");
    }
    assert.equal(await page.textContent(".big"), "9 of 10");
    assert.equal(await page.locator(".missed li").count(), 1);
    await shot(page, "3-result");
    await page.keyboard.press("r");
    assert.match(await page.textContent(".topic"), /card 1 of 10/); assert.equal(await page.textContent("#score"), "0 right");
    assert.deepEqual(w.faults, []);
    assert.ok(w.requests.every((u) => u.startsWith("file:")), String(w.requests));
  } finally { await w.close(); }
});
test("a double click counts once and skips nothing", async () => {
  const w = await open(URL_), { page } = w;
  try {
    await page.locator(".answers button").nth(await right(page)).dblclick();
    assert.equal(await page.textContent("#score"), "1 right"); assert.match(await page.textContent(".topic"), /card 1 of/);
    await page.evaluate(() => { const b = document.getElementById("next"); b.click(); b.click(); });
    assert.match(await page.textContent(".topic"), /card 2 of/);
    await page.click("#restart"); assert.equal(await page.textContent("#score"), "0 right");
  } finally { await w.close(); }
});
test("nothing is cut off on a small phone or a short window", async () => {
  for (const size of [{ width: 320, height: 568 }, { width: 700, height: 360 }]) {
    const w = await open(URL_, size), { page } = w;
    try {
      for (let i = 0; i < 10; i++) {
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        await page.locator(".answers button").nth(0).click();
        await page.locator("#next").scrollIntoViewIfNeeded(); assert.ok(await page.locator("#next").isVisible());
        if (i === 0) await shot(page, `small-${size.width}`);
        await page.click("#next");
      }
      assert.match(await page.textContent(".big"), /of 10/);
    } finally { await w.close(); }
  }
});
