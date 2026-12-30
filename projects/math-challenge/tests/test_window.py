import importlib.machinery, importlib.util, pathlib, random, time, tkinter, unittest

import challenge as rules

loader = importlib.machinery.SourceFileLoader("math_window", str(pathlib.Path(__file__).parents[1] / "main.pyw")); window = importlib.util.module_from_spec(importlib.util.spec_from_loader("math_window", loader)); loader.exec_module(window)


class Window(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0; self.root = tkinter.Tk(); self.root.geometry("560x500-4000+40"); self.addCleanup(self.end)
        self.w = window.Window(self.root, lambda: self.now, 60, random.Random(1)); self.root.update()

    def end(self):
        try: self.root.destroy()
        except tkinter.TclError: pass
    def answer(self, text=None): self.w.entry.delete(0, "end"); self.w.entry.insert(0, rules.show(self.w.round.answer) if text is None else text); self.w.submit()
    def words(self): return " ".join(c.cget("text") for c in self.w.winfo_children() if isinstance(c, tkinter.Label))
    def wait(self, seconds=0.25):
        end = time.monotonic() + seconds
        while time.monotonic() < end: self.root.update(); time.sleep(0.01)

    def test_a_round_with_right_wrong_and_nonsense(self):
        self.w.levels[1].invoke(); self.answer(); self.assertIn("✓", self.w.reply.cget("text")); self.answer("9999"); self.assertIn("not 9999", self.w.reply.cget("text"))
        self.answer("abc"); self.assertIn("not a number", self.w.reply.cget("text")); self.assertEqual(self.w.entry.get(), "abc"); self.answer(""); self.assertIn("Write a number", self.w.reply.cget("text"))
        self.now += 60; self.wait(); self.assertEqual(self.w.page, "result"); self.assertIn("1 right", self.words()); self.assertIn("of 2 answers", self.words()); self.assertIn("you wrote 9999", self.words())

    def test_an_answer_at_the_very_end_does_not_count(self):
        self.w.begin(1); self.answer(); self.now += 60; self.answer(); self.assertEqual(self.w.page, "result"); self.assertEqual(self.w.round.right, 1); self.w.submit(); self.wait(); self.assertEqual(self.w.page, "result")

    def test_many_quick_restarts_leave_one_timer(self):
        for _ in range(30): self.w.begin(2)
        self.assertEqual(len(self.root.tk.splitlist(self.root.tk.call("after", "info"))), 1)

    def test_an_old_round_never_ends_a_new_one(self):
        self.w.begin(1); self.now += 59.95; self.w.begin(1); self.now += 1; self.wait(0.4); self.assertEqual(self.w.page, "play"); self.assertEqual(self.w.round.right, 0)
        self.w.menu(); self.now += 100; self.wait(0.3); self.assertEqual(self.w.page, "menu")

    def test_the_end_button_is_not_pressed_by_the_last_enter(self):
        self.w.begin(1); self.now += 61; self.w.submit(); self.root.update(); self.assertNotIsInstance(self.root.focus_get(), tkinter.Button)

    def test_closing_in_the_middle(self): self.w.begin(1); self.w.close(); self.assertRaises(tkinter.TclError, self.root.winfo_exists)
