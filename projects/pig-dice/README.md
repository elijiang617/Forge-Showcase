# Pig, a dice game for two

**Wish:** "Make a dice game for two people at one computer."

**Start it:** open `index.html` with a double click. No internet, no installation.

Roll as often as you like. 2 to 6 add to your turn. A 1 loses the points of this turn. Hold puts them in your bank. Whoever has 100 in the bank first wins.

**Keys:** Tab goes from button to button, Enter or Space presses one. After each turn the focus is on Roll.

## How it is made

One file, `index.html`. Its first script holds the rules without the page, and takes the die as an argument, so tests decide every throw.

- **Good at:** the second half of a double click never rolls or holds for the other player. A key that is held down rolls once. The browser itself is told to load nothing from outside.
- **Limits:** the game is gone when the page closes, and "New game" does not ask first.
- **One choice the plan left open:** Hold also works without points and passes the turn on.
- **Tests:** `node --test tests/rules.test.mjs` and `node --test tests/page.test.mjs`. The second needs Chrome or Edge and `playwright-core`, and uses `showcase/tools/browser.mjs`, so keep the folders of the gallery together. Result: [test report](TEST_REPORT.md).

## Where it comes from

Codex planned it with the text that Forge sends, and wrote the [specification](SPECIFICATION.md). Claude Code built from it in a development session. **It is not a build that Forge ran.** Pig is an old folk game. No code was copied.

**Next:** names for the players, and a computer to play against.
