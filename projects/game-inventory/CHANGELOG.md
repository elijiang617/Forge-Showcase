# Changes

## 1.2.0, December 30, 2026

- The second review of Codex found four faults. All are fixed, with a test:
- Two windows with the same item: changes to different fields come together. If both changed the same field, a question names both texts before anything is saved.
- Use one and Get one no longer replace a quantity that you typed and did not save yet.
- An item that another window deletes at the wrong moment no longer stops this one.
- The file carries a mark. An older file must be exactly what this program made, so a database of another program is never changed.

## 1.1.0, December 30, 2026

- The review of Codex found eight faults, and each could be repeated. All are fixed, with a test:
- Two windows: saving an old view no longer writes over a change from the other window. It says what changed.
- Sorting, searching and "Use one" keep what is typed and not saved yet.
- A database of another program is left alone. Before, tables were added to it.
- An export cannot replace the inventory itself.
- "0000000000010000" is refused like 10000. A code with spaces around it is the same item everywhere.
- If the file is busy at the last moment, the next change works again.
- Added while fixing: a file that cannot be opened is named, and an item that was deleted in another window no longer stops the program.

## 1.0.0, December 30, 2026

- First version: items, search, history, export, three steps of the data format.
