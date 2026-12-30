// look.mjs <folder with the pages> [pictures folder] : opens every page as a visitor, at two widths, and uses it. Exits with 1 on any fault.
import { createServer } from "node:http";
import { readFileSync, readdirSync, mkdirSync, existsSync, statSync } from "node:fs";
import { createHash } from "node:crypto";
import { join, extname } from "node:path";
import { open } from "./browser.mjs";
const [root, shots] = process.argv.slice(2), KIND = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".jpg": "image/jpeg", ".zip": "application/zip", ".txt": "text/plain" }, bad = [], ok = (v, what) => { count++; if (!v) bad.push(what); }; let count = 0;
const server = createServer((q, a) => { const f = join(root, decodeURIComponent(q.url.split("?")[0])); if (existsSync(f) && statSync(f).isFile()) { a.writeHead(200, { "Content-Type": KIND[extname(f)] || "application/octet-stream" }); a.end(readFileSync(f)); } else { if (!q.url.endsWith("favicon.ico")) bad.push(`404: ${q.url}`); a.writeHead(404); a.end(); } }).listen(0, "127.0.0.1");
await new Promise(r => server.once("listening", r)); const base = process.env.LIVE || `http://127.0.0.1:${server.address().port}/`; // LIVE: the public address, with the same pages beside it to compare
const pages = ["index.html", "compare.html", "progress.html", "releases.html", ...readdirSync(join(root, "app")).map(f => "app/" + f)]; if (shots) mkdirSync(shots, { recursive: true });
await Promise.all([[1400, 900, "wide"], [390, 800, "phone"]].map(async ([width, height, name]) => {
  const w = await open(base + "index.html", { width, height }), p = w.page;
  for (const page of pages) {
    await p.goto(base + page); await p.waitForTimeout(150);
    ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${page} is wider than ${width}`); ok(await p.evaluate(() => document.querySelectorAll("h1").length === 1), `${page}: one h1`);
    const broken = await p.evaluate(async () => { const all = [...document.images]; for (const i of all) i.loading = "eager"; await Promise.all(all.map(i => i.decode().catch(() => 0))); return all.filter(i => !i.naturalWidth).map(i => i.src); }); ok(!broken.length, `${page}: pictures missing ${broken}`);
    if (shots) await p.screenshot({ path: join(shots, `${name}-${page.replace("/", "-").replace(".html", "")}.png`), fullPage: !page.startsWith("app") || page.includes("car") || page.includes("stairs") });
  }
  ok(!w.faults.length, `${name}: ${w.faults}`); ok(w.requests.every(u => u.startsWith(base) || u.startsWith("data:")), `${name}: something came from elsewhere`); await w.close();
}));
const w = await open(base + "index.html", { width: 1200, height: 900 }), p = w.page, seen = () => p.locator(".card:not([hidden])").count(), all = await seen(), plays = await p.locator('.card[data-does~="play"]').count();
await p.selectOption("#does", "play"); ok(plays >= 3 && await seen() === plays, "the filter shows what can be played"); await p.fill("#find", "dice"); const dice = await seen(); ok(dice >= 1 && dice < all, "dice finds something"); ok(p.url().includes("find=dice"), "the filter is in the address");
await p.reload(); ok(await seen() === dice, "a reload keeps the filter"); await p.fill("#find", "zebra"); ok(await p.isVisible("#none"), "nothing fits is said"); await p.click("#clear"); ok(all >= 12 && await seen() === all, "all are back");
// The three games, by their real buttons
await p.goto(base + "play/quiz-game/index.html"); for (let i = 0; i < 10; i++) { await p.keyboard.press("1"); await p.keyboard.press("Enter"); } ok(/of 10/.test(await p.innerText("body")), "the quiz ends with a result");
await p.goto(base + "play/pig-dice/index.html"); await p.getByRole("button", { name: /^Roll/ }).click(); ok(/roll|bust|turn/i.test(await p.innerText("body")), "a die was rolled");
await p.goto(base + "play/study-planner/index.html"); await p.getByRole("textbox", { name: "Task" }).fill("Read chapter 4"); await p.getByRole("combobox", { name: "Subject" }).or(p.getByRole("textbox", { name: "Subject" })).first().fill("History"); await p.getByRole("button", { name: "Add", exact: true }).click(); await p.reload(); ok((await p.innerText("body")).includes("Read chapter 4"), "the planner keeps a task");
await p.goto(base + "app/self-driving-car.html"); await p.getByRole("button", { name: "Random keys" }).click(); await p.fill("#when", "6.5"); ok(/left the road/.test(await p.innerText("#told")), "the replay reaches its end"); ok(await p.locator("#eye").isHidden(), "no camera for a driver without one");
await p.goto(base + "app/blender-stairs.html"); const spot = () => p.locator("#solid").screenshot().then(b => createHash("sha256").update(b).digest("hex")), one = await spot(); await p.focus("#solid"); await p.keyboard.press("ArrowRight"); await p.waitForTimeout(100); ok(one !== await spot(), "the stairs turn");
await p.goto(base + "compare.html"); ok(await p.locator(".pair").count() === 12, "twelve pairs"); await p.goto(base + "releases.html"); await p.selectOption("#kind", "released"); ok(await p.locator(".release:not([hidden])").count() >= 6, "releases are filtered");
await p.goto(base + "progress.html"); await p.hover("#chart svg"); ok(await p.isVisible(".tip"), "the chart answers");
// Every download that a page offers is listed. Those of the release are compared by downloads.py
const sums = new Map(readFileSync(join(root, "downloads/SHA256SUMS.txt"), "utf-8").trim().split("\n").map(l => l.split("  ").reverse())), offered = new Set();
for (const page of pages.filter(n => n.startsWith("app/"))) { await p.goto(base + page); for (const link of await p.locator("a[download]").evaluateAll(all => all.map(a => a.href))) { offered.add(link.split("/").at(-1)); ok(link.startsWith(base) || /^https:\/\/github\.com\/[\w-]+\/[\w-]+\/releases\/download\/downloads-\w+\//.test(link), `${page}: a download leads to ${link}`); } }
ok(offered.size === sums.size && [...offered].every(f => sums.has(f)), "every listed download is offered, and no other");
for (const [file, sum] of sums) { if (!existsSync(join(root, "downloads", file))) continue; const r = await fetch(base + "downloads/" + file); ok(r.ok && createHash("sha256").update(Buffer.from(await r.arrayBuffer())).digest("hex") === sum, `download ${file}`); }
ok(!w.faults.filter(f => !/404/.test(f)).length, `use: ${w.faults}`); /* the server above names each missing file */ await w.close(); server.close();
console.log(`${count - bad.length} of ${count} checks passed`); if (bad.length) { console.log(bad.join("\n")); process.exit(1); }
