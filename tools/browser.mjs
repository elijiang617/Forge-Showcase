// Opens a page in the installed Chrome or Edge for the tests. Nothing is downloaded.
// Playwright is looked for in PLAYWRIGHT_PATH, then as an installed package, then in Codex's own runtime.
import { createRequire } from "node:module";
import { homedir } from "node:os";
import { join } from "node:path";
import { mkdirSync } from "node:fs";
const require = createRequire(import.meta.url);

export function playwright() {
  for (const place of [process.env.PLAYWRIGHT_PATH, "playwright-core", join(homedir(), ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright-core")]) {
    if (!place) continue;
    try { return require(place); } catch { /* the next place */ }
  }
  throw new Error("Playwright was not found. Run: npm install playwright-core, or set PLAYWRIGHT_PATH.");
}

export async function open(url, size = { width: 1100, height: 800 }) {
  const { chromium } = playwright();
  let browser, last;
  for (const channel of ["chrome", "msedge"]) { try { browser = await chromium.launch({ channel, headless: true }); break; } catch (e) { last = e; } }
  if (!browser) throw last;
  const context = await browser.newContext({ viewport: size, reducedMotion: "reduce" }), page = await context.newPage(), faults = [], requests = [];
  page.setDefaultTimeout(5000);
  page.on("pageerror", (e) => faults.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") faults.push(m.text()); });
  page.on("request", (r) => requests.push(r.url()));
  await page.goto(url);
  return { browser, context, page, faults, requests, close: () => browser.close() };
}

export function shot(page, name) {
  const place = process.env.SHOTS; // pictures are made only when asked for
  if (!place) return;
  mkdirSync(place, { recursive: true });
  return page.screenshot({ path: join(place, name + ".png") });
}
