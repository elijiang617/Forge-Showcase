# Study planner

**Wish:** "Make me a study planner."

**Start it:** open `dist/index.html` with a double click. It is ready built and works without internet.

Tasks with a subject, a day and a priority, sorted into late, today, the next 7 days and later. Tick them off, search, filter, and take back up to 30 steps with *Undo* or Ctrl+Z. The plan stays in this browser.

## Change it

Node.js 22.18 or newer is needed.

```powershell
corepack pnpm install --ignore-scripts
```
```powershell
corepack pnpm build
```

`pnpm dev` shows changes while you type. `package.json` names exact versions, and `pnpm-lock.yaml` fixes everything below them.

| File | Holds |
|---|---|
| `src/plan.ts` | The rules, without a page |
| `src/App.tsx`, `src/style.css` | What you see |
| `dist/` | The built page, made by `pnpm build` |

- **Good at:** the 30th of February is refused, one damaged entry does not cost the others, and a full storage is reported.
- **Limits:** one browser on one computer. Undo ends when the page closes, or when another window changes the plan.
- **Tests:** `node --test tests/plan.test.mjs`, and `tests/page.test.mjs` with Chrome or Edge and `playwright-core`. The second uses `showcase/tools/browser.mjs`, so keep the folders of the gallery together. Result: [test report](TEST_REPORT.md).

## Where it comes from

Codex wrote the specification, and Claude Code built from it in a development session. **It is not a build that Forge ran.** It is not in the idea list, which has only Python projects. No code was copied. React's license (MIT) is in `dist/licenses.txt`.

**Next:** export and import, so that a plan can move to another computer.
