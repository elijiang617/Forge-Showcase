import random, re, unittest
from fractions import Fraction as F

import challenge as rules


class Answers(unittest.TestCase):
    def test_every_way_to_write_a_number(self):
        for text, number in {"7": 7, " 7 ": 7, "007": 7, "+7": 7, "-3": -3, "\u22123": -3, "- 3": -3, " +  7 ": 7, "- 1 / 2 ": F(-1, 2), "0.5": F(1, 2), "0,5": F(1, 2), ".5": F(1, 2), "2/4": F(1, 2), "1 / 2": F(1, 2), "-1/2": F(-1, 2), "3.0": 3}.items(): self.assertEqual(rules.value(text), number, text)
    def test_what_is_no_number(self):
        for text in ("", " ", "-", "seven", "1/0", "1e3", "nan", "inf", "1..2", "1/2/3", "--1", "1 2", "1 000", "1. 5", "0 .5", "1/2 3", "+ -1", "٣", "1_000", "9" * 21, "0x10", "2+2", "__import__('os')"): self.assertIsNone(rules.value(text), text)
    def test_no_rounding(self):
        r = rules.Challenge(4, 0); r.answer = F(1, 3); self.assertFalse(r.submit("0.333333333", 1))
        r.answer = F(3, 10); self.assertTrue(r.submit("0.3", 2)); r.answer = F(-2); self.assertTrue(r.submit("-2.0", 3))


class Questions(unittest.TestCase):
    def test_each_answer_is_right_and_in_range(self):
        names = {"\u2212": "-", "\u00d7": "*", "\u00f7": "/"}
        for level in rules.LEVELS:
            rng, seen = random.Random(level), set()
            for _ in range(3000):
                text, answer = rules.question(level, rng); seen.add(text)
                sums = "".join(names.get(c, c) for c in text); self.assertRegex(sums, r"^[\d ./*+-]+$")
                exact = eval(re.sub(r"\d+\.\d+|\d+", lambda m: f"F('{m[0]}')", sums), {"F": F})  # an independent way, only on text made here
                self.assertEqual(exact, answer, text); self.assertTrue(-30 <= answer <= 100, text); self.assertEqual(rules.value(rules.show(answer)), answer)
            self.assertGreater(len(seen), 60)
    def test_unknown_level(self): self.assertRaises(ValueError, rules.Challenge, 9, 0)
    def test_never_the_same_twice_in_a_row(self):
        r = rules.Challenge(1, 0, rng=random.Random(2)); last = r.text
        for _ in range(500): r.submit("0", 1); self.assertNotEqual(r.text, last); last = r.text


class Time(unittest.TestCase):
    def test_the_last_moment_and_the_moment_after(self):
        r = rules.Challenge(1, 100, 60); self.assertTrue(r.submit(rules.show(r.answer), 159.999)); self.assertIsNone(r.submit(rules.show(r.answer), 160)); self.assertEqual((r.right, len(r.answers)), (1, 1)); self.assertTrue(r.over(160)); self.assertEqual(r.left(500), 0)
    def test_nonsense_keeps_the_question_and_its_time(self):
        r = rules.Challenge(1, 0); q = r.text; self.assertIsNone(r.submit("abc", 3)); self.assertEqual((r.text, r.answers), (q, [])); r.submit(rules.show(r.answer), 5); self.assertEqual(r.pace, 5)
    def test_row_and_pace(self):
        r = rules.Challenge(1, 0)
        for i, good in enumerate((1, 1, 0, 1)): r.submit(rules.show(r.answer) if good else "999", (i + 1) * 2)
        self.assertEqual((r.right, r.streak, r.pace), (3, 2, 2)); self.assertIsNone(rules.Challenge(1, 0).pace)
