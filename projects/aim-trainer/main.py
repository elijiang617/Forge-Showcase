"""The window of the aim trainer. The rules are in aim.py."""

import sys

import aim

try:
    import pygame
except ImportError:
    message = f"Pygame is missing for Python {sys.version.split()[0]}.\n\nStart the game with 'Start aim trainer.cmd'. It sets everything up in this folder."
    try:
        import tkinter.messagebox
        tkinter.Tk().withdraw()
        tkinter.messagebox.showerror("Aim trainer", message)
    except Exception:
        print(message)
    sys.exit(1)

BACK, LINE, INK, SOFT = (18, 27, 38), (31, 45, 60), (238, 242, 245), (150, 168, 184)
RED, WHITE, GREEN, AMBER = (232, 84, 74), (246, 246, 240), (98, 201, 142), (240, 184, 74)
MENU, COUNT, PLAY, PAUSE, DONE = "menu", "count", "play", "pause", "done"
LONGEST_STEP = 0.25  # a window that was dragged or stuck does not eat the round
NOW = object()  # "where the mouse is now", which is not the same as "it was nowhere yet"
REST = 0.7  # after the end, so that a last fast click does not press a button of the result


class App:
    def __init__(self, screen, rng=None, seconds=aim.ROUND):
        self.screen, self.rng, self.seconds = screen, rng, seconds
        self.state, self.mode, self.level = MENU, aim.CLICK, "Normal"
        self.round, self.wait, self.marks, self.mouse, self.running = None, 0.0, [], None, True
        self.big, self.mid, self.small = (pygame.font.SysFont("segoeui,arial", size, bold=bold) for size, bold in ((54, True), (26, True), (19, False)))
        self.buttons, self.rest = {}, 0.0

    # what happens

    def start(self):
        self.round = aim.Round(self.mode, self.level, self.rng, self.seconds)
        self.state, self.wait, self.marks = COUNT, 3.0, []

    def pause(self):
        if self.state in (COUNT, PLAY):
            self.before, self.state = self.state, PAUSE
        elif self.state == PAUSE:
            self.state = self.before

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.WINDOWFOCUSLOST and self.state in (COUNT, PLAY):
            self.pause()
        elif event.type == pygame.MOUSEMOTION:
            self.mouse = event.pos
        elif event.type == pygame.KEYDOWN:
            self.key(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.mouse = event.pos
            if self.state == PLAY:
                hit = self.round.click(*event.pos)
                if hit is not None:
                    self.marks.append([event.pos, hit, 0.35])
            elif self.rest <= 0:
                for name, box in self.buttons.items():
                    if box.collidepoint(event.pos):
                        self.press(name)
                        break

    def key(self, key):
        if key == pygame.K_ESCAPE:
            if self.state in (COUNT, PLAY):
                self.pause()
            elif self.state == MENU:
                self.running = False
            else:
                self.state = MENU
        elif key in (pygame.K_p, pygame.K_SPACE) and self.state in (COUNT, PLAY, PAUSE):
            self.pause()
        elif key == pygame.K_r and self.state != MENU:
            self.start()
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.state in (MENU, DONE):
            self.start()
        elif key == pygame.K_RETURN and self.state == PAUSE:
            self.pause()
        elif self.state == MENU and key in (pygame.K_TAB, pygame.K_m):
            self.mode = aim.TRACK if self.mode == aim.CLICK else aim.CLICK
        elif self.state == MENU and pygame.K_1 <= key <= pygame.K_3:
            self.level = list(aim.LEVELS)[key - pygame.K_1]

    def press(self, name):
        if name in (aim.CLICK, aim.TRACK):
            self.mode = name
        elif name in aim.LEVELS:
            self.level = name
        elif name in ("Start", "Again"):
            self.start()
        elif name == "Go on":
            self.pause()
        elif name == "Menu":
            self.state = MENU

    def frame(self, seconds, events):
        """What the player did is judged by the picture they saw. In the last moment the time goes first, so nothing after the end counts."""
        before, ending = self.mouse, self.state == PLAY and self.round.left <= min(seconds, LONGEST_STEP)
        if ending:
            self.step(seconds, before)
        for event in events:
            self.handle(event)
        if not ending:
            self.step(seconds, before)

    def step(self, seconds, mouse=NOW):
        """`mouse` is where it was during this time, not where it is now."""
        seconds = min(seconds, LONGEST_STEP)
        self.rest = max(0.0, self.rest - seconds)
        for mark in self.marks:
            mark[2] -= seconds
        self.marks = [m for m in self.marks if m[2] > 0]
        if self.state == COUNT:
            self.wait -= seconds
            if self.wait <= 0:
                self.state = PLAY
        elif self.state == PLAY:
            self.round.advance(seconds, self.mouse if mouse is NOW else mouse)
            if self.round.over:
                self.state, self.rest = DONE, REST

    # what you see

    def text(self, words, font, color, x, y, middle=False):
        picture = font.render(words, True, color)
        box = picture.get_rect(center=(x, y)) if middle else picture.get_rect(topleft=(x, y))
        self.screen.blit(picture, box)
        return box

    def button(self, name, x, y, wide=150, on=False, hint=""):
        box = pygame.Rect(x, y, wide, 46)
        over = self.mouse and box.collidepoint(self.mouse)
        pygame.draw.rect(self.screen, AMBER if on else (52, 72, 92) if over else LINE, box, border_radius=8)
        self.text(name + (f"  {hint}" if hint else ""), self.small, BACK if on else INK, *box.center, True)
        self.buttons[name] = box

    def target(self):
        r = self.round
        hot = r.mode == aim.TRACK and self.mouse and r.covers(*self.mouse)
        for share, color in ((1, GREEN if hot else RED), (0.68, WHITE), (0.36, GREEN if hot else RED)):
            pygame.draw.circle(self.screen, color, (round(r.x), round(r.y)), round(r.radius * share))

    def bar(self):
        r = self.round
        pygame.draw.rect(self.screen, LINE, (0, 0, aim.WIDTH, aim.TOP))
        pygame.draw.rect(self.screen, AMBER, (0, aim.TOP - 4, round(aim.WIDTH * r.left / r.seconds), 4))
        share = "-" if r.accuracy is None else f"{r.accuracy:.0%}"
        facts = [f"{r.left:4.1f} s", f"Score {r.score}", f"On target {share}" if r.mode == aim.TRACK else f"Accuracy {share}"]
        if r.mode == aim.CLICK:
            facts += [f"Hits {r.hits}", f"Misses {r.misses}"] + ([f"Too slow {r.late}"] if r.life else [])
        for i, fact in enumerate(facts):
            self.text(fact, self.small, INK, 20 + i * 156, 13)

    def draw(self):
        s, mid = self.screen, aim.WIDTH // 2
        s.fill(BACK)
        self.buttons = {}
        for x in range(0, aim.WIDTH, 80):
            pygame.draw.line(s, LINE, (x, aim.TOP), (x, aim.HEIGHT))
        for y in range(aim.TOP, aim.HEIGHT, 73):
            pygame.draw.line(s, LINE, (0, y), (aim.WIDTH, y))
        if self.state == MENU:
            self.text("Aim trainer", self.big, INK, mid, 130, True)
            self.text("Click the target before it moves on." if self.mode == aim.CLICK else "Keep the mouse on the moving target. No clicking.", self.small, SOFT, mid, 190, True)
            for i, name in enumerate((aim.CLICK, aim.TRACK)):
                self.button(name, mid - 160 + i * 170, 230, on=self.mode == name)
            for i, name in enumerate(aim.LEVELS):
                self.button(name, mid - 245 + i * 170, 300, on=self.level == name, hint=str(i + 1))
            self.button("Start", mid - 75, 380, on=True, hint="Enter")
            self.text("Tab changes the mode, 1 to 3 the level, Esc closes", self.small, SOFT, mid, 470, True)
        else:
            self.bar()
            if self.state in (PLAY, PAUSE) or self.state == COUNT:
                self.target()
            for (x, y), hit, left in self.marks:
                size = round(8 + (0.35 - left) * 60)
                if hit:
                    pygame.draw.circle(s, GREEN, (x, y), size, 3)
                else:
                    pygame.draw.line(s, AMBER, (x - 8, y - 8), (x + 8, y + 8), 3)
                    pygame.draw.line(s, AMBER, (x + 8, y - 8), (x - 8, y + 8), 3)
            if self.state == COUNT:
                self.text(str(max(1, int(self.wait + 0.999))), self.big, INK, mid, 320, True)
                self.text("Get ready", self.small, SOFT, mid, 370, True)
            elif self.state in (PAUSE, DONE):
                veil = pygame.Surface(s.get_size(), pygame.SRCALPHA)
                veil.fill((*BACK, 225))
                s.blit(veil, (0, 0))
                self.end() if self.state == DONE else self.held()
        if self.state == PLAY and self.mouse:
            x, y = self.mouse
            for a, b in (((x - 12, y), (x - 4, y)), ((x + 4, y), (x + 12, y)), ((x, y - 12), (x, y - 4)), ((x, y + 4), (x, y + 12))):
                pygame.draw.line(s, INK, a, b, 2)

    def held(self):
        mid = aim.WIDTH // 2
        self.text("Paused", self.big, INK, mid, 230, True)
        self.button("Go on", mid - 160, 300, on=True, hint="P")
        self.button("Menu", mid + 10, 300, hint="Esc")

    def end(self):
        r, mid = self.round, aim.WIDTH // 2
        share = "nothing to measure" if r.accuracy is None else f"{r.accuracy:.0%}"
        self.text(f"{r.score} points", self.big, INK, mid, 190, True)
        facts = f"{share} of the time on the target" if r.mode == aim.TRACK else f"{r.hits} hit, {r.misses} missed, accuracy {share}"
        self.text(facts, self.mid, SOFT, mid, 250, True)
        self.text(f"{r.mode}, {r.level}, {r.seconds:.0f} seconds", self.small, SOFT, mid, 288, True)
        self.button("Again", mid - 160, 330, on=True, hint="Enter")
        self.button("Menu", mid + 10, 330, hint="Esc")


def main():
    pygame.init()
    pygame.display.set_caption("Aim trainer")
    screen = pygame.display.set_mode((aim.WIDTH, aim.HEIGHT), pygame.SCALED | pygame.RESIZABLE)
    app, clock = App(screen), pygame.time.Clock()
    while app.running:
        app.frame(clock.tick(120) / 1000, pygame.event.get())
        pygame.mouse.set_visible(app.state != PLAY)
        app.draw()
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
