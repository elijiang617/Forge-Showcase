"""The world of the car: track, physics, collisions, checkpoints and replays. It draws nothing and needs only Python.

Time goes in steps of 1/60 second, however fast the screen is. The same seed and the same controls always give the same drive.
Lengths are in metres, angles in radians, and speed is in metres per second.
"""

import hashlib
import json
import math
import random
from dataclasses import dataclass

STEP = 1 / 60
VERSION = 2             # of the physics. A replay of another version is refused
WHEELBASE, TURN = 2.5, 0.55  # distance between the axles, and how far the front wheels turn
PUSH, BRAKE, DRAG, ROLL = 5.0, 9.0, 0.012, 0.25
GRIP = 9.0              # most sideways pull before the car runs wide
LONG, WIDE = 3.6, 1.7   # the car
GATES = 12


def clamp(value, low, high):
    return low if not value > low else high if value > high else value  # also turns NaN into `low`


class Track:
    """A closed road. `seed` decides its shape."""

    def __init__(self, seed, size=70.0, width=9.0):
        self.seed, self.width, self.half = seed, width, width / 2
        for attempt in range(500):
            if self._shape(random.Random(f"{seed}/{attempt}"), size):
                break
        else:
            raise ValueError(f"No track was found for seed {seed}")
        self.length = self.at[-1] + math.dist(self.points[-1], self.points[0])

    def _shape(self, dice, size):
        count = dice.randint(7, 10)
        ring = []
        for i in range(count):
            angle, far = (i + dice.uniform(-0.25, 0.25)) / count * math.tau, size * dice.uniform(0.55, 1.15)
            ring.append((far * math.cos(angle), far * 0.75 * math.sin(angle)))
        fine = []
        for i in range(count):  # a Catmull-Rom curve goes through every point
            a, b, c, d = (ring[(i + k - 1) % count] for k in range(4))
            for step in range(40):
                t = step / 40
                fine.append(tuple(0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
        self.points, self.at, travelled = [], [], 0.0
        for i, p in enumerate(fine):  # one point for each metre
            q = fine[(i + 1) % len(fine)]
            gap = math.dist(p, q)
            while travelled <= gap:
                t = travelled / gap if gap else 0
                self.points.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
                travelled += 1.0
            travelled -= gap
        if math.dist(self.points[-1], self.points[0]) < 0.5:
            self.points.pop()
        n = len(self.points)
        self.at = [float(i) for i in range(n)]
        self.ways = [math.atan2(self.points[(i + 1) % n][1] - self.points[i - 1][1], self.points[(i + 1) % n][0] - self.points[i - 1][0]) for i in range(n)]
        bend = max(abs(turn(self.ways[(i + 5) % n] - self.ways[i])) / 5 for i in range(n))
        if bend > 1 / (self.half + 4):  # too tight for the car
            return False
        near = self.width + 4
        return all(math.dist(self.points[i], self.points[j]) > near for i in range(0, n, 3) for j in range(i + int(near * 1.8), min(n, n + i - int(near * 1.8)), 3))  # the road never meets itself

    def nearest(self, x, y, hint=None):
        """(index, how far to the left of the middle line). With a hint only the road nearby is searched."""
        n = len(self.points)
        some = range(n) if hint is None else [(hint + k) % n for k in range(-12, 13)]
        i = min(some, key=lambda k: (self.points[k][0] - x) ** 2 + (self.points[k][1] - y) ** 2)
        way = self.ways[i]
        dx, dy = x - self.points[i][0], y - self.points[i][1]
        return i, -dx * math.sin(way) + dy * math.cos(way)

    def ahead(self, index, metres):
        return self.points[int(index + metres) % len(self.points)]


def turn(angle):
    """The same angle between -pi and pi."""
    return (angle + math.pi) % math.tau - math.pi


@dataclass
class Controls:
    steer: float = 0.0   # -1 right, 1 left
    push: float = 0.0
    brake: float = 0.0

    def clean(self):
        return Controls(*(clamp(float(v), low, 1.0) if math.isfinite(v) else 0.0 for v, low in ((self.steer, -1.0), (self.push, 0.0), (self.brake, 0.0))))


class World:
    """One car on one track. Only `step` changes it."""

    def __init__(self, track, laps=1):
        self.track, self.laps = track, laps
        self.reset()

    def reset(self, index=0, side=0.0, tilt=0.0):
        """Put the car on the road. `index` is a place on the middle line, `side` metres to the left of it."""
        t = self.track
        way = t.ways[index]
        self.x, self.y = t.points[index][0] - side * math.sin(way), t.points[index][1] + side * math.cos(way)
        self.way, self.speed, self.steps = way + tilt, 0.0, 0
        self.index, self.side = t.nearest(self.x, self.y)
        self.start, self.gate, self.lap, self.driven = index, 1, 0, 0.0
        self.crashed, self.done = False, False
        return self

    @property
    def time(self):
        return self.steps * STEP

    def gates(self):
        """The places that must be passed in this order. The last one is the start again."""
        n = len(self.track.points)
        return [(self.start + round(k * n / GATES)) % n for k in range(GATES)]

    def corners(self):
        c, s = math.cos(self.way), math.sin(self.way)
        return [(self.x + a * LONG / 2 * c - b * WIDE / 2 * s, self.y + a * LONG / 2 * s + b * WIDE / 2 * c) for a, b in ((1, 1), (1, -1), (-1, -1), (-1, 1))]

    def step(self, controls):
        """One sixtieth of a second."""
        if self.crashed or self.done:
            return self
        c = controls.clean()
        self.speed = max(0.0, self.speed + (c.push * PUSH - c.brake * BRAKE - DRAG * self.speed ** 2 - (ROLL if self.speed > 0 else 0)) * STEP)
        rate = self.speed * math.tan(c.steer * TURN) / WHEELBASE
        if self.speed and abs(rate) * self.speed > GRIP:  # faster than the tyres can hold
            rate = math.copysign(GRIP / self.speed, rate)
        self.way = turn(self.way + rate * STEP)
        self.x += self.speed * math.cos(self.way) * STEP
        self.y += self.speed * math.sin(self.way) * STEP
        self.steps += 1
        before = self.index
        self.index, self.side = self.track.nearest(self.x, self.y, before)
        self.crashed = any(abs(self.track.nearest(x, y, self.index)[1]) > self.track.half for x, y in self.corners())  # first, so that a crash on the line is no lap
        self._count(before)
        return self

    def _count(self, before):
        """Passed the next checkpoint, forwards? Another one, or one from behind, does not count."""
        n = len(self.track.points)
        moved = (self.index - before + n // 2) % n - n // 2
        self.driven += moved
        if moved <= 0 or self.crashed:
            return
        gate = self.gates()[self.gate % GATES]
        if (gate - before - 1) % n < moved:
            if self.gate == GATES:
                self.gate, self.lap = 1, self.lap + 1
                self.done = self.lap >= self.laps
            else:
                self.gate += 1

    def state(self):
        """A short name for exactly this moment, to compare two drives."""
        said = json.dumps([self.steps, self.x.hex(), self.y.hex(), self.way.hex(), self.speed.hex(), self.gate, self.lap, self.crashed])
        return hashlib.sha256(said.encode()).hexdigest()[:16]


class Clock:
    """Turns the uneven time between two pictures into whole steps."""

    def __init__(self, most=0.25):
        self.rest, self.most = 0.0, most

    def steps(self, seconds):
        self.rest += clamp(seconds, 0.0, self.most)  # after a long pause the car does not jump
        count = int(self.rest / STEP + 1e-9)
        self.rest -= count * STEP
        return count


LONGEST = 60 * 60 * 60  # steps in a replay: one hour


class Replay:
    """A drive as seed, start and controls. It is played again by driving it again."""

    def __init__(self, seed, start=(0, 0.0, 0.0), laps=1):
        self.seed, self.start, self.laps, self.moves = seed, tuple(start), laps, []

    def add(self, controls):
        c = controls.clean()
        move = [c.steer, c.push, c.brake]
        if self.moves and self.moves[-1][1] == move:
            self.moves[-1][0] += 1
        else:
            self.moves.append([1, move])

    def save(self, path, end):
        with open(path, "w", encoding="utf-8") as file:
            json.dump({"physics": VERSION, "seed": self.seed, "start": self.start, "laps": self.laps, "end": end, "moves": self.moves}, file)

    @classmethod
    def load(cls, path):
        """(the replay, how it ended when it was saved)"""
        with open(path, encoding="utf-8") as file:
            kept = json.load(file)
        if not isinstance(kept, dict) or kept.get("physics") != VERSION:
            raise ValueError("This replay belongs to another version of the car.")
        one = cls(kept["seed"], kept["start"], kept["laps"])
        one.moves = [[n, list(move)] for n, move in kept["moves"]]
        one.check()
        return one, str(kept["end"])

    def part(self, steps):
        """The first `steps` steps of this drive."""
        one = Replay(self.seed, self.start, self.laps)
        for count, move in self.moves:
            if steps > 0:
                one.moves.append([min(count, steps), move])
                steps -= count
        return one

    def check(self):
        """A file of somebody else can say anything, so all of it is looked at before the drive begins."""
        number = lambda v, most: type(v) in (int, float) and abs(v) <= most  # not true for nan
        whole = lambda v, low, high: type(v) is int and low <= v <= high
        good = (whole(self.seed, 0, 999_999_999) and whole(self.laps, 1, 100) and len(self.start) == 3 and whole(self.start[0], 0, len(Track(self.seed).points) - 1) and number(self.start[1], 50) and number(self.start[2], 7)
                and all(whole(n, 1, LONGEST) and len(move) == 3 and all(number(v, 1) for v in move) for n, move in self.moves) and sum(n for n, _ in self.moves) <= LONGEST)
        if not good:
            raise ValueError("Its numbers do not describe a drive.")

    def play(self):
        """Every moment of the drive, one after another."""
        world = World(Track(self.seed), self.laps).reset(*self.start)
        yield world
        for count, move in self.moves:
            for _ in range(count):
                yield world.step(Controls(*move))
