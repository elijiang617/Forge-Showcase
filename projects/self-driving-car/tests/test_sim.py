import json, math, pathlib, random, tempfile, unittest

from drivers import Random, Scripted, lap
from sim import *
from sim import BRAKE, GATES, GRIP, LONG, PUSH, STEP, WHEELBASE, WIDE, clamp, turn


class Roads(unittest.TestCase):
    def test_the_same_seed_is_the_same_road(self): self.assertEqual(Track(7).points, Track(7).points); self.assertNotEqual(Track(7).points, Track(8).points)

    def test_many_roads_are_drivable(self):
        for seed in range(150):
            t = Track(seed); n = len(t.points)
            with self.subTest(seed):
                self.assertGreater(t.length, 200); self.assertTrue(all(0.5 < math.dist(t.points[i], t.points[(i + 1) % n]) < 1.6 for i in range(n)))
                self.assertTrue(all(math.dist(t.points[i], t.points[j]) > t.width for i in range(0, n, 5) for j in range(0, n, 5) if min((i - j) % n, (j - i) % n) > 30))

    def test_left_and_right_of_the_middle(self):
        t = Track(2); i = 40
        for side in (-3.0, 0.0, 2.5): w = World(t).reset(i, side); self.assertAlmostEqual(w.side, side, places=1); self.assertAlmostEqual(w.index, i, delta=1)


class Straight:
    """A road without an end or a bend, to look at the car alone."""
    width, half, seed, length = 40.0, 20.0, 0, 4000.0
    points = [(float(i), 0.0) for i in range(4000)]; ways = [0.0] * 4000
    nearest = Track.nearest; ahead = Track.ahead


class Physics(unittest.TestCase):
    def drive(self, seconds, *controls, world=None):
        w = world or World(Straight())
        for _ in range(round(seconds / STEP)): w.step(Controls(*controls))
        return w

    def test_push_drag_and_brake(self):
        w = self.drive(1, 0, 1); self.assertAlmostEqual(w.speed, PUSH, delta=0.6); top = self.drive(60, 0, 1, world=w).speed; self.assertAlmostEqual(self.drive(5, 0, 1, world=w).speed, top, places=2); self.assertAlmostEqual(top, math.sqrt((PUSH - 0.25) / 0.012), places=1)
        rolling = self.drive(3, world=w).speed; self.assertLess(rolling, top); self.drive(10, 0, 0, 1, world=w); self.assertEqual(w.speed, 0); x = w.x; self.drive(2, 1, 0, 1, world=w); self.assertEqual(w.x, x)  # it never rolls backwards

    def test_brake_distance(self):
        w = World(Straight()); w.speed = 20.0; x = w.x; self.drive(5, 0, 0, 1, world=w); hold = BRAKE + 0.25; self.assertAlmostEqual(w.x - x, math.log((hold + 0.012 * 400) / hold) / 0.024, delta=0.4)  # brake, wheels and air together

    def test_steering(self):
        w = World(Straight()); w.speed = 5.0; w.step(Controls(1)); self.assertGreater(w.way, 0); w.reset(); w.speed = 5.0; w.step(Controls(-1)); self.assertLess(w.way, 0); w.reset(); w.step(Controls(1)); self.assertEqual(w.way, 0)  # a standing car does not turn

    def test_a_fast_car_cannot_turn_as_tightly(self):
        def way(speed): w = World(Straight()); w.speed = speed; w.step(Controls(1)); return w.way / STEP
        self.assertLess(way(20.0), way(6.0)); self.assertLessEqual(way(20.0) * 20.0, GRIP + 0.1)

    def test_wrong_controls_do_no_harm(self):
        w = World(Straight()); w.speed = 5
        for bad in (float("nan"), float("inf"), -float("inf"), 99, -99): w.step(Controls(bad, bad, bad)); self.assertTrue(all(map(math.isfinite, (w.x, w.y, w.way, w.speed))))
        self.assertEqual((clamp(float("nan"), -1, 1), Controls(9, -9, 9).clean()), (-1, Controls(1, 0, 1)))

    def test_the_picture_rate_does_not_change_the_drive(self):
        ends = set()
        for rate in (17, 30, 60, 144, 1000):
            w, clock, n = World(Track(5)), Clock(), 0
            while n < 600:
                for _ in range(clock.steps(1 / rate)):
                    if n < 600: w.step(Controls(0.02, 0.4)); n += 1
            ends.add(w.state())
        self.assertEqual(len(ends), 1)
        c = Clock(); self.assertEqual((c.steps(3600), c.steps(-5), c.steps(float("nan"))), (15, 0, 0))  # a long sleep is not caught up
        c = Clock(); self.assertEqual(sum(c.steps(0.001) for _ in range(1000)), 60)


