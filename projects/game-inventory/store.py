"""The inventory's data. No window here, so tests can run it alone.

Every change is one transaction and leaves one line in `history`. Values never become part of an SQL text.
"""

import csv
import datetime
import os
import pathlib
import sqlite3
import tempfile

KINDS = ("Weapon", "Armor", "Potion", "Material", "Quest", "Other")
MOST = 9999
OURS = 0x466F4749  # "FoGI". SQLite keeps this number in the file, so that a program knows its own files
STEPS = [  # each step brings a file one version further. Never change an old one: add a new one
    "CREATE TABLE items (code TEXT PRIMARY KEY COLLATE NOCASE, name TEXT NOT NULL, kind TEXT NOT NULL, quantity INTEGER NOT NULL CHECK (quantity >= 0))",
    "ALTER TABLE items ADD COLUMN note TEXT NOT NULL DEFAULT ''",
    "CREATE TABLE history (id INTEGER PRIMARY KEY, at TEXT NOT NULL, code TEXT NOT NULL, what TEXT NOT NULL, change INTEGER NOT NULL)",
]


class Fault(Exception):
    """Something the user can put right. The text is shown as it is."""


def whole(text, least=0, most=MOST):
    """A whole number. '3.5', '1e3', '-2' and '٣' are refused with words, not guessed."""
    text = str(text).strip()
    digits = text.lstrip("0") or "0"
    if not (text.isascii() and text.isdigit()) or len(digits) > 12 or not least <= int(digits) <= most:
        raise Fault(f"Write a whole number from {least} to {most}.")
    return int(digits)


