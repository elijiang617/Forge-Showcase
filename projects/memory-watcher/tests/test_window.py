"""The real window, moved off the screen while it is tested."""

import importlib.machinery, importlib.util, pathlib, tempfile, time, tkinter, unittest, unittest.mock

HERE = pathlib.Path(__file__).parents[1]
loader = importlib.machinery.SourceFileLoader("memory_window", str(HERE / "main.pyw")); spec = importlib.util.spec_from_loader("memory_window", loader); window = importlib.util.module_from_spec(spec); loader.exec_module(window)


class Window(unittest.TestCase):
    def setUp(self):
        self.root = tkinter.Tk(); self.root.geometry("920x760-4000+40"); self.gone = False; self.addCleanup(lambda: self.gone or self.root.destroy()); self.w = window.Window(self.root, count=20); self.root.update()

    def until(self, true, seconds=40):
        end = time.time() + seconds
        while not true(): self.assertLess(time.time(), end, self.said()); self.root.update(); time.sleep(0.01)

    def said(self): return self.w.message.cget("text")
    def ready(self): return self.w.start.instate(["!disabled"])
    def rows(self): return {v[0]: v[1:] for v in (self.w.table.item(i, "values") for i in self.w.table.get_children())}
    def choose(self, i): self.w.chosen.current(i); self.w.chosen.event_generate("<<ComboboxSelected>>"); self.root.update()

    def test_measure_and_read_the_numbers(self):
        self.assertIn("Not measured yet", [self.w.kept.itemcget(i, "text") for i in self.w.kept.find_all() if self.w.kept.type(i) == "text"])
        self.w.start.invoke(); self.assertFalse(self.ready()); self.until(self.ready)
        self.assertIn("Before: It keeps", self.said()); self.assertIn("After: What it keeps stays level", self.said()); self.assertTrue(self.w.kept.find_withtag("before") and self.w.kept.find_withtag("after"))
        self.assertEqual(self.rows()["Files still open"], ("0", "0")); self.assertIn("MB", self.rows()["Kept by Python"][0]); self.assertIn("cases.py, line", self.w.held.cget("text"))
        self.w.kept.event_generate("<Motion>", x=self.w.kept.winfo_width() // 2, y=100); self.root.update(); self.assertRegex(self.w.under.cget("text"), r"^Round 1\d: before kept .* after kept")
        self.choose(3); self.assertEqual(self.rows()["Kept by Python"], ("–", "–"))  # numbers of another case do not stay

    def test_stop_and_measure_again(self):
        self.w.count = 400; self.choose(1); self.w.start.invoke(); self.until(lambda: len(self.w.results.get("before", {}).get("rounds", [])) > 3); self.w.stop.invoke(); self.until(self.ready); self.assertIn("Stopped", self.said()); self.assertEqual(self.w.runs, []); self.assertNotIn("after", self.w.results)
        self.w.count = 10; self.w.start.invoke(); self.until(self.ready); self.assertIn("level", self.said())

    def test_a_file_that_cannot_be_read(self):
        with tempfile.TemporaryDirectory() as temp:
            path = pathlib.Path(temp) / "x.csv"; path.write_bytes(b"\xff\xfe\x00\x80" * 9); self.choose(1); self.w.choose(str(path)); self.assertIn("only read", self.said()); self.w.start.invoke(); self.until(self.ready); self.assertIn("could not be read", self.said())

    def test_another_file_cannot_come_in_between(self):
        """Found by the review of Codex: a file chosen or changed during a measurement gave numbers of two files, or an error."""
        with tempfile.TemporaryDirectory() as temp:
            path = pathlib.Path(temp) / "x.csv"; path.write_text("minute,value\n" + "1,x\n" * 40, "utf-8"); self.choose(1); self.w.choose(str(path)); self.w.start.invoke(); self.assertTrue(self.w.pick.instate(["disabled"]))
            self.until(lambda: "before" in self.w.results); path.write_text("minute,value\n1,2\n", "utf-8"); self.until(self.ready); self.assertEqual([self.w.results[v]["bad"] for v in ("before", "after")], [40, 40]); self.assertTrue(self.w.pick.instate(["!disabled"]))

    def test_a_program_that_does_not_start_or_wants_too_much(self):
        def broken(*_): raise OSError(8, "Not enough memory")
        with unittest.mock.patch.object(window.measure, "Run", broken): self.w.start.invoke(); self.until(self.ready)
        self.assertIn("could not be measured: Not enough memory", self.said()); self.choose(1); self.w.file = "Z:/gone.csv"; self.w.start.invoke(); self.until(self.ready); self.assertIn("could not be measured", self.said()); self.choose(0)  # this one reads no file, so the missing one does not matter
        self.w.start.invoke(); self.until(self.ready); self.assertIn("Before: It keeps", self.said()); self.assertEqual(len(self.w.results["after"]["rounds"]), 20)
        self.w.results = {"before": {**self.w.results["before"], "rounds": [], "notes": ["Stopped early."]}}; self.w.said.put(""); self.w.listen(); self.assertIn("Before: Stopped early.", self.said())

    def test_only_examples_that_read_a_file_ask_for_one(self):
        """Found by the second review of Codex: the window promised to read your file also where nothing reads one."""
        for i, reads in enumerate((False, True, True, False, False)): self.choose(i); self.assertEqual(self.w.pick.instate(["!disabled"]), reads); self.assertEqual("reads no file" in self.said(), not reads)

    def test_the_results_can_be_read_while_new_ones_come(self):
        """Found by the second review of Codex: a second result in the wrong moment stopped the window for good."""
        self.w.start.invoke(); self.until(lambda: "before" in self.w.results); held = self.w.results; walk = iter(held.items()); next(walk); self.until(self.ready); self.assertEqual(list(walk), []); self.assertEqual((set(held), set(self.w.results)), ({"before"}, {"before", "after"}))

    def test_different_answers_are_said(self):
        self.w.start.invoke(); self.until(self.ready); self.w.results["after"]["answers"] = "x"; self.w.said.put(""); self.w.listen(); self.assertIn("cannot be compared", self.said())

    def test_closing_while_it_measures(self):
        self.w.count = 400; self.w.start.invoke(); self.until(lambda: self.w.runs); program = self.w.runs[0].program; self.w.leave(); self.gone = True; self.assertIsNotNone(program.poll()); self.assertFalse(self.w.thread.is_alive())

    def test_the_axis_and_the_small_window(self):
        for high, top in ((0, 1000), (900, 1000), (1500, 2000), (2_100_000, 4_000_000), (7_000_000, 10_000_000)): self.assertEqual(window.nice(high), top)
        self.root.geometry("820x640-4000+40"); self.root.update()
        for b in (self.w.start, self.w.stop, self.w.pick, self.w.table): self.assertLessEqual(b.winfo_rooty() + b.winfo_height(), self.root.winfo_rooty() + 640); self.assertLessEqual(b.winfo_rootx() + b.winfo_width(), self.root.winfo_rootx() + 820)
