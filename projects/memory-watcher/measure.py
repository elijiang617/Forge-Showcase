"""Measures one version of one case in a program of its own, and only itself.

    py measure.py history before --rounds 40

It prints one line of JSON for each round. A program of its own starts empty, so that one measurement cannot disturb the next.
Memory is measured in a second pass, because watching every allocation makes Python slower. The times come from the first pass.
"""

import argparse
import contextlib
import gc
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import tracemalloc

import cases

ROUNDS, MOST_ROUNDS, MOST_BYTES = 40, 400, 200_000_000
WITHOUT_LIMIT = 5_000_000  # the largest file if this computer sets no limit for the memory. As rows it takes many times its size
WARM = 5  # the first rounds load modules and fill caches, so they do not count for the trend


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in ("peak_set", "set", "a", "b", "c", "d", "page", "peak_page", "private")]
    kernel = ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]

    class Limits(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [("times", ctypes.c_int64 * 2), ("flags", wintypes.DWORD), ("sets", ctypes.c_size_t * 2), ("programs", wintypes.DWORD), ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD * 2),
                    ("io", ctypes.c_uint64 * 6), ("process", ctypes.c_size_t), ("job", ctypes.c_size_t), ("peaks", ctypes.c_size_t * 2)]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]


def process_memory():
    """This whole process in bytes: (what is in the working memory now, what Windows promised to it alone). Nothing on other systems."""
    if sys.platform != "win32":
        return None, None
    found = Counters()
    found.cb = ctypes.sizeof(found)
    return (found.set, found.private) if kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(found), found.cb) else (None, None)


def limit_memory(most):
    """Windows gives this process no more than `most` bytes. Asking for more is then a MemoryError, before the computer runs short. Returns if it is in force."""
    if sys.platform != "win32":
        return False
    job, limits = kernel.CreateJobObjectW(None, None), Limits(flags=0x100, process=most)  # 0x100: a limit for each process
    return bool(job and kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)) and kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()))


