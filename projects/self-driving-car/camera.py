"""What the car sees: a small picture of the road, drawn from the position of the car. Also reads the road back out of such a picture.

`Camera.look` may know where the car is, because it draws the world. `find_road` gets only the picture.
"""

import math

import numpy as np

from sim import LONG

HIGH, WIDE = 40, 64            # pixels
UP, DOWN, ANGLE = 1.4, math.radians(14), math.radians(95)  # height over the road, tilt, and how wide it sees
CELL = 0.25                    # size of one field of the map in metres
GRASS, ROAD, LINE, MIDDLE = range(4)
COLORS = np.array([[62, 118, 54], [92, 92, 98], [236, 236, 230], [214, 178, 60]], np.float32)
LINE_WIDE = 0.35


class Map:
    """The track painted on a grid, once for each track."""

    def __init__(self, track):
        points = np.array(track.points)
        room = track.half + 40
        self.low = points.min(0) - room
        shape = np.ceil((points.max(0) + room - self.low) / CELL).astype(int)
        far = np.full(shape, 1e9, np.float32)
        near = np.zeros(shape, np.int32)
        reach = int((track.half + 1.5) / CELL)
        for i, p in enumerate(points):
            cx, cy = ((p - self.low) / CELL).astype(int)
            box = (slice(cx - reach, cx + reach + 1), slice(cy - reach, cy + reach + 1))
            gx, gy = np.meshgrid(np.arange(cx - reach, cx + reach + 1), np.arange(cy - reach, cy + reach + 1), indexing="ij")
            d = np.hypot((gx + 0.5) * CELL + self.low[0] - p[0], (gy + 0.5) * CELL + self.low[1] - p[1])
            closer = d < far[box]
            far[box] = np.where(closer, d, far[box])
            near[box] = np.where(closer, i, near[box])
        kind = np.where(far <= track.half, ROAD, GRASS)
        kind[(far <= track.half) & (far > track.half - LINE_WIDE)] = LINE
        kind[(far < 0.15) & (near % 8 < 4)] = MIDDLE
        self.kind = kind.astype(np.uint8)
        dice = np.random.default_rng(12345)
        self.shade = dice.normal(0, 7, shape).astype(np.float32)  # grass and road are never one flat color


class Camera:
    def __init__(self, high=HIGH, wide=WIDE):
        self.high, self.wide = high, wide
        focus = wide / 2 / math.tan(ANGLE / 2)
        rows, columns = np.meshgrid(np.arange(high) + 0.5, np.arange(wide) + 0.5, indexing="ij")
        right, down = (columns - wide / 2) / focus, (rows - high * 0.35) / focus
        forward = math.cos(DOWN) - down * math.sin(DOWN)
        falls = math.sin(DOWN) + down * math.cos(DOWN)
        self.ground = falls > 0.03
        scale = np.where(self.ground, UP / np.where(self.ground, falls, 1), 0)
        self.front, self.left = scale * forward, -scale * right  # each pixel as a place in front of the car
        self.ground &= self.front < 70
        self.sky = np.linspace(150, 205, high)[:, None, None] * np.array([0.82, 0.93, 1.05])

    def look(self, world, ground, light=1.0, grain=0.0, dice=None):
        """A picture as (high, wide, 3) bytes. `ground` is the Map of the track."""
        c, s = math.cos(world.way), math.sin(world.way)
        front = self.front + LONG / 2
        x = world.x + front * c - self.left * s
        y = world.y + front * s + self.left * c
        i, j = ((x - ground.low[0]) / CELL).astype(int), ((y - ground.low[1]) / CELL).astype(int)
        inside = self.ground & (i >= 0) & (j >= 0) & (i < ground.kind.shape[0]) & (j < ground.kind.shape[1])
        i, j = np.where(inside, i, 0), np.where(inside, j, 0)
        kind = np.where(inside, ground.kind[i, j], GRASS)
        picture = COLORS[kind] + ground.shade[i, j][..., None]
        picture = np.where(self.ground[..., None], picture, self.sky) * light
        if grain:
            picture = picture + (dice or np.random.default_rng(0)).normal(0, grain, picture.shape[:2])[..., None]
        return np.clip(picture, 0, 255).astype(np.uint8)

    def row_at(self, metres):
        """The row of the picture that shows the road so far ahead."""
        middle = self.front[:, self.wide // 2]
        return int(np.argmin(np.where(self.ground[:, self.wide // 2], np.abs(middle - metres), 1e9)))


def small(picture):
    """The picture as a policy gets it: gray, half the size, without the sky."""
    gray = picture.astype(np.float32) @ np.array([0.3, 0.59, 0.11], np.float32)
    h, w = gray.shape[0] // 2, gray.shape[1] // 2
    return gray[: h * 2, : w * 2].reshape(h, 2, w, 2).mean((1, 3)).astype(np.uint8)[4:]


def is_road(picture):
    """Which pixels are road, lines included. Grass is the only thing that is clearly green."""
    p = picture.astype(np.float32)
    red, green, blue = p[..., 0], p[..., 1], p[..., 2]
    return green < 1.18 * np.maximum(np.maximum(red, blue), 1)


def find_road(picture, camera, half, distances=(4, 6, 8, 11, 14)):
    """[(metres ahead, metres from the car to the middle of the road, left is positive)], read from the picture alone."""
    road, found, last = is_road(picture), [], camera.wide / 2
    for metres in distances:
        row = camera.row_at(metres)
        band = road[max(0, row - 1): row + 2].mean(0) > 0.5
        edges = np.flatnonzero(np.diff(np.concatenate([[0], band.astype(int), [0]])))
        runs = [(a, b) for a, b in zip(edges[::2], edges[1::2]) if b - a >= 3]
        if not runs:
            continue
        a, b = min(runs, key=lambda r: max(r[0] - last, last - r[1], 0) - 0.01 * (r[1] - r[0]))
        left = camera.left[row]
        step = (left[0] - left[-1]) / (camera.wide - 1)  # metres for each pixel in this row
        edge = lambda column: left[0] + step / 2 - column * step
        if a > 0 and b < camera.wide:
            middle = (edge(a) + edge(b)) / 2
        elif a > 0:                      # only the left edge is in the picture
            middle = edge(a) - half
        elif b < camera.wide:
            middle = edge(b) + half
        else:
            middle = 0.0                 # road everywhere: no edge to measure from
        last = camera.wide / 2 - middle / step
        found.append((float(camera.front[row, 0] + LONG / 2), float(middle)))
    return found


def true_road(world, metres):
    """Where the middle of the road really is, so many metres in front of the car. Only for comparing."""
    t, best = world.track, None
    c, s = math.cos(world.way), math.sin(world.way)
    for k in range(-3, 45):
        x, y = t.points[(world.index + k) % len(t.points)]
        dx, dy = x - world.x, y - world.y
        front, left = dx * c + dy * s, -dx * s + dy * c
        if front > 0 and (best is None or abs(front - metres) < best[0]):
            best = (abs(front - metres), left)
    return best[1] if best and best[0] < 1.5 else None
