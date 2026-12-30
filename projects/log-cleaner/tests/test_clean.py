import contextlib, io, pathlib, random, tempfile, time, unittest

import clean, sample
from tests.labelled import BEGIN, CAUGHT, MISSED, STAYS


def masked(text, **how): return clean.mask(text, clean.find(text, **how))


class Known(unittest.TestCase):
    def test_everything_that_must_go_goes_and_the_rest_stays(self):
        for line, gone, stays in CAUGHT:
            with self.subTest(line):
                said = masked(line)
                for g in gone: self.assertNotIn(g, said)
                for s in stays: self.assertIn(s, said)
                if gone: self.assertRegex(said, r"\[[a-z ]+ \d+\]")

    def test_no_false_alarm(self):
        for line in STAYS:
            with self.subTest(line): self.assertEqual(masked(line), line)

    def test_the_known_limits_are_still_true(self):
        for line, value, _ in MISSED:
            with self.subTest(line): self.assertIn(value, masked(line))

    def test_a_version_without_the_word_is_a_known_false_alarm(self):
        self.assertEqual(masked("Tower builder 1.2.3.4 started"), "Tower builder [address 1] started")


class Names(unittest.TestCase):
    def test_the_same_value_has_the_same_name(self):
        self.assertEqual(masked("a@x.example b@x.example A@X.example"), "[email 1] [email 2] [email 1]")

    def test_one_value_written_in_two_ways(self): self.assertEqual(masked(r"C:\Work\a.txt, c:/work/a.txt, ana%40x.example, ANA@x.example"), "[path 1], [path 1], [email 1], [email 1]")

    def test_own_words(self):
        self.assertEqual(masked("Ana met Banana and ana.", words=["ana", " ", "x"]), "[word 1] met Banana and [word 1].")
        self.assertEqual(masked("a.b and aXb", words=["a.b"]), "[word 1] and aXb")  # a word is text and no pattern

    def test_a_kind_can_be_left_alone(self): self.assertEqual(masked("a@x.example 10.0.0.7", off=("address",)), "[email 1] 10.0.0.7")

    def test_the_practice_log(self):
        found = clean.find(sample.LOG); said = clean.mask(sample.LOG, found)
        for secret in (*sample.FAKE.values(), "mira", "tom", "203.0.113.24"): self.assertNotIn(secret, said)
        self.assertEqual(said.count("\n"), sample.LOG.count("\n")); self.assertEqual([f.line for f in found], [sample.LOG.count("\n", 0, f.start) + 1 for f in found])
        report = "\n".join(clean.summary(found))
        for f in found: self.assertNotIn(f.value, report)

    def test_a_log_that_was_cleaned_before_and_grew(self): self.assertEqual(masked("[email 3] wrote to a@x.example"), "[email 3] wrote to [email 4]")

    def test_clean_text_stays_clean(self):
        once = masked(sample.LOG); self.assertEqual(masked(once), once)


class Hard(unittest.TestCase):
    def test_strange_lines_do_not_take_long(self):
        for name, text in (("a", "a" * 300_000), ("@", "@" * 300_000), ("mail", "a@" * 150_000), ("dots", "a." * 150_000), ("quotes", 'password="' * 30_000), ("password", "password " * 40_000), ("slashes", "\\" * 300_000), ("begin", BEGIN.format("") * 10_000), ("numbers", "1." * 150_000), ("colons", "a:" * 150_000), ("scheme", "a://" * 80_000), ("users", "/home/" * 50_000), ("names", "a-" * 150_000)):
            with self.subTest(name):
                start = time.time(); clean.find(text); self.assertLess(time.time() - start, 8)

    def test_a_long_log(self):
        start = time.time(); found = clean.find(sample.LOG * 1500); self.assertEqual(len({f.name for f in found}), len({f.name for f in clean.find(sample.LOG)})); self.assertLess(time.time() - start, 25)

    def test_letters_of_other_alphabets(self): self.assertEqual(masked("Grüße an jörg@mail.example 🙂"), "Grüße an [email 1] 🙂")