def rounds(case, version, count, say):
    """Two passes over the same work: first the time, then the memory."""
    first = case()
    times, answers = [], hashlib.sha256()
    try:
        for n in range(count):
            start = time.perf_counter()
            answer = getattr(first, version)(n)
            times.append(time.perf_counter() - start)
            answers.update(repr(answer).encode())
            del answer
    finally:
        first.close()
    del first
    gc.collect()
    say({"kind": "time", "ms": round(sorted(times)[len(times) // 2] * 1000, 3), "answers": answers.hexdigest()})
    process_memory()  # what the measuring itself needs is loaded before the counting starts
    tracemalloc.start(1)
    second = case()
    try:
        before = tracemalloc.take_snapshot()
        gc.collect()
        empty = tracemalloc.get_traced_memory()[0]
        for n in range(count):
            tracemalloc.reset_peak()
            getattr(second, version)(n)
            gc.collect()  # what is still there now is really held by somebody
            now, peak = tracemalloc.get_traced_memory()
            say({"kind": "round", "n": n + 1, "kept": max(0, now - empty), "peak": max(0, peak - empty), **dict(zip(("process", "promised"), process_memory())), "files": second.opened()})
            if now > MOST_BYTES:  # for systems where the limit above does not exist
                raise MemoryError
        only = [tracemalloc.Filter(True, cases.__file__), tracemalloc.Filter(True, "*csv.py")]
        after = tracemalloc.take_snapshot()
        held = [s for s in after.filter_traces(only).compare_to(before.filter_traces(only), "lineno") if s.size_diff > 1000][:4]
        lines = pathlib.Path(cases.__file__).read_text("utf-8").splitlines()
        say({"kind": "held", "lines": [{"file": pathlib.Path(s.traceback[0].filename).name, "line": s.traceback[0].lineno, "bytes": s.size_diff, "pieces": s.count_diff,
                                         "text": lines[s.traceback[0].lineno - 1].strip() if s.traceback[0].filename == cases.__file__ else ""} for s in held]})
        say({"kind": "bad", "rows": second.bad // max(1, n + 1)})
    finally:
        second.close()
        tracemalloc.stop()


def trend(values):
    """How much `values` rise in each round: the slope of the line that fits best, after the first rounds."""
    values = values[WARM:] if len(values) > 2 * WARM else values
    if len(values) < 2:
        return 0.0
    middle, mean = (len(values) - 1) / 2, sum(values) / len(values)
    return sum((i - middle) * (v - mean) for i, v in enumerate(values)) / sum((i - middle) ** 2 for i in range(len(values)))


def verdict(result):
    """What the numbers say, in one sentence. 2 KB for each round is the noise of measuring."""
    if not result["rounds"]:
        return "unknown", "Not one round could be measured."
    kept, files = trend([r["kept"] for r in result["rounds"]]), trend([r["files"] for r in result["rounds"]])
    if files > 0.5:
        return "grows", f"One more file stays open in each round. At the end {result['rounds'][-1]['files']} are open."
    if kept > 2048:
        return "grows", f"It keeps {size(kept)} more after each round."
    return "level", "What it keeps stays level."


def same_work(results):
    """Did both versions give the same answers? Otherwise their numbers cannot be compared. True as long as one of them is missing."""
    found = [(r["answers"], r["bad"]) for r in results.values() if r["state"] == "done" and r["answers"] and not r["notes"]]
    return len(set(found)) < 2


def size(n):
    return f"{n / 1_000_000:.1f} MB" if abs(n) >= 1_000_000 else f"{n / 1000:.0f} KB" if abs(n) >= 1000 else f"{n:.0f} B"


class Halted(Exception):
    """Somebody pressed Stop while the file was copied."""


@contextlib.contextmanager
def table(file=None, halt=lambda: False):
    """A copy of the file, or a practice file. Before and after read the same one, also if yours changes meanwhile. It is removed at the end, also after a stop."""
    with tempfile.TemporaryDirectory(prefix="memory-watcher-", ignore_cleanup_errors=True) as folder:
        copy = os.path.join(folder, "table.csv")
        if file:
            with open(file, "rb") as old, open(copy, "wb") as new:  # in pieces, so that Stop also works with a very large file
                while piece := old.read(1_000_000):
                    if halt():
                        raise Halted
                    new.write(piece)
        else:
            cases.make_file(copy)
        yield copy


class Run:
    """One measurement in a program of its own, which reads `file`. `stop` ends it at once."""

    def __init__(self, case, version, count, file):
        args = [sys.executable.replace("pythonw", "python"), "-B", __file__, case, version, "--rounds", str(count), "--file", str(file)]
        self.result = {"rounds": [], "ms": None, "answers": "", "held": [], "notes": [], "bad": 0, "state": "running", "problem": ""}
        self.program = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.stopped = False

    def read(self, on_round=lambda _: None):
        """Take the numbers as they come. Returns the result."""
        with self.program as program:
            for line in program.stdout:
                try:
                    said = json.loads(line)
                except ValueError:
                    break  # it was stopped in the middle of a line
                kind = said.pop("kind")
                if kind == "round":
                    self.result["rounds"].append(said)
                    on_round(said)
                elif kind == "time":
                    self.result["ms"], self.result["answers"] = said["ms"], said["answers"]
                elif kind == "held":
                    self.result["held"] = said["lines"]
                elif kind == "bad":
                    self.result["bad"] = said["rows"]
                elif kind == "note":
                    self.result["notes"].append(said["text"])
            wrong = program.stderr.read().strip()
        self.result["state"] = "stopped" if self.stopped else "failed" if program.returncode else "done"
        self.result["problem"] = wrong.splitlines()[-1] if wrong and program.returncode and not self.stopped else ""
        return self.result

    def stop(self):
        self.stopped = True
        self.program.kill()


def main(args=None):
    options = argparse.ArgumentParser(prog="measure.py")
    options.add_argument("case", choices=cases.ALL)
    options.add_argument("version", choices=("before", "after"))
    options.add_argument("--rounds", type=int, default=ROUNDS)
    options.add_argument("--file", help="a CSV file with a column `value`. Without it, a practice file is made and removed again")
    chosen = options.parse_args(args)
    if not 1 <= chosen.rounds <= MOST_ROUNDS:
        options.error(f"--rounds must be from 1 to {MOST_ROUNDS}")
    say = lambda said: print(json.dumps(said), flush=True)
    if not limit_memory(MOST_BYTES) and chosen.file and os.path.getsize(chosen.file) > WITHOUT_LIMIT:
        sys.exit(f"This computer sets no limit for the memory, so only files up to {size(WITHOUT_LIMIT)} are measured.")
    try:
        with contextlib.nullcontext(chosen.file) if chosen.file else table() as file:
            rounds(lambda: cases.ALL[chosen.case](file), chosen.version, chosen.rounds, say)
    except MemoryError:
        say({"kind": "note", "text": f"Stopped early, because it needed more than {size(MOST_BYTES)}."})


if __name__ == "__main__":
    try:
        main()
    except (OSError, UnicodeDecodeError) as error:
        sys.exit(f"The file could not be read: {error}")
