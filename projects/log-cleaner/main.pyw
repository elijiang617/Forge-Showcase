"""The window of the log cleaner. What is private and how it is taken out is in clean.py."""

import pathlib
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import clean
import sample

MOST_SHOWN = 400_000  # characters. A text box gets slow after that, and the file is still cleaned as a whole


class Window(ttk.Frame):
    def __init__(self, root, ask=messagebox.askyesno):
        super().__init__(root, padding=16)
        self.root, self.ask, self.source, self.text, self.found, self.left, self.later = root, ask, None, "", [], set(), None  # `left` holds the values that stay readable, not their numbers: those change
        root.title("Log cleaner")
        root.minsize(860, 600)
        self.pack(fill="both", expand=True)
        style = ttk.Style(root)
        style.configure("Treeview", rowheight=26, font=("Segoe UI", 10))
        row = ttk.Frame(self)
        row.pack(fill="x")
        ttk.Button(row, text="Open a log…", command=self.open).pack(side="left")
        ttk.Button(row, text="Try the practice log", command=self.practice).pack(side="left", padx=8)
        self.save = ttk.Button(row, text="Save the clean copy…", command=self.export)
        self.save.pack(side="left")
        self.words = tk.StringVar()
        entry = ttk.Entry(row, textvariable=self.words, width=30)
        entry.pack(side="right")
        ttk.Label(row, text="Also take out these words (commas between)").pack(side="right", padx=6)
        self.words.trace_add("write", lambda *_: self.soon())
        self.names = tk.BooleanVar()
        ttk.Checkbutton(self, text="Leave the names of files readable, and take out only their folders", variable=self.names, command=self.look).pack(anchor="w", pady=(8, 0))
        self.message = ttk.Label(self, wraplength=900, text="Nothing leaves this computer, and the original is never changed.")
        self.message.pack(side="bottom", fill="x", pady=(10, 0))

        below = ttk.Frame(self)
        below.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Label(below, text="Taken out. Click a line to leave that value readable.").pack(anchor="w")
        self.table = ttk.Treeview(below, columns=("does", "name", "what", "value", "times"), show="headings", height=7, selectmode="browse")
        for name, title, width in (("does", "In the copy", 110), ("name", "Name", 120), ("what", "What it is", 220), ("value", "In the original", 330), ("times", "Times", 60)):
            self.table.heading(name, text=title, anchor="w")
            self.table.column(name, width=width, anchor="w", stretch=name == "value")
        bar = ttk.Scrollbar(below, command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(fill="x")
        self.table.bind("<ButtonRelease-1>", lambda e: self.flip(self.table.identify_row(e.y)))
        self.table.bind("<space>", lambda _: self.flip(self.table.focus()))

        both = ttk.PanedWindow(self, orient="horizontal")
        both.pack(fill="both", expand=True, pady=(12, 0))
        self.before, self.after = self._text(both, "Original"), self._text(both, "Clean copy")
        for box in (self.before, self.after):
            box.tag_configure("gone", background="#ffe1d3", foreground="#7a2b06")
            box.tag_configure("name", background="#dcebfb", foreground="#0e3d7e")
            box.tag_configure("kept", background="#fbeebf", foreground="#5c4400")
            box.tag_configure("look", underline=True)
        root.bind("<Control-o>", lambda _: self.open())
        root.bind("<Control-s>", lambda _: self.export())
        self.show()

    def _text(self, place, title):
        frame = ttk.LabelFrame(place, text=title, padding=4)
        box = tk.Text(frame, wrap="none", font=("Consolas", 10), height=8, width=40, state="disabled", borderwidth=0)
        down, right = ttk.Scrollbar(frame, command=box.yview), ttk.Scrollbar(frame, orient="horizontal", command=box.xview)
        box.configure(yscrollcommand=down.set, xscrollcommand=right.set)
        down.pack(side="right", fill="y")
        right.pack(side="bottom", fill="x")
        box.pack(fill="both", expand=True)
        place.add(frame, weight=1)
        return box

    @property
    def keep(self):
        return {f.name for f in self.found if clean.key(f) in self.left}

    def own_words(self):
        return [w for w in self.words.get().split(",") if w.strip()]

    def practice(self):
        self.source, self.text, self.left = None, sample.LOG, set()
        self.look()

    def open(self, path=None):
        path = path or filedialog.askopenfilename(parent=self.root, filetypes=[("Logs and text", "*.log *.txt *.json *.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            text = clean.read(path)
        except (OSError, ValueError) as error:
            self.message.configure(text=f"It could not be opened. {getattr(error, 'strerror', None) or error}")
            return
        self.source, self.text, self.left = pathlib.Path(path), text, set()
        self.look()

    def soon(self):
        """Look again when the user stops typing."""
        if self.later:
            self.root.after_cancel(self.later)
        self.later = self.root.after(250, self.look)

    def look(self):
        if self.later:
            self.root.after_cancel(self.later)
        self.later = None
        self.found = clean.find(self.text, self.own_words(), names=self.names.get())
        self.show()
        doubt = clean.doubtful(self.text, self.found)
        said = "; ".join(clean.summary(self.found, self.keep)) if self.text else ""
        self.message.configure(text=said + (f".  Left in, look yourself: " + "; ".join(f"line {n}, {why[0].lower() + why[1:]}" for n, why, _ in doubt[:3]) + (f" and {len(doubt) - 3} more" if len(doubt) > 3 else "") + "." if doubt else ""))

    def show(self):
        self._fill(self.before, [(self.text[a:b], tag) for a, b, tag, _ in self._parts()])
        self._fill(self.after, [(self.text[a:b] if tag != "gone" else name, {"gone": "name"}.get(tag, tag)) for a, b, tag, name in self._parts()])
        at = self.table.yview()[0]
        self.table.delete(*self.table.get_children())
        rows, keep = {}, self.keep
        for f in self.found:
            rows.setdefault(f.name, [f, 0])[1] += 1
        for name, (f, times) in rows.items():
            self.table.insert("", "end", iid=name, values=("Left readable" if name in keep else "Taken out", name, f.label, f.value.replace("\n", " ")[:80], times))
        self.table.yview_moveto(at)
        self.save.configure(state="normal" if self.text else "disabled")

    def _parts(self):
        at, keep = 0, self.keep
        for f in self.found:
            yield at, f.start, "", ""
            yield f.start, f.end, "kept" if f.name in keep else "gone", f.name
            at = f.end
        yield at, len(self.text), "", ""

    def _fill(self, box, parts):
        place = box.yview()[0]
        box.configure(state="normal")
        box.delete("1.0", "end")
        room = MOST_SHOWN
        for text, tag in parts:
            box.insert("end", text[:room], tag)
            room -= len(text)
            if room <= 0:
                box.insert("end", "\n… The rest is not shown here. It is cleaned as well.")
                break
        box.configure(state="disabled")
        box.yview_moveto(place)

    def flip(self, name):
        if name:
            self.left ^= {next(clean.key(f) for f in self.found if f.name == name)}
            self.show()
            self.table.selection_set(name)
            self.message.configure(text=f"{name} stays readable in the copy." if name in self.keep else f"{name} is taken out.")

    def export(self, path=None):
        if self.save.instate(["disabled"]):
            return
        if self.later:  # a word that was typed a moment ago counts too
            self.look()
        risky = {f.name for f in self.found if f.name in self.keep and f.kind in ("key", "token", "secret")}
        if risky and not self.ask("Leave a password readable?", f"{', '.join(sorted(risky))} would be readable for everyone who gets the copy. Go on?", parent=self.root, default="no", icon="warning"):
            return
        name = f"{self.source.stem}.safe{self.source.suffix or '.log'}" if self.source else "practice.safe.log"
        path = path or filedialog.asksaveasfilename(parent=self.root, initialfile=name, defaultextension=".log")
        if not path:
            return
        try:
            clean.save(self.text, self.source, path, self.own_words(), keep=self.keep, names=self.names.get())
            self.message.configure(text=f"Saved in {path}. Read it once before you share it.")
        except (OSError, ValueError) as error:
            self.message.configure(text=f"It was not saved. {getattr(error, 'strerror', None) or error}")


if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("1040x760")
    Window(root)
    root.mainloop()
