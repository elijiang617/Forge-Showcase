"""The real window, moved off the screen while it is tested."""

import importlib.machinery, importlib.util, os, pathlib, sys, tempfile, tkinter, unittest

import store as data

HERE = pathlib.Path(__file__).parents[1]
loader = importlib.machinery.SourceFileLoader("inventory_window", str(HERE / "main.pyw")); spec = importlib.util.spec_from_loader("inventory_window", loader); window = importlib.util.module_from_spec(spec); loader.exec_module(window)


class Window(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.store = data.Store(pathlib.Path(self.temp.name) / "x.db"); self.addCleanup(self.store.close)
        self.root = tkinter.Tk(); self.root.geometry("900x560-4000+40"); self.addCleanup(self.root.destroy); self.answer = True
        self.w = window.Window(self.root, self.store, ask=lambda *a, **k: self.answer); self.root.update()

    def fill(self, **fields): [self.w.fields[n].set(v) for n, v in fields.items()]
    def codes(self): return list(self.w.table.get_children())
    def said(self): return self.w.message.cget("text")

    def test_add_change_use_and_delete(self):
        self.assertIn("No items yet", self.w.empty.cget("text"))
        self.fill(code="r1", name="Rope", quantity="2"); self.w.save.invoke(); self.assertEqual(self.codes(), ["R1"]); self.assertEqual(self.w.fields["name"].get(), "")
        self.w.table.selection_set("R1"); self.root.update(); self.assertEqual(self.w.save.cget("text"), "Save"); self.assertTrue(self.w.inputs["code"].instate(["disabled"]))
        for _ in range(3): self.w.buttons["-1"].invoke()
        self.assertEqual(self.store.get("R1")["quantity"], 0); self.assertIn("only 0 of Rope", self.said())
        self.fill(name="Long rope", quantity="9"); self.w.save.invoke(); self.assertEqual(self.store.get("R1")["name"], "Long rope")
        self.answer = False; self.w.buttons["Delete"].invoke(); self.assertEqual(self.codes(), ["R1"])
        self.answer = True; self.w.buttons["Delete"].invoke(); self.assertEqual(self.codes(), []); self.assertIn("was deleted", self.said())

    def test_faults_are_shown_and_the_input_stays(self):
        self.fill(code="A", name="Lamp", quantity="many"); self.w.save.invoke(); self.assertIn("whole number", self.said()); self.assertEqual(self.w.fields["name"].get(), "Lamp"); self.assertEqual(self.codes(), [])

    def test_search_sort_and_export_what_is_seen(self):
        data.fill(self.store); self.w.show(); self.root.update()
        self.w.order("quantity"); self.assertEqual(self.codes()[-1], "ARR-01"); self.w.order("quantity"); self.assertEqual(self.codes()[0], "ARR-01")
        self.w.words.set("potion"); self.assertEqual(len(self.codes()), 2); out = pathlib.Path(self.temp.name) / "o.csv"; self.w.export(str(out)); self.assertEqual(len(out.read_text("utf-8-sig").splitlines()), 3)
        self.w.words.set("zzz"); self.assertIn("Nothing fits", self.w.empty.cget("text")); self.w.export(str(pathlib.Path(self.temp.name) / "no" / "o.csv")); self.assertIn("No such file", self.said()); self.assertEqual(str(self.w.message.cget("style")), "Bad.TLabel")

    def test_sorting_searching_and_using_keep_what_is_not_saved_yet(self):
        data.fill(self.store); self.w.show(); self.w.table.selection_set("ORE"); self.root.update(); self.fill(note="Ask the smith")
        self.w.order("name"); self.root.update(); self.w.words.set("ore"); self.root.update(); self.w.buttons["+1"].invoke(); self.root.update()
        self.assertEqual((self.w.fields["note"].get(), self.w.fields["quantity"].get()), ("Ask the smith", "13")); self.w.save.invoke(); self.root.update(); self.assertEqual((self.store.get("ORE")["note"], self.store.get("ORE")["quantity"]), ("Ask the smith", 13))
        self.w.words.set(""); self.w.table.selection_set("WOOD"); self.root.update(); self.assertEqual(self.w.fields["name"].get(), "Oak wood")

    def choose(self, code): self.w.show(); self.w.table.selection_set(code); self.root.update()
    def item(self, code="R"): return tuple(self.store.get(code))[1:]

    def test_changes_of_two_windows_come_together(self):
        """Found by the second review of Codex: a second Save wrote an old note over the new one of the other window."""
        self.store.add("R", "Rope", "Other", 2); self.choose("R"); self.store.edit("R", "Rope", "Other", 3, "wet")  # the other window
        self.fill(name="Long rope", quantity="many"); self.w.save.invoke(); self.assertIn("whole number", self.said()); self.fill(quantity="2"); self.w.save.invoke(); self.root.update()
        self.assertEqual(self.item(), ("Long rope", "Other", 3, "wet")); self.assertIn("another window", self.said()); self.assertEqual((self.w.fields["note"].get(), self.w.fields["quantity"].get()), ("wet", "3"))
        self.w.save.invoke(); self.assertEqual(self.item(), ("Long rope", "Other", 3, "wet"))

    def test_the_same_field_in_two_windows_is_a_question(self):
        self.store.add("R", "Rope", "Other", 2, "old"); self.choose("R"); self.store.edit("R", "Rope", "Other", 2, "theirs"); self.fill(note="mine"); asked = []; self.w.ask = lambda title, text, **_: (asked.append(text), self.answer)[1]
        self.answer = False
        for _ in range(2): self.w.save.invoke(); self.assertEqual(self.item()[3], "theirs"); self.assertEqual(self.w.fields["note"].get(), "mine"); self.assertIn("Nothing was saved", self.said())
        self.assertEqual(len(asked), 2); self.assertIn("theirs", asked[0]); self.assertIn("mine", asked[0]); self.answer = True; self.w.save.invoke(); self.assertEqual(self.item()[3], "mine")

    def test_an_item_that_is_gone(self):
        self.store.add("R", "Rope", "Other", 2); self.choose("R"); self.store.delete("R")
        for press in (self.w.save, self.w.buttons["Delete"], self.w.buttons["+1"]): press.invoke(); self.assertIn("no item", self.said())
        self.assertEqual(self.codes(), [])
        self.store.add("R", "Rope", "Other", 2); self.choose("R"); self.w.load("R"); real = self.store.move; self.store.move = lambda changes: (real(changes), self.store.delete("R"))[0]  # gone right after the change
        self.w.buttons["+1"].invoke(); self.assertEqual(self.said(), "One more."); self.assertEqual(self.w.fields["quantity"].get(), "3")

    def test_a_number_that_is_typed_is_not_lost_by_a_step(self):
        """Found by the second review of Codex: Get one replaced a typed 25 by 41."""
        self.store.add("R", "Rope", "Other", 40); self.choose("R"); self.fill(quantity="25"); self.w.buttons["+1"].invoke(); self.assertEqual((self.w.fields["quantity"].get(), self.item()[2]), ("25", 40)); self.assertIn("not saved yet", self.said())
        self.w.save.invoke(); self.w.buttons["+1"].invoke(); self.assertEqual((self.w.fields["quantity"].get(), self.item()[2]), ("26", 26))

    def test_the_small_window_still_shows_the_buttons(self):
        self.root.geometry("640x460-4000+40"); self.root.update()
        for b in (self.w.save, *self.w.buttons.values()): self.assertLessEqual(b.winfo_rooty() + b.winfo_height(), self.root.winfo_rooty() + 460); self.assertLessEqual(b.winfo_rootx() + b.winfo_width(), self.root.winfo_rootx() + 640)
