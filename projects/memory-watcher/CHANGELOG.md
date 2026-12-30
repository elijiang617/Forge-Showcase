# Changes

## 1.2.0, December 30, 2026

- The second review of Codex found five faults. All are fixed, with a test:
- A line break inside a value no longer gives the two versions different work. If their answers differ for any reason, the window says so and compares nothing.
- A result that arrives while the window draws no longer stops the window.
- Stop and closing also end the copying of a large file, and nothing of it stays on the disk.
- If the computer sets no limit for the memory, only files up to 5 MB are measured.
- Your own file can be chosen only for examples that read one.

## 1.1.0, December 30, 2026

- The review of Codex found six faults, and each could be repeated. All are fixed, with a test:
- Before and after read the same copy of your file. Before, a file that changed or was chosen during a measurement gave numbers of two files, or an error.
- Windows refuses more than 200 MB. Before, the limit was looked at after a round, when the memory was already taken.
- A stopped measurement no longer leaves its folder behind.
- The number called "whole process" was what Windows had promised, not what was in memory. Both are shown now, each with its name.
- The last numbers are always drawn, and a program that does not start no longer leaves the buttons gray.

## 1.0.0, December 30, 2026

- First version: five examples, measuring in a program of its own, two charts, window.
- Fixed while testing: what the measuring itself loads was counted as memory of the example, about 380 KB.
