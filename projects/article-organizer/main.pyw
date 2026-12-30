"""The window of the article organizer. Reading and storing is in articles.py, and the practice site in mock_site.py."""

import pathlib
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, ttk

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import articles
import mock_site

STATES = {"new": "New", "changed": "Changed", "same": "As before", "": ""}


class Window(ttk.Frame):
    def __init__(self, root, store, site=None, wait=None):
        super().__init__(root, padding=16)
        self.root, self.store, self.site = root, store, site or mock_site.Site()
        self.halt, self.said, self.thread, self.crawl, self.later = threading.Event(), queue.Queue(), None, None, None
        self.wait = wait or (lambda seconds: self.halt.wait(min(seconds, 0.2)))  # practice: a pause is shown and shortened
        root.title("Article organizer")
        root.minsize(680, 480)
        self.pack(fill="both", expand=True)
        style = ttk.Style(root)
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 11))
        style.configure("Treeview.Heading", font=("Segoe UI Semibold", 10))
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text=mock_site.HOME, font=("Segoe UI Semibold", 12)).pack(side="left")
        ttk.Label(top, text="   an invented site in this folder. Nothing goes over the internet.").pack(side="left")
        row = ttk.Frame(self)
        row.pack(fill="x", pady=(12, 0))
        self.start = ttk.Button(row, text="Read the site", command=self.read)
        self.stop = ttk.Button(row, text="Stop", command=self.halt.set, state="disabled")
        self.most = tk.StringVar(value=str(articles.PAGES))
        self.start.pack(side="left")
        self.stop.pack(side="left", padx=6)
        ttk.Spinbox(row, from_=1, to=500, textvariable=self.most, width=5).pack(side="right")
        ttk.Label(row, text="Most pages").pack(side="right", padx=6)
        self.save = ttk.Button(row, text="Save as CSV or JSON", command=self.export)
        self.save.pack(side="left")
        self.message = ttk.Label(self, text="")
        self.message.pack(side="bottom", fill="x", pady=(10, 0))
        under = ttk.LabelFrame(self, text="Not read, or not complete", padding=8)
        under.pack(side="bottom", fill="x", pady=(12, 0))
        self.problems = self._table(under, (("why", "Why", 300), ("address", "Address", 380)), 5)
        above = ttk.Frame(self)
        above.pack(fill="both", expand=True, pady=(12, 0))
        self.table = self._table(above, (("date", "Date", 100), ("title", "Title", 320), ("state", "Since last time", 120), ("link", "Link", 330)), 8)
        self.empty = ttk.Label(self.table, text="No articles yet. Press “Read the site”.")
        root.bind("<Control-s>", lambda _: self.export())
        root.bind("<Escape>", lambda _: self.halt.set())
        root.protocol("WM_DELETE_WINDOW", self.leave)
        self.show()

    def _table(self, place, columns, height):
        table = ttk.Treeview(place, columns=[c[0] for c in columns], show="headings", height=height, selectmode="browse")
        for name, title, width in columns:
            table.heading(name, text=title)
            table.column(name, width=width, minwidth=60, stretch=name != "date")
        bar = ttk.Scrollbar(place, command=table.yview)
        table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        table.pack(fill="both", expand=True)
        return table

    def show(self):
        states = self.crawl.states if self.crawl else {}
        self.table.delete(*self.table.get_children())
        for a in self.store.articles():
            self.table.insert("", "end", values=(a["date"] or "No date", a["title"], STATES[states.get(a["link"], "")], a["link"]))
        self.problems.delete(*self.problems.get_children())
        for address, why in (self.crawl.problems + self.crawl.skipped if self.crawl else []):
            self.problems.insert("", "end", values=(why, address))
        some = bool(self.table.get_children())
        self.empty.place_forget() if some else self.empty.place(relx=0.5, rely=0.5, anchor="center")
        self.save.configure(state="normal" if some else "disabled")

    def read(self):
        if self.thread and self.thread.is_alive():
            return
        most = articles.pages(self.most.get())
        if not most:
            self.message.configure(text="“Most pages” must be a whole number from 1 to 500.")
            return
        self.halt.clear()
        self.start.configure(state="disabled")
        self.stop.configure(state="normal")
        self.crawl = articles.Crawl(self.site.ask, self.store, most, wait=self.wait, tell=lambda address: self.said.put(address), stop=self.halt.is_set)

        def work():
            try:
                self.crawl.run(mock_site.HOME)
                self.said.put(None)
            except Exception as error:  # the window must not wait for ever
                self.said.put(error)
        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()
        self.listen()

    def listen(self):
        try:
            while True:
                said = self.said.get_nowait()
                if isinstance(said, str):
                    self.message.configure(text=f"Page {self.crawl.read}: {said}")
                else:
                    return self.done(said)
        except queue.Empty:
            self.later = self.root.after(50, self.listen)

    def done(self, error):
        self.start.configure(state="normal")
        self.stop.configure(state="disabled")
        self.show()
        new = sum(s == "new" for s in self.crawl.states.values())
        self.message.configure(text=f"It stopped because of a problem: {error}" if error else
                               f"{'Stopped by you. ' if self.halt.is_set() else ''}{self.crawl.read} pages read, {new} new {'article' if new == 1 else 'articles'}, {len(self.crawl.problems)} problems. The site asked for {self.crawl.waited:.0f} s of rest, made short for practice.")

    def export(self, path=None):
        if self.save.instate(["disabled"]):
            return
        path = path or filedialog.asksaveasfilename(parent=self.root, initialfile="articles.csv", defaultextension=".csv", filetypes=[("Table", "*.csv"), ("JSON", "*.json")])
        if path:
            try:
                articles.save(self.store.articles(), path)
                self.message.configure(text=f"Saved in {path}")
            except (OSError, ValueError) as error:
                self.message.configure(text=f"It could not be saved: {getattr(error, 'strerror', None) or error}")

    def leave(self):
        self.halt.set()
        if self.thread:
            self.thread.join(5)
        if self.later:
            self.root.after_cancel(self.later)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("940x640")
    Window(root, articles.Store(HERE / "articles.db"))
    root.mainloop()
