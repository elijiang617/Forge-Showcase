import contextlib, io, json, pathlib, subprocess, sys, tempfile, time, unittest
from concurrent.futures import ThreadPoolExecutor

import cases, measure


class Same(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.file = pathlib.Path(self.temp.name) / "é table.csv"; cases.make_file(self.file, bad=(3, 77))

    def test_before_and_after_give_the_same_answers(self):
        for name, case in cases.ALL.items():
            with self.subTest(name):
                one, two = case(self.file), case(self.file)
                self.addCleanup(one.close); self.addCleanup(two.close)
                self.assertEqual([one.before(n) for n in range(5)], [two.after(n) for n in range(5)])
                self.assertEqual(one.bad, two.bad)

    def test_a_line_break_inside_a_value(self):
        """Found by the second review of Codex: one version read 12, the other one nothing, and the window compared them."""
        for text in ('minute,value\n1,"1\n2"\n2,5\n', 'minute,value\r\n1,"7\r\n"\r\n2,5\r\n', "minute,value\n1,3\u2028\n2,5\n", "value\n\x0c4\n5\n"):
            with self.subTest(text): self.file.write_bytes(text.encode()); one, two = cases.Whole(self.file), cases.Whole(self.file); self.assertEqual((one.before(1), one.bad), (two.after(1), two.bad))

    def test_different_answers_are_noticed(self):
        r = lambda answers, bad=0, notes=(), state="done": {"answers": answers, "bad": bad, "notes": list(notes), "state": state}
        for one, two, same in ((r("a"), r("a"), True), (r("a"), r("b"), False), (r("a"), r("a", 3), False), (r("a", notes=["Stopped early"]), r("b"), True), (r("a", state="stopped"), r("b"), True)): self.assertEqual(measure.same_work({"before": one, "after": two}), same)
        self.assertTrue(measure.same_work({"before": r("a")}))

    def test_what_is_open_and_alive(self):
        c = cases.Handles(self.file)
        for n in range(4): c.before(n)
        self.assertEqual(c.opened(), 4); c.close(); self.assertEqual(c.opened(), 0)
        c.after(1); self.assertEqual(c.opened(), 0)
        w = cases.Listeners(self.file)
        for n in range(4): w.after(n)
        self.assertEqual((len(w.alive), len(w.listeners)), (0, 0))
        w.before(1); self.assertEqual(len(w.alive), 1)

    def test_a_listener_goes_also_after_a_mistake(self):
        w = cases.Listeners(self.file)
        with self.assertRaises(TypeError): w.after("not a number")
        self.assertEqual((len(w.alive), len(w.listeners)), (0, 0))


class Trend(unittest.TestCase):
    def rounds(self, kept, files=None): return {"rounds": [{"kept": k, "files": (files or [0] * len(kept))[i]} for i, k in enumerate(kept)]}

    def test_the_slope(self):
        self.assertEqual(measure.trend([5] * 30), 0); self.assertAlmostEqual(measure.trend([1000 + 7 * i for i in range(30)]), 7); self.assertEqual(measure.trend([1]), 0); self.assertEqual(measure.trend([]), 0)
        self.assertEqual(measure.trend([900_000, 500_000, 100, 5, 5, *[5] * 20]), 0)  # a slow start is not a leak

    def test_the_verdict(self):
        for name, kept, files, wanted in (("level", [40_000] * 30, None, "level"), ("up", [i * 50_000 for i in range(30)], None, "grows"), ("noise", [40_000 + (i % 3) * 900 for i in range(30)], None, "level"), ("one jump", [0] * 4 + [500_000] * 26, None, "level"),
                                          ("down", [900_000 - i * 9000 for i in range(30)], None, "level"), ("files", [10] * 30, list(range(30)), "grows")):
            with self.subTest(name): self.assertEqual(measure.verdict(self.rounds(kept, files))[0], wanted)


class Real(unittest.TestCase):
    """Each measurement is a real program."""

    def setUp(self):
        made = measure.table(); self.table = made.__enter__(); self.addCleanup(made.__exit__, None, None, None)

    def test_every_case_before_and_after(self):
        jobs = [(c, v) for c in cases.ALL for v in ("before", "after")]
        with ThreadPoolExecutor(5) as pool: found = dict(zip(jobs, pool.map(lambda j: measure.Run(*j, 30, self.table).read(), jobs)))
        for (case, version), r in found.items():
            with self.subTest(case, version=version):
                self.assertEqual((r["state"], len(r["rounds"]), r["problem"]), ("done", 30, ""))
                self.assertEqual(measure.verdict(r)[0], "grows" if version == "before" and case != "whole" else "level")
                self.assertTrue(all(0 <= x["kept"] <= x["peak"] for x in r["rounds"]))
                self.assertGreater(r["rounds"][-1]["process"], r["rounds"][-1]["kept"])  # Python itself is in the process and not in the first number
                self.assertGreater(r["ms"], 0)
        kept = lambda c, v: found[c, v]["rounds"][-1]["kept"]
        for case in ("history", "cache", "listeners"): self.assertGreater(kept(case, "before"), 8 * kept(case, "after"), case)
        high = lambda v: max(r["peak"] for r in found["whole", v]["rounds"])
        self.assertGreater(high("before"), 5 * high("after"))
        self.assertEqual((found["handles", "before"]["rounds"][-1]["files"], found["handles", "after"]["rounds"][-1]["files"]), (30, 0))
        self.assertIn("self.all.append", found["history", "before"]["held"][0]["text"])
        self.assertIn("bytearray", found["listeners", "before"]["held"][0]["text"])

    def test_the_same_measurement_twice(self):
        one, two = (measure.Run("cache", "before", 15, self.table).read()["rounds"][-1]["kept"] for _ in range(2))
        self.assertLess(abs(one - two) / one, 0.02)

    def test_stop_ends_the_program_at_once(self):
        seen, run = [], measure.Run("whole", "before", 400, self.table)
        def heard(r):
            seen.append(r)
            if len(seen) == 3: run.stop()
        start = time.time(); result = run.read(heard)
        self.assertEqual((result["state"], result["problem"]), ("stopped", "")); self.assertIsNotNone(run.program.poll()); self.assertLess(len(result["rounds"]), 200); self.assertLess(time.time() - start, 20)

    def test_files_that_cannot_be_read(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = pathlib.Path(temp); (folder / "picture.csv").write_bytes(b"\x89PNG\xff\xfe\x00" * 50); (folder / "broken.csv").write_text("minute,value\n1,2\n2,\n3,x\n4\n5,6\n", "utf-8"); (folder / "empty.csv").write_text("", "utf-8")
            for name in ("missing.csv", "picture.csv"):
                with self.subTest(name): r = measure.Run("whole", "after", 5, folder / name).read(); self.assertEqual(r["state"], "failed"); self.assertIn("could not be read", r["problem"])
            r = measure.Run("whole", "before", 5, folder / "broken.csv").read(); self.assertEqual((r["state"], r["bad"]), ("done", 3))
            self.assertEqual(measure.Run("whole", "after", 5, folder / "empty.csv").read()["state"], "done")
            self.assertEqual((folder / "broken.csv").read_text("utf-8")[:7], "minute,")

    def test_the_copy_is_removed_also_after_a_stop(self):
        """Found by the review of Codex: a stopped measurement left its folder behind."""
        for stop in (False, True):
            with self.subTest(stop=stop):
                with measure.table() as copy:
                    run = measure.Run("handles", "before", 400 if stop else 5, copy); run.read(lambda _: run.stop() if stop else None); self.assertTrue(pathlib.Path(copy).is_file())
                self.assertFalse(pathlib.Path(copy).parent.exists())

    def test_a_copy_can_be_stopped(self):
        """Found by the second review of Codex: closing the window during a long copy left a piece of the file on the disk."""
        big = pathlib.Path(self.table).with_name("big.bin"); big.write_bytes(b"x" * 5_000_000); asked, here = [], set(pathlib.Path(tempfile.gettempdir()).glob("memory-watcher-*"))
        def halt(): asked.append(1); return len(asked) > 2
        with self.assertRaises(measure.Halted), measure.table(big, halt): self.fail("it was not stopped")
        self.assertEqual(len(asked), 3); self.assertEqual(set(pathlib.Path(tempfile.gettempdir()).glob("memory-watcher-*")) - here, set())
        with measure.table(big) as copy: self.assertEqual(pathlib.Path(copy).read_bytes(), big.read_bytes())

    def test_without_a_limit_no_large_file(self):
        """Found by the second review of Codex: if Windows refused the limit, nothing held a large file back."""
        big = pathlib.Path(self.table).with_name("big.csv"); big.write_text("minute,value\n" + "1,2\n" * 1_300_000, "utf-8")
        for file, words in ((big, "only files up to 5.0 MB"), (self.table, "")):
            done = subprocess.run([sys.executable, "-B", "-c", f"import measure; measure.limit_memory = lambda most: False; measure.main(['whole', 'before', '--rounds', '2', '--file', {str(file)!r}])"], capture_output=True, text=True, cwd=pathlib.Path(measure.__file__).parent); self.assertIn(words, done.stderr); self.assertEqual(bool(done.stdout), not words, done.stderr)

    def test_the_program_reports_both_numbers_of_windows(self):
        last = measure.Run("history", "before", 20, self.table).read()["rounds"][-1]; self.assertGreater(last["process"], 5_000_000); self.assertGreater(last["promised"], 1_000_000); self.assertNotEqual(last["process"], last["promised"])

    @unittest.skipUnless(sys.platform == "win32", "the hard limit is made with Windows")
    def test_windows_stops_one_huge_request(self):
        """Found by the review of Codex: the limit was looked at only after a round, when the memory was already taken."""
        code = "import measure; assert measure.limit_memory(60_000_000); held = bytearray(1000)\ntry: bytearray(200_000_000); print('taken')\nexcept MemoryError: print('refused')"
        self.assertEqual(subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, cwd=pathlib.Path(measure.__file__).parent).stdout.strip(), "refused")
        big = pathlib.Path(self.table).with_name("big.csv"); big.write_text("minute,value\n" + "1,2\n" * 12_000_000, "utf-8")  # 48 MB, and several times that as rows
        result = measure.Run("whole", "before", 3, big).read(); self.assertEqual((result["state"], result["rounds"], result["notes"]), ("done", [], ["Stopped early, because it needed more than 200.0 MB."])); self.assertEqual(measure.verdict(result)[0], "unknown")

    def test_the_rounds_have_a_limit(self):
        for wrong in ("0", "401", "many"):
            with self.subTest(wrong), self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()): measure.main(["cache", "after", "--rounds", wrong])

    def test_it_ends_before_it_takes_too_much(self):
        done = subprocess.run([sys.executable, "-B", "-c", "import measure; measure.MOST_BYTES = 300_000; measure.limit_memory = lambda most: False; measure.main(['cache', 'before'])"], capture_output=True, text=True, cwd=pathlib.Path(measure.__file__).parent)
        said = [json.loads(line) for line in done.stdout.splitlines()]; self.assertLess(sum(s["kind"] == "round" for s in said), 5); self.assertIn("Stopped early", [s for s in said if s["kind"] == "note"][0]["text"])
