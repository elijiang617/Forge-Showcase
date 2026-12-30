"""Starts Blender for you: py make.py --steps 14 --width 1.2, or py make.py --height 2.7

Blender runs without a window, with factory settings and without scripts from files. Your own scenes and settings are not touched.
"""

import glob
import os
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).parent


def blender():
    found = os.environ.get("BLENDER") or shutil.which("blender")
    return found or next(iter(sorted(glob.glob(r"C:\Program Files\Blender Foundation\Blender *\blender.exe"), reverse=True)), None)


def run(args, scene=None, seconds=600):
    program = blender()
    if not program:
        raise FileNotFoundError("Blender was not found. Install it from blender.org, or set BLENDER to its program file.")
    command = [program, "--background", "--factory-startup", "--disable-autoexec", *([str(scene)] if scene else []), "--python-exit-code", "1", "--python", str(HERE / "build.py"), "--", *args]
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=seconds)


if __name__ == "__main__":
    args = sys.argv[1:]
    at = next((i for i, a in enumerate(args) if a.split("=")[0] == "--out"), None)
    if at is None:
        args += ["--out", str(HERE / "out")]
    elif "=" in args[at]:
        args[at:at + 1] = args[at].split("=", 1)
    try:
        done = run(args)
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
    said = [line for line in done.stdout.splitlines() if line.startswith("STAIRS")]
    print("\n".join(said) or done.stdout[-1500:] + done.stderr[-1500:])
    if done.returncode == 0:
        print("Saved in", args[args.index("--out") + 1])
    sys.exit(done.returncode)
