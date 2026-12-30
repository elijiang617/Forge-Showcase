"""The real window, moved off the screen while it is tested."""

import importlib.machinery, importlib.util, pathlib, tempfile, time, tkinter, unittest

import sample

HERE = pathlib.Path(__file__).parents[1]
loader = importlib.machinery.SourceFileLoader("log_window", str(HERE / "main.pyw")); spec = importlib.util.spec_from_loader("log_window", loader); window = importlib.util.module_from_spec(spec); loader.exec_module(window)


class Window(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.dir = pathlib.Path(self.temp.name); self.asked = []; self.answer = False
        self.root = tkinter.Tk(); self.root.geometry("1040x760-4000+40"); self.addCleanup(self.root.destroy); self.w = window.Window(self.root, ask=lambda *a, **k: self.asked.append(a) or self.answer); self.root.update()

    def said(self): return self.w.message.cget("text")
    def text(self, box): return box.get("1.0", "end-1c")
    def name(self, kind): return next(i for i in self.w.table.get_children() if i.startswith(f"[{kind}"))

    def test_look_change_and_save(self):
        self.assertTrue(self.w.save.instate(["disabled"])); self.w.practice(); self.root.update(); self.assertEqual(self.text(self.w.before), sample.LOG); self.assertNotIn("mira", self.text(self.w.after)); self.assertIn("look yourself", self.said())
        self.w.flip("[address 1]"); self.assertIn("1.2.3.4", self.text(self.w.after)); self.assertTrue(self.w.after.tag_ranges("kept")); out = self.dir / "o.log"; self.w.export(str(out)); self.assertIn("1.2.3.4", out.read_text("utf-8")); self.assertNotIn("mira", out.read_text("utf-8")); self.assertEqual(self.asked, [])
        self.w.flip("[address 1]"); self.assertNotIn("1.2.3.4", self.text(self.w.after))

    def test_a_password_stays_readable_only_after_a_question(self):
        self.w.practice(); self.w.flip(self.name("secret")); out = self.dir / "o.log"; self.w.export(str(out)); self.assertEqual((len(self.asked), out.exists()), (1, False)); self.answer = True; self.w.export(str(out)); self.assertTrue(out.exists())

    def test_own_words_while_typing(self):
        self.w.practice(); self.w.words.set("tower, door"); end = time.time() + 5
        while self.w.later and time.time() < end: self.root.update(); time.sleep(0.01)
        self.assertNotIn("tower", self.text(self.w.after).lower()); self.assertIn("[word 1]", self.w.table.get_children())

    def test_an_exception_stays_with_its_value(self):
        """Found by the review of Codex: a new word changed the numbers, and the exception went to another value."""
        log = self.dir / "a.log"; log.write_text("Aaron Alice", "utf-8"); self.w.open(str(log)); self.w.words.set("Alice"); self.w.look(); self.w.flip("[word 1]"); self.assertEqual(self.text(self.w.after), "Aaron Alice")
        self.w.words.set("Aaron, Alice"); out = self.dir / "o.log"; self.w.export(str(out)); self.assertEqual(out.read_text("utf-8"), "[word 1] Alice"); self.assertEqual(self.text(self.w.after), "[word 1] Alice")

    def test_file_names_on_request(self):
        self.w.practice(); self.assertNotIn("settings.json", self.text(self.w.after)); self.w.names.set(True); self.w.look(); self.assertIn("settings.json", self.text(self.w.after)); self.assertNotIn("Documents", self.text(self.w.after))

    def test_files_that_do_not_open_and_a_save_over_the_original(self):
        bad = self.dir / "x.log"; bad.write_bytes(b"\0\0"); self.w.open(str(bad)); self.assertIn("no text file", self.said()); self.w.open(str(self.dir / "none.log")); self.assertIn("could not be opened", self.said()); self.assertTrue(self.w.save.instate(["disabled"]))
        good = self.dir / "g.log"; good.write_text("a@x.example", "utf-8"); self.w.open(str(good)); self.w.export(str(good)); self.assertIn("never overwritten", self.said()); self.assertEqual(good.read_text("utf-8"), "a@x.example")

    def test_a_long_log_and_the_small_window(self):
        big = self.dir / "b.log"; big.write_text(sample.LOG * 400, "utf-8"); self.w.open(str(big)); self.assertIn("The rest is not shown", self.text(self.w.before)); self.root.geometry("860x600-4000+40"); self.root.update()
        for b in (self.w.save, self.w.table, self.w.message): self.assertLessEqual(b.winfo_rooty() + b.winfo_height(), self.root.winfo_rooty() + 600); self.assertLessEqual(b.winfo_rootx() + b.winfo_width(), self.root.winfo_rootx() + 860)
        self.assertGreater(self.w.after.winfo_height(), 60)
