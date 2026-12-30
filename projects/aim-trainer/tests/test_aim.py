import math, random, unittest

import aim


def play(mode, level="Normal", fps=60, seconds=5.0, pointer=None, seed=1):
    r = aim.Round(mode, level, random.Random(seed), seconds)
    places = []
    for _ in range(round(seconds * fps)):
        r.advance(1 / fps, pointer(r) if pointer else None)
        places.append((r.x, r.y))
    return r, places


class Clicking(unittest.TestCase):
    def test_every_hit_moves_the_target_away(self):
        for level in aim.LEVELS:
            r = aim.Round(aim.CLICK, level, random.Random(3))
            for n in range(500):
                old = r.x, r.y
                self.assertTrue(r.click(*old))
                self.assertGreaterEqual(math.dist(old, (r.x, r.y)), 160)
                self.assertFalse(r.covers(*old))
            self.assertEqual((r.hits, r.misses, r.accuracy), (500, 0, 1.0))

    def test_a_second_click_on_the_same_spot_is_a_miss(self):
        r = aim.Round(aim.CLICK, "Easy", random.Random(3))
        spot = r.x, r.y
        self.assertEqual([r.click(*spot), r.click(*spot)], [True, False])
        self.assertEqual((r.hits, r.misses, r.accuracy), (1, 1, 0.5))

    def test_the_edge_belongs_to_the_target_and_nothing_beyond(self):
        r = aim.Round(aim.CLICK, "Normal", random.Random(3))
        r.x, r.y = 300, 300
        self.assertTrue(r.covers(330, 300))
        self.assertFalse(r.covers(330.01, 300))
        self.assertFalse(r.covers(300 + 22, 300 + 22))  # the corner of the square around it
        self.assertIs(r.click(330.01, 300), False); self.assertIs(r.click(330, 300), True); self.assertEqual((r.hits, r.misses), (1, 1))

    def test_clicks_outside_the_field_do_not_count(self):
        r = aim.Round(aim.CLICK, "Normal", random.Random(3))
        for spot in ((-1, 300), (aim.WIDTH, 300), (10, aim.TOP - 1), (10, aim.HEIGHT)):
            self.assertIsNone(r.click(*spot))
        self.assertIsNone(r.accuracy)
        r.x, r.y = 480, 300
        for spot in ((0, aim.TOP), (aim.WIDTH - 1, aim.TOP), (0, aim.HEIGHT - 1), (aim.WIDTH - 1, aim.HEIGHT - 1)): self.assertIs(r.click(*spot), False)  # the last points inside do
        self.assertEqual(r.misses, 4)

    def test_targets_are_always_wholly_inside(self):
        for level, (radius, *_ ) in aim.LEVELS.items():
            r = aim.Round(aim.CLICK, level, random.Random(8))
            for _ in range(2000):
                self.assertTrue(radius <= r.x <= aim.WIDTH - radius and aim.TOP + radius <= r.y <= aim.HEIGHT - radius)
                r.click(r.x, r.y)

    def test_an_old_target_moves_on_and_is_counted(self):
        r = aim.Round(aim.CLICK, "Hard", random.Random(5), 10)
        old = r.x, r.y
        r.advance(1.39); self.assertEqual((r.x, r.y), old)
        r.advance(0.02); self.assertNotEqual((r.x, r.y), old)
        r.advance(60)
        self.assertEqual(r.late, 7)  # 10 / 1.4
        easy = aim.Round(aim.CLICK, "Easy", random.Random(5), 10); easy.advance(9); self.assertEqual(easy.late, 0)

    def test_the_same_moment_with_every_number_of_frames(self):
        """Found by the second review of Codex: 250 times 0.01 is a little less than 2.5, and the target stayed for one more frame."""
        for level, life in (("Normal", 2.5), ("Hard", 1.4)):
            for frames in (1, 3, 7, 60, 100, 250, 333, 1000):
                with self.subTest(level=level, frames=frames):
                    r = aim.Round(aim.CLICK, level, random.Random(5)); old = r.x, r.y
                    for _ in range(frames - 1): r.advance(life / frames)
                    self.assertEqual((r.late, r.x, r.y), (0, *old) if frames > 1 else (0, *old)); r.advance(life / frames); self.assertEqual(r.late, 1)

    def test_faster_hits_are_worth_more(self):
        fast, slow = (aim.Round(aim.CLICK, "Easy", random.Random(5)) for _ in range(2))
        fast.advance(0.2); slow.advance(1.5)
        fast.click(fast.x, fast.y); slow.click(slow.x, slow.y)
        self.assertGreater(fast.score, slow.score)

    def test_nothing_counts_after_the_end(self):
        r = aim.Round(aim.CLICK, "Easy", random.Random(5), 1)
        r.advance(1)
        self.assertTrue(r.over)
        self.assertIsNone(r.click(r.x, r.y))
        r.advance(5)
        self.assertEqual((r.time, r.left, r.hits), (1, 0, 0))


class Tracking(unittest.TestCase):
    def test_the_target_really_moves_and_stays_inside(self):
        for level, (radius, *_ ) in aim.LEVELS.items():
            for seed in range(20):
                r, places = play(aim.TRACK, level, seconds=30, seed=seed)
                self.assertGreater(len({(round(x), round(y)) for x, y in places}), 1000)
                self.assertTrue(all(math.dist(a, b) > 0 for a, b in zip(places, places[1:])))
                self.assertTrue(all(radius <= x <= aim.WIDTH - radius and aim.TOP + radius <= y <= aim.HEIGHT - radius for x, y in places))

    def test_no_jumps(self):
        _, places = play(aim.TRACK, "Hard", seconds=30)
        self.assertLess(max(math.dist(a, b) for a, b in zip(places, places[1:])), 25)

    def test_the_same_at_30_60_and_240_frames(self):
        ends = [play(aim.TRACK, fps=fps, pointer=lambda r: (480, 330)) for fps in (30, 60, 240)]
        for r, places in ends:
            self.assertAlmostEqual(r.x, ends[0][0].x, 6)
            self.assertAlmostEqual(r.on_target, ends[0][0].on_target, delta=0.03)

    def test_following_it_scores_and_staying_away_does_not(self):
        self.assertGreater(play(aim.TRACK, pointer=lambda r: (r.x, r.y))[0].accuracy, 0.99)
        self.assertEqual(play(aim.TRACK, pointer=lambda r: (0, 0))[0].score, 0)
        self.assertEqual(play(aim.TRACK)[0].score, 0)

    def test_a_click_means_nothing_here(self):
        r = aim.Round(aim.TRACK, "Easy", random.Random(1))
        self.assertIsNone(r.click(r.x, r.y))
        self.assertEqual(r.misses, 0)

    def test_harder_is_faster_and_smaller(self):
        def speed(level):
            _, places = play(aim.TRACK, level, seconds=20)
            return sum(math.dist(a, b) for a, b in zip(places, places[1:]))

        self.assertTrue(speed("Easy") < speed("Normal") < speed("Hard"))


class Rules(unittest.TestCase):
    def test_unknown_choices_are_refused(self):
        for bad in (("Throw", "Easy"), (aim.CLICK, "Huge")):
            self.assertRaises(ValueError, aim.Round, *bad)

    def test_no_time_no_accuracy(self):
        self.assertIsNone(aim.Round(aim.TRACK).accuracy)
