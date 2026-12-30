# Math challenge

**Wish:** "Build a timed math challenge."

**Start it:** double-click `main.pyw`. Python 3 from python.org is enough.

60 seconds, four levels, as many answers as you can. The end shows your best row, your usual time and the questions to look at again.

| Key | Does |
|---|---|
| 1 to 4 | Choose a level |
| Enter | Send the answer |
| Ctrl+R | Start over |
| Esc | Back to the levels |

## How it is made

`challenge.py` holds the questions, the checking of answers and the time. `main.pyw` is the window.

- **Good at:** answers are compared as exact fractions, so 0.5, 0,5, 1/2 and 2/4 are the same and 0.333 is not 1/3. The time comes from a clock that cannot be set back. An answer after the last moment does not count, and an earlier round can never end a new one.
- **Limits:** no saved results, one player.
- **Tests:** `py -m unittest tests.test_challenge tests.test_window`. Result: [test report](TEST_REPORT.md).

## Where it comes from

Codex wrote the specification, and Claude Code built from it in a development session. **It is not a build that Forge ran.** The idea is number 8 in [awesome-python-project-ideas](https://github.com/Ritesh-456/awesome-python-project-ideas). The window, the levels, fractions and the review at the end were added here. No code was copied.

**Next:** questions that you missed come back more often.
