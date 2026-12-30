# Aim trainer

**Wish:** "Make me an aim trainer."

**Start it:** double-click `Start aim trainer.cmd`. The first start makes a folder `.venv` here and downloads pygame-ce, about 10 MB. Nothing else on the computer changes.

| Mode | What to do | Counts |
|---|---|---|
| Click | Hit the target. It jumps away after each hit, and moves on by itself if you are too slow | Hits, misses, accuracy, more points for speed |
| Track | Keep the mouse on a target that never stands still | Share of the time on it |

| Key | Does |
|---|---|
| Enter | Start, or once more |
| Tab, 1 to 3 | Mode, level |
| P or Space | Pause. It also pauses when you change to another window |
| R | Start over |
| Esc | Pause, menu, close |

## How it is made

`aim.py` holds the rules and knows no window. `main.py` draws. The moving target's place depends only on the time, so it is the same at 30 and 240 frames a second.

- **Good at:** the target is proven to move, in the rules and in the drawn picture. An earlier trainer from Forge had one that stood still.
- **Limits:** no saved results, no sound, one window size that scales.
- **Tests:** `.venv\Scripts\python -m unittest tests.test_aim tests.test_window`. Result: [test report](TEST_REPORT.md).
- **pygame or pygame-ce?** The older pygame has no ready package for Python 3.14. pygame-ce does, and is used the same way. Never install both.

## Where it comes from

Codex wrote the specification, and Claude Code built from it in a development session. **It is not a build that Forge ran.** The idea is number 20 in [awesome-python-project-ideas](https://github.com/Ritesh-456/awesome-python-project-ideas). Tracking, levels, pause and the countdown were added here. No code was copied.

**Next:** saved results, and a third mode with several targets.
