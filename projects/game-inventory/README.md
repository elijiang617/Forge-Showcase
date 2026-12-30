# Game inventory

**Wish:** "Track my game inventory."

**Start it:** double-click `main.pyw`. Python 3 from python.org is enough. The first start fills in nine invented items.

Add, change, count and delete items. Search looks at code, name and note. Click a column to sort. *Export CSV* saves what you see for a spreadsheet.

| Key | Does |
|---|---|
| Ctrl+N, Ctrl+S | New, save |
| Ctrl+F | Search |
| Ctrl+E | Export |
| Delete | Delete the chosen item, after a question |

Your items are in `inventory.db` in this folder. Delete that file to begin again.

## How it is made

`store.py` holds the data and every rule. `main.pyw` is the window. An older file is brought up to date when it opens, and a newer or foreign file is left alone.

- **Good at:** each change happens wholly or not at all, also with several windows open. Text that looks like SQL stays text. Text that looks like a formula is made harmless in the export.
- **Limits:** one list. The history of changes is saved but not shown yet.
- **Tests:** `py -m unittest tests.test_store tests.test_window`. Result: [test report](TEST_REPORT.md).

## Where it comes from

Codex wrote the specification, and Claude Code built from it in a development session. **It is not a build that Forge ran.** The idea list has no inventory. Its nearest relatives are the finance tracker and the banking system. No code was copied.

**Next:** show the history, and crafting recipes. The data part can do a recipe already.
