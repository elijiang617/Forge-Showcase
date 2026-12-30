# Changes

## 1.1.0, December 30, 2026

- The second review of Codex found three faults. All are fixed, with a test:
- A first start that was cut off, for example without internet, goes on the next time. The start file also checks that Python is new enough.
- A target moves on at the same moment with every number of pictures for each second.
- The first movement of the mouse earns nothing for the time before it.

## 1.0.1, December 30, 2026

- Found by the review of Codex: with a slow picture, a click could count although the time was over. Now the end of the round comes first.
- Found while checking that: a last fast click could press "Again" and skip the result. The buttons wait 0.7 seconds.
- Two tests of the edges could pass although the edge was wrong. They look at each corner now.

## 1.0.0, December 30, 2026

- First version: Click and Track, three levels, countdown, pause, results.
