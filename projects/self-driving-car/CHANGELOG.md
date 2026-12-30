# Changes

## 0.3.2, December 30, 2026

- The second review of Codex found five faults. All are fixed, with a test. The exam was repeated and gave the same numbers:
- A crash on the finish line is a crash and no lap. Replays of the version before are refused, because the rules of the world changed.
- Points only for meters that the car really drove. A jump along the road earned one point before.
- All trainings of 24 hours share ten minutes. Each run writes down how long it really took.
- “Learned nothing” is said only if the network was never corrected.
- A new drive begins with a straight wheel.

## 0.3.1, December 30, 2026

- The review of Codex found six faults, and each could be repeated. All are fixed, with a test:
- A training ends at its minute, also in the middle of its work. Before, it looked at the time only between two long rounds.
- Learning from points: what the network expects after a drive that ran out of time was made ten times too small. A second short training after the repair is in the table.
- A replay that is saved half way ends half way. A replay with numbers that are no drive is refused before it starts. The window says if a replay does not stop where the drive stopped.
- The test for going back and forth really puts the car back now.
- Two networks with the same settings are both in the exam, and two trainings in the same second get two folders.

## 0.3.0, December 30, 2026

- Stage C: learning task, small network, two short trainings and a first exam on 20 unseen tracks.

## 0.2.0, December 30, 2026

- Stage B: camera, finding the road, a driver that uses only the picture.

## 0.1.0, December 30, 2026

- Stage A: tracks, physics, collisions, checkpoints, replay, window.