class Store:
    def __init__(self, path):
        self.path = str(path)
        try:
            self.db = sqlite3.connect(self.path, isolation_level=None)
        except sqlite3.Error as error:
            raise Fault(f"This file cannot be opened: {self.path}") from error
        self.db.row_factory = sqlite3.Row
        try:
            self._upgrade()
        except sqlite3.DatabaseError as error:
            self.db.close()
            raise Fault(f"This file is not an inventory, or it is damaged: {pathlib.Path(self.path).name}") from error

    def _upgrade(self):
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version > len(STEPS):
            self.db.close()
            raise Fault("This inventory was saved by a newer version of the program. Nothing was changed.")
        if not self._ours(version):
            self.db.close()
            raise Fault(f"This file is not an inventory. Nothing was changed: {pathlib.Path(self.path).name}")
        for number in range(version, len(STEPS)):
            with self.change():
                self.db.execute(STEPS[number])
                self.db.execute(f"PRAGMA user_version = {number + 1}")
        if not self.db.execute("PRAGMA application_id").fetchone()[0]:
            self.db.execute(f"PRAGMA application_id = {OURS}")

    def _ours(self, version):
        """An empty file, one with our mark, or an older one that is exactly what this version made. The version alone says nothing: other programs count too."""
        everything, mark = "SELECT type, name, sql FROM sqlite_master ORDER BY name", self.db.execute("PRAGMA application_id").fetchone()[0]
        if not mark:
            made = sqlite3.connect(":memory:")
            for step in STEPS[:version]:
                made.execute(step)
            same = made.execute(everything).fetchall() == [tuple(row) for row in self.db.execute(everything)]
            made.close()
            return same
        if mark != OURS or not version:
            return False
        has = lambda table: {row["name"] for row in self.db.execute(f"PRAGMA table_info({table})")}
        need = {"code", "name", "kind", "quantity"} | ({"note"} if version > 1 else set())
        return need <= has("items") and (version < 3 or {"at", "code", "what", "change"} <= has("history"))

    def close(self):
        self.db.close()

    def change(self):
        return _Change(self.db)

    def _note(self, code, what, change=0):
        self.db.execute("INSERT INTO history (at, code, what, change) VALUES (?, ?, ?, ?)", (datetime.datetime.now().isoformat(" ", "seconds"), code, what, change))

    @staticmethod
    def _checked(name, kind, quantity, note):
        name = " ".join(name.split())
        if not name or len(name) > 80:
            raise Fault("Give the item a name of 1 to 80 letters.")
        if kind not in KINDS:
            raise Fault("Choose a kind from the list.")
        if len(note) > 500:
            raise Fault("Keep the note under 500 letters.")
        return name, kind, whole(quantity), note.strip()

    def add(self, code, name, kind, quantity, note=""):
        code = code.strip().upper()
        if not code or len(code) > 20 or not all(c.isalnum() or c in "-_" for c in code):
            raise Fault("The code may have 1 to 20 letters, digits, - and _.")
        name, kind, quantity, note = self._checked(name, kind, quantity, note)
        with self.change():
            if self.get(code):
                raise Fault(f"The code {code} is already used by {self.get(code)['name']}.")
            self.db.execute("INSERT INTO items (code, name, kind, quantity, note) VALUES (?, ?, ?, ?, ?)", (code, name, kind, quantity, note))
            self._note(code, "Added", quantity)
        return code

    def edit(self, code, name, kind, quantity, note="", seen=None):
        """`seen` is the item as the user saw it. If somebody changed it since then, nothing is written."""
        name, kind, quantity, note = self._checked(name, kind, quantity, note)
        with self.change():
            old = self._need(code)
            if seen and any(old[key] != seen[key] for key in ("name", "kind", "quantity", "note")):
                raise Fault(f"{old['code']} was changed in the meantime. It is now {old['name']}, {old['kind']}, {old['quantity']} pieces. Compare, then save again.")
            self.db.execute("UPDATE items SET name = ?, kind = ?, quantity = ?, note = ? WHERE code = ?", (name, kind, quantity, note, old["code"]))
            self._note(old["code"], "Changed", quantity - old["quantity"])

    def move(self, changes):
        """Several quantities at once, such as crafting: {'WOOD': -3, 'BOW': 1}. All of it happens, or nothing. Returns the new quantities."""
        now = {}
        with self.change():
            for code, change in changes.items():
                item = self._need(code)
                after = item["quantity"] + int(change)
                if after < 0:
                    raise Fault(f"There are only {item['quantity']} of {item['name']}.")
                if after > MOST:
                    raise Fault(f"More than {MOST} of {item['name']} do not fit.")
                self.db.execute("UPDATE items SET quantity = ? WHERE code = ?", (after, item["code"]))
                self._note(item["code"], "Taken" if change < 0 else "Received", int(change))
                now[item["code"]] = after
        return now

    def delete(self, code):
        with self.change():
            item = self._need(code)
            self.db.execute("DELETE FROM items WHERE code = ?", (item["code"],))
            self._note(item["code"], "Deleted", -item["quantity"])

    def get(self, code):
        return self.db.execute("SELECT * FROM items WHERE code = ?", (code.strip(),)).fetchone()

    def _need(self, code):
        item = self.get(code)
        if not item:
            raise Fault(f"There is no item with the code {code}.")
        return item

    def search(self, words="", kind=""):
        """Every word must be in the code, name or note. % and _ are plain letters here."""
        sql, values = "SELECT * FROM items WHERE 1 = 1", []
        for word in words.split():
            like = "%" + word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            sql += " AND (code LIKE ? ESCAPE '\\' OR name LIKE ? ESCAPE '\\' OR note LIKE ? ESCAPE '\\')"
            values += [like] * 3
        if kind:
            sql, values = sql + " AND kind = ?", values + [kind]
        return self.db.execute(sql + " ORDER BY name COLLATE NOCASE, code", values).fetchall()

    def history(self, limit=200):
        return self.db.execute("SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

    def export(self, path, rows=None):
        """A CSV file for a spreadsheet. A half-written file never replaces a good one."""
        path, own = pathlib.Path(path), os.path.normcase(os.path.realpath(self.path))
        if os.path.normcase(os.path.realpath(path)) in {own + end for end in ("", "-journal", "-wal", "-shm")}:
            raise Fault("This file is the inventory itself. Choose another name.")
        rows = self.search() if rows is None else rows
        handle, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8-sig", newline="") as file:
                out = csv.writer(file)
                out.writerow(("Code", "Name", "Kind", "Quantity", "Note"))
                for row in rows:
                    out.writerow([plain(row["code"]), plain(row["name"]), row["kind"], row["quantity"], plain(row["note"])])
            os.replace(temp, path)
        except BaseException:
            pathlib.Path(temp).unlink(missing_ok=True)
            raise
        return len(rows)


def merge(seen, mine, now):
    """Two people changed one item. `seen` is how it was before, `mine` is what is in the fields, `now` is what the other one saved.

    Returns the fields together, the names of those taken from the other one, and of those that both changed differently."""
    same = lambda a, b: str(a).strip() == str(b).strip()
    theirs = [name for name in mine if not same(now[name], seen[name]) and not same(now[name], mine[name])]
    both = [name for name in theirs if not same(mine[name], seen[name])]
    taken = [name for name in theirs if name not in both]
    return mine | {name: str(now[name]) for name in taken}, taken, both


def plain(text):
    """A spreadsheet runs text that begins like a formula. A leading ' makes it text again."""
    return "'" + text if text.lstrip()[:1] in ("=", "+", "-", "@") or text[:1] in ("\t", "\r") else text


class _Change:
    """BEGIN IMMEDIATE, then COMMIT, or ROLLBACK if anything goes wrong."""

    def __init__(self, db):
        self.db = db

    def __enter__(self):
        self.db.execute("BEGIN IMMEDIATE")

    def __exit__(self, kind, *_):
        try:
            if not kind:
                self.db.execute("COMMIT")
        finally:
            if self.db.in_transaction:  # also when COMMIT itself failed, or else no later change could begin
                self.db.execute("ROLLBACK")


SAMPLES = [
    ("SWD-01", "Iron sword", "Weapon", 1, "Good against wood spirits"), ("BOW-01", "Short bow", "Weapon", 2, ""), ("ARR-01", "Arrow", "Weapon", 64, "Sold in bundles of 16"),
    ("HLM-02", "Leather cap", "Armor", 1, ""), ("POT-HP", "Red potion", "Potion", 7, "Heals 50"), ("POT-MP", "Blue potion", "Potion", 3, ""),
    ("WOOD", "Oak wood", "Material", 40, ""), ("ORE", "Iron ore", "Material", 12, "From the north mine"), ("KEY-7", "Rusty key", "Quest", 1, "Opens the old mill"),
]


def fill(store):
    for row in SAMPLES:
        if not store.get(row[0]):
            store.add(*row)
