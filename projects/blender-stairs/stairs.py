"""The shape of a staircase as plain numbers, in meters. No Blender here, so tests can check it with ordinary Python.

The stairs climb along +Y, are centered on X = 0 and stand on Z = 0.
"""

import dataclasses
import math
import re


class Fault(ValueError):
    """A size that makes no staircase. The text says what to change."""


LIMITS = {"steps": (2, 60), "rise": (0.05, 0.40), "tread": (0.10, 0.80), "width": (0.30, 6.0), "nosing": (0.0, 0.05), "slab": (0.02, 0.10)}


@dataclasses.dataclass(frozen=True)
class Stairs:
    steps: int = 14
    rise: float = 0.18     # height of one step
    tread: float = 0.28    # depth of one step
    width: float = 1.10
    nosing: float = 0.02   # how far a tread stands out over the one below
    slab: float = 0.04     # thickness of the wooden tread

    def __post_init__(self):
        for name, (low, high) in LIMITS.items():
            value = getattr(self, name)
            whole = name == "steps"
            if isinstance(value, bool) or not isinstance(value, int if whole else (int, float)) or not low <= value <= high:  # NaN fails too
                raise Fault(f"{name} must be {'a whole number ' if whole else ''}from {low} to {high}{'' if whole else ' m'}, not {value}.")
        if self.slab >= self.rise:
            raise Fault("The tread is thicker than the step is high. Make slab smaller or rise larger.")

    @classmethod
    def climb(cls, height, **more):
        """Steps that reach exactly this height, each as near to 18 cm as possible."""
        if not math.isfinite(height):
            raise Fault(f"height must be a number of meters, not {height}.")
        steps = max(2, round(height / 0.18))
        return cls(steps=steps, rise=height / steps, **more)

    @property
    def height(self):
        return self.steps * self.rise

    @property
    def length(self):
        return self.steps * self.tread

    @property
    def advice(self):
        """Common rules for comfortable stairs. They are no building code."""
        found, walk = [], 2 * self.rise + self.tread
        if not 0.59 <= walk <= 0.66:
            found.append(f"Twice the rise plus the tread is {walk * 100:.0f} cm. 59 to 66 cm is comfortable to walk.")
        if self.rise > 0.20:
            found.append("Steps over 20 cm are steep.")
        return found


def color(text):
    """'#c08040' as the three numbers that Blender uses for light. They are not the ones of a screen."""
    if not isinstance(text, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", text):
        raise Fault(f"A color is written like #c08040, not {text}.")
    parts = [int(text[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(round(p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4, 5) for p in parts)


# name: (usual value, lowest, highest, what it means)
LOOK = {"rough": (0.42, 0.0, 1.0, "treads: 0 is shiny, 1 is dull"), "grain": (0.55, 0.0, 1.0, "treads: how strong the wood grain is. 0 is one plain color"),
        "lens": (50.0, 15.0, 200.0, "camera: millimeters. Less shows more around the stairs"), "turn": (0.0, -180.0, 180.0, "camera: degrees around the stairs"), "distance": (1.0, 0.4, 5.0, "camera: 2 is twice as far away"),
        "light": (1.0, 0.0, 20.0, "lamps: 2 is twice as bright"), "light_turn": (0.0, -180.0, 180.0, "lamps: degrees around the stairs"), "sky": (0.55, 0.0, 10.0, "light from all sides")}


@dataclasses.dataclass(frozen=True)
class Look:
    """Colors, camera and light. It changes no size."""
    treads: tuple = (0.52, 0.30, 0.14)
    body: tuple = (0.50, 0.50, 0.48)
    floor: tuple = (0.70, 0.71, 0.70)
    rough: float = LOOK["rough"][0]
    grain: float = LOOK["grain"][0]
    lens: float = LOOK["lens"][0]
    turn: float = LOOK["turn"][0]
    distance: float = LOOK["distance"][0]
    light: float = LOOK["light"][0]
    light_turn: float = LOOK["light_turn"][0]
    sky: float = LOOK["sky"][0]

    def __post_init__(self):
        for name, (_, low, high, _) in LOOK.items():
            if not low <= getattr(self, name) <= high:  # NaN fails too
                raise Fault(f"{name.replace('_', '-')} must be from {low:g} to {high:g}, not {getattr(self, name)}.")


def around(x, y, degrees):
    """The place (x, y) after a turn around the middle, seen from above against the clock."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return x * c - y * s, x * s + y * c


def box(x0, x1, y0, y1, z0, z1):
    """Eight corners and six faces that all look outwards."""
    points = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    return points, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]


def body(s):
    """The solid under the treads: one closed shape with a stepped side."""
    side = [(0.0, 0.0)]
    for i in range(s.steps):
        side += [(i * s.tread, (i + 1) * s.rise - s.slab), ((i + 1) * s.tread, (i + 1) * s.rise - s.slab)]
    side.append((s.length, 0.0))
    n, half = len(side), s.width / 2
    points = [(-half, y, z) for y, z in side] + [(half, y, z) for y, z in side]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    return points, faces


def treads(s):
    """One slab for each step. The nosing stands out to the front and to both sides."""
    half = s.width / 2 + s.nosing
    return [box(-half, half, i * s.tread - s.nosing, (i + 1) * s.tread, (i + 1) * s.rise - s.slab, (i + 1) * s.rise) for i in range(s.steps)]


def volume(points, faces):
    """Volume inside a closed shape. Positive only if every face looks outwards."""
    total = 0.0
    for face in faces:
        a = points[face[0]]
        for i, j in zip(face[1:], face[2:]):
            b, c = points[i], points[j]
            total += a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])
    return total / 6


def open_edges(faces):
    """Edges that do not belong to exactly two faces running in opposite directions. Empty for a watertight shape."""
    seen = {}
    for face in faces:
        for a, b in zip(face, face[1:] + face[:1]):
            seen[a, b] = seen.get((a, b), 0) + 1
    return [e for e, n in seen.items() if n != 1 or seen.get((e[1], e[0])) != 1]