class Road(unittest.TestCase):
    def test_the_edge_of_the_road(self):
        t = Track(4); room = t.half - WIDE / 2
        self.assertFalse(World(t).reset(30, room - 0.4).step(Controls()).crashed); self.assertTrue(World(t).reset(30, room + 0.4).step(Controls()).crashed); self.assertTrue(World(t).reset(30, -room - 0.4).step(Controls()).crashed)
        self.assertTrue(World(t).reset(30, 3.0, math.pi / 2).step(Controls()).crashed)  # only the nose is over the edge

    def test_a_crash_on_the_line_is_no_lap(self):
        """Found by the second review of Codex: both happened in one step, and the exam counted a finished lap."""
        t, together = Track(4), 0
        for k in range(200):
            w = World(t).reset(0); w.x, w.y = t.points[-2]; w.way = t.ways[-2] + 0.35; w.index = len(t.points) - 2; w.gate = GATES; side = t.half - 2.6 + k / 100; w.x -= side * math.sin(t.ways[-2]); w.y += side * math.cos(t.ways[-2]); w.speed = 25.0
            while not (w.crashed or w.done): w.step(Controls())
            self.assertNotEqual(w.crashed, w.done); self.assertEqual(w.lap, int(w.done)); together += w.crashed and w.index == 0
        self.assertGreater(together, 0)

    def test_nothing_happens_after_a_crash(self): w = World(Track(4)).reset(30, 4.4).step(Controls()); s = w.state(); w.step(Controls(1, 1)); self.assertEqual(w.state(), s)

    def test_a_lap_passes_every_gate_once_and_in_order(self):
        w, seen = World(Track(3)), []
        d = Scripted()
        while not w.done:
            before = w.gate, w.lap; w.step(d.drive(w)); self.assertFalse(w.crashed)
            if (w.gate, w.lap) != before: seen.append(before[0])
        self.assertEqual(seen, list(range(1, GATES + 1))); self.assertAlmostEqual(w.driven, len(w.track.points), delta=3)

    def test_a_gate_from_behind_or_out_of_order_does_not_count(self):
        t = Track(3); w = World(t); gates = w.gates(); w.reset(0, 0, math.pi)  # the wrong way round
        d = Scripted(6)
        for _ in range(1500):
            if w.crashed: break
            i = (w.index - 6) % len(t.points); x, y = t.points[i]; a = turn(math.atan2(y - w.y, x - w.x) - w.way); w.step(Controls(clamp(a * 2, -1, 1), 0.3 if w.speed < 6 else 0))
        self.assertLess(w.driven, -40); self.assertEqual((w.gate, w.lap), (1, 0))
        w.reset(); w.x, w.y = t.points[gates[5] - 1]; w.way = t.ways[gates[5] - 1]; w.index = gates[5] - 1; w.speed = 10
        for _ in range(30): w.step(Controls())
        self.assertEqual(w.gate, 1)  # put down before the sixth gate: it does not count, because the first one is missing

    def test_reset(self): w = World(Track(3)); s = w.state(); lap(w, Scripted(), 5); self.assertNotEqual(w.state(), s); w.reset(); self.assertEqual(w.state(), s)

    def test_two_laps(self): w = lap(World(Track(6), laps=2), Scripted(), 200); self.assertEqual((w.done, w.lap), (True, 2))

    def test_scripted_and_random_on_many_roads(self):
        self.assertEqual([s for s in range(25) if not lap(World(Track(s)), Scripted()).done], []); self.assertEqual([s for s in range(10) if lap(World(Track(s)), Random(s)).done], [])


class Replays(unittest.TestCase):
    def test_a_replay_ends_in_the_same_place(self):
        with tempfile.TemporaryDirectory() as temp:
            for seed, driver in ((3, Scripted()), (4, Random(1))):
                w, r = World(Track(seed)), Replay(seed)
                for _ in range(900): c = driver.drive(w); r.add(c); w.step(c)
                path = pathlib.Path(temp) / "r.json"; r.save(path, w.state()); back, end = Replay.load(path); last = None
                for last in back.play(): pass
                with self.subTest(seed): self.assertEqual((last.state(), end), (w.state(), w.state()))

    def test_a_part_ends_where_it_was_stopped(self):
        w, r, d = World(Track(3)), Replay(3), Scripted(); ends = [w.state()]
        for _ in range(300): c = d.drive(w); r.add(c); w.step(c); ends.append(w.state())
        for steps in (0, 1, 150, 299, 300, 999):
            with self.subTest(steps): self.assertEqual(list(r.part(steps).play())[-1].state(), ends[min(steps, 300)])

    def test_numbers_that_are_no_drive_are_refused_before_it_starts(self):
        """Found by the review of Codex: four controls in one move stopped the window later."""
        good = {"physics": VERSION, "seed": 3, "start": [0, 0.0, 0.0], "laps": 1, "end": "x", "moves": [[5, [0.0, 1, 0.0]]]}
        with tempfile.TemporaryDirectory() as temp:
            path = pathlib.Path(temp) / "r.json"; path.write_text(json.dumps(good), "utf-8"); Replay.load(path)
            for name, wrong in (("moves", [[5, [0, 1, 0, 0]]]), ("moves", [[5, [0, 1]]]), ("moves", [[5, [0, float("nan"), 0]]]), ("moves", [[5, [0, 7, 0]]]), ("moves", [[5, "abc"]]), ("moves", [[-1, [0, 1, 0]]]), ("moves", [[1.5, [0, 1, 0]]]), ("moves", [[10 ** 9, [0, 1, 0]]]), ("moves", [[200_000, [0, 1, 0]]] * 2), ("moves", 5), ("moves", [5]),
                                ("seed", "3"), ("seed", -1), ("start", [0, 0]), ("start", [99999, 0, 0]), ("start", [0, float("inf"), 0]), ("start", None), ("laps", 0), ("laps", True)):
                path.write_text(json.dumps({**good, name: wrong}), "utf-8")
                with self.subTest(name, wrong=str(wrong)[:30]), self.assertRaises((ValueError, TypeError)): Replay.load(path)

    def test_another_version_is_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            path = pathlib.Path(temp) / "r.json"
            for text in ('{"physics": 99}', "[]", "{", "{}"):
                path.write_text(text, "utf-8")
                with self.subTest(text), self.assertRaises(ValueError): Replay.load(path)
