"""Reads a CSV file and counts. There is no window here, so tests can check every number alone.

Each number is kept exactly as it is written: 0.3 is three tenths, and not the nearest number that a computer likes. Only `show` rounds.
"""

import csv
import io
import math
import pathlib
import re
import statistics
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction

LARGEST = 10_000_000  # bytes. GUESS: enough for some hundred thousand measurements, and still quick
NUMBER = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d{1,3})?", re.ASCII)


class Fault(ValueError):
    """Why a file cannot be shown, with what to do about it."""


@dataclass(frozen=True)
class Table:
    name: str
    header: list  # as it is written in the file
    rows: list
    titles: list  # the same names, but none empty and none twice


@dataclass(frozen=True)
class Cell:
    row: int             # 1 is the first row under the header
    text: str
    value: Fraction | None
    kind: str            # "used", "blank" or "no number"


# ---- Reading ----

def load(path):
    """The table in this file. The file is only read."""
    path = pathlib.Path(path)
    try:
        if path.stat().st_size > LARGEST:
            raise Fault(f"It is larger than {LARGEST // 1_000_000} MB. Split it into smaller files.")
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Fault("It is not written in UTF-8. In Excel, choose “Save as” and “CSV UTF-8”.") from None
    except OSError as error:
        raise Fault(f"{error.strerror or error}.") from None
    rows, reader = [], csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        rows.extend(reader)
    except csv.Error as error:
        raise Fault(f"Line {reader.line_num} breaks the rules of CSV: {error}. Look for a quotation mark that never closes.") from None
    while rows and not rows[-1]:  # empty lines at the end are no rows. A line with only a comma is one, with blank cells
        rows.pop()
    if not rows:
        raise Fault("It is empty.")
    header, wide = [cell.strip() for cell in rows[0]], len(rows[0])
    if not any(header):
        raise Fault("The first line must hold the names of the columns.")
    lines = [line for line in text.splitlines()[:50] if line.strip()]
    if len(lines) > 1 and lines[0].count(";") and len({line.count(";") for line in lines}) == 1:  # every line has as many, so they separate the columns
        raise Fault("Its columns are separated by semicolons. Save it with commas and with points in the numbers.")
    for n, row in enumerate(rows[1:], 1):
        if not row:
            rows[n] = [""] * wide  # an empty line in the middle keeps its place
        elif len(row) != wide:
            raise Fault(f"Row {n} has {len(row)} cells, but the header has {wide}. A comma inside a cell needs quotation marks around the cell.")
    return Table(path.name, header, rows[1:], names(header))


def names(header):
    """The names for choosing a column: none empty, and no two the same."""
    given = [name or f"Column {i}" for i, name in enumerate(header, 1)]
    found = []
    for i, name in enumerate(given, 1):
        if given.count(name) > 1 or name in found:
            name += f" (column {i})"
            while name in found or name in given:
                name += "*"
        found.append(name)
    return found


def number(text):
    """Exactly the number that is written, or None. Words, NaN, infinity, 1,000 and 5 kg are no numbers here.

    There is an end: 400 signs and an exponent of three digits, because a longer exponent would keep the computer busy for ever."""
    return Fraction(text) if len(text) <= 400 and NUMBER.fullmatch(text) else None


def column(table, n):
    """Every cell of a column with its place, used or not."""
    found = []
    for row, cells in enumerate(table.rows, 1):
        text = cells[n].strip()
        value = number(text)
        found.append(Cell(row, text, value, "used" if value is not None else "no number" if text else "blank"))
    return found


def first(table):
    """The first column that holds a number, or the first of all."""
    return next((n for n in range(len(table.header)) if any(number(row[n].strip()) is not None for row in table.rows)), 0)


# ---- The numbers ----

def summary(cells):
    """What the values say together. Where nothing can be said, there is None."""
    values = [c.value for c in cells if c.kind == "used"]
    count = {kind: sum(c.kind == kind for c in cells) for kind in ("used", "blank", "no number")}
    if not values:
        return {**count, **dict.fromkeys(("mean", "median", "least", "most", "range", "deviation"))}
    least, most = min(values), max(values)
    return {**count, "mean": statistics.mean(values), "median": statistics.median(values), "least": least, "most": most, "range": most - least,
            "deviation": deviation(values, most - least) if len(values) > 1 else None}


