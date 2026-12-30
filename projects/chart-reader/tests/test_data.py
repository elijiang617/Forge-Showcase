"""Every number is compared with one that was worked out without this program."""

import math, pathlib, random, tempfile, unittest
from fractions import Fraction as F

import data
from data import bins, labels, load, number, runs, show, summary, thin, ticks


def cells(*texts):
    return data.column(data.Table("t", ["a"], [[str(t)] for t in texts], ["a"]), 0)


class Statistics(unittest.TestCase):
    def test_known_answers(self):
        for values, mean, median, spread, deviation in (
            ((2, 4, 4, 4, 5, 5, 7, 9), 5, 4.5, 7, math.sqrt(32 / 7)),             # by hand: squares 9 1 1 1 0 0 4 16
            ((10, 1, 2), 13 / 3, 2, 9, math.sqrt(73 / 3)),                          # by hand, odd and not sorted
            ((0.1, 0.2, 0.3), 0.2, 0.2, 0.2, 0.1),
            ((-3, 3), 0, 0, 6, math.sqrt(18)),
            ((10000001, 10000003, 10000002), 10000002, 10000002, 2, 1),             # the three sets from here on are test data of NIST, with their certified answers
            ((1.2, *(1.1, 1.3) * 500), 1.2, 1.2, 0.2, 0.1),
            ((10000000.2, *(10000000.1, 10000000.3) * 500), 10000000.2, 10000000.2, 0.2, 0.1),
        ):
            with self.subTest(values[:4]):
                found = summary(cells(*values)); self.assertEqual(found["used"], len(values))
                for name, wanted in (("mean", mean), ("median", median), ("range", spread), ("deviation", deviation)): self.assertAlmostEqual(float(found[name]), wanted, 12, name)

    def test_against_a_second_way_of_counting(self):
        rng = random.Random(4)
        for _ in range(200):
            v = [round(rng.uniform(-1000, 1000), rng.randint(0, 4)) for _ in range(rng.randint(2, 60))]; found = summary(cells(*v))
            mean = math.fsum(v) / len(v); s = sorted(v); half = len(v) // 2
            self.assertAlmostEqual(float(found["mean"]), mean, 9); self.assertAlmostEqual(float(found["median"]), s[half] if len(v) % 2 else (s[half - 1] + s[half]) / 2, 9)
            self.assertAlmostEqual(float(found["deviation"]), math.sqrt(math.fsum((x - mean) ** 2 for x in v) / (len(v) - 1)), 8); self.assertEqual((float(found["least"]), float(found["most"])), (s[0], s[-1]))

    def test_one_value_the_same_values_and_none(self):
        one = summary(cells(7)); self.assertEqual((one["mean"], one["median"], one["range"], one["deviation"]), (7, 7, 0, None))
        same = summary(cells(3.3, 3.3, 3.3)); self.assertEqual((same["mean"], same["range"], same["deviation"]), (F(33, 10), 0, 0))
        none = summary(cells("", "x")); self.assertEqual((none["used"], none["blank"], none["no number"], none["mean"]), (0, 1, 1, None)); self.assertEqual(summary([])["used"], 0)

    def test_what_is_a_number(self):
        for text, wanted in (("12", 12), ("-0.5", F(-1, 2)), ("+3", 3), (".5", F(1, 2)), ("5.", 5), ("1e3", 1000), ("2.5E-1", F(1, 4)), ("5.e3", 5000), ("0", 0), ("-0", 0), ("0.3", F(3, 10)), ("007", 7), ("1e-160", F(1, 10 ** 160)), ("1e999", 10 ** 999), ("0e-999", 0)):
            with self.subTest(text): self.assertEqual(number(text), wanted)
        for text in ("", " ", "x", "nan", "NaN", "inf", "-Infinity", "1,000", "1_000", "5 kg", "٣", "1e-999999999", "1e1000", "--1", "1.2.3", "0x10", "=1+1", "1/3", ".", "-", "9" * 500, "½"):
            with self.subTest(text): self.assertIsNone(number(text))

    def test_very_large_and_very_small_values_count_too(self):
        """Found by the review of Codex: 1e-160 was called no number, and another column was chosen."""
        for size in (F(10) ** 300, F(10) ** -160, F(10) ** -330, F(10) ** 900):
            with self.subTest(float(size.numerator > size.denominator)):
                found = summary(cells(*(f"{v}e{data.decimal(size).adjusted()}" for v in (2, 4, 4, 4, 5, 5, 7, 9)))); self.assertEqual((found["used"], found["mean"], found["median"]), (8, 5 * size, F(9, 2) * size)); self.assertAlmostEqual(float(found["deviation"] / size), math.sqrt(32 / 7), 12)
        close = cells("1", "1." + "0" * 330 + "1"); self.assertEqual(sum(n for *_, n in bins(close)), 2); self.assertEqual(summary(close)["range"], F(1, 10 ** 331))

    def test_the_three_counts(self):
        found = data.column(data.Table("t", ["a", "b"], [["1", " 2.5 "], ["", ""], ["x", "NaN"], ["3", "\t"]], ["a", "b"]), 1)
        self.assertEqual([(c.row, c.text, c.kind) for c in found], [(1, "2.5", "used"), (2, "", "blank"), (3, "NaN", "no number"), (4, "", "blank")]); s = summary(found); self.assertEqual((s["used"], s["blank"], s["no number"]), (1, 2, 1))


