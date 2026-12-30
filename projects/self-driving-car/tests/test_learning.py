"""The learning part. The trainings are seconds long: they show that everything fits together and not that it learns well."""

import contextlib, io, itertools, json, pathlib, tempfile, unittest, unittest.mock

import gymnasium
import numpy as np
import torch
from gymnasium.utils.env_checker import check_env

import env as task, evaluate, policy, train
from drivers import Scripted, Sight


class Task(unittest.TestCase):
    def test_gymnasium_accepts_it(self):
        with contextlib.redirect_stderr(io.StringIO()): check_env(task.CarEnv(render_mode="rgb_array"), skip_render_check=True)

    def go(self, car, action, most=400):
        total, about = 0, {}
        for _ in range(most):
            seen, reward, over, cut, about = car.step(action(car) if callable(action) else action); total += reward
            self.assertTrue(car.observation_space.contains(seen))
            if over or cut: break
        return total, about

    def test_the_same_seed_is_the_same_drive(self):
        def one(): car = task.CarEnv(); car.reset(seed=5); return [car.step([0.1, 0.5])[1] for _ in range(30)]
        self.assertEqual(one(), one())

    def test_a_crash_standing_still_and_a_lap(self):
        car = task.CarEnv(vary=False); car.reset(options={"track": 3}); points, about = self.go(car, [1.0, 1.0]); self.assertEqual(about["end"], "crash"); self.assertLess(points, 0)
        car.reset(options={"track": 3}); points, about = self.go(car, [0.0, -1.0]); self.assertEqual((about["end"], points), ("stood still", task.IDLE))
        car.reset(options={"track": 3}); points, about = self.go(car, lambda c: train.teacher(c.world, Scripted())); self.assertEqual(about["end"], "lap"); self.assertGreater(points, 300)

    def test_going_back_and_forth_earns_nothing(self):
        """The car is really put back along the road and forward again, over the same places. The old test only changed a number (found by the review of Codex)."""
        car = task.CarEnv(vary=False); car.reset(options={"track": 3}); self.go(car, [0.0, 0.5], 15); w, t = car.world, car.world.track; w.speed = 0.0; car.step([0.0, -1.0]); there, best = w.index, car.best
        def put(index): w.x, w.y = t.points[index]; w.way = t.ways[index]; w.speed = 0.0; before = w.driven; points = car.step([0.0, -1.0])[1]; return points, w.driven - before
        for _ in range(4):
            self.assertEqual(put(there - 8), (0.0, -8)); self.assertEqual(put(there), (0.0, 8)); self.assertLess(car.best - best, 0.6)
        for more in (1, 2, 9): self.assertEqual(put(there + more)[0], 0.0)  # new metres, but the car did not move (found by the second review of Codex)
        w.driven = best + 200; self.assertEqual(car.step([0.0, 0.0])[1], 0.0)  # a jump along the road does not pay either

    def test_every_metre_that_is_driven_pays_once(self):
        for seed in (3, 5, 8):
            with self.subTest(seed): car = task.CarEnv(vary=False); car.reset(options={"track": seed}); driver, paid = Scripted(), 0.0; steer = [0.0]
            for _ in range(120): move = train.teacher(car.world, driver); reward = car.step(move)[1]; paid += reward - task.JERK * abs(float(move[0]) - steer[0]); steer[0] = float(move[0])
            self.assertGreater(car.best - car.first, 60); self.assertAlmostEqual(paid, car.best - car.first, delta=1.0)

    def test_strange_actions(self):
        car = task.CarEnv(); car.reset(seed=1)
        for a in ([np.nan, np.inf], [99, -99], [-np.inf, np.nan]): self.assertTrue(np.isfinite(car.step(np.array(a))[1]))

    def test_the_time_has_an_end(self):
        car = task.CarEnv(vary=False); car.reset(options={"track": 3}); car.count = task.LONGEST - 1; _, _, over, cut, _ = car.step([0, 0.5]); self.assertEqual((over, cut), (False, True))

    def test_the_exam_tracks_are_not_for_learning(self): self.assertFalse(set(task.TRAIN) & set(task.TEST)); car = task.CarEnv(); self.assertTrue(all(car.reset(seed=s)[1]["track"] in task.TRAIN for s in range(40)))


