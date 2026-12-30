# Changes

## 1.2.0, December 30, 2026

- The review of Codex, which saw all files for the first time, found seven faults. All are fixed, with a test:
- If a damaged plan cannot be copied, nothing is saved over it until you agree. Before, good tasks could be lost.
- Every change begins with the newest saved plan, also when the other window's message is late.
- A finished task cannot be opened again next to the same open one.
- A long subject no longer covers the buttons or makes the page too wide on a phone.
- When a task leaves the list, the keyboard goes on with the next one. Ctrl+Z works there too.
- A day that you chose stays, also if it was today. Node.js 22.18 is needed to run the tests.

## 1.1.0, December 30, 2026

- Two open windows no longer overwrite each other's plan. Found while looking for faults that the reviews had named in other apps.
- The form offers the new day after midnight.
- One undo takes back all examples.
- The README says which file the page tests need from the gallery.

## 1.0.0, December 30, 2026

- First version: tasks, groups by day, filters, undo, saving, dark setting, phone size.
