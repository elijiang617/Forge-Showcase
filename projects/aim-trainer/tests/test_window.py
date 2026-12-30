"""The real window code, drawn into memory: no screen is needed."""

import os, pathlib, random, shutil, subprocess, sys, tempfile, unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
import pygame

import aim, main

SHOTS = os.environ.get("SHOTS")


class Window(unittest.TestCase):
    def setUp(self):
        pygame.init()
        self.app = main.App(pygame.display.set_mode((aim.WIDTH, aim.HEIGHT)), random.Random(4), 5)

    def key(self, key): self.app.handle(pygame.event.Event(pygame.KEYDOWN, key=key))
    def click(self, spot): self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(round(spot[0]), round(spot[1]))))
    def move(self, spot): self.app.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=spot))

    def frame(self, seconds=1 / 60, name=None):
        self.app.step(seconds); self.app.draw()
        if SHOTS and name:
            pathlib.Path(SHOTS).mkdir(parents=True, exist_ok=True); pygame.image.save(self.app.screen, os.path.join(SHOTS, name + ".png"))
        return pygame.image.tobytes(self.app.screen, "RGB")

    def begin(self, mode=aim.CLICK, level="Normal"):
        self.app.mode, self.app.level = mode, level
        self.key(pygame.K_RETURN)
        for _ in range(200):
            self.frame()
            if self.app.state == main.PLAY: return
        self.fail("the countdown never ended")

    def test_menu_by_mouse_and_keyboard(self):
        self.frame(name="1-menu")
        self.click(self.app.buttons[aim.TRACK].center); self.click(self.app.buttons["Hard"].center)
        self.assertEqual((self.app.mode, self.app.level), (aim.TRACK, "Hard"))
        self.key(pygame.K_TAB); self.key(pygame.K_1)
        self.assertEqual((self.app.mode, self.app.level), (aim.CLICK, "Easy"))
        self.click(self.app.buttons["Start"].center); self.frame()
        self.assertEqual(self.app.state, main.COUNT)

    def test_a_click_during_the_countdown_is_no_shot(self):
        self.key(pygame.K_RETURN); self.frame()
        self.click((self.app.round.x, self.app.round.y))
        self.assertEqual((self.app.round.hits, self.app.round.time), (0, 0))

    def test_a_round_of_clicks(self):
        self.begin()
        for _ in range(3): self.click((self.app.round.x, self.app.round.y)); self.frame(0.1)
        self.click((aim.WIDTH - 1, aim.HEIGHT - 1)); self.frame(0.05, "2-click")
        self.assertEqual((self.app.round.hits, self.app.round.misses), (3, 1))
        for _ in range(400): self.frame()
        self.assertEqual(self.app.state, main.DONE); self.frame(name="4-result")
        self.click(self.app.buttons["Again"].center)
        self.assertEqual((self.app.state, self.app.round.hits, self.app.round.time), (main.COUNT, 0, 0))

    def test_the_picture_itself_changes_while_tracking(self):
        self.begin(aim.TRACK)
        r, seen, pictures = self.app.round, [], set()
        for i in range(60):
            pictures.add(self.frame(name="3-track" if i == 40 else None)); seen.append((round(r.x), round(r.y)))
            self.assertEqual(self.app.screen.get_at(seen[-1])[:3], main.RED)  # the target is drawn where the rules say
            self.move((r.x, r.y - 200) if r.y > 300 else (r.x, r.y + 200))
        self.assertGreater(len(set(seen)), 50); self.assertEqual(len(pictures), 60)

    def test_pause_stops_everything(self):
        self.begin(aim.TRACK)
        self.key(pygame.K_p); held = (self.app.round.time, self.app.round.x)
        for _ in range(30): self.frame(0.1)
        self.click((self.app.round.x, self.app.round.y))
        self.assertEqual((self.app.round.time, self.app.round.x), held); self.frame(name="5-pause")
        self.key(pygame.K_p); self.frame(); self.assertGreater(self.app.round.time, held[0])
        self.app.handle(pygame.event.Event(pygame.WINDOWFOCUSLOST)); self.assertEqual(self.app.state, main.PAUSE)

    def test_a_stuck_window_does_not_eat_the_round(self):
        self.begin(); self.frame(9)
        self.assertEqual(self.app.state, main.PLAY); self.assertLessEqual(self.app.round.time, 0.3)

    def test_a_click_after_the_end_scores_nothing(self):
        """Found by the review of Codex: with a slow picture, a click could count although the time was over."""
        shot = lambda: pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(round(self.app.round.x), round(self.app.round.y)))
        self.begin(); self.app.round.advance(4.99 - self.app.round.time)
        self.app.frame(0.1, [shot()]); self.assertEqual((self.app.round.hits, self.app.round.misses, self.app.state), (0, 0, main.DONE))
        self.app.state = main.MENU; self.begin(level="Hard"); self.app.round.advance(1.39 - self.app.round.time); seen = shot()
        self.app.frame(0.1, [seen]); self.assertEqual((self.app.round.hits, self.app.round.late), (1, 0))  # before the end, the target that was on the screen counts

    def test_tracking_uses_the_place_where_the_mouse_was(self):
        self.begin(aim.TRACK); r = self.app.round; self.move((0, 0)); held = r.on_target
        self.app.frame(0.1, [pygame.event.Event(pygame.MOUSEMOTION, pos=r.path.at(r.time + 0.1))])
        self.assertEqual(r.on_target, held); self.app.frame(0.01, []); self.assertGreater(r.on_target, held)

    def test_the_first_movement_earns_nothing_for_the_time_before(self):
        """Found by the second review of Codex: a mouse that had not been anywhere yet counted as on the target."""
        self.app.mouse = None; self.begin(aim.TRACK); r = self.app.round; self.assertIsNone(self.app.mouse); held = r.on_target; self.app.frame(0.01, [pygame.event.Event(pygame.MOUSEMOTION, pos=r.path.at(r.time + 0.01))]); self.assertEqual(r.on_target, held); self.app.frame(0.01, []); self.assertGreater(r.on_target, held)

    def test_a_last_fast_click_does_not_skip_the_result(self):
        self.begin()
        while self.app.state == main.PLAY: self.frame()
        again = self.app.buttons["Again"].center
        for _ in range(20): self.click(again); self.frame(0.03)
        self.assertEqual(self.app.state, main.DONE); self.frame(0.2); self.click(again); self.assertEqual(self.app.state, main.COUNT)

    def test_restart_escape_and_closing(self):
        self.begin(); self.click((self.app.round.x, self.app.round.y)); self.key(pygame.K_r)
        self.assertEqual((self.app.state, self.app.round.score), (main.COUNT, 0))
        self.key(pygame.K_ESCAPE); self.assertEqual(self.app.state, main.PAUSE)
        self.key(pygame.K_ESCAPE); self.assertEqual(self.app.state, main.MENU)
        self.key(pygame.K_ESCAPE); self.assertFalse(self.app.running)


