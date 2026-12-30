"""The rules of the aim trainer. No window and no clock, so tests can run it alone.

Time is always handed in. The place of the moving target depends only on the time, not on the number of frames.
"""

import math
import random

WIDTH, HEIGHT, TOP = 960, 640, 56  # TOP is the bar with the numbers. Targets stay below it
ROUND = 30.0
CLICK, TRACK = "Click", "Track"
LEVELS = {  # radius, seconds until an unhit target moves on (None: never), speed of the moving target
    "Easy": (42, None, 0.55),
    "Normal": (30, 2.5, 0.85),
    "Hard": (20, 1.4, 1.25),
}


class Path:
    """A smooth way through the field. Two waves for each direction, with periods that do not repeat within a round."""

    def __init__(self, rng, radius, speed):
        self.radius, self.speed = radius, speed
        self.waves = [[(rng.uniform(0.9, 1.3), rng.uniform(0, math.tau), 0.62), (rng.uniform(2.1, 2.9), rng.uniform(0, math.tau), 0.38)] for _ in "xy"]

    def at(self, t):
        x, y = (sum(part * math.sin(rate * self.speed * t + start) for rate, start, part in wave) for wave in self.waves)
        half_w, half_h = WIDTH / 2 - self.radius, (HEIGHT - TOP) / 2 - self.radius
        return WIDTH / 2 + x * half_w, TOP + (HEIGHT - TOP) / 2 + y * half_h


class Round:
    """One round. `advance` moves the time on, `click` and `aim` say what the player did."""

    def __init__(self, mode=CLICK, level="Normal", rng=None, seconds=ROUND):
        if mode not in (CLICK, TRACK) or level not in LEVELS:
            raise ValueError(f"Unknown mode or level: {mode}, {level}")
        self.mode, self.level, self.seconds = mode, level, seconds
        self.rng = rng or random.Random()
        self.radius, self.life, speed = LEVELS[level]
        self.time = 0.0
        self.hits = self.misses = self.late = self.points = 0
        self.on_target = 0.0
        self.path = Path(self.rng, self.radius, speed)
        self.born, self.x, self.y = 0.0, 0.0, 0.0
        self.x, self.y = self.path.at(0) if mode == TRACK else self._place(None)

    @property
    def over(self):
        return self.time >= self.seconds

    @property
    def left(self):
        return max(0.0, self.seconds - self.time)

    @property
    def accuracy(self):
        """Share from 0 to 1, or None while there is nothing to measure."""
        if self.mode == TRACK:
            return self.on_target / self.time if self.time else None
        shots = self.hits + self.misses
        return self.hits / shots if shots else None

    @property
    def score(self):
        return round(self.on_target * 100) if self.mode == TRACK else self.points

    def covers(self, x, y):
        return math.hypot(x - self.x, y - self.y) <= self.radius

    def _place(self, old):
        """A new place inside the field, far enough from the old one to need a real movement."""
        r, far = self.radius, 160
        for _ in range(60):
            x, y = self.rng.uniform(r, WIDTH - r), self.rng.uniform(TOP + r, HEIGHT - r)
            if old is None or math.hypot(x - old[0], y - old[1]) >= far:
                break
        return x, y

    def _move(self, at):
        self.x, self.y = self._place((self.x, self.y))
        self.born = at

    def advance(self, seconds, aim=None):
        """`aim` is where the mouse is. Only the time before the end of the round counts."""
        if self.over or seconds <= 0:
            return
        step = min(seconds, self.seconds - self.time)
        if self.mode == TRACK:
            slices = max(1, math.ceil(step / 0.01))  # a slow computer must not get coarser results
            for _ in range(slices):
                self.time += step / slices
                self.x, self.y = self.path.at(self.time)
                if aim and self.covers(*aim):
                    self.on_target += step / slices
        else:
            self.time += step
            while self.life and self.time - self.born >= self.life - 1e-9 and self.born + self.life < self.seconds:
                self.late += 1
                self._move(self.born + self.life)
        if self.seconds - self.time < 1e-9:
            self.time = self.seconds

    def click(self, x, y):
        """True for a hit, False for a miss, None when a click does not count."""
        if self.over or self.mode == TRACK or not (0 <= x < WIDTH and TOP <= y < HEIGHT):
            return None
        if not self.covers(x, y):
            self.misses += 1
            return False
        self.hits += 1
        self.points += max(20, round(100 - 40 * (self.time - self.born)))  # faster is worth more
        self._move(self.time)
        return True
