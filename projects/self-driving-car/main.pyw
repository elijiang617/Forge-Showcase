"""Watch a car drive, or drive it yourself. The world is in sim.py, and the camera in camera.py."""

import math
import pathlib
import sys
import time
import tkinter as tk
from tkinter import filedialog, ttk

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
OWN = HERE / ".venv" / "Scripts" / "pythonw.exe"
try:
    import numpy as np
except ImportError:  # double-clicked with the Python of the computer: go on with the one of this folder
    if OWN.is_file() and pathlib.Path(sys.prefix) != HERE / ".venv":
        import subprocess
        subprocess.Popen([str(OWN), str(pathlib.Path(__file__))])
        sys.exit()
    root = tk.Tk()
    root.title("Self-driving car")
    ttk.Label(root, padding=24, text="NumPy is missing. In this folder, run:\n\npy -3.14 -m venv .venv\n.venv\\Scripts\\python -m pip install -r requirements.txt", font=("Segoe UI", 11)).pack()
    root.mainloop()
    sys.exit()

from camera import LINE_WIDE, Camera, Map, find_road
from drivers import Looking, Random, Scripted, Sight
from sim import GATES, STEP, Clock, Controls, Replay, Track, World

GRASS, ROAD, LINE, CAR, SEEN = "#3e7636", "#5c5c62", "#ecece6", "#f47230", "#257de0"
KEYS = {"Left": "left", "a": "left", "Right": "right", "d": "right", "Up": "up", "w": "up", "Down": "down", "s": "down", "space": "down"}


class Hand:
    """Turns pressed keys into soft steering."""

    def __init__(self):
        self.down, self.steer = set(), 0.0

    def drive(self, world):
        wanted = ("left" in self.down) - ("right" in self.down)
        self.steer += max(-3 * STEP, min(3 * STEP, wanted - self.steer))
        return Controls(self.steer / (1 + world.speed / 14), "up" in self.down, "down" in self.down)


