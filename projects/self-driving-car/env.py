"""The car as a learning task, in the form that Gymnasium knows.

Seen: the small gray picture and the car's own speed. Done: steering, and one pedal from full brake (-1) to full push (1), ten times a second.

What earns points: metres along the road that were not reached before. What costs points: a crash, standing still and jerky steering.
Going back and forth or cutting across earns nothing, because only new metres in the right order count.
"""

import gymnasium
import numpy as np
from gymnasium import spaces

from camera import Camera, Map, small
from sim import Controls, Track, World

EVERY = 6            # physics steps for each decision
CRASH, LAP, IDLE, JERK = -20.0, 50.0, -10.0, -0.05
PATIENCE = 30        # decisions almost without moving until the drive ends
LONGEST = 1500       # decisions, 150 seconds
FAST = 20.0          # speed that counts as 1.0 for the policy
TRAIN, TEST = range(0, 60), range(1000, 1020)  # the tracks for learning and for the exam. They never mix
_made = {}


def road(seed):
    """A track and its map. Each is made once."""
    if seed not in _made:
        track = Track(seed)
        _made[seed] = track, Map(track)
    return _made[seed]


class CarEnv(gymnasium.Env):
    metadata = {"render_modes": ["rgb_array"], "render_fps": 10}

    def __init__(self, tracks=TRAIN, laps=1, vary=True, render_mode=None):
        self.tracks, self.laps, self.vary, self.render_mode, self.camera = list(tracks), laps, vary, render_mode, Camera()
        self.observation_space = spaces.Dict({"picture": spaces.Box(0, 255, (16, 32), np.uint8), "speed": spaces.Box(0.0, 5.0, (1,), np.float32)})
        self.action_space = spaces.Box(-1.0, 1.0, (2,), np.float32)
        self.world = None

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        dice, wanted = self.np_random, (options or {}).get("track")
        self.track_seed = int(wanted if wanted is not None else dice.choice(self.tracks))
        track, self.ground = road(self.track_seed)
        self.light = float(dice.uniform(0.75, 1.2)) if self.vary else 1.0
        start = (int(dice.integers(len(track.points))), float(dice.uniform(-1.5, 1.5)), float(dice.uniform(-0.2, 0.2))) if self.vary else (0, 0.0, 0.0)
        self.world = World(track, self.laps).reset(*start)
        self.count, self.idle, self.last = 0, 0, 0.0
        self.first = self.best = self._far()
        return self._see(), {"track": self.track_seed}

    def _see(self):
        self.picture = self.camera.look(self.world, self.ground, self.light)
        return {"picture": small(self.picture), "speed": np.array([self.world.speed / FAST], np.float32)}

    def _far(self):
        """Metres along the road, also between two of its points. They are one metre apart."""
        w, way = self.world, self.world.track.ways[self.world.index]
        x, y = w.track.points[w.index]
        return w.driven + max(-0.6, min(0.6, (w.x - x) * float(np.cos(way)) + (w.y - y) * float(np.sin(way))))

    def step(self, action):
        action = np.nan_to_num(np.asarray(action, np.float64), nan=0.0, posinf=1.0, neginf=-1.0).clip(-1, 1)
        steer, pedal = float(action[0]), float(action[1])
        w, before = self.world, (self.world.x, self.world.y)
        move = Controls(steer, max(0.0, pedal), max(0.0, -pedal))
        for _ in range(EVERY):
            w.step(move)
        self.count += 1
        moved = float(np.hypot(w.x - before[0], w.y - before[1]))
        far = self._far()
        new = min(max(0.0, far - self.best), 1.5 * moved)  # nothing without moving. The inside of a bend is shorter than the middle of the road, so a little more than the car moved is possible
        self.best = max(self.best, far)
        reward = new + JERK * abs(steer - self.last)
        self.last = steer
        self.idle = self.idle + 1 if moved < 0.1 else 0
        stuck = self.idle >= PATIENCE
        reward += CRASH * w.crashed + LAP * w.done + IDLE * stuck
        end = "crash" if w.crashed else "lap" if w.done else "stood still" if stuck else "time" if self.count >= LONGEST else ""
        return self._see(), float(reward), bool(w.crashed or w.done or stuck), self.count >= LONGEST, {"end": end, "metres": self.best - self.first, "track": self.track_seed}

    def render(self):
        return self.picture.copy()