class Files(unittest.TestCase):
    def setUp(self): self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.dir = pathlib.Path(self.temp.name); self.log = self.dir / "a.log"

    def test_the_original_stays_and_line_ends_too(self):
        self.log.write_bytes(b"\xef\xbb\xbfone a@x.example\r\ntwo\r\n"); before = self.log.read_bytes(); clean.save(clean.read(self.log), self.log, self.dir / "b.log")
        self.assertEqual((self.log.read_bytes(), (self.dir / "b.log").read_bytes()), (before, b"one [email 1]\r\ntwo\r\n"))
        for same in (self.log, self.dir / "x" / ".." / "a.log", self.dir / "A.LOG"):
            (self.dir / "x").mkdir(exist_ok=True)
            with self.subTest(same), self.assertRaisesRegex(ValueError, "never overwritten"): clean.save("x", self.log, same)

    def test_other_encodings_and_no_text(self):
        for data, wanted in (("é a".encode("cp1252"), "é a"), ("é a".encode("utf-16"), "é a"), ("é a".encode(), "é a"), (b"", "")):
            self.log.write_bytes(data)
            with self.subTest(data): self.assertEqual(clean.read(self.log), wanted)
        self.log.write_bytes(b"MZ\0\0"); self.assertRaisesRegex(ValueError, "no text", clean.read, self.log)

    def test_what_the_user_wants_to_keep(self):
        found, _ = clean.save("a@x.example b@x.example", None, self.dir / "o.log", keep={"[email 2]"}); self.assertEqual((self.dir / "o.log").read_text("utf-8"), "[email 1] b@x.example"); self.assertIn("Left readable because you said so: 1", clean.summary(found, {"[email 2]"}))

    def test_a_find_that_uncovers_another(self):
        """The mail address touches the token, so it is seen only when the token is gone."""
        text = "Bearer abcdefg\u00e9lan@x.example"; self.assertEqual(masked(text), "Bearer [token 1]")
        clean.save(text, None, self.dir / "o.log"); self.assertEqual((self.dir / "o.log").read_text("utf-8"), masked(text))

    def test_what_you_see_is_what_is_saved(self):
        """Found by the second review of Codex: saving took out more than the window showed."""
        rng = random.Random(5); pieces = [line for line, *_ in CAUGHT if len(line) < 300] + STAYS + ["[email 1]", "=", " ", "é", '"', ",", "@", "\\", "x"]
        for _ in range(1500):
            text = "".join(rng.choice(pieces) for _ in range(rng.randint(1, 5))); shown = masked(text)
            with self.subTest(text): self.assertEqual(masked(shown), shown); clean.save(text, None, self.dir / "o.log"); self.assertEqual(clean.read(self.dir / "o.log"), shown)

    def test_a_folder_that_may_go_on_is_named(self): self.assertIn("rest of the name of a folder", str(clean.doubtful(t := r"opened C:\Users\ana lopez", clean.find(t)))); self.assertEqual(clean.doubtful(t := r"C:\Work was read", clean.find(t)), [])

    def test_saving_uses_no_file_that_was_there(self):
        """Found by the review of Codex: the file for the time of writing was called like the new one with .part, and that could be the log itself."""
        log = self.dir / "copy.log.part"; log.write_text("a@x.example", "utf-8"); clean.save(clean.read(log), log, self.dir / "copy.log")
        self.assertEqual((log.read_text("utf-8"), (self.dir / "copy.log").read_text("utf-8")), ("a@x.example", "[email 1]")); self.assertEqual(len(list(self.dir.iterdir())), 2)
        with self.assertRaises(OSError): clean.save("x", None, self.dir)
        self.assertEqual(len(list(self.dir.iterdir())), 2)

    def test_file_names_stay_only_on_request(self):
        for text, wanted in ((r"open C:\Work\Ana\a.txt now", "open [path 1]a.txt now"), ("/home/ana/x and /home/ana/b.tar.gz", "[path 1] and [path 2]b.tar.gz"), (r'"C:\\Work\\My plan.txt"', '"[path 1]My plan.txt"')):
            with self.subTest(text): self.assertEqual(masked(text, names=True), wanted)

    def test_nothing_is_written_if_something_stays(self):
        real = clean.mask; clean.mask = lambda text, *a: text; self.addCleanup(setattr, clean, "mask", real)  # as if taking out did not work
        with self.assertRaisesRegex(ValueError, "nothing was saved"): clean.save("a@x.example", None, self.dir / "o.log")
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_the_command(self):
        self.log.write_text(sample.LOG, "utf-8"); out = io.StringIO()
        with contextlib.redirect_stdout(out): clean.main([str(self.log), "--word", "tower"])
        said = (self.dir / "a.safe.log").read_text("utf-8"); self.assertNotIn("tower", said.lower()); self.assertIn("Look at line", out.getvalue()); self.assertNotIn("555 0100", out.getvalue())
        with self.assertRaisesRegex(SystemExit, "is there already"): clean.main([str(self.log)])
        with self.assertRaises(SystemExit): clean.main([str(self.dir / "no.log")])
