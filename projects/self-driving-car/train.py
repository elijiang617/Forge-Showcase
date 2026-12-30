"""A short training on the processor. It stops by itself after the minutes you give, and all trainings of 24 hours together get ten.

    .venv\\Scripts\\python train.py imitate --minutes 2      copies the scripted driver, and practises what goes wrong
    .venv\\Scripts\\python train.py reinforce --minutes 5    learns from points alone (PPO)

Every run gets a folder under `runs` with its settings, its seed, a log and the network.
The scripted driver is a teacher: it knows the road. The network never does. It gets the picture and the speed.
"""

import argparse
import csv
import json
import pathlib
import time

import numpy as np
import torch

import env as task
from drivers import Scripted
from policy import Net, batch, save

MOST_MINUTES = 10
HERE = pathlib.Path(__file__).parent


class Log:
    def __init__(self, folder, about):
        folder.mkdir(parents=True)
        self.folder, self.start, self.about, self.learned = folder, time.time(), about, 0  # `learned` counts the corrections of the network
        self._write()
        self.file = open(folder / "log.csv", "w", encoding="utf-8", newline="")
        self.rows = csv.writer(self.file)

    def _write(self):
        (self.folder / "config.json").write_text(json.dumps(self.about, indent=1), "utf-8")

    def close(self):
        self.file.close()
        self.about |= {"seconds": round(time.time() - self.start, 1), "corrections": self.learned}
        self._write()

    def add(self, **what):
        if self.file.tell() == 0:
            self.rows.writerow(["seconds", *what])
        self.rows.writerow([round(time.time() - self.start, 1), *what.values()])
        self.file.flush()
        print(f"{time.time() - self.start:6.0f} s  " + "  ".join(f"{k} {v}" for k, v in what.items()), flush=True)


class Until:
    """The end of the training. It is asked at every decision and every correction, so nothing goes on after it."""

    def __init__(self, seconds, clock=time.monotonic):
        self.clock, self.end = clock, clock() + seconds

    def over(self):
        return self.clock() >= self.end


def teacher(world, driver):
    move = driver.drive(world)
    return np.array([move.steer, move.push - move.brake], np.float32)


def imitate(net, until, seed, log):
    """The network drives more and more itself, and the teacher says what would have been right (DAgger)."""
    dice, car, driver = np.random.default_rng(seed), task.CarEnv(), Scripted(most=10.0)
    way = torch.optim.Adam(net.parameters(), 1e-3)
    seen, right, turn, decisions = [], [], 0, 0
    now, _ = car.reset(seed=seed)
    while True:
        ends, share = [], max(0.0, 1 - turn / 4)  # how often the teacher drives
        for _ in range(1500):
            if until.over():
                return decisions
            decisions += 1
            good = teacher(car.world, driver)
            seen.append(now)
            right.append(good)
            with torch.no_grad():
                own = net(*batch([now]))[0][0].numpy()
            action = good if dice.random() < share else own
            now, _, over, cut, about = car.step(action + dice.normal(0, 0.1, 2))
            if over or cut:
                ends.append(about)
                now, _ = car.reset()
        seen, right = seen[-40000:], right[-40000:]
        pictures, speeds = batch(seen)
        wanted, wrong = torch.from_numpy(np.stack(right)), []
        for _ in range(min(400, 60 * (turn + 1))):
            if until.over():
                return decisions
            pick = torch.from_numpy(dice.integers(len(seen), size=256))
            loss = ((net(pictures[pick], speeds[pick])[0] - wanted[pick]) ** 2 * torch.tensor([4.0, 1.0])).mean()
            way.zero_grad()
            loss.backward()
            way.step()
            log.learned += 1
            wrong.append(float(loss.detach()))
        turn += 1
        log.add(turn=turn, examples=len(seen), error=round(float(np.mean(wrong[-50:])), 4), drives=len(ends), laps=sum(e["end"] == "lap" for e in ends), metres=round(float(np.mean([e["metres"] for e in ends])) if ends else 0))


def paid(points, later=0.0):
    """What one decision is worth to the network: its points on the small scale that the network counts in, and what it expects `later`, which is on that scale already."""
    return points / 10 + 0.99 * later


def credit(rewards, worths, overs, after):
    """How much better each decision was than expected (generalized advantage estimation). Rows are decisions, columns are cars, `after` is expected after the last row."""
    better, gains = torch.zeros_like(after), []
    for reward, worth, over in zip(reversed(rewards), reversed(worths), reversed(overs)):
        better = reward + 0.99 * after * (1 - over) - worth + 0.99 * 0.95 * (1 - over) * better
        gains.append(better)
        after = worth
    return torch.stack(gains[::-1])


