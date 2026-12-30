# Chart reader

**Wish:** "Make me a small Python app that reads a CSV file with measurements and shows me charts and the most important numbers. I want to be able to trust the numbers."

**Start it:** double-click `main.pyw`, or run `py main.pyw` in this folder. Python 3 from python.org is enough, 3.11 or later, with Tkinter, which belongs to it. To check: `py -m tkinter` opens a small window. An invented example is open at once.

Choose a column, and see how often each size occurs and how the values follow each other. Move the mouse over a chart to read it. On the left are the numbers, and under them every cell as it stands in the file.

## What the numbers mean

| Number | How it is counted |
|---|---|
| Average (mean) | all values together, divided by how many there are |
| Median | the middle value. With an even count, the mean of the two in the middle |
| Range | the largest minus the smallest |
| Standard deviation | how far values usually lie from the average. Divided by n − 1, as for a sample. It needs two values |

Blank cells and cells that are no number are counted apart and left out. The charts show them as gaps.

## The file

CSV with commas, points in the numbers, and the names of the columns in the first line. In Excel, save it as "CSV UTF-8". It is only read, never changed. The most is 10 MB.

## How it is made

- `data.py` reads and counts, `main.pyw` is the window. No other library, and no code for the internet.
- **Good at:** every number is kept exactly as it is written. A computer usually keeps 0.3 a little too small, so it would land in the wrong bar. Only the display is rounded, to six digits. Numbers up to 15 digits before the point keep all of those. Longer ones look like 1.00000e+20.
- **Checked against:** answers worked out by hand, a second way of counting, and three test sets of NIST with certified answers.
- With more than four values for each dot of the screen, the lower chart draws the first, the lowest, the highest and the last of them. It looks the same, and the mouse still reads every row.
- **Limits:** one column at a time. 1,000 with a comma, 5 kg, exponents with four digits and cells over 400 signs count as no number.
- **Tests:** `py -m unittest tests.test_data tests.test_window`. Result: [test report](TEST_REPORT.md).

## Where it comes from

Codex planned it with the text that Forge sends, and wrote the [specification](SPECIFICATION.md). Claude Code built from it in a development session. **It is not a build that Forge ran.** The test sets are from the [NIST reference datasets](https://www.itl.nist.gov/div898/strd/univ/homepage.html). No code was copied.

**Next:** two columns in one chart.
