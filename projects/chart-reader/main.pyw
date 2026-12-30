"""The window of the chart reader. Reading and counting is in data.py."""

import pathlib
import re
import sys
import tkinter as tk
from tkinter import filedialog, ttk
from tkinter.font import Font

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data

EXAMPLE = HERE / "invented_example.csv"
BLUE, STRONG, INK, SOFT, GRID, PAPER = "#257de0", "#134f97", "#191919", "#5c5c5c", "#e4e4e4", "#ffffff"
LISTED = 3000  # rows in the list of values. More would make the window slow
NUMBERS = (("used", "Values used"), ("blank", "Blank cells"), ("no number", "Cells that are no number"), ("mean", "Average (mean)"), ("median", "Median, the middle value"), ("least", "Smallest"), ("most", "Largest"), ("range", "Range, largest minus smallest"), ("deviation", "Standard deviation (sample)"))


def short(text, fits):
    """As much of a long name as fits. The unit at its end stays: “temperature of the wat… (°C)”."""
    if fits(text):
        return text
    unit = re.search(r"\s*[(\[][^()\[\]]{1,20}[)\]]$", text)
    unit = unit[0] if unit else ""
    name = text[:len(text) - len(unit)][:300]
    while name and not fits(f"{name}…{unit}"):
        name = name[:-1]
    return f"{name}…{unit}"


def plus(name, more):
    """The name of an axis whose numbers begin at `more`."""
    return f"+ {data.show(more)}, {name}" if more else name


class Chart(tk.Canvas):
    """The frame of both charts: title, axes and what is under the mouse."""

    def __init__(self, place, title, say):
        super().__init__(place, background=PAPER, highlightthickness=1, highlightbackground=GRID, width=300, height=200)
        self.title, self.say, self.font = title, say, Font(family="Segoe UI", size=9)
        self.cells, self.name, self.empty = [], "", ""
        self.bind("<Configure>", lambda _: self.draw())
        self.bind("<Motion>", lambda e: self.point(e.x))
        self.bind("<Leave>", lambda _: self.point(None))

    def give(self, cells, name, empty):
        self.cells, self.name, self.empty = cells, name, empty
        self.prepare()
        self.draw()

    def frame(self, labels):
        """Where the chart itself begins and ends, with room for the longest label."""
        self.left, self.right = 34 + max((self.font.measure(t) for t in labels), default=0), self.winfo_width() - 18
        self.top, self.low = 40, self.winfo_height() - 46

    def x(self, value, least, most):
        return self.left + float((value - least) / (most - least)) * (self.right - self.left)

    def y(self, value, least, most):
        return self.low - float((value - least) / (most - least)) * (self.low - self.top)

    def axes(self, levels, texts, under, beside):
        """Lines across, their numbers, and the names of both axes."""
        for level, text in zip(levels, texts):
            y = self.y(level, levels[0], levels[-1])
            self.create_line(self.left, y, self.right, y, fill=SOFT if level == levels[0] else GRID)
            self.create_text(self.left - 6, y, text=text, anchor="e", fill=SOFT, font=self.font)
        self.create_text(10, (self.top + self.low) / 2, text=self.fit(beside, self.low - self.top + 20), angle=90, fill=INK, font=self.font)
        self.create_text((self.left + self.right) / 2, self.winfo_height() - 12, text=self.fit(under, self.right - self.left), fill=INK, font=self.font)

    def fit(self, text, wide):
        return short(text, lambda t: self.font.measure(t) <= wide)

    def below(self, places):
        """Numbers under the axis: as many as fit without touching."""
        end = -100
        for x, text in places:
            half = self.font.measure(text) / 2
            if x - half > end + 8 and x + half < self.winfo_width():
                self.create_text(x, self.low + 12, text=text, fill=SOFT, font=self.font)
                end = x + half

    def draw(self):
        self.delete("all")
        if self.winfo_width() < 60:
            return
        self.create_text(12, 16, text=self.title, anchor="w", fill=INK, font=("Segoe UI Semibold", 10))
        if any(c.kind == "used" for c in self.cells):
            self.paint()
        else:
            self.create_text(self.winfo_width() / 2, self.winfo_height() / 2, text=self.empty, fill=SOFT, width=self.winfo_width() - 40, justify="center", font=("Segoe UI", 11))

    def point(self, x):
        self.delete("here")
        used = any(c.kind == "used" for c in self.cells)
        self.say(self.under(x) if used and x is not None and self.left <= x <= self.right else "")


