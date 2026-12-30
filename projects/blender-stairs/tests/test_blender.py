"""The real Blender: builds, saves, opens the file again and builds a second time."""

import json, os, pathlib, tempfile, unittest

import make, stairs

SHOTS = os.environ.get("SHOTS")


@unittest.skipUnless(make.blender(), "Blender is not installed")
class Blender(unittest.TestCase):
    def setUp(self): self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(self.temp.cleanup); self.out = pathlib.Path(self.temp.name)
    def build(self, *args, scene=None):
        done = make.run([*map(str, args), "--out", str(self.out)], scene, 170); self.assertEqual(done.returncode, 0, done.stdout[-2000:] + done.stderr[-2000:]); return json.loads((self.out / "facts.json").read_text("utf-8"))

    def right(self, facts, s):
        found = facts["found"]; self.assertEqual((found["treads"], found["objects"], found["lights"], found["cameras"]), (s.steps, s.steps + 6, 3, 1)); self.assertEqual(len(found["materials"]), 3)
        for got, wanted in zip(found["high"], (s.width / 2 + s.nosing, s.length, s.height)): self.assertAlmostEqual(got, wanted, 4)
        for got, wanted in zip(found["low"], (-s.width / 2 - s.nosing, -s.nosing, 0)): self.assertAlmostEqual(got, wanted, 4)
        for i, top in enumerate(found["tops"]): self.assertAlmostEqual(top, (i + 1) * s.rise, 4)

    def test_pictures_file_reopen_and_a_second_run(self):
        first = self.build("--steps", 12, "--width", 1.4, "--samples", 24, "--size", 720); self.right(first, stairs.Stairs(12, width=1.4))
        for side in ("side", "front"):
            data = (self.out / f"{side}.png").read_bytes(); self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n"); self.assertGreater(len(data), 60_000)
            if SHOTS: pathlib.Path(SHOTS).mkdir(parents=True, exist_ok=True); (pathlib.Path(SHOTS) / f"{side}.png").write_bytes(data)
        self.assertGreater((self.out / "stairs.blend").stat().st_size, 50_000); meshes = first["found"]["meshes"]
        again = self.build("--steps", 12, "--width", 1.4, "--no-render", scene=self.out / "stairs.blend"); self.assertEqual(again["found"], first["found"]); self.assertEqual(again["found"]["meshes"], meshes)
        fewer = self.build("--steps", 5, "--no-render", scene=self.out / "stairs.blend"); self.right(fewer, stairs.Stairs(5)); self.assertLess(fewer["found"]["meshes"], meshes)

    def test_colors_camera_and_light_arrive_in_blender(self):
        """Found missing by the review of Codex: they could only be changed in the code."""
        usual = self.build("--no-render")["found"]; own = self.build("--no-render", "--treads-color", "#203a8c", "--body-color", "#ffffff", "--rough", 0.1, "--lens", 35, "--turn", 90, "--distance", 2, "--light", 0.5, "--light-turn", 180, "--sky", 1.5)["found"]
        a, b = usual.pop("looks"), own.pop("looks"); self.assertEqual(usual, own)  # no size changed
        self.assertEqual((a["treads"], a["lens"], a["sky"]), ([0.52, 0.3, 0.14], 50, 0.55)); self.assertEqual((b["treads"], b["body"], b["rough"], b["lens"], b["sky"]), (list(stairs.color("#203a8c")), [1, 1, 1], 0.1, 35, 1.5))
        s = stairs.Stairs(); size, middle = s.length, (0, s.length * 0.5, s.height * 0.44)
        for name, (power, at) in a["lamps"].items(): self.assertAlmostEqual(b["lamps"][name][0], power / 2, 2); self.assertAlmostEqual(b["lamps"][name][1][0], -at[0], 3); self.assertAlmostEqual(b["lamps"][name][1][1] - middle[1], middle[1] - at[1], 3); self.assertAlmostEqual(b["lamps"][name][1][2], at[2], 3)
        x, y = a["camera"][0], a["camera"][1] - middle[1]; self.assertAlmostEqual(b["camera"][0], -2 * y, 2); self.assertAlmostEqual(b["camera"][1] - middle[1], 2 * x, 2)

    def test_a_wrong_choice_stops_with_words(self):
        for args, words in ((["--steps", "0"], "steps must be a whole number"), (["--height", "nan"], "height must be a number"), (["--lens", "5"], "lens must be from 15 to 200"), (["--body-color", "red"], "color")):
            with self.subTest(args): done = make.run([*args, "--out", str(self.out)], None, 120); self.assertIn(done.returncode, (2, 3)); self.assertIn(words, done.stdout + done.stderr); self.assertNotIn("Traceback", done.stdout + done.stderr); self.assertEqual(list(self.out.iterdir()), [])
