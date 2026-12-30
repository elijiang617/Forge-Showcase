import csv, os, pathlib, sqlite3, tempfile, threading, unittest

import store as data


class Case(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = pathlib.Path(self.temp.name) / "stock.db"; self.store = data.Store(self.path); self.addCleanup(lambda: self.store.close())

    def refused(self, words, action, *args):
        with self.assertRaises(data.Fault) as caught: action(*args)
        self.assertIn(words, str(caught.exception))


class Rules(Case):
    def test_it_is_still_there_after_a_restart(self):
        self.store.add("a1", "Lamp", "Other", "3", "warm"); self.store.close(); self.store = data.Store(self.path)
        self.assertEqual(tuple(self.store.get("A1")), ("A1", "Lamp", "Other", 3, "warm"))

    def test_a_code_exists_once_in_any_case(self):
        self.store.add("A1", "Lamp", "Other", 3); self.refused("already used by Lamp", self.store.add, "a1", "Rope", "Other", 1)
        self.assertEqual([r["name"] for r in self.store.search()], ["Lamp"]); self.assertEqual(len(self.store.history()), 1)

    def test_only_whole_numbers_in_range(self):
        for bad in ("", "-1", "1.5", "1e3", "abc", "10000", "٣", "²", " ", "9" * 400, "0" * 13 + "10000", "0" * 13 + "9" * 25, None): self.refused("whole number", self.store.add, "A", "Lamp", "Other", bad)
        for good in ("0", "000", " 7 ", "0" * 30 + "12", 9999): self.assertEqual(data.whole(good), int(str(good)))

    def test_missing_and_strange_names(self):
        for code in ("", "a b", "x" * 21, "a;b", "'"): self.refused("code may", self.store.add, code, "Lamp", "Other", 1)
        self.refused("name", self.store.add, "A", "  ", "Other", 1); self.refused("kind", self.store.add, "A", "Lamp", "Car", 1)

    def test_text_that_looks_like_sql_stays_text(self):
        for i, evil in enumerate(("Robert'); DROP TABLE items;--", 'O"Brien\'s', "100% _pure_", "\\")): self.store.add(f"E{i}", evil, "Other", 1, evil)
        self.assertEqual(len(self.store.search()), 4); self.assertEqual(self.store.search("' OR '1'='1"), [])
        self.assertEqual([r["code"] for r in self.store.search("%")], ["E2"]); self.assertEqual([r["code"] for r in self.store.search("_pure")], ["E2"]); self.assertEqual([r["code"] for r in self.store.search("\\")], ["E3"])

    def test_search_uses_every_word_and_the_kind(self):
        data.fill(self.store)
        self.assertEqual({r["code"] for r in self.store.search("iron")}, {"SWD-01", "ORE"}); self.assertEqual([r["code"] for r in self.store.search("mine IRON")], ["ORE"])
        self.assertEqual(len(self.store.search("", "Potion")), 2); self.assertEqual(self.store.search("iron", "Potion"), [])

    def test_edit_and_delete(self):
        self.store.add("A", "Lamp", "Other", 3); self.store.edit("A", "Big lamp", "Quest", 5, "x"); self.assertEqual(self.store.get("a")["quantity"], 5)
        self.refused("whole number", self.store.edit, "A", "Lamp", "Other", "-3"); self.assertEqual(self.store.get("A")["name"], "Big lamp")
        self.store.delete("A"); self.refused("no item", self.store.delete, "A"); self.refused("no item", self.store.edit, "A", "Lamp", "Other", 1)
        self.assertEqual([(h["what"], h["change"]) for h in self.store.history()], [("Deleted", -5), ("Changed", 2), ("Added", 3)])

    def test_a_code_with_spaces_around_it_is_the_same_item_everywhere(self):
        self.store.add("A", "Lamp", "Other", 3); self.store.edit(" a ", "Big lamp", "Other", 4); self.store.move({" A": 2}); self.assertEqual((self.store.get("A")["name"], self.store.get("A")["quantity"]), ("Big lamp", 6))
        self.store.delete(" A "); self.assertIsNone(self.store.get("A")); self.assertEqual([h["code"] for h in self.store.history()], ["A"] * 4)


class Together(Case):
    def test_crafting_happens_wholly_or_not_at_all(self):
        self.store.add("WOOD", "Wood", "Material", 5); self.store.add("BOW", "Bow", "Weapon", 0); before = len(self.store.history())
        self.assertEqual(self.store.move({"WOOD": -3, "bow": 1}), {"WOOD": 2, "BOW": 1}); self.assertEqual([self.store.get(c)["quantity"] for c in ("WOOD", "BOW")], [2, 1])
        self.refused("only 2 of Wood", self.store.move, {"BOW": 1, "WOOD": -3}); self.refused("no item", self.store.move, {"WOOD": -1, "GOLD": 1})
        self.assertEqual([self.store.get(c)["quantity"] for c in ("WOOD", "BOW")], [2, 1]); self.assertEqual(len(self.store.history()), before + 2)
        self.store.edit("BOW", "Bow", "Weapon", data.MOST); self.refused("do not fit", self.store.move, {"BOW": 1})

    def test_an_error_in_the_middle_takes_everything_back(self):
        self.store.add("A", "Lamp", "Other", 3)
        with self.assertRaises(ZeroDivisionError):
            with self.store.change(): self.store.db.execute("UPDATE items SET quantity = 99"); 1 / 0
        self.assertEqual(self.store.get("A")["quantity"], 3); self.store.move({"A": 1})  # and it works on

    def test_two_windows_at_once_lose_nothing(self):
        self.store.add("A", "Lamp", "Other", 0)
        def work():
            mine = data.Store(self.path)
            for _ in range(40): mine.move({"A": 1})
            mine.close()
        many = [threading.Thread(target=work) for _ in range(4)]; [t.start() for t in many]; [t.join() for t in many]
        self.assertEqual(self.store.get("A")["quantity"], 160)

    def test_a_change_from_another_window_is_not_written_over(self):
        self.store.add("A", "Rope", "Other", 2); seen, other = self.store.get("A"), data.Store(self.path); other.move({"A": 1}); other.close()
        self.refused("in the meantime", self.store.edit, "A", "Long rope", "Other", 2, "", seen); self.assertEqual(tuple(self.store.get("A"))[1:4], ("Rope", "Other", 3))
        self.store.edit("A", "Long rope", "Other", 3, "", self.store.get("A")); self.assertEqual(self.store.get("A")["name"], "Long rope")

    def test_two_people_change_the_same_item(self):
        seen = {"code": "A", "name": "Rope", "kind": "Other", "quantity": 2, "note": ""}; now = seen | {"note": "wet", "quantity": 3}; mine = lambda **new: {"name": "Rope", "kind": "Other", "quantity": "2", "note": ""} | new
        self.assertEqual(data.merge(seen, mine(name="Long rope"), now), (mine(name="Long rope", quantity="3", note="wet"), ["quantity", "note"], []))
        self.assertEqual(data.merge(seen, mine(quantity="9"), now), (mine(quantity="9", note="wet"), ["note"], ["quantity"])); self.assertEqual(data.merge(seen, mine(quantity=" 3 ", note="wet"), now), (mine(quantity=" 3 ", note="wet"), [], [])); self.assertEqual(data.merge(seen, mine(note="dry"), seen), (mine(note="dry"), [], []))

    def test_after_a_failed_commit_the_next_change_works(self):
        self.store.add("A", "Rope", "Other", 2); self.store.db.execute("PRAGMA busy_timeout = 50"); reader = sqlite3.connect(self.path, isolation_level=None); self.addCleanup(reader.close)
        reader.execute("BEGIN"); reader.execute("SELECT * FROM items").fetchall()
        with self.assertRaises(sqlite3.OperationalError): self.store.move({"A": 5})
        reader.execute("COMMIT"); self.assertEqual(self.store.get("A")["quantity"], 2); self.store.move({"A": 1}); self.assertEqual(self.store.get("A")["quantity"], 3)


class Files(Case):
    def old(self, version):
        path = pathlib.Path(self.temp.name) / f"old{version}.db"; db = sqlite3.connect(path)
        for step in data.STEPS[:version]: db.execute(step)
        db.execute("INSERT INTO items (code, name, kind, quantity) VALUES ('OLD', 'Old thing', 'Other', 4)"); db.execute(f"PRAGMA user_version = {version}"); db.commit(); db.close(); return path

    def test_older_files_are_brought_forward_with_their_items(self):
        for version in (1, 2):
            new = data.Store(self.old(version)); self.assertEqual(tuple(new.get("OLD")), ("OLD", "Old thing", "Other", 4, "")); new.move({"OLD": 1}); self.assertEqual(len(new.history()), 1); new.close()

    def test_newer_and_foreign_files_are_left_alone(self):
        self.store.db.execute("PRAGMA user_version = 99"); self.store.close(); before = self.path.read_bytes()
        self.refused("newer version", data.Store, self.path); self.assertEqual(self.path.read_bytes(), before)
        text = pathlib.Path(self.temp.name) / "letter.db"; text.write_bytes(b"Dear diary, " * 200); self.refused("not an inventory", data.Store, text); self.assertEqual(text.read_bytes(), b"Dear diary, " * 200)

    def test_a_database_that_only_looks_alike_is_not_touched(self):
        """Found by the second review of Codex: a file with fitting columns and a table of customers was brought "up to date"."""
        for version, extra in ((1, "CREATE TABLE customers (name TEXT)"), (2, "CREATE INDEX by_name ON items (name)"), (3, "CREATE VIEW v AS SELECT 1"), (1, "PRAGMA application_id = 7"), (3, "PRAGMA application_id = 7")):
            with self.subTest(version=version, extra=extra):
                path = self.old(version); db = sqlite3.connect(path); db.execute(extra); db.commit(); db.close(); before = path.read_bytes(); self.refused("not an inventory", data.Store, path); self.assertEqual(path.read_bytes(), before); path.unlink()
        path = pathlib.Path(self.temp.name) / "empty.db"; db = sqlite3.connect(path); db.execute("PRAGMA application_id = 7"); db.commit(); db.close(); self.refused("not an inventory", data.Store, path)

    def test_the_file_says_whose_it_is(self):
        for version in (1, 3):
            store = data.Store(self.old(version)); self.assertEqual(store.db.execute("PRAGMA application_id").fetchone()[0], data.OURS); store.db.execute("CREATE INDEX mine ON items (name)"); store.close(); data.Store(store.path).close()  # an index that somebody adds later does no harm
        self.assertEqual(self.store.db.execute("PRAGMA application_id").fetchone()[0], data.OURS)

    def test_a_database_of_another_program_is_not_touched(self):
        for version in (0, 1, 3):
            path = pathlib.Path(self.temp.name) / f"customers{version}.db"; db = sqlite3.connect(path); db.execute("CREATE TABLE customers (name TEXT)"); db.execute(f"PRAGMA user_version = {version}"); db.commit(); db.close(); before = path.read_bytes()
            self.refused("not an inventory", data.Store, path); self.assertEqual(path.read_bytes(), before)
        self.refused("cannot be opened", data.Store, self.temp.name)

    def test_an_export_never_replaces_the_inventory_itself(self):
        self.store.add("A", "Lamp", "Other", 1)
        for name in ("stock.db", "STOCK.DB", "./stock.db", "stock.db-journal", "stock.db-wal"): self.refused("the inventory itself", self.store.export, pathlib.Path(self.temp.name) / name)
        self.assertEqual(self.store.get("A")["quantity"], 1); self.assertEqual(self.path.read_bytes()[:15], b"SQLite format 3")

    def test_csv_keeps_quotes_and_letters_and_runs_no_formula(self):
        for i, name in enumerate(('A "big", blue lamp', "=1+1", "+49 30", "-5", "@SUM(A1)", "  =2", "Žluťoučký 灯", "2 = two")): self.store.add(f"C{i}", name, "Other", i, "line\nbreak")
        out = pathlib.Path(self.temp.name) / "out.csv"; self.assertEqual(self.store.export(out), 8)
        with open(out, encoding="utf-8-sig", newline="") as file: rows = {r["Code"]: r for r in csv.DictReader(file)}
        self.assertEqual(rows["C0"]["Name"], 'A "big", blue lamp'); self.assertEqual(rows["C6"]["Name"], "Žluťoučký 灯"); self.assertEqual(rows["C7"]["Name"], "2 = two"); self.assertEqual(rows["C0"]["Note"], "line\nbreak")
        for code in ("C1", "C2", "C3", "C4", "C5"): self.assertTrue(rows[code]["Name"].startswith("'"), rows[code])

    def test_a_failed_export_keeps_the_old_file(self):
        self.store.add("A", "Lamp", "Other", 1); out = pathlib.Path(self.temp.name) / "out.csv"; out.write_text("good")
        with self.assertRaises(KeyError): self.store.export(out, [{"code": "A"}])
        self.assertEqual(out.read_text(), "good"); self.assertEqual([p for p in os.listdir(self.temp.name) if p.endswith(".tmp")], [])
        with self.assertRaises(OSError): self.store.export(pathlib.Path(self.temp.name) / "missing" / "out.csv")