class Shown(unittest.TestCase):
    def test_rounding_is_only_for_the_eye(self):
        for value, wanted in ((None, "–"), (0, "0"), (F(1, 3), "0.333333"), (F(200, 3), "66.6667"), (5, "5"), (F(-5, 2), "−2.5"), (1234567, "1234567"), (F(12345678, 10), "1234568"), (F(1, 1000), "0.001"), (math.sqrt(32 / 7), "2.13809"), (F(1, 10 ** 9), "1.00000e-9"), (10 ** 20, "1.00000e+20"), (F(999999999, 1000), "1000000")):
            with self.subTest(value): self.assertEqual(show(value), wanted)

    def test_labels_by_hand(self):
        for values, step, wanted, more in (((F(1, 10), F(2, 10), F(3, 10)), F(1, 10), ["0.1", "0.2", "0.3"], 0), ((-20, 0, 20), F(20), ["−20", "0", "20"], 0), ((F(3, 2), 2), F(1, 2), ["1.5", "2.0"], 0), ((10 ** 12, 10 ** 12 + 1), F(1), ["1000000000000", "1000000000001"], 0),
                                          ((10 ** 20, 10 ** 20 + 1), F(1), ["0", "+1"], 10 ** 20), ((10 ** 20, 2 * 10 ** 20), F(10 ** 20), ["1e+20", "2e+20"], 0), ((F(1, 10 ** 9), F(12, 10 ** 10)), F(2, 10 ** 10), ["1.0e−9", "1.2e−9"], 0)):
            with self.subTest(wanted): self.assertEqual(labels([F(v) for v in values], step), (wanted, more))

    def test_different_numbers_never_look_the_same(self):
        """Found by the review of Codex: a bar went from 1.000e+12 to 1.000e+12."""
        rng = random.Random(3)
        for _ in range(600):
            step = F(rng.choice((1, 2, 5))) * F(10) ** rng.randint(-40, 40); start = rng.randint(-10 ** rng.randint(0, 20), 10 ** rng.randint(0, 20)); values = [(start + i) * step for i in range(rng.randint(2, 20))]; texts, more = labels(values, step)
            self.assertEqual(len(set(texts)), len(values), texts); self.assertLess(max(map(len, texts)), 22)
            for value, text in zip(values, texts): self.assertEqual(F(text.replace("−", "-").lstrip("+")) + more, value)


