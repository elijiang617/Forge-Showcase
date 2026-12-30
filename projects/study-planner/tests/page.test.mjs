import test from "node:test"; import assert from "node:assert/strict"; import { existsSync } from "node:fs"; import { fileURLToPath } from "node:url"; import { open, shot } from "../../../tools/browser.mjs";
const URL_ = new URL("../dist/index.html", import.meta.url).href;
assert.ok(existsSync(fileURLToPath(URL_)), "Build the page first: pnpm build");
const add = async (page, title, subject, due) => { await page.getByRole("textbox", { name: "Task" }).fill(title); await page.getByRole("combobox", { name: "Subject" }).first().fill(subject); if (due !== undefined) await page.getByLabel("Due", { exact: true }).fill(due); await page.getByRole("button", { name: "Add", exact: true }).click(); };

test("plan, finish, undo, search and reload, opened as a file", async () => {
  const w = await open(URL_), { page } = w;
  try {
    assert.match(await page.textContent(".empty"), /empty/); await shot(page, "1-empty");
    await page.getByRole("button", { name: "Show me an example" }).click(); assert.equal(await page.locator("li").count(), 5); await shot(page, "2-plan");
    await add(page, "Learn the planets", "Science"); assert.equal(await page.locator("li").count(), 6);
    assert.equal(await page.evaluate(() => document.activeElement.placeholder), "What do you want to do?");
    await add(page, "learn the PLANETS", "science"); assert.match(await page.textContent(".fault"), /already/); assert.equal(await page.locator("li").count(), 6);
    await page.getByLabel(/Learn the planets/).first().click(); assert.equal(await page.locator("li").count(), 5);
    await page.getByRole("button", { name: "Undo" }).click(); assert.equal(await page.locator("li").count(), 6);
    await page.getByRole("button", { name: "Delete Learn the planets" }).click(); await page.keyboard.press("Control+z"); assert.equal(await page.locator("li").count(), 6);
    await page.reload(); assert.equal(await page.locator("li").count(), 6); assert.equal(await page.getByRole("button", { name: "Undo" }).isDisabled(), true);
    await page.getByLabel("Search").fill("fractions"); assert.equal(await page.locator("li").count(), 1);
    await page.getByLabel("Search").fill("zzz"); assert.match(await page.textContent(".empty"), /Nothing fits/);
    await page.getByLabel("Search").fill(""); await page.getByRole("button", { name: "Finished", exact: true }).click(); assert.equal(await page.locator("li").count(), 1); await shot(page, "3-finished");
    assert.deepEqual(w.faults, []); assert.ok(w.requests.every((u) => u.startsWith("file:")));
  } finally { await w.close(); }
});
test("an empty form says what is missing and goes to the first fault", async () => {
  const w = await open(URL_), { page } = w;
  try {
    await page.getByLabel("Due", { exact: true }).fill(""); await page.getByRole("button", { name: "Add", exact: true }).click();
    assert.equal(await page.locator(".fault").count(), 3); assert.equal(await page.evaluate(() => document.activeElement.getAttribute("aria-invalid")), "true"); await shot(page, "4-faults");
  } finally { await w.close(); }
});
test("damaged saved data is reported and kept", async () => {
  const w = await open(URL_), { page } = w;
  try {
    await page.evaluate(() => localStorage.setItem("study-planner", "{broken")); await page.reload();
    assert.match(await page.textContent(".note"), /could not be read/); assert.equal(await page.evaluate(() => localStorage.getItem("study-planner-unreadable")), "{broken");
  } finally { await w.close(); }
});
test("no room for a copy: nothing is saved over the damaged plan until you agree", async () => {
  const w = await open(URL_), { page } = w;
  try {
    const good = { id: "a", title: "Good one", subject: "Art", due: "2027-05-05", priority: "normal", done: false }, saved = JSON.stringify({ version: 1, tasks: [good, { ...good, id: "b", due: "2027-02-30" }] });
    await page.evaluate((text) => { localStorage.clear(); localStorage.setItem("study-planner", text); let n = 4_000_000, i = 0; while (n > 10) { try { localStorage.setItem("fill" + i++, "x".repeat(n)); } catch { n = Math.floor(n / 2); } } }, saved); await page.reload();
    const stored = () => page.evaluate(() => localStorage.getItem("study-planner"));
    assert.match(await page.textContent(".note"), /no room for a copy/); assert.equal(await page.locator("li").count(), 1); assert.equal(await stored(), saved);
    await page.getByRole("button", { name: "Delete Good one" }).click(); assert.equal(await stored(), saved); await page.getByRole("button", { name: "Undo" }).click();
    await page.getByRole("button", { name: "Save without the unreadable part" }).click(); assert.deepEqual(JSON.parse(await stored()).tasks, [good]); assert.equal(await page.locator(".note").count(), 0);
  } finally { await w.close(); }
});
test("a full storage is reported, not hidden", async () => {
  const w = await open(URL_), { page } = w;
  try {
    await page.evaluate(() => { Storage.prototype.setItem = () => { throw new DOMException("full", "QuotaExceededError"); }; });
    await add(page, "Read", "Art"); assert.match(await page.textContent(".note"), /could not be saved/);
  } finally { await w.close(); }
});
test("two windows with the same plan do not overwrite each other", async () => {
  const w = await open(URL_), { page } = w;
  try {
    const two = await w.context.newPage(); two.setDefaultTimeout(5000); await two.goto(URL_);
    await add(page, "From the first", "Art"); await two.getByText("From the first").waitFor(); await add(two, "From the second", "Art"); await page.getByText("From the second").waitFor();
    assert.equal(await page.getByRole("button", { name: "Undo" }).isDisabled(), true); // it would take the second window's task away
    await page.getByRole("button", { name: "Delete From the first" }).click(); await two.getByText("From the first").waitFor({ state: "detached" }); await page.reload(); assert.equal(await page.locator("li").count(), 1);
  } finally { await w.close(); }
});
test("a window that has not heard of the other one yet still keeps its work", async () => {
  const w = await open(URL_), { page } = w;
  try { // the news is held back, so both windows act on the old plan
    await page.evaluate(() => addEventListener("storage", (e) => e.stopImmediatePropagation(), true)); const two = await w.context.newPage(); two.setDefaultTimeout(5000); await two.addInitScript(() => addEventListener("storage", (e) => e.stopImmediatePropagation(), true)); await two.goto(URL_);
    await add(two, "From the second", "Art"); await page.reload(); await page.evaluate(() => 0); await add(page, "From the first", "Art"); await add(two, "Second again", "Art");
    await page.reload(); assert.deepEqual((await page.locator("li b").allTextContents()).sort(), ["From the first", "From the second", "Second again"]);
  } finally { await w.close(); }
});
test("the keyboard goes on with the next task when one leaves the list", async () => {
  const w = await open(URL_), { page } = w, at = () => page.evaluate(() => document.activeElement.closest("li")?.querySelector("b").textContent ?? document.activeElement.textContent);
  try {
    for (const [n, title] of ["First", "Second", "Third"].entries()) await add(page, title, "Art", `2099-01-0${n + 1}`);
    await page.getByRole("checkbox", { name: /First/ }).focus(); await page.keyboard.press("Space"); assert.equal(await at(), "Second"); await page.getByRole("button", { name: "Delete Third" }).focus(); await page.keyboard.press("Enter"); assert.equal(await at(), "Second"); await page.keyboard.press("Space"); assert.equal(await at(), "Open");
  } finally { await w.close(); }
});
test("a finished task that is planned again cannot be opened twice", async () => {
  const w = await open(URL_), { page } = w;
  try {
    await add(page, "Read", "Art"); await page.getByRole("checkbox").click(); await add(page, "Read", "Art"); await page.getByRole("button", { name: "All", exact: true }).click(); await page.locator("li.done input").click();
    assert.match(await page.textContent(".note"), /already open/); assert.equal(await page.locator("li.done").count(), 1);
  } finally { await w.close(); }
});
test("a form left open over midnight offers the new day, but keeps a day that was chosen", async () => {
  const w = await open("about:blank"), { page } = w;
  try {
    await page.clock.install({ time: new Date(2027, 2, 10, 23, 59, 0) }); await page.goto(URL_); const due = page.getByLabel("Due", { exact: true });
    assert.equal(await due.inputValue(), "2027-03-10"); await page.clock.runFor(120_000); assert.equal(await due.inputValue(), "2027-03-11"); await due.fill("2027-04-01"); await page.clock.fastForward(86_400_000); assert.equal(await due.inputValue(), "2027-04-01");
    await page.reload(); const today = await due.inputValue(); await due.fill("2027-05-01"); await due.fill(today); await page.clock.fastForward(86_400_000); assert.equal(await due.inputValue(), today); // today, on purpose
  } finally { await w.close(); }
});
test("a phone, a wide screen and the dark setting", async () => {
  for (const [width, dark] of [[320, false], [375, true], [1400, true]]) {
    const w = await open(URL_, { width, height: 700 }), { page } = w;
    try {
      if (dark) await page.emulateMedia({ colorScheme: "dark" });
      await page.getByRole("button", { name: "Show me an example" }).click(); await add(page, "Averyveryveryveryveryveryverylongwordwithoutanyspaceatallinit".repeat(2).slice(0, 110), "W".repeat(40)); assert.equal(await page.locator("li").count(), 6);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), String(width)); assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("li")].filter((li) => { const words = li.querySelector("label").getBoundingClientRect(), text = [...li.querySelectorAll("b, small")].some((e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().right > words.right + 1; }); return text; }).length), 0, "words over a button"); await shot(page, `5-${width}`);
    } finally { await w.close(); }
  }
});
