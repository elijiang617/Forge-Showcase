"""The window of the memory watcher. The small programs are in cases.py, and the measuring is in measure.py."""

import pathlib
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, ttk

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import cases
import measure

BEFORE, AFTER = "#f47230", "#257de0"  # tested to stay apart for color-blind eyes, and both lines carry their name
INK, SOFT, GRID, PAPER = "#191919", "#666666", "#e7e7e7", "#ffffff"
VERSIONS = (("before", "Before", BEFORE), ("after", "After", AFTER))


class Chart(tk.Canvas):
    """Two lines over the rounds. All values are bytes and share one axis that starts at zero."""

    def __init__(self, place, title, key, point):
        super().__init__(place, background=PAPER, highlightthickness=1, highlightbackground="#d0d0d0", height=220, width=360)
        self.title, self.key, self.point, self.data, self.count, self.at = title, key, point, {}, measure.ROUNDS, None
        self.bind("<Configure>", lambda _: self.draw())
        self.bind("<Motion>", self.move)
        self.bind("<Leave>", lambda _: self.point(None))

    def show(self, data, count):
        self.data, self.count = data, count
        self.draw()

    def _frame(self):
        return 64, 40, max(80, self.winfo_width() - 66), max(60, self.winfo_height() - 30)

    def place(self, n, value, top):
        left, up, right, low = self._frame()
        return left + (n - 1) / max(1, self.count - 1) * (right - left), low - value / top * (low - up)

    def draw(self):
        self.delete("all")
        left, up, right, low = self._frame()
        self.create_text(12, 14, text=self.title, anchor="w", fill=INK, font=("Segoe UI Semibold", 10))
        high = max((r[self.key] for rounds in self.data.values() for r in rounds), default=0)
        top = nice(high)
        for i in range(5):
            y = low - i / 4 * (low - up)
            self.create_line(left, y, right, y, fill=GRID if i else "#c2c2c2")
            self.create_text(left - 8, y, text=measure.size(top * i / 4) if high else "", anchor="e", fill=SOFT, font=("Segoe UI", 9))
        for n in (1, self.count):
            self.create_text(self.place(n, 0, top)[0], low + 14, text=f"Round {n}", anchor="w" if n == 1 else "e", fill=SOFT, font=("Segoe UI", 9))
        ends = []
        for name, label, color in VERSIONS:
            points = [self.place(r["n"], r[self.key], top) for r in self.data.get(name, [])]
            if len(points) > 1:
                self.create_line(*[c for p in points for c in p], fill=color, width=2, tags=name)
            if points:
                x, y = points[-1]
                self.create_oval(x - 4, y - 4, x + 4, y + 4, fill=color, outline=PAPER, width=2)
                ends.append([y, x, label])
        if len(ends) == 2 and abs(ends[0][0] - ends[1][0]) < 16:  # the names must not cover each other
            upper = min(ends)
            upper[0] -= 16 - abs(ends[0][0] - ends[1][0])
        for y, x, label in ends:
            self.create_text(x + 9, y, text=label, anchor="w", fill=INK, font=("Segoe UI", 10))
        if not high:
            self.create_text((left + right) / 2, (up + low) / 2, text="Not measured yet", fill=SOFT, font=("Segoe UI", 11))
        elif self.at and self.at <= max(len(r) for r in self.data.values()):
            x = self.place(self.at, 0, top)[0]
            self.create_line(x, up, x, low, fill=SOFT, dash=(3, 3))

    def move(self, event):
        left, _, right, _ = self._frame()
        n = round((event.x - left) / (right - left) * (self.count - 1)) + 1
        self.point(n if 1 <= n <= self.count else None)


def nice(high):
    """The next round number above the largest value, so that the axis can be read."""
    step = 1000
    while step < high:
        for by in (2, 4, 10):
            if step * by >= high:
                return step * by
        step *= 10
    return step


