"""The real window, moved off the screen while it is tested."""

import importlib.machinery, importlib.util, pathlib, tempfile, time, tkinter, unittest

import articles, mock_site

HERE = pathlib.Path(__file__).parents[1]
loader = importlib.machinery.SourceFileLoader("article_window", str(HERE / "main.pyw")); spec = importlib.util.spec_from_loader("article_window", loader); window = importlib.util.module_from_spec(spec); loader.exec_module(window)


class Window(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.store = articles.Store(pathlib.Path(self.temp.name) / "x.db")
        self.root = tkinter.Tk(); self.root.geometry("940x640-4000+40"); self.gone = False; self.addCleanup(lambda: self.gone or self.root.destroy()); self.pause = 0
        self.w = window.Window(self.root, self.store, wait=lambda _: time.sleep(self.pause)); self.root.update()

    def until(self, true, seconds=20):
        end = time.time() + seconds
        while not true():
            self.assertLess(time.time(), end, self.w.message.cget("text")); self.root.update(); time.sleep(0.01)

    def rows(self, table): return [table.item(i, "values") for i in table.get_children()]
    def ready(self): return self.w.start.instate(["!disabled"])

    def test_read_twice_and_save(self):
        self.assertTrue(self.w.empty.winfo_ismapped()); self.assertTrue(self.w.save.instate(["disabled"]))
        self.w.start.invoke(); self.assertFalse(self.ready()); self.until(self.ready)
        self.assertEqual(len(self.rows(self.w.table)), 7); self.assertEqual(self.rows(self.w.table)[0][:3], ("2026-04-02", "New ferry starts in May", "New")); self.assertEqual(self.rows(self.w.table)[-1][0], "No date")
        self.assertIn("40 pages read, 7 new articles, 4 problems", self.w.message.cget("text")); self.assertEqual(len(self.rows(self.w.problems)), 6)
        self.w.start.invoke(); self.until(self.ready); self.assertEqual({r[2] for r in self.rows(self.w.table)}, {"As before"})
        out = pathlib.Path(self.temp.name) / "o.json"; self.w.export(str(out)); self.assertTrue(out.is_file()); self.w.export(str(out.parent / "no" / "o.csv")); self.assertIn("could not be saved", self.w.message.cget("text"))

    def test_stop_and_go_on(self):
        self.pause = 0.05; self.w.start.invoke(); self.until(lambda: self.w.crawl.read >= 3); self.w.stop.invoke(); self.until(self.ready)
        self.assertIn("Stopped by you", self.w.message.cget("text")); self.assertLess(self.w.crawl.read, 10); self.pause = 0; self.w.start.invoke(); self.until(self.ready); self.assertEqual(len(self.rows(self.w.table)), 7)

    def test_a_wrong_number_and_a_broken_site(self):
        for wrong in ("0", "many", "", "501", "²", "٣", "9" * 5000, "1.5", "-1"): self.w.most.set(wrong); self.w.start.invoke(); self.assertIn("whole number", self.w.message.cget("text")); self.assertTrue(self.ready())
        self.w.most.set("5"); self.w.site.ask = lambda *_: 1 / 0; self.w.start.invoke(); self.until(self.ready); self.assertIn("because of a problem", self.w.message.cget("text"))

    def test_closing_while_it_reads(self):
        self.pause = 0.05; self.w.start.invoke(); self.until(lambda: self.w.crawl.read >= 2); self.w.leave(); self.gone = True; self.assertFalse(self.w.thread.is_alive())

    def test_the_small_window_still_shows_the_buttons(self):
        self.root.geometry("680x480-4000+40"); self.root.update()
        for b in (self.w.start, self.w.stop, self.w.save, self.w.message): self.assertLessEqual(b.winfo_rooty() + b.winfo_height(), self.root.winfo_rooty() + 480); self.assertLessEqual(b.winfo_rootx() + b.winfo_width(), self.root.winfo_rootx() + 680)
