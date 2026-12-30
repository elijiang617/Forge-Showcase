"""Compares every Windows program of the release with its check sum. GitHub runs it before every deployment.

    python tools/downloads.py               reads them from the release
    python tools/downloads.py <folder>      reads them from a folder, for a try before the release exists
"""

import hashlib, json, pathlib, sys, urllib.request

HERE = pathlib.Path(__file__).resolve().parents[1]


def check(folder=None):
    place = json.loads((HERE / "site/public.json").read_text("utf-8"))
    bad, seen = [], 0
    for d in json.loads((HERE / "site/downloads.json").read_text("utf-8")):
        if not d["works"] or (HERE / "downloads" / d["file"]).is_file():
            continue
        seen += 1
        sum_ = hashlib.sha256()
        try:
            with open(pathlib.Path(folder) / d["file"], "rb") if folder else urllib.request.urlopen(f"{place['repository']}/releases/download/{place['release']}/{d['file']}", timeout=60) as r:
                while part := r.read(1 << 20):
                    sum_.update(part)
        except OSError as exc:
            bad.append(f"{d['file']}: {exc}")
            continue
        if sum_.hexdigest() != d["sha256"]:
            bad.append(f"{d['file']} is another file than the listed one")
    return seen, bad


if __name__ == "__main__":
    seen, bad = check(*sys.argv[1:])
    print(f"{seen - len(bad)} of {seen} Windows programs are the listed ones", *bad, sep="\n")
    sys.exit(bool(bad))
