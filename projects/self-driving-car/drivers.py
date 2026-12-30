"""Drivers. Each one has `drive(...)` and returns Controls.

The scripted driver and the random one get the whole world. A driver that uses the camera gets a `Sight` and nothing else.
"""

import math
import random
from dataclasses import dataclass

from sim import GRIP, Controls, clamp, turn


@dataclass(frozen=True)
class Sight:
    """All that a camera driver may know: the picture and its own speed."""
    picture: object
    speed: float


class Scripted:
    """Knows the road. It aims at a point ahead and slows down for bends."""

    def __init__(self, most=16.0):
        self.most = most

    def drive(self, world):
        t, look = world.track, 5.0 + world.speed * 0.45
        x, y = t.ahead(world.index, look)
        angle = turn(math.atan2(y - world.y, x - world.x) - world.way)
        steer = math.atan2(2 * 2.5 * math.sin(angle), look) / 0.55
        n = len(t.points)
        wanted = self.most
        for far in range(0, 36, 4):  # the tightest bend ahead that must be slowed for
            bend = abs(turn(t.ways[(world.index + far + 4) % n] - t.ways[(world.index + far) % n])) / 4
            wanted = min(wanted, math.sqrt((GRIP * 0.45 / max(bend, 1e-3)) + 2 * 5 * far))
        more = wanted - world.speed
        return Controls(clamp(steer, -1, 1), clamp(more * 0.6, 0, 1), clamp(-more * 0.5, 0, 1))


class Random:
    """Presses something for a while. It is the lowest bar to compare with."""

    def __init__(self, seed=0):
        self.dice, self.left, self.now = random.Random(seed), 0, Controls()

    def drive(self, world):
        if not self.left:
            self.left, self.now = self.dice.randint(10, 60), Controls(self.dice.uniform(-1, 1), self.dice.uniform(0, 1), self.dice.random() * (self.dice.random() < 0.2))
        self.left -= 1
        return self.now


class Looking:
    """Drives by the picture alone. It finds the road in it and steers to its middle."""

    def __init__(self, camera, half, most=9.0):
        self.camera, self.half, self.most, self.steer = camera, half, most, 0.0

    def drive(self, sight):
        from camera import find_road
        road = find_road(sight.picture, self.camera, self.half)
        if not road:  # nothing that looks like a road: slow down and keep the wheel as it is
            return Controls(self.steer, 0, 0.6)
        look = 4.5 + sight.speed * 0.45
        front, left = min(road, key=lambda r: abs(r[0] - look))
        self.steer = clamp(math.atan2(2 * 2.5 * left, front * front + left * left) / 0.55, -1, 1)
        far_front, far_left = road[-1]
        bend = abs(2 * far_left / (far_front ** 2 + far_left ** 2))
        more = clamp(math.sqrt(GRIP * 0.35 / max(bend, 1e-3)), 4.0, self.most) - sight.speed
        return Controls(self.steer, clamp(more * 0.6, 0, 1), clamp(-more * 0.5, 0, 1))


def lap(world, driver, seconds=180, every=1, see=None):
    """Drive until the lap is done, the car crashes or the time is over. A camera driver decides every few steps."""
    move = Controls()
    while not (world.crashed or world.done) and world.time < seconds:
        if world.steps % every == 0:
            move = driver.drive(see(world) if see else world)
        world.step(move)
    return world
