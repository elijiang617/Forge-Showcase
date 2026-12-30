# Memory watcher

**Wish:** "Show me why my Python app uses more memory over time."

**Start it:** double-click `main.pyw`. Python 3 from python.org is enough. Choose an example and press **Measure before and after**.

Five small programs keep more memory than they need, each next to a repaired one. The left chart shows what stays after each round, the right one the most that was used. Below, it names the lines that hold the memory.

| Example | The repair |
|---|---|
| A history that only grows | `deque(maxlen=50)` |
| A file that is read at once | row by row |
| Files that stay open | `with open(...)` |
| Answers remembered without a limit | `lru_cache(maxsize=64)` |
| Closed windows that are still remembered | take the entry out in `finally` |

## How it is made

- `cases.py` holds the examples. `measure.py` runs one version in a program of its own and measures only that program. `main.pyw` is the window.
- **Python's own count** comes from `tracemalloc`. **The whole program** is what Windows counts, with Python itself in it: what is in memory now, and what Windows promised to this program alone. All three differ, and all are shown.
- **Times** come from a first pass, because watching every allocation makes Python slower.
- "Grows" means more than 2 KB for each round after the first five, or one more open file. Smaller changes are noise. GUESS.
- **Good at:** the same work before and after, the same result twice, the same copy of your file for both, and an end at 200 MB: Windows refuses more, so one huge step cannot fill the computer.
- **Limits:** it shows its own examples, not your app. To look at your app, use the pattern in `measure.py`. Memory that a library takes outside Python is only in the numbers of Windows.
- **Tests:** `py -m unittest tests.test_measure tests.test_window`. Result: [test report](TEST_REPORT.md).

## Where it comes from

Codex wrote the specification, and Claude Code built from it in a development session. **It is not a build that Forge ran.** The parts it uses are described in the Python documentation: [tracemalloc](https://docs.python.org/3/library/tracemalloc.html) and [functools](https://docs.python.org/3/library/functools.html). No code was copied.

**Next:** measure a function of your own that you name.