class Drawn(unittest.TestCase):
    def test_a_histogram_by_hand(self):
        self.assertEqual(bins(cells(1, 2, 2, 3, 5)), [(1, 2, 1), (2, 3, 2), (3, 4, 1), (4, 5, 0), (5, 6, 1)])
        self.assertEqual(bins(cells(0.1, 0.2, 0.3, 0.3, 0.5)), [(F(n, 10), F(n + 1, 10), c) for n, c in ((1, 1), (2, 1), (3, 2), (4, 0), (5, 1))])  # with the usual numbers of a computer, 0.3 falls into the bar of 0.2
        self.assertEqual(bins([]), []); self.assertEqual(sum(n for *_, n in bins(cells(7, 7, 7))), 3); self.assertEqual(len(bins(cells(0))), 1)

    def test_how_many_bars(self):
        for n, low, high in ((3, 2, 8), (45, 5, 10), (400, 14, 28), (90_000, 14, 28)): bars = bins(cells(*range(n))); self.assertTrue(low <= len(bars) <= high, (n, len(bars)))
        for span in range(1, 200): self.assertTrue(3 <= len(bins(cells(*[i * span / 49 for i in range(50)]))) <= 11, span)

    def test_every_value_is_in_exactly_one_bar(self):
        rng = random.Random(9)
        for _ in range(400):
            size = 10 ** rng.uniform(-8, 9); shift = rng.choice((0, 0, size * 1000, -size)); v = [rng.choice((round(rng.gauss(shift, size), rng.randint(0, 9)), round(shift), 0.1)) for _ in range(rng.randint(1, 300))]; found = cells(*v); bars = bins(found)
            self.assertEqual(sum(n for *_, n in bars), len(v)); self.assertLessEqual(len(bars), 31); self.assertTrue(all(b == c for (_, b, _), (c, _, _) in zip(bars, bars[1:])))
            for start, end, n in bars: self.assertEqual(n, sum(start <= c.value < end for c in found))
            self.assertTrue(bars[0][2] and bars[-1][2])

    def test_a_histogram_with_cells_left_out(self): self.assertEqual(bins(cells(1, "", 2, "old", 2, "nan", 3, " ", 5)), [(1, 2, 1), (2, 3, 2), (3, 4, 1), (4, 5, 0), (5, 6, 1)])

    def test_the_order_keeps_the_rows_and_the_gaps(self):
        found = cells(1, 2, "", 4, "x", "", 7, 8, 9); self.assertEqual(runs(found), [[(1, 1), (2, 2)], [(4, 4)], [(7, 7), (8, 8), (9, 9)]]); self.assertEqual(runs(cells("", "x")), [])

    def test_ticks_hold_every_value(self):
        rng = random.Random(2)
        for _ in range(500):
            a, b = sorted(F(round(rng.uniform(-1, 1) * 10 ** rng.uniform(-6, 9), 6)).limit_denominator(10 ** 6) for _ in range(2)); found, step = ticks(a, b); self.assertTrue(found[0] <= a and b <= found[-1] and 2 <= len(found) <= 8, (a, b, found)); self.assertTrue(all(y - x == step for x, y in zip(found, found[1:])))
        self.assertEqual(ticks(F(0), F(0))[0], [-1, 0, 1])

    def test_fewer_points_keep_the_peaks(self):
        points = [(i, F(i % 7)) for i in range(5000)]; points[1234] = (1234, F(99)); points[4321] = (4321, F(-99)); few = thin(points, 400)
        self.assertLessEqual(len(few), 404); self.assertTrue({points[0], points[-1], points[1234], points[4321]} <= set(few)); self.assertEqual(few, sorted(few)); self.assertIs(thin(points[:9], 9).__class__, list)


