import math, random, unittest

import stairs
from stairs import Fault, Stairs


class Shape(unittest.TestCase):
    def many(self):
        rng = random.Random(6)
        yield Stairs()
        for _ in range(200):
            rise = rng.uniform(0.05, 0.40)
            yield Stairs(rng.randint(2, 60), rise, rng.uniform(0.1, 0.8), rng.uniform(0.3, 6), rng.uniform(0, 0.05), rng.uniform(0.02, min(0.1, rise * 0.9)) if rise * 0.9 > 0.02 else 0.02)

    def test_every_shape_is_closed_and_looks_outwards(self):
        for s in self.many():
            for points, faces in (stairs.body(s), *stairs.treads(s)): self.assertEqual(stairs.open_edges(faces), []); self.assertGreater(stairs.volume(points, faces), 0); self.assertEqual({i for f in faces for i in f}, set(range(len(points))))

    def test_the_volume_agrees_with_a_sum_by_hand(self):
        for s in self.many():
            by_hand = sum(((i + 1) * s.rise - s.slab) * s.tread * s.width for i in range(s.steps)); self.assertAlmostEqual(stairs.volume(*stairs.body(s)), by_hand, 6)
            wood = sum(stairs.volume(*t) for t in stairs.treads(s)); self.assertAlmostEqual(wood, s.steps * (s.width + 2 * s.nosing) * (s.tread + s.nosing) * s.slab, 6)

    def test_sizes_and_counts(self):
        for s in self.many():
            parts = stairs.treads(s); self.assertEqual(len(parts), s.steps); tops = [max(p[2] for p in points) for points, _ in parts]
            for i, top in enumerate(tops): self.assertAlmostEqual(top, (i + 1) * s.rise)
            self.assertAlmostEqual(tops[-1], s.height); self.assertAlmostEqual(max(p[1] for p in stairs.body(s)[0]), s.length); self.assertAlmostEqual(min(p[2] for p in stairs.body(s)[0]), 0)

    def test_treads_lie_on_the_body_and_do_not_cut_each_other(self):
        """The first version of this test never looked at the body (found by the review of Codex)."""
        for s in self.many():
            parts = [([min(p[i] for p in t) for i in range(3)], [max(p[i] for p in t) for i in range(3)]) for t, _ in stairs.treads(s)]; points = stairs.body(s)[0]
            flat = sorted({(round(a[2], 9), min(a[1], b[1]), max(a[1], b[1])) for a, b in zip(points[1:], points[2:len(points) // 2]) if abs(a[2] - b[2]) < 1e-9}); self.assertEqual(len(flat), s.steps)  # the level places of the body
            for (low, high), (z, y0, y1) in zip(parts, flat): self.assertAlmostEqual(low[2], z); self.assertAlmostEqual(high[1], y1); self.assertAlmostEqual(low[1], y0 - s.nosing); self.assertAlmostEqual(high[0], s.width / 2 + s.nosing)
            for (_, high), (low, _) in zip(parts, parts[1:]): self.assertGreaterEqual(low[2] + s.slab, high[2] + s.rise - 1e-9); self.assertGreater(low[2], high[2] - 1e-9)

    def test_a_wished_height_is_reached_exactly(self):
        for height in (0.4, 1.0, 2.7, 3.141, 9.0): s = Stairs.climb(height); self.assertAlmostEqual(s.height, height); self.assertTrue(0.12 <= s.rise <= 0.27)

    def test_impossible_sizes_are_refused_with_words(self):
        for bad in ({"steps": 0}, {"steps": 1}, {"steps": 61}, {"steps": 3.5}, {"steps": True}, {"rise": -1}, {"rise": math.nan}, {"rise": math.inf}, {"tread": 0}, {"width": "wide"}, {"rise": 0.05, "slab": 0.06}):
            with self.assertRaises(Fault, msg=str(bad)): Stairs(**bad)
        for height in (40, 0, -3, math.nan, math.inf, -math.inf): self.assertRaises(Fault, Stairs.climb, height)

    def test_colors_and_choices(self):
        self.assertEqual(stairs.color("#ffffff"), (1, 1, 1)); self.assertEqual(stairs.color("#000000"), (0, 0, 0)); self.assertAlmostEqual(stairs.color("#808080")[0], 0.21586, 5)
        for bad in ("red", "#fff", "#gggggg", "", None): self.assertRaises(Fault, stairs.color, bad)
        for bad in ({"lens": 5}, {"lens": math.nan}, {"light": -1}, {"sky": math.inf}, {"rough": 1.1}, {"distance": 0}): self.assertRaises(Fault, stairs.Look, **bad)
        for given, wanted in (((1, 0, 90), (0, 1)), ((1, 0, -90), (0, -1)), ((2, 3, 180), (-2, -3)), ((2, 3, 0), (2, 3))):
            for got, want in zip(stairs.around(*given), wanted): self.assertAlmostEqual(got, want)

    def test_advice(self): self.assertEqual(Stairs().advice, []); self.assertEqual(len(Stairs(rise=0.3, tread=0.2).advice), 2)
    def test_the_check_itself_finds_holes(self): points, faces = stairs.box(0, 1, 0, 1, 0, 1); self.assertTrue(stairs.open_edges(faces[1:])); self.assertTrue(stairs.open_edges([faces[0][::-1], *faces[1:]]))