def reinforce(net, until, seed, log, cars=8, length=256):
    """Proximal policy optimization: try, look what earned more than expected, and do a little more of it."""
    torch.manual_seed(seed)
    all_cars = [task.CarEnv() for _ in range(cars)]
    now = [c.reset(seed=seed * 1000 + i)[0] for i, c in enumerate(all_cars)]
    way = torch.optim.Adam(net.parameters(), 3e-4)
    turn, decisions, sums = 0, 0, [0.0] * cars
    while True:
        kept, ends, points = [], [], []
        for _ in range(length):
            if until.over():
                return decisions
            decisions += cars
            pictures, speeds = batch(now)
            with torch.no_grad():
                middle, worth = net(pictures, speeds)
                chance = torch.distributions.Normal(middle, net.spread.exp())
                action = chance.sample()
                likely = chance.log_prob(action).sum(1)
            rewards, overs = [], []
            for i, c in enumerate(all_cars):
                now[i], reward, over, cut, about = c.step(action[i].numpy())
                sums[i] += reward
                later = 0.0
                if cut and not over:  # the time was over, not the drive: what would have come still counts
                    with torch.no_grad():
                        later = float(net(*batch([now[i]]))[1])
                if over or cut:
                    ends.append(about)
                    points.append(sums[i])
                    sums[i] = 0.0
                    now[i] = c.reset()[0]
                rewards.append(paid(reward, later))
                overs.append(over or cut)
            kept.append((pictures, speeds, action, likely, worth, torch.tensor(rewards, dtype=torch.float32), torch.tensor(overs, dtype=torch.float32)))
        with torch.no_grad():
            after = net(*batch(now))[1]
        gain = credit([k[5] for k in kept], [k[4] for k in kept], [k[6] for k in kept], after).flatten()
        pictures, speeds, action, likely, worth = (torch.cat([k[i] for k in kept]) for i in range(5))
        target, gain = gain + worth, (gain - gain.mean()) / (gain.std() + 1e-8)
        for _ in range(4):
            for pick in torch.randperm(len(gain)).split(512):
                if until.over():
                    return decisions
                middle, value = net(pictures[pick], speeds[pick])
                chance = torch.distributions.Normal(middle, net.spread.clamp(-2.5, 0).exp())
                ratio = (chance.log_prob(action[pick]).sum(1) - likely[pick]).exp()
                loss = -torch.min(ratio * gain[pick], ratio.clamp(0.8, 1.2) * gain[pick]).mean() + 0.5 * (value - target[pick]).pow(2).mean() - 0.002 * chance.entropy().sum(1).mean()
                way.zero_grad()
                loss.backward()
                nn_clip(net)
                way.step()
                log.learned += 1
        turn += 1
        if turn % 5 == 0 or turn == 1:
            log.add(turn=turn, decisions=decisions, drives=len(ends), laps=sum(e["end"] == "lap" for e in ends), crashes=sum(e["end"] == "crash" for e in ends), metres=round(float(np.mean([e["metres"] for e in ends])) if ends else 0), points=round(float(np.mean(points)) if points else 0, 1), spread=round(float(net.spread.detach().exp().mean()), 3))


def spent(folder):
    """Minutes of all trainings in this folder that began in the last 24 hours. One that is still running, or was cut off, counts with all it asked for."""
    minutes = 0.0
    for file in pathlib.Path(folder).glob("*/config.json"):
        if time.time() - file.stat().st_ctime < 24 * 3600:
            about = json.loads(file.read_text("utf-8"))
            minutes += about["seconds"] / 60 if "seconds" in about else about["minutes"]
    return minutes


def nn_clip(net):
    torch.nn.utils.clip_grad_norm_(net.parameters(), 0.5)


def main(args=None):
    options = argparse.ArgumentParser(prog="train.py")
    options.add_argument("method", choices=("imitate", "reinforce"))
    options.add_argument("--minutes", type=float, default=2)
    options.add_argument("--seed", type=int, default=1)
    options.add_argument("--out", default=str(HERE / "runs"))
    chosen = options.parse_args(args)
    if not 0 < chosen.minutes <= MOST_MINUTES:
        options.error(f"--minutes must be more than 0 and at most {MOST_MINUTES}")
    if spent(chosen.out) + chosen.minutes > MOST_MINUTES:
        options.error(f"{spent(chosen.out):.1f} of {MOST_MINUTES} minutes for 24 hours are used. Ask for less, or go on tomorrow")
    torch.manual_seed(chosen.seed)
    torch.set_num_threads(4)  # the computer stays usable
    about = {"method": chosen.method, "seed": chosen.seed, "minutes": chosen.minutes, "tracks": [task.TRAIN.start, task.TRAIN.stop - 1], "torch": torch.__version__.split("+")[0], "numpy": np.__version__, "physics": __import__("sim").VERSION,
             "points": {"crash": task.CRASH, "lap": task.LAP, "idle": task.IDLE, "jerk": task.JERK, "new metre": 1.0}}
    name = f"{chosen.method}-{chosen.seed}-{time.strftime('%Y%m%d-%H%M%S')}"
    folder = next(f for f in (pathlib.Path(chosen.out) / f"{name}{more}" for more in ("", *(f"-{i}" for i in range(2, 100)))) if not f.exists())
    log, net = Log(folder, about), Net()
    try:
        about["decisions"] = {"imitate": imitate, "reinforce": reinforce}[chosen.method](net, Until(chosen.minutes * 60), chosen.seed, log)
        if not log.learned:
            print("The time was over before it could learn anything. Give it more minutes.")
    finally:
        log.close()
        save(net, folder / "net.pt", about)
    print(f"Saved in {folder}")
    return folder


if __name__ == "__main__":
    main()