class Files(unittest.TestCase):
    def setUp(self): self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.file = pathlib.Path(self.temp.name) / "ä b.csv"

    def read(self, text): self.file.write_bytes(text if isinstance(text, bytes) else text.encode()); return load(self.file)

    def test_what_csv_allows(self):
        t = self.read('\ufeff"day",x\r\n"a, b",1\r\n"two\nlines",2\r\n"say ""hi""",3\r\n\r\n\r\n'); self.assertEqual((t.header, t.rows), (["day", "x"], [["a, b", "1"], ["two\nlines", "2"], ['say "hi"', "3"]]))
        self.assertEqual(self.read("x\n1\n\n3\n").rows, [["1"], [""], ["3"]])  # an empty line in the middle is a blank cell, and the third row stays the third
        self.assertEqual(self.read("a,b\n1,2\n\n3,4").rows[1], ["", ""]); self.assertEqual(self.read("x").rows, [])
        self.assertEqual(self.read("a,b\n1,2\n,\n").rows, [["1", "2"], ["", ""]])  # a last row of blank cells is a row
        for text in ('"Temperature; indoor (°C)"\n21\n', "a;b\n", '"a;b"\n1\n2\n'): self.assertEqual(len(self.read(text).header), 1)  # a semicolon in a name is allowed

    def test_names_of_columns(self): self.assertEqual(self.read("a,,a, b \n1,2,3,4\n").titles, ["a (column 1)", "Column 2", "a (column 3)", "b"]); self.assertEqual(data.names(["a", "a", "a (column 1)", "", "Column 4"]), ["a (column 1)*", "a (column 2)", "a (column 1)", "Column 4 (column 4)", "Column 4 (column 5)"])

    def test_the_first_column_with_a_number(self):
        for text, wanted in (("d,x\na,\nb,5\n", 1), ("a,b\nx,y\n", 0), ("a\n", 0), ("a,b\n1,2\n", 0), ("a,b\nnan,2\n", 1)): self.assertEqual(data.first(self.read(text)), wanted, text)

    def test_files_that_cannot_be_shown_say_what_to_do(self):
        for text, words in (("", "empty"), ("\n\n", "empty"), (",,\n1,2,3\n", "names of the columns"), ("a,b\n1\n", "Row 1 has 1 cells, but the header has 2"), ("a,b\n1,2\n1,2,3\n", "Row 2 has 3 cells"), ("a,b\n1,2\n,,\n", "Row 2 has 3 cells"), ('a\n"never closed\n', "Line"), ('a\n"x"y\n', "breaks the rules"), ("a;b\n1,5;2\n", "semicolons"), ("a;b\n1;2\n", "semicolons"),
                            ("temperatur\nkält\n".encode("latin-1"), "UTF-8"), (b"\x89PNG\r\n\xff\x00", "UTF-8"), ("a\n" + "x" * 200_000, "field larger"), (b"a\n" + b"1\n" * 6_000_000, "larger than 10 MB")):
            with self.subTest(words, start=text[:12]), self.assertRaises(data.Fault) as fault: self.read(text)
            self.assertIn(words, str(fault.exception))
        for path in (self.file.with_name("missing.csv"), self.file.parent): self.assertRaises(data.Fault, load, path)

    def test_the_file_is_only_read(self): before = b"a\r\n1\r\n"; self.read(before); self.assertEqual(self.file.read_bytes(), before); self.assertEqual(len(list(self.file.parent.iterdir())), 1)

    def test_the_example(self):
        t = load(pathlib.Path(data.__file__).with_name("invented_example.csv")); self.assertEqual(data.first(t), 1); self.assertIn("invented", t.header[3]); found = summary(data.column(t, 1)); self.assertEqual((found["used"], found["blank"], found["no number"]), (45, 2, 1)); self.assertEqual(data.column(t, 1)[21].text, "sensor off")


class Offline(unittest.TestCase):
    def test_only_the_standard_library_and_nothing_for_the_internet(self):
        import ast, sys
        for file in pathlib.Path(data.__file__).parent.glob("*.py*"):
            names = {n.split(".")[0] for node in ast.walk(ast.parse(file.read_text("utf-8"))) for n in ([a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) else [])} - {"data"}
            self.assertTrue(names <= sys.stdlib_module_names, names); self.assertFalse(names & {"socket", "http", "urllib", "ssl", "ftplib", "asyncio", "webbrowser", "smtplib"})