@unittest.skipUnless(os.name == "nt", "the start file is for Windows")
class Start(unittest.TestCase):
    def test_a_setup_that_was_cut_off_goes_on(self):
        """Found by the second review of Codex: after a failed download, the start file never tried again. No download here: the list is empty, and a small file plays pygame."""
        with tempfile.TemporaryDirectory() as folder:
            place = pathlib.Path(folder); shutil.copy(pathlib.Path(main.__file__).with_name("Start aim trainer.cmd"), place / "start.cmd"); (place / "requirements.txt").write_text(""); subprocess.run([sys.executable, "-m", "venv", "--without-pip", place / ".venv"], check=True)
            go = lambda: subprocess.run(["cmd", "/c", str(place / "start.cmd"), "check"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=90)
            first = go(); self.assertEqual(first.returncode, 1, first.stdout); self.assertIn("It goes on now", first.stdout); self.assertIn("start again", first.stdout)
            (place / "pygame.py").write_text("IS_CE = True"); again = go(); self.assertEqual((again.returncode, again.stdout), (0, ""))


class Dependency(unittest.TestCase):
    def test_it_is_the_maintained_edition(self):
        self.assertTrue(getattr(pygame, "IS_CE", False), "This is the older 'pygame'. It has no version for Python 3.14: use pygame-ce.")
