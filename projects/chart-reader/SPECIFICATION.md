# Specification

Written by Codex on December 30, 2026, from this wish. Word for word:

> Make me a small Python app that reads a CSV file with measurements and shows me charts and the most important numbers, such as the average, the median and the spread. It must work without the internet. Use invented data for the example. I want to be able to trust the numbers.

**Chart Reader · Offline Python app for CSV measurements**

Let someone open a CSV, choose a measurement column, and see two charts and a statistical summary they can verify against the underlying values.

## Scope

- Build a small Python desktop app using Tkinter and the Python standard library. Include a short README with prerequisites and launch instructions.
- Open an invented example CSV at startup. Provide a file picker for opening a local CSV and a way to return to the example.
- Read comma-separated UTF-8 CSV files with a header row. Let the user select a measurement column and show the source filename and column name.
- Use the same finite numeric values for the charts and summary. Show how many values were used and how many cells were blank or invalid.
- Show the mean, median, minimum, maximum, range and sample standard deviation. Explain the two measures of spread and the rounding used for display.
- Draw a histogram and a chart of measurements in file order, with labeled axes and units when included in the column header.
- Handle unreadable files, malformed CSV, empty columns, single values and constant measurements with clear feedback.
- Include standard-library tests with independently calculated expected results for the statistics, CSV handling and chart data.

## Not part of it

- The first build covers a single selected measurement column at a time. Comparisons across columns, data editing and report export are outside the requested task.
- The CSV reader supports the documented input format. Automatic detection of other delimiters, encodings and decimal conventions is outside this build.
- Forge manages its own report and any suggested FORGE.md entries. The user adds those entries.

## Assumed

- Default: Use a local desktop window with a file picker and a short README showing how to launch it with Python 3.11 or later and Tkinter installed.
- Default: Start with the bundled example visible and let the user reopen it after loading another file.
- Default: Expect a header row, comma separators, UTF-8 with an optional BOM, and decimal points. Honor CSV quoting and trim surrounding whitespace in measurement cells.
- Default: Show a column selector and initially select the first column containing a finite number. Identify the active file and column alongside the results.
- Default: Count blank cells separately from invalid cells, including nonnumeric text, NaN and infinities. Use only finite numbers and display every count alongside the results.
- Default: Include the observation count, minimum and maximum alongside the requested average, median and spread. Interpret spread as both range and sample standard deviation, with the sample convention labeled explicitly.
- Default: Calculate from unrounded values and round only for display. Explain the formulas and display precision in the app or README.
- Default: Show a histogram for the distribution and a plot against original data-row position for the sequence. Label axes using the measurement header and preserve gaps for skipped cells.
- Default: Give actionable feedback for file and parsing errors, show an empty state when a column has no usable values, and handle single and constant values without division by zero.
- Default: Provide reproducible tests with known answers so the user can check the calculations offline.

## Checks

1. A documented Python entry point opens a Tkinter desktop window with the standard library alone.
2. The README lists Python 3.11 or later and Tkinter as prerequisites and gives a local launch command.
3. The app resolves the bundled example CSV relative to the app files and loads it on startup.
4. The example CSV contains clearly identified invented measurements.
5. A file picker loads a user-selected local CSV.
6. A control restores the bundled example after another file has been opened.
7. The CSV reader handles quoted fields, a header row and UTF-8 with or without a BOM.
8. The initial selection is the first column containing a finite numeric value when one exists.
9. Changing the selected column refreshes its summary and both charts.
10. The results identify the active filename and measurement column.
11. The measurement parser trims whitespace and accepts finite decimal-point numbers.
12. The summary displays the count of usable measurements.
13. The summary displays a separate count of blank cells.
14. The summary displays a separate count of invalid cells, including text, NaN and infinities.
15. Both charts and all statistics consume the same filtered measurements.
16. The average is the arithmetic mean of the usable values.
17. The median uses the middle value for odd counts and the mean of the two middle values for even counts.
18. The summary displays the minimum and maximum of the usable values.
19. The displayed range equals maximum minus minimum.
20. The labeled sample standard deviation uses the n − 1 denominator for at least two observations.
21. The app or README explains the range and sample standard deviation conventions.
22. Rounding occurs only when formatting results for display, with the precision documented.
23. The histogram displays frequencies for the selected measurement and assigns each usable value to exactly one bin.
24. The sequence chart plots each usable value at its original data-row position and leaves gaps at skipped cells.
25. Both charts label their axes and retain any units in the measurement header.
26. The app loads its data and renders its charts locally without network requests or remote assets.
27. Unreadable files and malformed CSV produce an actionable error while preserving the last successfully loaded dataset.
28. A column with zero usable values clears the previous statistics and plots and displays an empty-state message.
29. A single usable value displays an unavailable sample standard deviation.
30. Constant measurements produce a valid plot scale and a zero range.
31. Offline tests assert independently calculated mean, median, range and sample standard deviation for known datasets, including odd and even counts.
32. Offline tests cover quoted CSV fields, blank and invalid cells, single values and constant values.
33. Offline tests verify histogram counts and original row positions against a fixture with skipped cells.

## Prompt for the builder

Build Chart Reader as a small offline Python desktop app. Inspect the project first and follow existing conventions where applicable. Limit edits to the app, its invented example CSV, a short README and focused tests. Leave FORGE.md and Reports untouched.

Use Python 3.11+ with Tkinter and standard-library modules only. Draw both charts locally with Tkinter Canvas. Document prerequisites, launch and unittest commands, CSV format, calculation conventions and display precision. Resolve bundled paths relative to the app. Open a clearly labeled synthetic measurement CSV at startup. Provide an Open CSV picker, an example reset and a column selector. Show the active filename and column. Initially select the first column with a finite number.

Use csv.reader with strict parsing, UTF-8 with optional BOM, comma delimiters, quoting and a header row. Validate row widths. Report file and format errors clearly and retain the last successful dataset. Trim measurement cells, parse decimal-point numbers and retain original one-based data-row positions. Count usable, blank and invalid cells separately. Treat text, NaN and infinities as invalid. Refresh all results on selection changes.

Use one filtered dataset for both charts and the summary. Use statistics.mean, median and stdev on unrounded values. Show count, mean, median, minimum, maximum, range and explicitly labeled sample standard deviation. Explain range and the n − 1 convention. Round only for display. For zero usable values clear results and show a message. For one value mark sample deviation unavailable. Handle constant values with a valid chart scale.

Draw a frequency histogram with each value in exactly one bin and a sequence plot with gaps at skipped rows. Label axes using the full measurement header, including units. Keep labels readable when resized.

Keep calculations and chart data preparation independently testable. Add unittest fixtures with hand-calculated expectations for odd and even counts, CSV quoting, skipped cells, single and constant values, histogram counts and row positions. Review the changed files against the checks and report that runtime verification requires a local Python environment.
