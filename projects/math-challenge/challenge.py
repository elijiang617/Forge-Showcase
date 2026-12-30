"""The rules of the challenge. No window here, and the time is always handed in, so tests can run it alone."""

import random
import re
from fractions import Fraction

SECONDS = 60
LEVELS = {1: "Plus and minus to 20", 2: "Times tables, plus to 100", 3: "Division and negative numbers", 4: "Fractions and decimals"}
MINUS, TIMES, DIVIDE = "\u2212", "\u00d7", "\u00f7"


def value(text):
    """The exact number behind an answer such as '7', '-3', '1/2', '0.5' or '0,5'. None if it is no number."""
    text = re.sub(r"\s*(/)\s*|(?<=[+-])\s+", r"\1", text.strip().replace(MINUS, "-"))  # "- 3" and "1 / 2" are fine, "1 2" is no number
    if len(text) > 20 or not re.fullmatch(r"[+-]?(\d+([.,]\d+)?|[.,]\d+|\d+/\d+)", text, re.ASCII):
        return None
    try:
        return Fraction(text.replace(",", "."))
    except ZeroDivisionError:
        return None


def show(number):
    """How a right answer is written: 7, −3, 1/2."""
    return str(number).replace("-", MINUS)


def question(level, rng):
    """(text, exact answer)"""
    if level == 1:
        a, b = rng.randint(1, 10), rng.randint(1, 10)
        return (f"{a} + {b}", Fraction(a + b)) if rng.random() < 0.5 else (f"{a + b} {MINUS} {b}", Fraction(a))
    if level == 2:
        if rng.random() < 0.6:
            a, b = rng.randint(2, 10), rng.randint(2, 10)
            return f"{a} {TIMES} {b}", Fraction(a * b)
        a = rng.randint(11, 89)
        b = rng.randint(2, 100 - a)
        return f"{a} + {b}", Fraction(a + b)
    if level == 3:
        if rng.random() < 0.5:
            a, b = rng.randint(2, 12), rng.randint(2, 12)
            return f"{a * b} {DIVIDE} {b}", Fraction(a)
        a, b = rng.randint(2, 30), rng.randint(2, 30)
        return f"{a} {MINUS} {a + b}", Fraction(-b)
    if level == 4:
        if rng.random() < 0.5:
            a, b = Fraction(rng.randint(1, 5), rng.choice((2, 3, 4, 6))), Fraction(rng.randint(1, 5), rng.choice((2, 3, 4, 6)))
            return f"{a} + {b}", a + b
        a, b = rng.randint(1, 9), rng.randint(2, 9)
        return f"0.{a} {TIMES} {b}", Fraction(a * b, 10)
    raise ValueError(f"There is no level {level}.")


class Challenge:
    """One round. An answer counts only if it arrives before the time is over."""

    def __init__(self, level, now, seconds=SECONDS, rng=None):
        self.level, self.seconds, self.rng = level, seconds, rng or random.Random()
        self.start = self.asked = now
        self.answers = []  # (question, right answer, given text, was right, seconds)
        self.text = None
        self._next()

    def _next(self):
        old = self.text
        while self.text == old:  # never the same question twice in a row
            self.text, self.answer = question(self.level, self.rng)

    def left(self, now):
        return max(0.0, self.start + self.seconds - now)

    def over(self, now):
        return now >= self.start + self.seconds

    def submit(self, text, now):
        """True or False for an answer, None if it is no number or too late. The question stays after None."""
        given = value(text)
        if self.over(now) or given is None:
            return None
        right = given == self.answer
        self.answers.append((self.text, self.answer, text.strip(), right, max(0.0, now - self.asked)))
        self.asked = now
        self._next()
        return right

    @property
    def right(self):
        return sum(a[3] for a in self.answers)

    @property
    def streak(self):
        best = run = 0
        for a in self.answers:
            run = run + 1 if a[3] else 0
            best = max(best, run)
        return best

    @property
    def pace(self):
        """Middle number of seconds for a right answer, or None."""
        times = sorted(a[4] for a in self.answers if a[3])
        if not times:
            return None
        half = len(times) // 2
        return times[half] if len(times) % 2 else (times[half - 1] + times[half]) / 2