class Bars(Chart):
    """How often values of each size occur."""

    def prepare(self):
        self.bars = data.bins(self.cells)

    def paint(self):
        levels, step = data.ticks(data.Fraction(0), data.Fraction(max(n for *_, n in self.bars)))
        if step < 1:
            levels, step = [data.Fraction(n) for n in range(max(n for *_, n in self.bars) + 1)], data.Fraction(1)
        texts, _ = data.labels(levels, step)
        self.frame(texts)
        least, most, wide = self.bars[0][0], self.bars[-1][1], self.bars[0][1] - self.bars[0][0]
        edges = [b[0] for b in self.bars] + [most]
        self.edges, more = data.labels(edges, wide)
        self.added = f", each added to {data.show(more)}" if more else ""
        self.axes(levels, texts, plus(self.name, more), "How many values")
        for n, (start, end, count) in enumerate(self.bars):
            if count:
                a, b = self.x(start, least, most), self.x(end, least, most)
                self.create_rectangle(a + 1, self.y(count, levels[0], levels[-1]), b - 1, self.low, fill=BLUE, outline="", tags=("bar", f"bar{n}"))
        self.below([(self.x(v, least, most), text) for v, text in zip(edges, self.edges)])

    def under(self, x):
        n = min(len(self.bars) - 1, int((x - self.left) / (self.right - self.left) * len(self.bars)))
        self.itemconfigure("bar", fill=BLUE)
        self.itemconfigure(f"bar{n}", fill=STRONG)
        count = self.bars[n][2]
        return f"From {self.edges[n]} to under {self.edges[n + 1]}{self.added}: {count} {'value' if count == 1 else 'values'}"

    def point(self, x):
        self.itemconfigure("bar", fill=BLUE)
        super().point(x)


class Order(Chart):
    """The values one after another, as they stand in the file."""

    def prepare(self):
        self.runs, self.rows = data.runs(self.cells), len(self.cells)

    def paint(self):
        values = [v for run in self.runs for _, v in run]
        self.levels, step = data.ticks(min(values), max(values))
        texts, more = data.labels(self.levels, step)
        self.frame(texts)
        self.axes(self.levels, texts, "Row in the file", plus(self.name, more))
        shown = len(values) <= (self.right - self.left) / 7
        for run in self.runs:
            places = [self.place(*p) for p in data.thin(run, max(8, int((self.right - self.left) * 4 * len(run) / len(values))))]
            if len(places) > 1:
                self.create_line([c for p in places for c in p], fill=BLUE, width=2, joinstyle="round", tags="line")
            for x, y in places if shown or len(places) == 1 else ():
                self.create_oval(x - 3, y - 3, x + 3, y + 3, fill=BLUE, outline=PAPER, tags="dot")
        if self.rows > 1:
            marks, _ = data.ticks(data.Fraction(1), data.Fraction(self.rows), 8)
            self.below([(self.place(int(m), self.levels[0])[0], str(int(m))) for m in [1, *(m for m in marks if 1 < m <= self.rows and m.denominator == 1)]])
        else:
            self.below([(self.place(1, self.levels[0])[0], "1")])

    def place(self, row, value):
        share = (row - 1) / (self.rows - 1) if self.rows > 1 else 0.5
        return self.left + 6 + share * (self.right - self.left - 12), self.y(value, self.levels[0], self.levels[-1])

    def under(self, x):
        n = round((x - self.left - 6) / (self.right - self.left - 12) * (self.rows - 1))
        cell = self.cells[max(0, min(self.rows - 1, n))]
        x, y = self.place(cell.row, cell.value if cell.kind == "used" else self.levels[0])
        self.create_line(x, self.top, x, self.low, fill=SOFT, dash=(3, 3), tags="here")
        if cell.kind == "used":
            self.create_oval(x - 5, y - 5, x + 5, y + 5, fill=STRONG, outline=PAPER, width=2, tags="here")
        return f"Row {cell.row}: " + {"used": cell.text, "blank": "blank, left out", "no number": f"“{cell.text[:60]}” is no number, left out"}[cell.kind]


