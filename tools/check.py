"""Stops a site that the owner did not approve. GitHub runs it before every deployment.

    python tools/check.py               fails unless approved.json names exactly the files that are here
    python tools/check.py --what        lists what differs, for a look before the approval

approved.json is written when the owner approves in Forge. It holds the check sum of every file, so one changed letter needs a new approval.
"""

import hashlib, json, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parents[1]
LIST = "approved.json"


def files(place=HERE):
    """What Git would publish: every file that it knows or that is new, and nothing that is ignored."""
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=place, capture_output=True, check=True).stdout.decode("utf-8")
    return {p: hashlib.sha256((place / p).read_bytes()).hexdigest() for p in sorted(set(out.split("\0"))) if p and p != LIST and (place / p).is_file()}


def differences(place=HERE):
    now = files(place)
    said = json.loads((place / LIST).read_text("utf-8")) if (place / LIST).is_file() else {"files": {}}
    was = said["files"]
    found = [("new", p) for p in now if p not in was] + [("changed", p) for p in now if p in was and was[p] != now[p]] + [("gone", p) for p in was if p not in now]
    if not (place / "LICENSE").is_file():
        found.append(("missing", "LICENSE"))
    return found


if __name__ == "__main__":
    found = differences()
    for kind, path in found:
        print(f"{kind:8} {path}")
    print("Everything here was approved by the owner." if not found else f"{len(found)} files wait for the owner's approval.")
    sys.exit(bool(found) and "--what" not in sys.argv)
