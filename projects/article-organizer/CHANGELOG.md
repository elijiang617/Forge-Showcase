# Changes

## 1.2.0, December 30, 2026

- The second review of Codex found five faults. All are fixed, with a test:
- When a page is gone for good, its article leaves the list and both files. A page that only fails today changes nothing.
- An original that asks not to be listed hides its copies too.
- A script or style inside a heading is no part of the title.
- The practice site cannot read a file outside its folder through a linked index page.
- Digits such as ² in “Most pages” get the normal message. In an answer of a busy site they count as no number.

## 1.1.0, December 30, 2026

- The review of Codex found five faults, and each could be repeated. All are fixed, with a test:
- Saving under the name of the database deleted everything that was read. A file never replaces a database now.
- An article whose page names another address, or asks not to be listed, no longer stays in the list.
- A link inside a headline no longer cuts the title.
- A broken base address on one page, or a broken line in robots.txt, no longer stops the whole visit.
- A page with a fault is named again on the next visit, also if it did not change.

## 1.0.0, December 30, 2026

- First version: practice site, reading in order, SQLite, CSV and JSON, window.
- Fixed while testing: closing the window during a run left a timer behind.
- A page on which nothing can be read is now named. Before, it was left out silently.