def deviation(values, wide):
    """The sample standard deviation, with n - 1. Very large and very small values are counted on a scale that a computer can hold."""
    scale = Fraction(10) ** decimal(wide).adjusted() if wide else Fraction(1)
    if 1e-100 < scale < 1e100:
        scale = Fraction(1)
    return Fraction(statistics.stdev(v / scale for v in values)) * scale


def decimal(value):
    """As a decimal number with 40 digits. Only for showing."""
    if not isinstance(value, Fraction):
        value = Fraction(value)
    with localcontext(prec=40):
        return Decimal(value.numerator) / Decimal(value.denominator)


def show(value):
    """Rounded to six digits for the eye. Whole numbers keep all their digits."""
    if value is None:
        return "–"
    if not value:
        return "0"
    exact = decimal(value)
    size = exact.adjusted()
    if not -5 <= size < 15:
        return f"{exact:.5e}"
    text = f"{exact:.{max(0, 5 - size)}f}"
    return (text.rstrip("0").rstrip(".") if "." in text else text).replace("-", "−")


# ---- What the charts draw ----

def nice(least):
    """The smallest of 1, 2, 5, 10, 20, 50 … that is not smaller than `least`."""
    step = Fraction(10) ** decimal(least).adjusted()
    return next(step * by for by in (1, 2, 5, 10, 20) if step * by >= least)


def labels(values, step):
    """The numbers at an axis: (texts, what must be added to each). No two different numbers get the same text.

    1000000001 and 1000000002 are written out. Of numbers that would need more than 15 digits, only the difference to the first is shown."""
    last = decimal(step).adjusted()  # the place of the last digit that matters
    size = max((decimal(v).adjusted() for v in values if v), default=last)
    if size - last > 14:
        return ["+" + t if t != "0" else t for t in labels([v - values[0] for v in values], step)[0]], values[0]
    if -6 <= last and size < 15:
        texts = [f"{decimal(v):.{max(0, -last)}f}" for v in values]
    else:
        texts = [f"{decimal(v):.{max(0, decimal(v).adjusted() - last)}e}" if v else "0" for v in values]
    return [t.replace("-", "−") for t in texts], Fraction(0)


def ticks(least, most, about=5):
    """Round numbers that reach from below `least` to above `most`, and the step between them."""
    if least == most:
        step = nice(abs(least) / 10 or Fraction(1))
    else:
        step = nice((most - least) / about)
    low, high = math.floor(least / step), math.ceil(most / step)
    if low == high:
        low, high = low - 1, high + 1
    return [n * step for n in range(low, high + 1)], step


def bins(cells):
    """The histogram: [(from, up to, how many)]. A value on a border belongs to the bar that begins there, so each value is in one bar."""
    values = [c.value for c in cells if c.kind == "used"]
    if not values:
        return []
    least, most = min(values), max(values)
    about = min(20, max(5, round(math.sqrt(len(values)))))
    step = nice((most - least) / about if most > least else abs(least) / 10 or Fraction(1))
    finer = nice(step / 3)  # 5 becomes 2, 2 becomes 1 and 1 becomes 0.5
    step = min((step, finer), key=lambda s: abs(math.floor(most / s) - math.floor(least / s) + 1 - about)) if most > least else step
    start = math.floor(least / step)
    counts = [0] * (math.floor(most / step) - start + 1)
    for value in values:
        counts[math.floor(value / step) - start] += 1
    return [((start + i) * step, (start + i + 1) * step, n) for i, n in enumerate(counts)]


def runs(cells):
    """The values in the order of the file, cut wherever a cell was left out: [[(row, value), …], …]"""
    found, open_ = [], False
    for cell in cells:
        if cell.kind != "used":
            open_ = False
        elif open_:
            found[-1].append((cell.row, cell.value))
        else:
            found.append([(cell.row, cell.value)])
            open_ = True
    return found


def thin(points, most):
    """Fewer points for the same picture: of each slice the first, the lowest, the highest and the last stay."""
    if len(points) <= most:
        return points
    size, kept = math.ceil(len(points) / max(1, most // 4)), []
    for i in range(0, len(points), size):
        part = points[i:i + size]
        kept += sorted({part[0], min(part, key=lambda p: p[1]), max(part, key=lambda p: p[1]), part[-1]})
    return kept