class Window(ttk.Frame):
    def __init__(self, root, count=measure.ROUNDS):
        super().__init__(root, padding=16)
        self.root, self.count, self.file, self.results, self.runs, self.said = root, count, None, {}, [], queue.Queue()
        self.halt, self.thread, self.later = threading.Event(), None, None
        root.title("Memory watcher")
        root.minsize(820, 640)
        self.pack(fill="both", expand=True)
        ttk.Style(root).configure("Treeview", rowheight=26, font=("Segoe UI", 10))
        row = ttk.Frame(self)
        row.pack(fill="x")
        self.names = {c.title: k for k, c in cases.ALL.items()}
        self.chosen = ttk.Combobox(row, values=list(self.names), state="readonly", width=44)
        self.chosen.current(0)
        self.start = ttk.Button(row, text="Measure before and after", command=self.measure)
        self.stop = ttk.Button(row, text="Stop", command=self.end, state="disabled")
        self.pick = ttk.Button(row, text="Use my own CSV…", command=self.choose)
        for part in (self.chosen, self.start, self.stop, self.pick):
            part.pack(side="left", padx=(0, 8))
        self.about = ttk.Label(self, justify="left", wraplength=880)
        self.about.pack(fill="x", pady=(12, 0))
        self.message = ttk.Label(self, wraplength=880, font=("Segoe UI Semibold", 11))
        self.message.pack(fill="x", pady=(10, 0))
        charts = ttk.Frame(self)
        charts.pack(fill="both", expand=True, pady=(12, 0))
        self.kept, self.peak = Chart(charts, "What it still keeps after each round", "kept", self.point), Chart(charts, "The most it used during each round", "peak", self.point)
        self.kept.pack(side="left", fill="both", expand=True, padx=(0, 6))
        self.peak.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self.under = ttk.Label(self, foreground=SOFT, text=" ")
        self.under.pack(fill="x", pady=(6, 0))
        self.table = ttk.Treeview(self, columns=("what", "before", "after"), show="headings", height=6, selectmode="none")  # six lines
        for name, title, width in (("what", "At the end", 360), ("before", "Before", 150), ("after", "After", 150)):
            self.table.heading(name, text=title, anchor="w")
            self.table.column(name, width=width, anchor="w")
        self.table.pack(fill="x", pady=(8, 0))
        self.held = ttk.Label(self, justify="left", wraplength=880, font=("Consolas", 10))
        self.held.pack(fill="x", pady=(8, 0))
        self.chosen.bind("<<ComboboxSelected>>", lambda _: self.fresh())
        root.bind("<Escape>", lambda _: self.end())
        root.protocol("WM_DELETE_WINDOW", self.leave)
        self.fresh()

    def fresh(self):
        case = cases.ALL[self.names[self.chosen.get()]]
        self.about.configure(text=f"Before: {case.why}\nAfter: {case.fix}")
        self.results = {}
        self.pick.configure(state="normal" if case.reads else "disabled")
        self.message.configure(text="Both versions do the same work. Each one runs in a program of its own." + (f" They read {pathlib.Path(self.file).name}." if self.file and case.reads else "" if case.reads else " This example reads no file."))
        self.show()

    def choose(self, path=None):
        path = path or filedialog.askopenfilename(parent=self.root, title="A CSV file with a column named value", filetypes=[("Table", "*.csv"), ("All files", "*.*")])
        if path:
            self.file = path
            self.fresh()
            self.message.configure(text=f"The next measurement reads {pathlib.Path(path).name}. It is only read.")

    def measure(self):
        if self.thread and self.thread.is_alive():
            return
        self.fresh()
        self.halt.clear()
        for part in (self.start, self.chosen, self.pick):
            part.configure(state="disabled")
        self.stop.configure(state="normal")
        case = self.names[self.chosen.get()]
        file = self.file if cases.ALL[case].reads else None

        def work():
            wrong = ""
            try:
                with measure.table(file, self.halt.is_set) as copy:
                    for name, *_ in VERSIONS:
                        if self.halt.is_set():
                            break
                        run = measure.Run(case, name, self.count, copy)
                        self.runs.append(run)
                        self.results = {**self.results, name: run.result}  # a new one, because the window may be going through the old one right now
                        if self.halt.is_set():
                            run.stop()
                        run.read()
                        self.runs.remove(run)
            except measure.Halted:
                pass
            except Exception as error:  # the window must not wait for ever
                self.end()
                wrong = f"It could not be measured: {getattr(error, 'strerror', None) or error}"
            self.said.put(wrong)
        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()
        self.listen()

    def listen(self):
        self.show()
        if self.said.empty():
            self.later = self.root.after(80, self.listen)
            return
        wrong = self.said.get()
        self.show()  # what came between the last look and the end
        self.later = None
        for part, state in ((self.start, "normal"), (self.chosen, "readonly"), (self.pick, "normal" if cases.ALL[self.names[self.chosen.get()]].reads else "disabled"), (self.stop, "disabled")):
            part.configure(state=state)
        wrong = wrong or next((r["problem"] for r in self.results.values() if r["problem"]), "")
        notes = [f"{label}: {note}" for name, label, _ in VERSIONS for note in self.results.get(name, {}).get("notes", [])]
        if wrong:
            self.message.configure(text=wrong)
        elif self.halt.is_set():
            self.message.configure(text="Stopped. The numbers so far are shown.")
        elif notes:
            self.message.configure(text="  ".join(notes) + " The numbers so far are shown.")
        elif not measure.same_work(self.results):
            self.message.configure(text="The two versions gave different answers for this file, so their numbers cannot be compared.")
        else:
            said = {n: measure.verdict(r)[1] for n, r in self.results.items()}
            bad = self.results["before"]["bad"]
            self.message.configure(text=f"Before: {said['before']}  After: {said['after']}" + (f"  {bad} rows of the file could not be read and were left out." if bad else ""))

    def show(self):
        done = {n: r for n, r in self.results.items() if r["rounds"]}
        data = {n: list(r["rounds"]) for n, r in done.items()}
        self.kept.show(data, self.count)
        self.peak.show(data, self.count)
        last = lambda key: [measure.size(done[n]["rounds"][-1][key]) if n in done and done[n]["rounds"][-1][key] is not None else "–" for n, *_ in VERSIONS]
        most = [measure.size(max(r["peak"] for r in done[n]["rounds"])) if n in done else "–" for n, *_ in VERSIONS]
        self.table.delete(*self.table.get_children())
        for row in (("Kept by Python", *last("kept")), ("The most that Python used", *most), ("The whole program in memory now, with Python itself", *last("process")), ("What Windows promised to it alone", *last("promised")),
                    ("Files still open", *[done[n]["rounds"][-1]["files"] if n in done else "–" for n, *_ in VERSIONS]), ("Time for one round, without measuring", *[f"{done[n]['ms']} ms" if n in done else "–" for n, *_ in VERSIONS])):
            self.table.insert("", "end", values=row)
        held = done.get("before", {}).get("held", [])
        self.held.configure(text="\n".join(["Before, these lines hold the most:"] + [f"{measure.size(h['bytes']):>8}  {h['file']}, line {h['line']}: {h['text'][:80]}" for h in held[:3]]) if held else "")

    def point(self, n):
        self.kept.at = self.peak.at = n
        said = []
        for name, label, _ in VERSIONS:
            rounds = self.results.get(name, {}).get("rounds", [])
            if n and n <= len(rounds):
                said.append(f"{label.lower()} kept {measure.size(rounds[n - 1]['kept'])}, most {measure.size(rounds[n - 1]['peak'])}")
        self.under.configure(text=f"Round {n}: " + "; ".join(said) if said else " ")
        self.kept.draw()
        self.peak.draw()

    def end(self):
        if self.thread and self.thread.is_alive():
            self.halt.set()
            for run in list(self.runs):
                run.stop()

    def leave(self):
        self.end()
        if self.thread:
            self.thread.join(30)  # it removes its copy of the file first
        if self.later:
            self.root.after_cancel(self.later)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("920x760")
    Window(root)
    root.mainloop()
