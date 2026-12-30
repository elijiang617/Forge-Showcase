"""The real window, moved off the screen while it is tested. Time is played, so that a test does not wait."""

import importlib.machinery, importlib.util, json, pathlib, tempfile, tkinter, unittest

HERE = pathlib.Path(__file__).parents[1]
loader = importlib.machinery.SourceFileLoader("car_window", str(HERE / "main.pyw")); spec = importlib.util.spec_from_loader("car_window", loader); window = importlib.util.module_from_spec(spec); loader.exec_module(window)


class Window(unittest.TestCase):
    def setUp(self):
        self.now = 0.0; self.root = tkinter.Tk(); self.root.geometry("1120x700-4000+40"); self.addCleanup(self.root.destroy); self.w = window.Window(self.root, clock=lambda: self.now); self.root.after_cancel(self.w.later); self.root.update()

    def run_for(self, seconds):
        for _ in range(round(seconds / 0.2)): self.now += 0.2; self.w.tick(); self.root.after_cancel(self.w.later)
        self.root.update()

    def choose(self, i, track="1"): self.w.who.current(i); self.w.seed.set(track); self.w.fresh()
    def said(self): return self.w.message.cget("text")

    def test_the_picture_driver_finishes_and_the_replay_is_the_same(self):
        self.choose(1); self.run_for(60); self.assertIn("Finished in", self.said()); end = self.w.world.state(); self.assertIn("12 of 12", self.w.numbers.cget("text"))
        with tempfile.TemporaryDirectory() as temp:
            path = pathlib.Path(temp) / "r.json"; self.w.save(str(path)); self.w.save(str(path.parent / "no" / "r.json")); self.assertIn("could not be saved", self.said()); self.choose(3, "9"); self.w.open(str(path)); self.assertEqual(self.said(), "Replay"); self.run_for(60); self.assertEqual(self.w.world.state(), end)
            self.w.open(str(path)); self.run_for(3); middle, half = self.w.world.state(), path.with_name("half.json"); self.w.save(str(half)); self.w.open(str(half)); self.run_for(9); self.assertEqual((self.w.world.state(), self.said()), (middle, "The replay is over."))  # saved half way, it ends half way
            kept = json.loads(half.read_text("utf-8")); half.write_text(json.dumps({**kept, "end": "x"}), "utf-8"); self.w.open(str(half)); self.run_for(9); self.assertIn("stopped elsewhere", self.said())
            before = self.w.world; half.write_text(json.dumps({**kept, "moves": [[1, [0, 0, 0, 0]]]}), "utf-8"); self.w.open(str(half)); self.assertIn("cannot be opened", self.said()); self.assertIs(self.w.world, before); self.assertIsNotNone(self.w.later)
            path.write_text("{", "utf-8"); self.w.open(str(path)); self.assertIn("cannot be opened", self.said())

    def test_you_drive(self):
        self.choose(0); self.root.event_generate("<KeyPress-Up>"); self.w.hand.down.add("up"); self.run_for(1); self.assertGreater(self.w.world.speed, 2); self.w.hand.down.add("left"); self.run_for(6); self.assertIn("left the road", self.said())
        self.w.fresh(); self.assertEqual((self.w.world.steps, self.w.world.crashed), (0, False))

    def test_a_new_drive_begins_with_a_straight_wheel(self):
        """Found by the second review of Codex: the car turned at once if the last one was steering."""
        self.w.who.current(0); self.w.hand.down = {"left"}; self.w.fresh()
        for _ in range(60): self.w.hand.drive(self.w.world)
        self.assertGreater(self.w.hand.steer, 0.5); self.w.hand.down = {"up"}; self.w.fresh(); way = self.w.world.way
        for _ in range(60): self.w.one()
        self.assertEqual(self.w.world.way, way); self.assertGreater(self.w.world.speed, 1)

    def test_pause_and_wrong_track(self):
        self.choose(2); self.run_for(1); self.w.hold(); n = self.w.world.steps; self.run_for(2); self.assertEqual(self.w.world.steps, n); self.w.hold(); self.run_for(1); self.assertGreater(self.w.world.steps, n)
        for wrong in ("", "x", "-1", "1" * 12): self.w.seed.set(wrong); self.w.fresh(); self.assertIn("whole number", self.said())

    def test_a_file_that_is_no_network(self):
        with tempfile.TemporaryDirectory() as temp: path = pathlib.Path(temp) / "x.pt"; path.write_bytes(b"no"); self.w.load_net(str(path)); self.assertRegex(self.said(), "no network|PyTorch is missing")

    def test_the_small_window(self):
        self.root.geometry("900x600-4000+40"); self.root.update(); self.run_for(0.4)
        for b in (self.w.message, self.w.numbers, self.w.eye): self.assertLessEqual(b.winfo_rooty() + b.winfo_height(), self.root.winfo_rooty() + 600); self.assertLessEqual(b.winfo_rootx() + b.winfo_width(), self.root.winfo_rootx() + 900)