class Window(ttk.Frame):
    def __init__(self, root, clock=time.perf_counter):
        super().__init__(root, padding=12)
        self.root, self.clock, self.hand, self.camera, self.later, self.net = root, clock, Hand(), Camera(), None, None
        root.title("Self-driving car")
        root.minsize(900, 600)
        self.pack(fill="both", expand=True)
        row = ttk.Frame(self)
        row.pack(fill="x")
        self.names = ["You, with the arrow keys", "Picture and rules", "Scripted, knows the road", "Random"]
        self.who = ttk.Combobox(row, values=self.names, state="readonly", width=26)
        self.who.current(1)
        self.seed = tk.StringVar(value="1")
        self.start = ttk.Button(row, text="Start again", command=self.fresh)
        self.pause = ttk.Button(row, text="Pause", command=self.hold)
        self.overlay = tk.BooleanVar(value=True)
        ttk.Label(row, text="Driver").pack(side="left")
        self.who.pack(side="left", padx=(6, 12))
        ttk.Label(row, text="Track").pack(side="left")
        ttk.Spinbox(row, from_=0, to=9999, textvariable=self.seed, width=6, command=self.fresh).pack(side="left", padx=(6, 12))
        self.start.pack(side="left")
        self.pause.pack(side="left", padx=6)
        ttk.Button(row, text="Load a network…", command=self.load_net).pack(side="left")
        ttk.Checkbutton(row, text="Show what it finds", variable=self.overlay).pack(side="left", padx=10)
        ttk.Button(row, text="Save replay…", command=self.save).pack(side="right")
        ttk.Button(row, text="Open replay…", command=self.open).pack(side="right", padx=6)
        self.message = ttk.Label(self, font=("Segoe UI", 11))
        self.message.pack(side="bottom", fill="x", pady=(8, 0))
        right = ttk.Frame(self)
        right.pack(side="right", fill="y", padx=(12, 0), pady=(10, 0))
        ttk.Label(right, text="What the car sees").pack(anchor="w")
        self.eye = tk.Canvas(right, width=320, height=200, highlightthickness=0)
        self.eye.pack()
        self.numbers = ttk.Label(right, justify="left", font=("Consolas", 11))
        self.numbers.pack(anchor="w", pady=(12, 0))
        ttk.Label(right, justify="left", foreground="#555555", wraplength=320, text="Orange: the car. Blue: where it sees the middle of the road. A driver that uses the picture gets only the picture and its own speed.").pack(anchor="w", pady=(12, 0))
        self.map = tk.Canvas(self, background=GRASS, highlightthickness=0)
        self.map.pack(fill="both", expand=True, pady=(10, 0))
        self.map.bind("<Configure>", lambda _: self.draw_track())
        self.who.bind("<<ComboboxSelected>>", lambda _: (self.fresh(), self.map.focus_set()))
        root.bind("<KeyPress>", self.key)
        root.bind("<KeyRelease>", lambda e: self.hand.down.discard(KEYS.get(e.keysym) or KEYS.get(e.keysym.lower())))
        root.bind("<FocusOut>", lambda _: self.hand.down.clear())  # a key that is let go elsewhere must not stay pressed
        root.protocol("WM_DELETE_WINDOW", self.leave)
        self.track, self.paused, self.replay = None, False, None
        self.fresh()
        self.tick()

    def key(self, event):
        if isinstance(event.widget, (ttk.Entry, ttk.Spinbox)):
            if event.keysym == "Return":
                self.fresh()
            return
        name = KEYS.get(event.keysym) or KEYS.get(event.keysym.lower())
        if name:
            self.hand.down.add(name)
        elif event.keysym.lower() == "r":
            self.fresh()
        elif event.keysym.lower() == "p":
            self.hold()

    def fresh(self, replay=None, end=""):
        """A new drive on the chosen track, or an old one again, which stopped at `end`."""
        text = str(replay.seed) if replay else self.seed.get()
        if not (text.isascii() and text.isdigit()) or len(text) > 9:
            self.message.configure(text="The track must be a whole number.")
            return
        seed = int(text)
        if not self.track or self.track.seed != seed:
            self.track = Track(seed)
            self.ground = Map(self.track)
            self.draw_track()
        self.hand.steer = 0.0  # the wheel of a new car is straight
        self.world, self.time, self.last, self.move = World(self.track), Clock(), self.clock(), Controls()
        self.record, self.replay, self.end, self.moves = Replay(seed), replay, end, iter(replay.play()) if replay else None
        choice = self.who.current()
        self.sees = choice in (1, 4)
        self.driver = [self.hand, None, Scripted(), Random(seed), self.net][choice] or Looking(self.camera, self.track.half)
        if replay:
            self.world = next(self.moves)
        self.paused = False
        self.pause.configure(text="Pause", state="normal")
        self.message.configure(text="Replay" if replay else "Drive with the arrow keys or WASD. R starts again, P pauses." if choice == 0 else "It drives by itself.")

    def hold(self):
        self.paused = not self.paused
        self.last = self.clock()
        self.pause.configure(text="Go on" if self.paused else "Pause")

    def tick(self):
        now = self.clock()
        if not self.paused:
            for _ in range(self.time.steps(now - self.last)):
                self.one()
        self.last = now
        self.draw()
        self.later = self.root.after(15, self.tick)

    def one(self):
        w = self.world
        if w.crashed or w.done:
            return
        if self.replay:
            w = next(self.moves, None)
            if w is None:
                self.paused = True
                self.message.configure(text="The replay is over." + self.same())
                return
        else:
            if not self.sees:
                self.move = self.driver.drive(w)
            elif w.steps % 6 == 0:
                self.move = self.driver.drive(Sight(self.camera.look(w, self.ground), w.speed))
            self.record.add(self.move)
            w.step(self.move)
        if self.world.crashed or self.world.done:
            said = f"Finished in {self.world.time:.1f} s." if self.world.done else f"It left the road after {max(0, self.world.driven):.0f} m."
            self.message.configure(text=f"{said}{self.same()} Press “Start again”, or R.")

    def same(self):
        """A replay must stop exactly where the drive stopped."""
        return " It stopped elsewhere than when it was saved, so the file or this program was changed." if self.replay and self.end != self.world.state() else ""

    # ---- Drawing ----

    def spot(self, x, y):
        return self.mid[0] + (x - self.center[0]) * self.scale, self.mid[1] - (y - self.center[1]) * self.scale

    def draw_track(self):
        self.map.delete("all")
        if not self.track or self.map.winfo_width() < 50:
            return
        xs, ys = zip(*self.track.points)
        wide, high = self.map.winfo_width(), self.map.winfo_height()
        self.scale = min((wide - 30) / (max(xs) - min(xs) + 14), (high - 30) / (max(ys) - min(ys) + 14))
        self.center, self.mid = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2), (wide / 2, high / 2)
        line = [c for p in (*self.track.points, *self.track.points[:2]) for c in self.spot(*p)]
        self.map.create_line(line, width=self.track.width * self.scale, fill=LINE, joinstyle="round")
        self.map.create_line(line, width=(self.track.width - 2 * LINE_WIDE) * self.scale, fill=ROAD, joinstyle="round")
        self.map.create_line(line, width=1, fill="#d6b23c", dash=(6, 6))
        t = self.track
        a, b = (self.spot(t.points[0][0] - s * t.half * math.sin(t.ways[0]), t.points[0][1] + s * t.half * math.cos(t.ways[0])) for s in (1, -1))
        self.map.create_line(*a, *b, width=3, fill="#ffffff")

    def draw(self):
        w = self.world
        self.map.delete("moving")
        if not self.map.find_all():
            self.draw_track()
            if not self.map.find_all():
                return
        self.map.create_polygon([c for p in w.corners() for c in self.spot(*p)], fill="#c62f2f" if w.crashed else CAR, outline="#ffffff", tags="moving")
        picture = self.camera.look(w, self.ground)
        found = find_road(picture, self.camera, self.track.half) if self.overlay.get() else []
        c, s = math.cos(w.way), math.sin(w.way)
        for front, left in found:
            x, y = self.spot(w.x + front * c - left * s, w.y + front * s + left * c)
            self.map.create_oval(x - 3, y - 3, x + 3, y + 3, fill=SEEN, outline="", tags="moving")
        big = np.repeat(np.repeat(picture, 5, 0), 5, 1)
        self.photo = tk.PhotoImage(data=b"P6 %d %d 255\n" % (big.shape[1], big.shape[0]) + big.tobytes(), format="PPM")
        self.eye.delete("all")
        self.eye.create_image(0, 0, image=self.photo, anchor="nw")
        for front, left in found:
            row = self.camera.row_at(front - 1.8)
            side = self.camera.left[row]
            x = (side[0] - left) / ((side[0] - side[-1]) / (self.camera.wide - 1)) + 0.5
            if 0 <= x <= self.camera.wide:
                self.eye.create_oval(x * 5 - 4, row * 5 - 2, x * 5 + 4, row * 5 + 6, fill=SEEN, outline="#ffffff")
        self.numbers.configure(text=f"Time     {w.time:6.1f} s\nSpeed    {w.speed * 3.6:6.0f} km/h\nDriven   {max(0, w.driven):6.0f} of {self.track.length:.0f} m\nGates    {GATES if w.done else w.gate - 1:6} of {GATES}\nOff the middle {abs(w.side):4.1f} m")

    # ---- Files ----

    def load_net(self, path=None):
        path = path or filedialog.askopenfilename(parent=self.root, initialdir=HERE / "models", filetypes=[("Network", "*.pt")])
        if not path:
            return
        try:
            from policy import Neural, load
            net, about = load(path)
        except ImportError:
            self.message.configure(text="PyTorch is missing. The README says how to add it.")
            return
        except Exception as error:  # a file of another program can fail in many ways
            self.message.configure(text=f"This is no network of this car. {type(error).__name__}")
            return
        self.net = Neural(net)
        self.who.configure(values=[*self.names, f"Network ({about.get('method', 'unknown')})"])
        self.who.current(4)
        self.fresh()

    def save(self, path=None):
        path = path or filedialog.asksaveasfilename(parent=self.root, defaultextension=".json", initialfile=f"track-{self.track.seed}.json")
        if path:
            try:
                (self.replay.part(self.world.steps) if self.replay else self.record).save(path, self.world.state())  # what was driven until now
                self.message.configure(text=f"Saved in {path}")
            except OSError as error:
                self.message.configure(text=f"It could not be saved. {error.strerror}")

    def open(self, path=None):
        path = path or filedialog.askopenfilename(parent=self.root, filetypes=[("Replay", "*.json")])
        if path:
            try:
                self.fresh(*Replay.load(path))
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.message.configure(text=f"This replay cannot be opened. {error}")

    def leave(self):
        if self.later:
            self.root.after_cancel(self.later)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("1120x700")
    Window(root)
    root.mainloop()