class Window(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=16)
        self.root, self.table = root, None
        root.title("Chart reader")
        root.minsize(900, 640)
        self.pack(fill="both", expand=True)
        style = ttk.Style(root)
        style.configure("Treeview", rowheight=24, font=("Segoe UI", 10))
        row = ttk.Frame(self)
        row.pack(fill="x")
        ttk.Button(row, text="Open CSV…", command=self.open).pack(side="left")
        ttk.Button(row, text="Show the example", command=self.example).pack(side="left", padx=8)
        ttk.Label(row, text="Column").pack(side="left", padx=(12, 6))
        self.which = ttk.Combobox(row, state="readonly", width=38)
        self.which.pack(side="left")
        self.which.bind("<<ComboboxSelected>>", lambda _: self.show())
        self.head = ttk.Label(self, font=("Segoe UI Semibold", 13), wraplength=850)
        self.head.pack(fill="x", pady=(12, 0))
        self.head.bind("<Enter>", lambda _: self.here.configure(text=self.full[:600]))
        self.head.bind("<Leave>", lambda _: self.here.configure(text=" "))
        self.message = ttk.Label(self, wraplength=850)
        self.message.pack(fill="x", pady=(2, 0))
        self.here = ttk.Label(self, text=" ", foreground=SOFT, wraplength=850)
        self.here.pack(side="bottom", fill="x", pady=(8, 0))
        side = ttk.Frame(self)
        side.pack(side="left", fill="y", pady=(12, 0), padx=(0, 14))
        self.numbers = ttk.Treeview(side, columns=("what", "value"), show="", height=len(NUMBERS), selectmode="none")
        self.numbers.column("what", width=215)
        self.numbers.column("value", width=120, anchor="e")
        self.numbers.pack(fill="x")
        ttk.Label(side, wraplength=330, foreground=SOFT, justify="left", text="The standard deviation says how far values usually lie from the average. It divides by n − 1, as for a sample. Everything is counted without rounding, and shown with six digits.").pack(fill="x", pady=(8, 10))
        listed = ttk.Frame(side)
        listed.pack(fill="both", expand=True)
        self.values = ttk.Treeview(listed, columns=("row", "text", "kind"), show="headings", height=4, selectmode="browse")
        for name, title, width, anchor in (("row", "Row", 60, "e"), ("text", "In the file", 155, "e"), ("kind", "", 100, "w")):
            self.values.heading(name, text=title, anchor=anchor)
            self.values.column(name, width=width, minwidth=40, anchor=anchor)
        bar = ttk.Scrollbar(listed, command=self.values.yview)
        self.values.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.values.pack(side="left", fill="both", expand=True)
        charts = ttk.Frame(self)
        charts.pack(side="left", fill="both", expand=True, pady=(12, 0))
        say = lambda text: self.here.configure(text=text or " ")
        self.bars, self.order = Bars(charts, "How often each size occurs", say), Order(charts, "In the order of the file", say)
        self.bars.pack(fill="both", expand=True, pady=(0, 10))
        self.order.pack(fill="both", expand=True)
        root.bind("<Control-o>", lambda _: self.open())
        self.example()

    def example(self):
        self.open(EXAMPLE)

    def open(self, path=None):
        path = path or filedialog.askopenfilename(parent=self.root, title="A CSV file with measurements", filetypes=[("CSV", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            table = data.load(path)
        except data.Fault as fault:
            self.message.configure(text=f"{pathlib.Path(path).name} was not opened. {fault}" + (" The file before it is still shown." if self.table else ""))
            return
        self.table, self.invented = table, pathlib.Path(path) == EXAMPLE
        self.which.configure(values=table.titles)
        self.which.current(data.first(table))
        self.show()

    def show(self):
        n = self.which.current()
        name, cells = self.table.titles[n], data.column(self.table, n)
        found = data.summary(cells)
        self.full = f"{self.table.name}: {name}"
        self.head.configure(text=short(self.full, lambda t: len(t) <= 90))
        self.message.configure(text=("These measurements are invented. " if self.invented else "Your file is only read. ") + ("" if found["used"] else "This column holds no number that can be used. Choose another one."))
        self.numbers.delete(*self.numbers.get_children())
        for key, what in NUMBERS:
            self.numbers.insert("", "end", values=(what, str(found[key]) if isinstance(found[key], int) else data.show(found[key]) if key != "deviation" or found["used"] != 1 else "needs 2 values"))
        self.values.delete(*self.values.get_children())
        for cell in cells[:LISTED]:
            self.values.insert("", "end", values=(cell.row, cell.text[:60], {"used": "", "blank": "blank", "no number": "no number"}[cell.kind]))
        if len(cells) > LISTED:
            self.values.insert("", "end", values=("…", f"{len(cells) - LISTED} more", "counted too"))
        for chart in (self.bars, self.order):
            chart.give(cells, name, "No numbers in this column")
        self.here.configure(text=" ")


if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("1080x740")
    Window(root)
    root.mainloop()
