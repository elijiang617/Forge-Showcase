"""The window of the math challenge. The rules are in challenge.py."""

import pathlib
import sys
import time
import tkinter as tk

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import challenge as rules

PAGE, INK, SOFT, MAIN, GOOD, BAD, LINE = "#f6f1ff", "#2a2140", "#675c80", "#5a36b0", "#1c7a4a", "#b02a37", "#d9cdf2"
FACE = "Segoe UI"


class Window(tk.Frame):
    def __init__(self, root, clock=time.monotonic, seconds=rules.SECONDS, rng=None):
        super().__init__(root, bg=PAGE, padx=28, pady=22)
        self.root, self.clock, self.seconds, self.rng = root, clock, seconds, rng
        self.round, self.level, self.timer = None, 1, None
        root.title("Math challenge")
        root.configure(bg=PAGE)
        root.minsize(520, 440)
        self.pack(fill="both", expand=True)
        self.bind("<Destroy>", lambda event: event.widget is self and self.timer and root.after_cancel(self.timer))
        root.bind("<Escape>", lambda _: self.menu())
        root.bind("<Control-r>", lambda _: self.begin(self.level) if self.round else None)
        for n in rules.LEVELS:
            root.bind(str(n), lambda _, n=n: self.begin(n) if self.page == "menu" else None)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.menu()

    # small helpers

    def fresh(self, page):
        """An empty page. The old timer is stopped here, so an earlier round can never end a new one."""
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.page = page
        for child in self.winfo_children():
            child.destroy()

    def text(self, words, size=12, color=INK, bold=False, **pack):
        label = tk.Label(self, text=words, font=(FACE, size, "bold" if bold else "normal"), fg=color, bg=PAGE, wraplength=460, justify="left")
        label.pack(anchor="w", **pack)
        return label

    def button(self, words, action, main=False, where=None, **pack):
        b = tk.Button(where or self, text=words, command=action, font=(FACE, 12, "bold" if main else "normal"), relief="flat", bd=0, padx=16, pady=9, cursor="hand2", bg=MAIN if main else LINE, fg="white" if main else INK, activebackground=INK, activeforeground="white", highlightthickness=3, highlightbackground=PAGE, highlightcolor=INK)
        b.bind("<Return>", lambda _: b.invoke())
        b.pack(**(pack or {"anchor": "w", "fill": "x", "pady": 3}))
        return b

    # pages

    def menu(self):
        self.fresh("menu")
        self.round = None
        self.text("Math challenge", 26, bold=True)
        self.text(f"As many as you can in {self.seconds:g} seconds.", 13, SOFT, pady=(0, 14))
        self.levels = [self.button(f"{n}   {name}", lambda n=n: self.begin(n)) for n, name in rules.LEVELS.items()]
        self.text("Press 1 to 4, or Tab and Enter", 11, SOFT, pady=(12, 0))
        self.levels[self.level - 1].focus_set()

    def begin(self, level):
        self.fresh("play")
        self.level = level
        self.round = rules.Challenge(level, self.clock(), self.seconds, self.rng)
        self.bar = tk.Canvas(self, height=10, bg=LINE, highlightthickness=0)
        self.bar.pack(fill="x")
        self.facts = self.text("", 12, SOFT, pady=(6, 26))
        self.ask = self.text(self.round.text, 40, bold=True)
        self.entry = tk.Entry(self, font=(FACE, 26), width=10, relief="flat", highlightthickness=2, highlightbackground=LINE, highlightcolor=MAIN)
        self.entry.pack(anchor="w", pady=12, ipady=6)
        self.entry.bind("<Return>", lambda _: self.submit())
        self.entry.bind("<KP_Enter>", lambda _: self.submit())
        self.entry.focus_set()
        self.reply = self.text("Write the answer and press Enter." + (" 1/2 and 0.5 are both fine." if level == 4 else ""), 13, SOFT)
        self.update_idletasks()
        self.tick()

    def tick(self):
        """Shows the time. How long the round lasts depends on the clock, not on how often this runs."""
        self.timer = None
        now = self.clock()
        if self.round.over(now):
            return self.result()
        left = self.round.left(now)
        self.facts.configure(text=f"{left:.0f} seconds, {self.round.right} right")
        self.bar.delete("all")
        self.bar.create_rectangle(0, 0, self.bar.winfo_width() * left / self.seconds, 10, fill=MAIN if left > 10 else BAD, width=0)
        self.timer = self.root.after(100, self.tick)

    def submit(self):
        if self.page != "play":
            return
        now, asked, answer, given = self.clock(), self.round.text, self.round.answer, self.entry.get()
        if self.round.over(now):  # the time ran out between two ticks
            return self.result()
        right = self.round.submit(given, now)
        if right is None:
            self.reply.configure(text="That is not a number. Try again." if given.strip() else "Write a number first.", fg=BAD)
            return
        self.reply.configure(text=f"✓ {asked} = {rules.show(answer)}" if right else f"✗ {asked} = {rules.show(answer)}, not {given.strip()}", fg=GOOD if right else BAD)
        self.entry.delete(0, "end")
        self.ask.configure(text=self.round.text)

    def result(self):
        self.fresh("result")
        r = self.round
        self.text(f"{r.right} right", 34, bold=True)
        facts = f"of {len(r.answers)} answers. Best row: {r.streak}." + (f" Usual time: {r.pace:.1f} seconds." if r.pace is not None else "")
        self.text(facts if r.answers else "No answer this time. Try an easier level.", 13, SOFT, pady=(0, 12))
        wrong = [a for a in r.answers if not a[3]]
        if wrong:
            self.text("Look at these again", 14, bold=True, pady=(4, 2))
            for asked, answer, given, *_ in wrong[-5:]:
                self.text(f"{asked} = {rules.show(answer)}, you wrote {given}", 13)
            if len(wrong) > 5:
                self.text(f"and {len(wrong) - 5} more", 12, SOFT)
        row = tk.Frame(self, bg=PAGE)
        row.pack(anchor="w", pady=(18, 0))
        again = self.button("Once more", lambda: self.begin(self.level), True, row, side="left")
        self.button("Other level", self.menu, False, row, side="left", padx=8)
        self.timer = self.root.after(400, again.focus_set)  # Enter from the last answer must not start a new round

    def close(self):
        self.fresh("closed")
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("560x500")
    Window(root)
    root.mainloop()