class Training(unittest.TestCase):
    def setUp(self): self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); torch.manual_seed(1); torch.set_num_threads(2)

    def train(self, method, looks=None):
        """`looks` is how often it may look at the clock, so the same work is done on every computer."""
        looks, real = looks or {"imitate": 1565, "reinforce": 280}[method], train.Until; self.said = io.StringIO()
        with unittest.mock.patch.object(train, "Until", lambda _: real(looks, itertools.count().__next__)), contextlib.redirect_stdout(self.said): return train.main([method, "--minutes", "0.02", "--out", self.temp.name, "--seed", "4"])

    def test_both_methods_change_the_network_and_save_everything(self):
        torch.manual_seed(4); empty = policy.Net().state_dict()
        for method in ("imitate", "reinforce"):
            with self.subTest(method):
                folder = self.train(method); net, about = policy.load(folder / "net.pt"); self.assertEqual((about["method"], about["seed"], about["tracks"]), (method, 4, [0, 59])); self.assertGreater(about["decisions"], 0)
                self.assertTrue(any((a != b).any() for a, b in zip(net.state_dict().values(), empty.values()))); self.assertTrue(all(torch.isfinite(v).all() for v in net.state_dict().values())); self.assertEqual(json.loads((folder / "config.json").read_text())["points"]["crash"], task.CRASH); self.assertIn("seconds", (folder / "log.csv").read_text())
                rows = evaluate.exam(lambda t, s: policy.Neural(net), True, range(1000, 1002)); self.assertEqual(len(rows), 2)

    def test_the_end_holds_in_the_middle_of_the_work(self):
        """Found by the review of Codex: a training looked at the time only between two long rounds of work."""
        class Log:
            learned = 0
            def add(self, **_): pass
        for method, seconds, about in ((train.imitate, 40, "collecting"), (train.imitate, 1500 + 20, "correcting"), (train.reinforce, 40, "collecting"), (train.reinforce, 256 + 3, "correcting")):
            with self.subTest(method.__name__, about=about):
                asked = []
                def clock(): asked.append(1); return len(asked)  # each look at the clock costs one second
                decisions = method(policy.Net(), train.Until(seconds, clock), 4, Log()); self.assertEqual(len(asked), seconds + 1)
                self.assertEqual(decisions, min(seconds - 1, 1500) if method is train.imitate else min(seconds - 1, 256) * 8)

    def test_what_is_expected_after_the_time_is_counted_once(self):
        """Found by the review of Codex: it was divided by ten although it is on the small scale already."""
        self.assertAlmostEqual(train.paid(0, 2.0), 1.98); self.assertAlmostEqual(train.paid(10), 1.0)
        one = lambda *v: torch.tensor([float(x) for x in v])
        gain = train.credit([one(train.paid(0, 2.0), 0.5)], [one(0.3, 0.3)], [one(1, 0)], one(7, 7))[0]; self.assertAlmostEqual(float(gain[0]) + 0.3, 1.98, places=5); self.assertAlmostEqual(float(gain[1]) + 0.3, 0.5 + 0.99 * 7, places=5)  # the first car was stopped, the second goes on
        gain = train.credit([one(1), one(1), one(1)], [one(0), one(0), one(0)], [one(0), one(1), one(0)], one(0)).flatten().tolist(); self.assertAlmostEqual(gain[1], 1.0); self.assertAlmostEqual(gain[0], 1 + 0.99 * 0.95, places=5)  # nothing comes over from the next drive

    def test_two_runs_with_the_same_settings_are_both_in_the_exam(self):
        import shutil
        folder = self.train("imitate"); twin = folder.with_name("twin"); shutil.copytree(folder, twin)
        with unittest.mock.patch.object(evaluate, "exam", lambda *_: [{"end": "lap", "seconds": 1.0, "share": 1.0, "off": 0.1}]), contextlib.redirect_stdout(io.StringIO()): found = evaluate.main([str(folder), str(twin)])
        self.assertEqual(sum(n.startswith("Network") for n in found), 2)

    def test_too_short_to_learn_is_said(self): self.train("imitate", 20); self.assertIn("before it could learn", self.said.getvalue()); self.train("imitate", 1520); self.assertNotIn("before it could learn", self.said.getvalue())  # a few corrections, but no line in the log yet

    def test_all_trainings_of_a_day_share_ten_minutes(self):
        """Found by the second review of Codex: each training had ten minutes of its own."""
        def asks(minutes):
            with contextlib.redirect_stderr(io.StringIO()) as said, unittest.mock.patch.object(train, "imitate", lambda *_: 0), contextlib.redirect_stdout(io.StringIO()):
                try: return train.main(["imitate", "--minutes", str(minutes), "--out", self.temp.name])
                except SystemExit: return said.getvalue()
        folder = asks(9); about = json.loads((folder / "config.json").read_text()); self.assertLess(about["seconds"], 5); self.assertEqual(about["corrections"], 0); self.assertLess(train.spent(self.temp.name), 0.1)  # only what was really used counts
        about["seconds"] = 7 * 60; (folder / "config.json").write_text(json.dumps(about)); self.assertIn("7.0 of 10 minutes", asks(3.5)); self.assertTrue(asks(2.9).is_dir())
        del about["seconds"]; (folder / "config.json").write_text(json.dumps(about)); self.assertAlmostEqual(train.spent(self.temp.name), 9, delta=0.1); self.assertIn("minutes", asks(2))  # it was cut off
        with unittest.mock.patch.object(train.time, "time", lambda now=train.time.time() + 25 * 3600: now): self.assertEqual(train.spent(self.temp.name), 0)

    def test_the_minutes_have_a_limit(self):
        for wrong in ("0", "11", "-1", "nan"):
            with self.subTest(wrong), self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()): train.main(["imitate", "--minutes", wrong])

    def test_a_network_file_cannot_bring_code(self):
        import pickle
        class Bad:
            def __reduce__(self): return (print, ("this must not run",))
        path = pathlib.Path(self.temp.name) / "x.pt"; path.write_bytes(pickle.dumps(Bad()))
        with self.assertRaises(Exception): policy.load(path)
        torch.save({"net": Bad(), "about": {}}, path)
        with self.assertRaises(pickle.UnpicklingError): policy.load(path)

    def test_the_light_of_the_day_does_not_matter_much(self):
        net = policy.Net(); p = np.random.default_rng(1).integers(40, 120, (1, 16, 32)); a, b = (net(torch.from_numpy(x.astype(np.uint8)), torch.zeros(1, 1))[0] for x in (p, p + 60)); self.assertTrue(torch.allclose(a, b, atol=1e-5))
