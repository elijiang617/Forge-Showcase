"""The real window, moved off the screen while it is tested."""

import importlib.machinery, importlib.util, os, pathlib, tempfile, time, tkinter, unittest

HERE = pathlib.Path(__file__).parents[1]
loader = importlib.machinery.SourceFileLoader("chart_window", str(HERE / "main.pyw")); spec = importlib.util.spec_from_loader("chart_window", loader); window = importlib.util.module_from_spec(spec); loader.exec_module(window)


class Window(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.folder = pathlib.Path(self.temp.name)
        self.root = tkinter.Tk(); self.root.geometry("1080x740-4000+40"); self.addCleanup(self.root.destroy); self.w = window.Window(self.root); self.root.update()
        self.root.report_callback_exception = lambda *problem: self.faults.append(problem); self.faults = []; self.addCleanup(lambda: self.assertEqual(self.faults, []))

    def open(self, text, name="mine.csv"): path = self.folder / name; path.write_bytes(text if isinstance(text, bytes) else text.encode()); self.w.open(str(path)); self.root.update()
    def numbers(self): return {v[0]: v[1] for v in (self.w.numbers.item(i, "values") for i in self.w.numbers.get_children())}
    def words(self, chart): return [chart.itemcget(i, "text") for i in chart.find_all() if chart.type(i) == "text"]
    def head(self): return self.w.head.cget("text")
    def said(self): return self.w.message.cget("text")

    def test_the_example_is_there_at_once(self):
        self.assertEqual(self.head(), "invented_example.csv: temperature (°C)"); self.assertIn("invented", self.said()); n = self.numbers(); self.assertEqual((n["Values used"], n["Blank cells"], n["Cells that are no number"]), ("45", "2", "1"))
        self.assertIn("temperature (°C)", self.words(self.w.bars)); self.assertIn("temperature (°C)", self.words(self.w.order)); self.assertIn("Row in the file", self.words(self.w.order)); self.assertIn("How many values", self.words(self.w.bars))
        self.assertEqual(len(self.w.order.find_withtag("line")), 4); self.assertEqual(len(self.w.order.find_withtag("dot")), 45)  # three gaps make four lines

    def test_another_column_changes_everything(self):
        self.w.which.current(2); self.w.which.event_generate("<<ComboboxSelected>>"); self.root.update(); self.assertIn("humidity (%)", self.head()); self.assertEqual(self.numbers()["Blank cells"], "1"); self.assertIn("humidity (%)", self.words(self.w.order)); self.assertEqual(len(self.w.order.find_withtag("line")), 2)
        self.w.which.current(3); self.w.which.event_generate("<<ComboboxSelected>>"); self.root.update(); self.assertIn("no number that can be used", self.said()); self.assertEqual(self.numbers()["Average (mean)"], "–"); self.assertFalse(self.w.bars.find_withtag("bar") or self.w.order.find_withtag("line")); self.assertIn("No numbers in this column", self.words(self.w.bars))

    def test_an_own_file_and_back(self):
        self.open("weight (kg)\n2\n4\n4\n4\n5\n5\n7\n9\n"); n = self.numbers(); self.assertEqual([n[k] for k in ("Average (mean)", "Median, the middle value", "Range, largest minus smallest", "Standard deviation (sample)")], ["5", "4.5", "7", "2.13809"]); self.assertNotIn("invented", self.said())
        self.open("a,b\n1\n", "bad.csv"); self.assertIn("bad.csv was not opened. Row 1 has 1 cells", self.said()); self.assertIn("still shown", self.said()); self.assertEqual((self.head(), self.numbers()), ("mine.csv: weight (kg)", n)); self.assertEqual(len(self.w.bars.find_withtag("bar")), 4)  # 2 to 4, 4 to 6, 6 to 8 and 8 to 10
        self.w.example(); self.assertIn("invented_example.csv", self.head()); self.assertIn("invented", self.said())

    def test_one_value_the_same_values_and_none(self):
        self.open("x\n7\n"); self.assertEqual(self.numbers()["Standard deviation (sample)"], "needs 2 values"); self.assertEqual(len(self.w.order.find_withtag("dot")), 1); self.assertEqual(len(self.w.bars.find_withtag("bar")), 1)
        self.open("x\n0\n0\n0\n"); self.assertEqual((self.numbers()["Range, largest minus smallest"], self.numbers()["Standard deviation (sample)"]), ("0", "0")); y = self.w.order.coords("line"); self.assertEqual(y[1], y[3])
        self.open("x\n"); self.assertEqual(self.numbers()["Values used"], "0")

    def test_the_mouse_reads_the_charts(self):
        self.open("x\n1\n2\n\nold\n5\n"); o, b = self.w.order, self.w.bars; here = lambda: self.w.here.cget("text"); at = lambda row: int(o.place(row, o.levels[0])[0])
        for row, words in ((1, "Row 1: 1"), (3, "Row 3: blank, left out"), (4, "Row 4: “old” is no number"), (5, "Row 5: 5")): o.event_generate("<Motion>", x=at(row), y=80); self.root.update(); self.assertIn(words, here()); self.assertTrue(o.find_withtag("here"))
        o.event_generate("<Leave>"); self.root.update(); self.assertEqual(here(), " "); self.assertFalse(o.find_withtag("here"))
        b.event_generate("<Motion>", x=b.left + 4, y=80); self.root.update(); self.assertIn("From 1 to under 2: 1 value", here()); self.assertEqual(sum(b.itemcget(i, "fill") == window.STRONG for i in b.find_withtag("bar")), 1)

    def test_numbers_and_names_that_are_hard_to_draw(self):
        for text in ("x\n1000000000.001\n1000000000.002\n1000000000.004\n", "x\n1e140\n-1e140\n", "x\n1e-140\n2e-140\n", "x\n0.0000001\n0.0000009\n", "n" * 400 + "\n1\n2\n", "x\n-5\n-4\n", "x\n" + "1\n\n" * 900):
            with self.subTest(text[:30]): self.open(text); self.assertTrue(self.w.bars.find_withtag("bar")); self.assertIn("mine.csv", self.head())
            for chart in (self.w.bars, self.w.order):
                for i in chart.find_all():
                    if chart.type(i) == "text": a, b, c, d = chart.bbox(i); self.assertTrue(a >= -2 and b >= -2 and c <= chart.winfo_width() + 2 and d <= chart.winfo_height() + 2, (chart.itemcget(i, "text")[:30], a, b, c, d))

    def test_a_long_name_keeps_its_unit(self):
        """Found by the review of Codex: the end of the name was cut off, and the unit with it."""
        name = "temperature of the water in the second tank behind the house " * 3 + "(°C)"; self.open(name + "\n1\n2\n")
        for chart in (self.w.bars, self.w.order): self.assertTrue(any(t.endswith("… (°C)") for t in self.words(chart)), self.words(chart))
        self.w.head.event_generate("<Enter>"); self.assertIn(name, self.w.here.cget("text"))

    def test_large_numbers_that_are_close_together(self):
        self.open("x\n1000000000000\n1000000000001\n"); b = self.w.bars; b.event_generate("<Motion>", x=b.left + 4, y=80); self.root.update(); said = self.w.here.cget("text"); first, last = said.removeprefix("From ").split(":")[0].split(" to under "); self.assertNotEqual(first, last); self.assertIn("1000000000000", first)
        self.open("x\n1e20\n100000000000000000001\n"); self.assertTrue(any(t.startswith("+ 1.00000e+20, x") for t in self.words(b))); ticks = [t for t in self.words(self.w.order) if t[:1] == "+" and t[1:2].isdigit()]; self.assertEqual(len(ticks), len(set(ticks)))

    def test_a_large_file_stays_quick(self):
        text = "a,b\n" + "".join(f"{i},{(i * 7919) % 10007 / 100}\n" for i in range(150_000)); start = time.perf_counter(); self.open(text); self.w.which.current(1); self.w.show(); self.root.update(); took = time.perf_counter() - start
        self.assertLess(took, 20); self.assertEqual(self.numbers()["Values used"], "150000"); self.assertIn("147000 more", self.w.values.item(self.w.values.get_children()[-1], "values")[1]); self.assertLess(len(self.w.order.coords("line")), 9000)

    def test_the_small_window(self):
        self.root.geometry("900x640-4000+40"); self.root.update()
        for b in (self.w.here, self.w.values, self.w.numbers, self.w.order, self.w.which): self.assertLessEqual(b.winfo_rooty() + b.winfo_height(), self.root.winfo_rooty() + 640); self.assertLessEqual(b.winfo_rootx() + b.winfo_width(), self.root.winfo_rootx() + 900)
        self.open("n" * 900 + " (°C)\n1\n2\n"); self.assertGreater(self.w.order.winfo_height(), 120); self.assertIn("(°C)", self.head())
        self.assertGreater(self.w.values.winfo_height(), 60); self.assertGreater(self.w.order.winfo_height(), 150)
