# Ten Cards, a quiz game

**Wish:** "Make me a quiz game."

**Start it:** open `index.html` with a double click. No internet, no installation.

Ten of twenty questions in a new order each time. Every answer is explained, and the end shows what is worth remembering.

| Key | Does |
|---|---|
| 1 to 4 | Answer |
| Enter | Next card |
| R | Start over |

## How it is made

| File | Holds |
|---|---|
| `questions.js` | The questions, all written for this game. Add your own in the same form |
| `quiz.js` | The rules, without a page, so tests can run them alone |
| `app.js`, `index.html`, `style.css` | What you see |

- **Good at:** a double click or a second key never counts twice and never skips a card. A faulty question is named instead of shown.
- **Limits:** one player, one language, no saved best score.
- **Tests:** `node --test tests/quiz.test.js` and `node --test tests/page.test.mjs`. The second needs Chrome or Edge and `playwright-core`, and uses `showcase/tools/browser.mjs`, so keep the folders of the gallery together. Result: [test report](TEST_REPORT.md).

## Where it comes from

Codex wrote the specification, and Claude Code built from it in a development session. **It is not a build that Forge ran.** The idea of a quiz is in [awesome-python-project-ideas](https://github.com/Ritesh-456/awesome-python-project-ideas). The explanations, the topics and the list of missed cards were added here. No code was copied.

**Next:** choose a topic, and a best score that stays.
