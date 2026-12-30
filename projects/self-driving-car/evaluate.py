"""An exam on tracks that nobody learned on: every driver gets the same tracks and the same starts.

    .venv\\Scripts\\python evaluate.py runs\\imitate-1-...  [more runs]
"""

import argparse
import json
import pathlib
import statistics

from camera import Camera
from drivers import Looking, Random, Scripted, Sight
from env import TEST, road
from sim import World

SECONDS = 150


def exam(make, sees, tracks=TEST, every=6):
    """One lap on each track. `sees` tells whether the driver gets only the picture and its speed."""
    camera, rows = Camera(), []
    for seed in tracks:
        track, ground = road(seed)
        world, driver, off, move = World(track), make(track, seed), [], None
        while not (world.crashed or world.done) and world.time < SECONDS:
            if world.steps % every == 0:
                move = driver.drive(Sight(camera.look(world, ground), world.speed) if sees else world)
                off.append(abs(world.side))
            world.step(move)
        rows.append({"track": seed, "end": "lap" if world.done else "crash" if world.crashed else "time", "seconds": round(world.time, 1), "share": round(max(0.0, min(1.0, world.driven / track.length)), 3), "off": round(statistics.mean(off), 2)})
    return rows


def short(rows):
    laps = [r for r in rows if r["end"] == "lap"]
    return {"tracks": len(rows), "laps": len(laps), "crashes": sum(r["end"] == "crash" for r in rows), "road driven": round(statistics.mean(r["share"] for r in rows), 3), "metres off the middle": round(statistics.mean(r["off"] for r in rows), 2), "seconds for a lap": round(statistics.mean(r["seconds"] for r in laps), 1) if laps else None}


def main(args=None):
    options = argparse.ArgumentParser(prog="evaluate.py")
    options.add_argument("runs", nargs="*")
    options.add_argument("--out", help="write the numbers of every track to this JSON file")
    chosen = options.parse_args(args)
    camera = Camera()
    drivers = {"Random": (lambda t, s: Random(s), False), "Scripted, knows the road": (lambda t, s: Scripted(), False), "Picture and rules": (lambda t, s: Looking(camera, t.half), True)}
    for run in chosen.runs:
        from policy import Neural, load
        net, about = load(pathlib.Path(run) / "net.pt")
        name = f"Network, {about['method']}, seed {about['seed']}, {about['minutes']} min"
        drivers[f"{name}, {run}" if name in drivers else name] = (lambda t, s, n=net: Neural(n), True)
    found = {name: exam(*how) for name, how in drivers.items()}
    for name, rows in found.items():
        print(f"{name}: {short(rows)}")
    if chosen.out:
        pathlib.Path(chosen.out).write_text(json.dumps({n: {"short": short(r), "tracks": r} for n, r in found.items()}, indent=1), "utf-8")
    return found


if __name__ == "__main__":
    main()
