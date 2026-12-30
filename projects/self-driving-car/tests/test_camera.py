import dataclasses, math, random, unittest

import numpy as np

from camera import *
from camera import find_road, small, true_road
from drivers import Looking, Scripted, Sight, lap
from sim import Track, World


class Pictures(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.camera = Camera(); cls.roads = [(t, Map(t)) for t in map(Track, range(6))]

    def test_the_same_place_is_the_same_picture(self):
        t, m = self.roads[0]; a, b = (self.camera.look(World(t).reset(9, 1), m) for _ in range(2)); self.assertTrue((a == b).all()); self.assertEqual((a.shape, a.dtype), ((40, 64, 3), np.uint8)); self.assertFalse((a == self.camera.look(World(t).reset(9, -1), m)).all())

    def test_what_is_left_is_left(self):
        t, m = self.roads[1]
        for side in (-2.0, 2.0): road = find_road(self.camera.look(World(t).reset(5, side), m), self.camera, t.half); self.assertLess(road[0][1] * side, 0)  # a car on the left sees the middle on its right

    def errors(self, **how):
        dice, off = random.Random(1), {}
        for t, m in self.roads:
            for _ in range(60):
                w = World(t).reset(dice.randrange(len(t.points)), dice.uniform(-2, 2), dice.uniform(-0.2, 0.2))
                for metres, left in find_road(self.camera.look(w, m, **how), self.camera, t.half):
                    real = true_road(w, metres)
                    if real is not None: off.setdefault(round(metres), []).append(abs(left - real))
        return {k: float(np.mean(v)) for k, v in off.items()}

    def test_the_road_in_the_picture_is_where_it_really_is(self):
        off = self.errors(); near = min(off); self.assertLess(off[near], 0.25); self.assertLess(max(off.values()), 1.2); self.assertLess(off[near], off[max(off)])

    def test_dim_bright_and_grainy_pictures(self):
        for how in ({"light": 0.5}, {"light": 1.3}, {"grain": 12.0, "dice": np.random.default_rng(3)}):
            with self.subTest(how): self.assertLess(min(self.errors(**how).values()), 0.6)

    def test_pictures_without_a_road(self):
        for name, picture in (("grass", np.full((40, 64, 3), (62, 118, 54), np.uint8)), ("black", np.zeros((40, 64, 3), np.uint8)), ("white", np.full((40, 64, 3), 255, np.uint8)), ("noise", np.random.default_rng(1).integers(0, 255, (40, 64, 3)).astype(np.uint8))):
            with self.subTest(name): c = Looking(self.camera, 4.5).drive(Sight(picture, 5.0)); self.assertTrue(all(map(math.isfinite, dataclasses.astuple(c))))
        self.assertEqual(find_road(np.full((40, 64, 3), (62, 118, 54), np.uint8), self.camera, 4.5), []); self.assertGreater(Looking(self.camera, 4.5).drive(Sight(np.full((40, 64, 3), (62, 118, 54), np.uint8), 5.0)).brake, 0)

    def test_a_camera_driver_gets_only_the_picture_and_its_speed(self):
        self.assertEqual([f.name for f in dataclasses.fields(Sight)], ["picture", "speed"])
        t, m = self.roads[2]; w = World(t).reset(50, 1); s = Sight(self.camera.look(w, m), w.speed)
        with self.assertRaises(AttributeError): Scripted().drive(s)  # the scripted driver needs the world, and a Sight has none
        with self.assertRaises(dataclasses.FrozenInstanceError): s.world = w

    def test_it_drives_whole_laps_by_the_picture(self):
        for t, m in self.roads:
            with self.subTest(t.seed): self.assertTrue(lap(World(t), Looking(self.camera, t.half), every=6, see=lambda w: Sight(self.camera.look(w, m), w.speed)).done)

    def test_the_small_picture(self): self.assertEqual(small(np.zeros((40, 64, 3), np.uint8)).shape, (16, 32))
