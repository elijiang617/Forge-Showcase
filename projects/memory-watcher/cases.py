"""Five small programs that use more memory than they need, each next to a repaired one.

`before` and `after` do the same work and give the same result. Each call is one round, as when an app handles one more click or file.
Everything is invented and small. `opened` counts the files that this program still holds open.
"""

import collections
import csv
import functools
import io
import pathlib
import weakref

ROWS = 3000


def make_file(path, bad=()):
    """A practice table with invented numbers. The rows in `bad` cannot be read."""
    with open(path, "w", encoding="utf-8", newline="") as file:
        rows = csv.writer(file)
        rows.writerow(("minute", "value"))
        rows.writerows((i, "oops" if i in bad else i % 97) for i in range(ROWS))


class Case:
    """What both versions share. `handles` are files that are open."""
    title = why = fix = ""
    reads = False  # does it read the file?

    def __init__(self, file):
        self.file, self.handles, self.bad = pathlib.Path(file), [], 0

    def opened(self):
        return sum(not h.closed for h in self.handles)

    def close(self):
        for handle in self.handles:
            handle.close()

    def number(self, text):
        """One value of the file, or None. A broken row is counted and does not end the work."""
        try:
            return int(text)
        except (TypeError, ValueError):
            self.bad += 1
            return None


class History(Case):
    title = "A history that only grows"
    why = "Every round adds a message to a list, and nothing ever leaves it."
    fix = "Keep the newest 50 in deque(maxlen=50)."

    def __init__(self, file):
        super().__init__(file)
        self.all, self.newest = [], collections.deque(maxlen=50)

    def before(self, n):
        for i in range(200):
            self.all.append(f"round {n}, message {i} " + "." * 200)
        return self.all[-1]

    def after(self, n):
        for i in range(200):
            self.newest.append(f"round {n}, message {i} " + "." * 200)
        return self.newest[-1]


class Whole(Case):
    reads = True
    title = "A file that is read at once"
    why = "The whole file and a list of all its rows are in memory, only to add up one column. It is given back, but the peak is high."
    fix = "Go through the file row by row."

    def before(self, n):
        with open(self.file, encoding="utf-8", newline="") as file:
            text = file.read()
        rows = list(csv.DictReader(io.StringIO(text, newline="")))  # a value may hold a line break, so the text is not cut into lines here
        return sum(self.number(r.get("value")) or 0 for r in rows)

    def after(self, n):
        with open(self.file, encoding="utf-8", newline="") as file:
            return sum(self.number(r.get("value")) or 0 for r in csv.DictReader(file))


class Handles(Case):
    reads = True
    title = "Files that stay open"
    why = "Each round opens the file and forgets to close it."
    fix = "Open it with `with`, which closes it also after a mistake."

    def before(self, n):
        file = open(self.file, encoding="utf-8")
        self.handles.append(file)
        return file.readline()

    def after(self, n):
        with open(self.file, encoding="utf-8") as file:
            self.handles[:] = [file]
            return file.readline()


class Cache(Case):
    title = "A memory of answers without a limit"
    why = "Every answer is remembered for ever, also those that nobody asks for again."
    fix = "Use lru_cache(maxsize=64), which forgets the oldest."

    def __init__(self, file):
        super().__init__(file)
        self.known = {}
        self.limited = functools.lru_cache(maxsize=64)(self._draw)

    @staticmethod
    def _draw(key):
        return bytes([key % 256]) * 4000

    def before(self, n):
        for i in range(n * 40, n * 40 + 60):  # 20 of the 60 were asked for before
            if i not in self.known:
                self.known[i] = self._draw(i)
        return self.known[n * 40 + 59]

    def after(self, n):
        for i in range(n * 40, n * 40 + 60):
            self.limited(i)
        return self.limited(n * 40 + 59)


class Listeners(Case):
    title = "Windows that are closed but still remembered"
    why = "Each round opens a window and closes it, but its entry in the list of listeners keeps all of it alive."
    fix = "Take the entry out when the window closes, also after a mistake (try and finally)."

    class Window:
        def __init__(self):
            self.picture = bytearray(60_000)

        def hear(self, event):
            return len(self.picture) + event

    def __init__(self, file):
        super().__init__(file)
        self.listeners, self.alive = [], weakref.WeakSet()

    def _open(self):
        window = self.Window()
        self.alive.add(window)
        self.listeners.append(window.hear)
        return window

    def before(self, n):
        self._open()
        return self.listeners[-1](n)

    def after(self, n):
        window = self._open()
        try:
            return self.listeners[-1](n)
        finally:
            self.listeners.remove(window.hear)


ALL = {"history": History, "whole": Whole, "handles": Handles, "cache": Cache, "listeners": Listeners}
