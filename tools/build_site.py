"""Writes the showcase as plain pages. Nothing is fetched from the internet, and every link is relative.

    py -3.14 showcase/tools/build_site.py             the owner's preview in showcase/public, with pictures that still wait for a look
    py -3.14 showcase/tools/build_site.py --export    a copy for the public in showcase/build/export, only with approved pictures

In the public repository it lies in tools, always writes the public pages to build/site, and links the Windows programs to the release.

Change the data (project.json, site/*.json) or this file, never the pages: they are written again each time.
"""

import datetime, hashlib, html, io, json, os, pathlib, re, shutil, sys, zipfile

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "tools"))
try:
    import pictures  # the owner's list, with those that wait
except ImportError:
    class pictures:
        """The public repository holds the approved ones only."""
        PICTURES = HERE / "pictures"
        read = staticmethod(lambda: load("pictures.json", {}))
try:
    from pack import private  # knows the names of the owner's computer, so it stays there
except ImportError:
    private = lambda data: None

SITE = HERE / "site"
OUTSIDE = json.loads((SITE / "public.json").read_text("utf-8"))  # where the public copy lives
IN_PUBLIC = (HERE / "downloads").is_dir()  # this is the public repository itself
FILES = pathlib.Path(os.environ.get("DOWNLOADS") or HERE / ("downloads" if IN_PUBLIC else "build/downloads"))
REFERENCE = "Reference: made by Claude Code in a development session, from a specification by Codex. Forge did not build it"
KINDS = {"play": "Play in the browser", "windows": "Windows download", "watch": "3D or replay"}
MOMENTS = {"start": "At the start", "active": "In use", "done": "At the end"}
PLAY = {"quiz-game": ["index.html", "app.js", "questions.js", "quiz.js", "style.css"], "pig-dice": ["index.html"], "study-planner": ["dist/index.html", "dist/planner.js", "dist/licenses.txt"]}
e = lambda text: html.escape(str(text), quote=True)


def load(name, empty=None):
    file = SITE / name
    return json.loads(file.read_text("utf-8")) if file.is_file() else empty


def marks(text):
    """The few marks that the changelog uses."""
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", re.sub(r"`([^`]+)`", r"<code>\1</code>", e(text))))


def size(n):
    return f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{max(1, round(n / 1e3))} KB"


def share(n, of):
    return f"{n} of {of}" + (f", {round(100 * n / of)}%" if of else "")


def day(iso):
    return datetime.datetime.fromisoformat(iso).strftime("%B %d, %Y").replace(" 0", " ")


def words(names):
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)


def readme(folder):
    """What a project says about itself: {"good", "limits", "next"}, from its own README."""
    file = folder / "README.md"
    text = file.read_text("utf-8") if file.is_file() else ""
    find = lambda pattern: (m[1].strip() if (m := re.search(pattern, text, re.M)) else "")
    return {"good": find(r"^- \*\*Good at:\*\* (.+)$"), "limits": find(r"^- \*\*Limits[^*]*\*\*:? ?(.+)$"), "next": find(r"^\*\*Next:\*\* (.+)$")}


def bundle(slug, folder, pairs):
    """The source ZIP of a project that Forge added. The same files give the same ZIP."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in pairs:
            info = zipfile.ZipInfo(f"{slug}/{f.relative_to(folder).as_posix()}", (2026, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, f.read_bytes())
    return data.getvalue()


class Site:
    def __init__(self, out, public):
        self.out, self.public = out, public
        self.pictures, self.downloads, self.bench = pictures.read(), [d for d in load("downloads.json", []) if d["works"]], load("benchmark.json", {"rows": [], "funnel": {}, "starts": {}, "limits": {}})
        self.made = {}
        self.refused = [d for d in load("downloads.json", []) if not d["works"]]
        self.releases, self.steps = load("releases.json", {"releases": [], "problems": [], "next": []}), sorted((json.loads(x) for x in (SITE / "progress.jsonl").read_text("utf-8").splitlines()), key=lambda s: datetime.datetime.fromisoformat(s["when"]))
        self.apps = []
        for file in HERE.glob("projects/*/project.json"):
            a = json.loads(file.read_text("utf-8")) | {"slug": file.parent.name}
            ran = file.parent / "tests/last_run.json"
            a["ran"] = json.loads(ran.read_text("utf-8")) if ran.is_file() else None
            a["forge"] = a.get("origin") == "forge"  # added by the owner with "Add to Showcase"
            a["says"] = readme(file.parent) | load("about.json", {}).get(a["slug"], {}) | {k: a[k] for k in ("about", "good", "limits", "next") if a.get(k)}
            if a["forge"]:
                self.add_forge(a, file.parent)
            a["files"] = [d for d in self.downloads if d["project"] == a["slug"]]
            a["does"] = ["play"] * (a["slug"] in PLAY or a["forge"] and a["start"] == "index.html") + ["windows"] * any(d["kind"] == "windows" for d in a["files"]) + ["watch"] * (a["slug"] in ("self-driving-car", "blender-stairs"))
            self.apps.append(a)
        self.apps.sort(key=lambda a: a["order"])
        self.waiting = 0

    def add_forge(self, a, folder):
        """A project from Forge has its files in a folder of their own, and its ZIP is made here."""
        files = sorted(f for f in (folder / "files").rglob("*") if f.is_file())
        data, name = bundle(a["slug"], folder / "files", files), f'{a["slug"]}-{a["version"]}-source.zip'
        self.made[name] = data
        self.downloads.append({"file": name, "project": a["slug"], "kind": "source", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "start": a["start"], "needs": a["libraries"], "tested": "Not tried", "works": True})

    def origin(self, a):
        if not a["forge"]:
            return REFERENCE
        m = a["made"]
        return f'Built with Forge: {m["builds"]} finished build{"s" * (m["builds"] != 1)} by an AI agent, {m["reviews"]} AI review{"s" * (m["reviews"] != 1)}' if m["builds"] else "Added by the owner. Forge has no record of a real AI build for it"

    def link(self, d, up):
        """Small files are part of the site. The Windows programs are large, so the public copy takes them from the release."""
        return f'{OUTSIDE["repository"]}/releases/download/{OUTSIDE["release"]}/{d["file"]}' if IN_PUBLIC and d["file"] not in self.made and not (FILES / d["file"]).is_file() else f'{up}downloads/{d["file"]}'

    # ---- Pieces ----

    def picture(self, name, up, big=True, alt=None):
        p = self.pictures.get(name)
        file = pictures.PICTURES / f"{name}.png"
        good = p and file.is_file() and hashlib.sha256(file.read_bytes()).hexdigest() == p["sha256"] and (p["reviewed"] or not self.public)
        if not good:
            self.waiting += bool(p)
            return '<div class="nopic">The picture waits for the owner to look at it</div>' if p else ""
        place = self.out / "pictures" / f"{name}.png"
        place.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, place)
        image = f'<img src="{up}pictures/{name}.png" width="{p["wide"]}" height="{p["high"]}" loading="lazy" alt="{e(alt or p["caption"])}">'
        return f'<a class="shot" href="{up}pictures/{name}.png">{image}</a>' if big else image

    def cover(self, a):
        """The picture of a card. In public, a card without an approved one has no empty box."""
        shown = self.picture(a["slug"] + ("/active" if a["slug"] + "/active" in self.pictures else "/done"), "", big=False)
        return f'<a class="cover" href="app/{a["slug"]}.html" tabindex="-1" aria-hidden="true">{shown}</a>\n' if shown and not (self.public and shown.startswith("<div")) else ""

    def page(self, file, title, about, body, scripts=()):
        up = "../" * file.count("/")
        here = lambda n: ' aria-current="page"' if n == file else ""
        links = "".join(f'<a href="{up}{n}"{here(n)}>{t}</a>' for n, t in (("index.html", "Gallery"), ("compare.html", "Compare"), ("progress.html", "Forge Progress"), ("releases.html", "Release History"))) + (f'<a href="{OUTSIDE["repository"]}">Source on GitHub</a>' if IN_PUBLIC else "")
        note = "" if self.public else '<p class="note" role="note">Owner\'s preview on this computer. Pictures here still wait for your look, and nobody else can open this page.</p>'
        place = self.out / file
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_text(f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(about)}">
<link rel="icon" href="data:,">
<link rel="stylesheet" href="{up}style.css">
</head>
<body>
<a class="skip" href="#main">Skip to the content</a>
<header class="band"><a class="brand" href="{up}index.html">Forge showcase</a><nav aria-label="Pages">{links}</nav></header>
{note}
<main id="main">
{body}
</main>
<footer class="band"><p>Forge is a local Windows app. Codex refines a wish, a person approves it, Claude Code builds it and Codex reviews it.</p><p>Written on {day(datetime.date.today().isoformat())} from the projects' own files. No tracking, and nothing is loaded from elsewhere.</p><p>The example programs with a LICENSE file are under the MIT License. The website, its pictures and the name Forge: all rights reserved.</p></footer>
{"".join(f'<script src="{up}{s}"></script>' for s in ("site.js", *scripts))}
</body>
</html>
''', "utf-8", newline="\n")

    def action(self, a, up):
        """What a visitor can do first, and it always works."""
        slug = a["slug"]
        first = f'<a class="go" href="{up}play/{slug}/index.html">Play now</a>' if "play" in a["does"] else f'<a class="go" href="{up}app/{slug}.html#watch">{"Turn it in 3D" if slug == "blender-stairs" else "Watch it drive"}</a>' if "watch" in a["does"] else ""
        win = next((d for d in a["files"] if d["kind"] == "windows"), None)
        return first + (f'<a class="{"go" if not first else "more"}" href="{self.link(win, up)}" download>For Windows, {size(win["bytes"])}</a>' if win else "")

    # ---- Pages ----

    def gallery(self):
        tests = sum(a["ran"]["run"] for a in self.apps if a["ran"])
        passed = sum(a["ran"]["run"] - a["ran"]["failed"] - a["ran"]["skipped"] for a in self.apps if a["ran"])
        own = sum(a["forge"] for a in self.apps)
        tools = sorted({t for a in self.apps for t in a["libraries"] if t in ("Python", "JavaScript", "TypeScript", "Tkinter", "SQLite", "PyTorch", "Blender (bpy)", "pygame-ce")})
        cards = "".join(f'''<li class="card" data-does="{" ".join(a["does"])}" data-made="{e("|".join(a["libraries"]))}" data-words="{e((a["name"] + " " + a["wish"] + " " + " ".join(a["libraries"])).lower())}">
{self.cover(a)}<h2><a href="app/{a["slug"]}.html">{e(a["name"])}</a></h2><p class="wish">“{e(a["wish"])}”</p><p>{e(a["says"].get("about") or "")}</p><p class="dim">{e(", ".join(a["libraries"]))}</p><p class="acts">{self.action(a, "")}</p></li>''' for a in self.apps)
        n = {k: sum(k in a["does"] for a in self.apps) for k in KINDS}
        self.page("index.html", "Forge showcase", "Small programs, each from one sentence. Play them, download them, and see how they were tested.", f'''<section class="band hero"><h1>{"Twelve" if len(self.apps) == 12 else len(self.apps)} programs, each from one sentence</h1>
<p class="lead">Play {n["play"]} of them here, download {n["windows"]} for Windows, or watch a car that steers by its camera. Every one comes with its source.</p>
<p class="dim">{passed} of {tests} tests passed when they last ran. {f"{len(self.apps) - own} are references: made" if own else "They are references: made"} by Claude Code in a development session, from specifications by Codex. {f"{own} came from Forge." if own else "Forge did not build them."} <a href="compare.html">What Forge itself makes of such wishes</a> is measured apart.</p></section>
<section class="band"><h2>What is Forge?</h2><p>A Windows app for people who want to build software with AI agents and stay in control. You describe a wish in your own words. Codex turns it into a plan, you approve it, Claude Code builds it, and Codex reviews the result. Nothing is built before your approval.</p><p>Forge is in development and cannot be downloaded yet. <a href="progress.html">How far it is</a>, and <a href="releases.html">what each version brought</a>.</p></section>
<section class="band"><form class="filter" role="search" onsubmit="return false"><label>Search <input id="find" type="search" autocomplete="off"></label><label>Show <select id="does"><option value="">everything</option>{"".join(f'<option value="{k}">{v}</option>' for k, v in KINDS.items())}</select></label><label>Made with <select id="made"><option value="">anything</option>{"".join(f"<option>{e(t)}</option>" for t in tools)}</select></label><output id="shown" for="find does made">{len(self.apps)} programs</output></form>
<ul class="cards">{cards}</ul><p id="none" hidden>Nothing fits. <button type="button" id="clear">Show everything</button></p></section>''')

    def app(self, a):
        slug = a["slug"]
        folder = HERE / "projects" / slug
        shots = [f'<figure>{self.picture(f"{slug}/{m}", "../")}<figcaption>{"" if slug == "blender-stairs" else f"<b>{t}.</b> "}{e(self.pictures[f"{slug}/{m}"]["caption"])}</figcaption></figure>' for m, t in MOMENTS.items() if f"{slug}/{m}" in self.pictures]
        rows = "".join(f'<tr><td><a href="{self.link(d, "../")}" download>{e({"source": "Source", "windows": "Windows program", "scene": "Blender scene, GLB and pictures"}[d["kind"]])}</a></td><td>{size(d["bytes"])}</td><td>{e(", ".join(d["needs"]))}</td><td>{e(d["tested"])}</td><td><code class="sum">{d["sha256"]}</code></td></tr>' for d in a["files"])
        steps = []
        if "play" in a["does"]:
            steps.append("<h3>In the browser</h3><p>Press <b>Play now</b>. Nothing is installed or sent. " + ("Your plan is saved in this browser only." if slug == "study-planner" else "") + "</p>")
        if win := next((d for d in a["files"] if d["kind"] == "windows"), None):
            steps.append(f'<h3>On Windows</h3><ol><li>Download the Windows program and choose “Extract all”.</li><li>Open the folder <b>{e(a["name"])}</b> and double-click <b>{e(win["start"])}</b>.</li></ol><p>It is 64 bit and holds {e(win["holds"])}. <b>It is not signed</b>, so Windows may ask before the first start. Compare the check sum if you want to be sure.</p>')
        start = a["start"]
        steps.append(f'<h3>From the source</h3><ol><li>Download the source and choose “Extract all”.</li><li>{"Open" if start.endswith(".html") else "Run <code>py -3.14 make.py</code> with Blender installed, in" if start == "make.py" else "Double-click"} <b>{e(start) if start != "make.py" else "its folder"}</b>.</li></ol><p>{f"Needs {e(words(a["libraries"]))}." if a["libraries"] else ""} {"The README in the ZIP has the details." if (folder / "README.md").is_file() else ""}</p>')
        for d in self.refused:
            if d["project"] == slug:
                steps.append(f'<p>There is no Windows program: {e(d["why"])}.</p>')
        watch, scripts = "", ()
        if slug == "self-driving-car":
            shutil.copyfile(SITE / "data/car.js", self.out / "car.js"); shutil.copyfile(SITE / "data/camera.jpg", self.out / "camera.jpg")
            scripts = ("car.js", "replay.js")
            watch = '''<section class="band" id="watch"><h2>Watch it drive</h2><p>A recording of real drives in the simulator, on track 3. The page plays it back and does not run the simulator.</p><div class="drive"><canvas id="road" width="900" height="620" role="img" aria-label="The track from above, with the car"></canvas><div><div class="picks" id="drivers" role="group" aria-label="Driver"></div><p id="told" aria-live="polite"></p><canvas id="eye" width="320" height="200" role="img" aria-label="What the camera of the car saw"></canvas><p class="dim" id="eyetext"></p><label class="full">Time <input id="when" type="range" min="0" value="0"></label><button type="button" id="play">Pause</button></div></div>
<h3>What the drivers can and cannot do</h3><ul><li><b>Picture and rules</b> gets only the camera picture and its own speed. Nothing in it is learned.</li><li><b>Scripted</b> knows the exact road. It shows what is possible.</li><li><b>Random keys</b> is the lowest bar.</li><li>Two small networks were trained for minutes only. The one that learned from points alone crashed in 7 of 20 laps. That is a first look and no proof of learning.</li><li>It is a flat simulation without other cars, weather or a real camera. It says nothing about a real car.</li></ul></section>'''
        if slug == "blender-stairs":
            shutil.copyfile(SITE / "data/stairs.js", self.out / "stairs.js")
            scripts = ("stairs.js", "solid.js")
            watch = '<section class="band" id="watch"><h2>Turn it in 3D</h2><p>The real shape from the Blender scene. Drag, or use the arrow keys. The wood grain is in the pictures and the scene only.</p><canvas id="solid" width="1100" height="640" tabindex="0" role="img" aria-label="A staircase in 3D. Turn it with the arrow keys"></canvas><p id="solidtext" class="dim" aria-live="polite"></p></section>'
        ran = a["ran"]
        change = (folder / "CHANGELOG.md").read_text("utf-8").split("\n", 1)[1] if (folder / "CHANGELOG.md").is_file() else f'- {a["version"]}: the first version here.'
        said = a["says"]
        tested = f'<p class="big">{ran["run"] - ran["failed"] - ran["skipped"]} of {ran["run"]}</p><p>tests passed on {day(ran["date"])}, version {e(a["version"])}. {ran["failed"]} failed and {ran["skipped"]} were skipped.</p><p><b>Review by Codex.</b> {e(a["review"])}.</p>' if ran else f'<p>No test result was added. {e(a.get("review") or "No review was added")}.</p>'
        untried = f'<h3>Nobody has tried</h3><ul>{"".join(f"<li>{e(x)}</li>" for x in a["not tested"])}</ul>' if a.get("not tested") else ""
        part = lambda title, text, none: f"<div><h2>{title}</h2><p>{marks(text[0].upper() + text[1:]) if text else none}</p></div>"
        facts = f'''<section class="band"><h2>What it is</h2><p>{e(said.get("about") or "Its maker wrote nothing about it.")}</p><p><b>Made with</b> {e(words(a["libraries"])) if a["libraries"] else "tools that were not named"}. {f'<a href="{OUTSIDE["repository"]}/tree/main/projects/{slug}">See the source</a>.' if IN_PUBLIC else ""}</p><p><b>License</b> {"MIT. You may use, change and share it, if you keep the notice. Software of others in it keeps its own license." if (folder / "LICENSE").is_file() else "All rights reserved."}</p></section>
<section class="band two">{part("Strengths", said["good"], "Nobody wrote down its strengths.")}{part("Limits and known issues", said["limits"], "Nobody wrote down its limits.")}</section>''' + (f'<section class="band"><h2>Next</h2><p>{marks(said["next"][0].upper() + said["next"][1:])}</p></section>' if said["next"] else "")
        self.page(f"app/{slug}.html", a["name"], f'{a["name"]}: {a["wish"]}', f'''<section class="band hero"><h1>{e(a["name"])}</h1><p class="lead">From the wish “{e(a["wish"])}”</p><p class="acts">{self.action(a, "../")}</p><p class="tag">{self.origin(a)}.</p></section>
{facts}{watch}{f'<section class="band"><h2>Pictures</h2><div class="shots">{"".join(shots)}</div></section>' if shots else ""}
<section class="band two"><div><h2>Start it</h2>{"".join(steps)}</div><div><h2>How it was tested</h2>{tested}{untried}</div></section>
<section class="band"><h2>Downloads</h2><div class="wide"><table><thead><tr><th>What</th><th>Size</th><th>Needs</th><th>Tried</th><th>SHA-256</th></tr></thead><tbody>{rows}</tbody></table></div></section>
<section class="band"><h2>Versions</h2><div class="log">{self.log(change)}</div></section>''', scripts)

    @staticmethod
    def log(text):
        out, inside = [], False
        for line in text.splitlines():
            point = line.startswith("- ")
            if inside != point and (point or line.strip()):
                out.append("<ul>" if point else "</ul>")
                inside = point
            if point:
                out.append(f"<li>{marks(line[2:])}</li>")
            elif line.startswith("#"):
                out.append(f"<h3>{marks(line.lstrip('# '))}</h3>")
            elif line.strip():
                out.append(f"<p>{marks(line)}</p>")
        return "".join(out) + ("</ul>" if inside else "")

    def compare(self):
        b = self.bench
        rows = {r["slug"]: r for r in b["rows"]}
        pairs, both = "", [a for a in self.apps if not a["forge"]]
        for a in both:
            r = rows.get(a["slug"], {"says": "Not started", "state": "none", "did": {}, "scores": {}, "corrections": 0, "starts": {}})
            state = "waiting" if r["state"] in ("draft", "awaiting_approval") else "none" if r["state"] == "none" else "done" if r["did"].get("reviewed") else "moving"
            sides = [("Reference", "ready", self.picture(a["slug"] + ("/active" if a["slug"] + "/active" in self.pictures else "/done"), "", alt=f'{a["name"]}, the reference') + f'<p>{a["ran"]["run"]} tests. Not scored yet: it is scored together with the others, by the same checks.</p>')]
            for key, name in (("first", "First Forge attempt"), ("corrected", "Corrected Forge attempt")):
                shot = f'{a["slug"]}/forge-{key}'
                points = r["scores"].get(key)
                sides.append((name, "", (self.picture(shot, "") if shot in self.pictures else '<div class="nopic">No result yet</div>') + f'<p>{"Scored " + str(points) + " of 100" if points is not None else e(r["says"]) if key == "first" else "Only if the review asks for a correction"}</p>'))
            pairs += f'<li class="pair" data-state="{state}"><h2><a href="app/{a["slug"]}.html">{e(a["name"])}</a></h2><p class="wish">Forge gets: “{e(r.get("wish", a["wish"]))}”</p>{f'<p class="dim">The reference was made from other words: “{e(a["wish"])}”</p>' if r.get("wish", a["wish"]) != a["wish"] else ""}<div class="sides">' + "".join(f"<div><h3>{n}</h3>{body}</div>" for n, _, body in sides) + f'</div><p class="verdict"><b>Winner:</b> none. Evidence for the comparison is missing.</p></li>'
        used = ", ".join(f'{b["starts"].get(k, 0)} of {v} {"Codex" if k == "codex" else "Claude Code"} starts' for k, v in b["limits"].items())
        self.page("compare.html", "Compare", "Twelve wishes, built by hand-led sessions and by Forge itself, scored by the same checks.", f'''<section class="band hero"><h1>The same kind of wish, built twice</h1><p class="lead">Forge gets only the sentence, an empty project and its ordinary settings. Codex refines it, the owner approves the exact plan, Claude Code builds it, and Codex reviews it.</p>
<p>So far Forge has built <b>{b["funnel"].get("built", 0)} of {len(both)}</b>. Used: {used}.</p></section>
<section class="band"><details><summary>How they are compared</summary><ul><li>The checks were written down before the first Forge result, and their check sum was kept.</li><li>Functionality 40 points, reliability 20, launch 15, use and accessibility 15, upkeep 10.</li><li>The reference, the first attempt and the corrected one get the same checks and data. The first attempt is kept unchanged.</li><li>Nothing is run again for a better score. Without the needed evidence there is no winner.</li><li>{sum(rows.get(a["slug"], a)["wish"] != a["wish"] for a in both)} of the references were made from slightly other words than Forge gets. Both are shown.</li><li>The references had long specifications and up to two reviews. Forge gets one sentence. That is a harder task, so a lower score there is no surprise.</li></ul></details>
<form class="filter" onsubmit="return false"><label>Show <select id="state"><option value="">all twelve</option><option value="done">built and reviewed</option><option value="moving">under way</option><option value="waiting">waiting for the owner</option><option value="none">not started</option></select></label><output id="shown">{len(both)} pairs</output></form><ul class="pairs">{pairs}</ul><p id="none" hidden>None yet.</p></section>''')

    def progress(self):
        now, first = self.steps[-1], self.steps[0]
        b, r = self.bench, self.releases
        installed = next((s for s in reversed(self.steps) if any(x["tag"] and x["version"] == s["version"] for x in r["releases"])), now)
        bars = "".join(f'<div class="bar"><span>{name}</span><div class="track"><i style="width:{100 * n / of if of else 0:.1f}%"></i></div><b>{share(n, of)}</b><small>{about}</small></div>' for name, n, of, about in (
            ("Built", now["built"], now["counted"], "of all planned features. Built means that the code and its tests are there."), ("Released", now["released"], now["counted"], "of all planned features. Released means that it is in an installed version."),
            ("Tested", now["tested"], now["built"], "of the built ones have a test of any kind."), ("Seen with real AI", now["live"], now["built"], "of the built ones. The rest was tested with stand-ins only.")))
        names = {"planned": "Planned by Codex", "approved": "Approved by the owner", "built": "Built by Claude Code", "launched": "Started and used", "reviewed": "Reviewed by Codex", "first pass": "Passed at the first attempt", "corrected pass": "Passed after a correction", "blocked": "Blocked"}
        funnel = "".join(f'<div class="bar"><span>{names[k]}</span><div class="track"><i style="width:{100 * n / 12:.1f}%"></i></div><b>{n} of 12</b></div>' for k, n in b["funnel"].items())
        judged = b["funnel"].get("reviewed", 0)
        table = "".join(f'<tr><td>{e(datetime.datetime.fromisoformat(s["when"]).strftime("%b %d, %H:%M"))}</td><td>{s["counted"]}</td><td>{s["built"]}</td><td>{s["released"]}</td><td>{s["live"]}</td><td>{s["test functions"]}</td><td>{e(s["version"])}</td></tr>' for s in self.steps)
        big = [i for i in range(1, len(self.steps)) if self.steps[i]["counted"] != self.steps[i - 1]["counted"]]
        why = "".join(f'<li>{datetime.datetime.fromisoformat(self.steps[i]["when"]).strftime("%b %d, %H:%M")}: from {self.steps[i - 1]["counted"]} to {self.steps[i]["counted"]}.</li>' for i in big)
        before = f'<div class="shots"><figure>{self.picture("forge/usage-before", "")}<figcaption>{e(self.pictures["forge/usage-before"]["caption"])}</figcaption></figure><figure>{self.picture("forge/usage-after", "")}<figcaption>{e(self.pictures["forge/usage-after"]["caption"])}</figcaption></figure></div>' if "forge/usage-before" in self.pictures else ""
        self.page("progress.html", "Forge Progress", "How much of Forge is built, released and tested, counted from its own records.", f'''<section class="band hero"><h1>{round(100 * now["built"] / now["counted"])}% of the planned features are built, {round(100 * now["released"] / now["counted"])}% are released</h1><p class="lead">That is {now["built"]} and {now["released"]} of {now["counted"]}. The installed version is {e(installed["version"])}. What came after it is in development, and no person has used it yet.</p></section>
<section class="band"><h2>Now, {day(now["when"])}</h2><div class="bars">{bars}</div><p class="dim">Counted from Forge's feature list. {now["proposed"]} proposed ideas without a yes are left out. A count says nothing about effort: features differ in size.</p></section>
<section class="band"><h2>From {day(first["when"])} to {day(now["when"])}</h2><p>{first["built"]} built features became {now["built"]}, and {first["test functions"]} test functions became {now["test functions"]}. The total grew too, from {first["counted"]} to {now["counted"]}, because new wishes were added to the list before they were built. So the share can fall while more is done. Where two branches were worked on at once, the chart shows the further one.</p>
<div id="chart" class="viz"></div><details><summary>All {len(self.steps)} saved counts</summary><div class="wide"><table><thead><tr><th>When</th><th>Planned in all</th><th>Built</th><th>Released</th><th>Seen with real AI</th><th>Test functions</th><th>Version file</th></tr></thead><tbody>{table}</tbody></table></div></details><details><summary>When the total changed</summary><ul>{why}</ul></details></section>
<section class="band"><h2>Twelve blind builds</h2><p>{b.get("projects", 0)} of 12 projects exist in Forge. Codex was started {b["starts"].get("codex", 0)} times of at most {b["limits"].get("codex", 0)}, Claude Code {b["starts"].get("claude", 0)} of {b["limits"].get("claude", 0)}.</p><div class="bars">{funnel}</div><p>{f"Of {judged} reviewed builds, {b['funnel']['first pass']} passed at once and {b['funnel']['corrected pass']} after a correction." if judged else "No build was reviewed yet, so there is no pass rate."} This batch will be the baseline. One batch is not a trend.</p></section>
<section class="band"><h2>Latest repair: how much of the plan is left</h2><p>The top bar showed one number per program, the highest of its limits, as if it were the whole plan. Now each limit has its own bar, by its length. All numbers in the pictures are invented.</p>{before}</section>
<section class="band two"><div><h2>Known weaknesses</h2><ul>{"".join(f"<li><b>{marks(p[0])}.</b> {marks(p[1])}</li>" for p in r["problems"][:8])}</ul></div><div><h2>Next</h2><ul>{"".join(f'<li><b>{e(n["name"])}</b> <span class="tag">{e(n["priority"])}</span><br>{e(n["about"])}</li>' for n in r["next"][:7])}</ul></div></section>
<script>window.STEPS = {json.dumps([{k: s[k] for k in ("when", "counted", "built", "released")} for s in self.steps]).replace("<", "\\u003c")};</script>''', ("chart.js",))

    def history(self):
        parts = ""
        for r in self.releases["releases"]:
            state = f'<span class="tag good">Released {day(r["when"])}</span>' if r["tag"] else '<span class="tag">In development</span>' if r["version"] == "Not released" else '<span class="tag">Never released by itself</span>'
            name = "Next version" if r["version"] == "Not released" else r["version"]
            groups = "".join((f'<h3>{e(g["name"])}</h3>' if g["name"] else "") + "<ul>" + "".join(f"<li>{marks(p)}</li>" for p in g["points"]) + "</ul>" for g in r["changes"])
            features = f'<details><summary>{len(r["features"])} features of the list</summary><ul>{"".join(f"<li><b>{e(f["name"])}.</b> {e(f["about"])}</li>" for f in r["features"])}</ul></details>' if r["features"] else ""
            parts += f'<article class="release" id="v{e(r["version"].replace(" ", "-"))}" data-kind="{"released" if r["tag"] else "other"}"><header><h2>{e(name)}</h2>{state}</header><div>{groups}{features}</div></article>'
        n = sum(bool(r["tag"]) for r in self.releases["releases"])
        self.page("releases.html", "Release History", "What each version of Forge brought.", f'<section class="band hero"><h1>{n} releases, and what comes next</h1><p class="lead">From Forge\'s own changelog and tags. What is in development is marked and is in no installed version.</p></section><section class="band"><form class="filter" onsubmit="return false"><label>Show <select id="kind"><option value="">all versions</option><option value="released">released ones</option><option value="other">others</option></select></label><output id="shown">{len(self.releases["releases"])} versions</output></form><div class="releases">{parts}</div></section>')

    # ---- All of it ----

    def write(self):
        if self.out.exists():
            if not (self.out / ".made-by-build-site").is_file():
                raise SystemExit(f"{self.out} was not made by this program. Nothing was removed.")
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        (self.out / ".made-by-build-site").write_text("", "utf-8")
        for name in ("style.css", "site.js", "chart.js", "replay.js", "solid.js"):
            shutil.copyfile(SITE / name, self.out / name)
        for a in self.apps:
            if a["forge"] and "play" in a["does"]:
                shutil.copytree(HERE / "projects" / a["slug"] / "files", self.out / "play" / a["slug"])
        for slug, files in PLAY.items():
            for f in files:
                place = self.out / "play" / slug / f.removeprefix("dist/")
                place.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(HERE / "projects" / slug / f, place)
        (self.out / "downloads").mkdir()
        for d in self.downloads:
            if self.link(d, "").startswith("https:"):
                continue  # downloads.py compares it with the release
            data = self.made.get(d["file"]) or ((FILES / d["file"]).read_bytes() if (FILES / d["file"]).is_file() else b"")
            if hashlib.sha256(data).hexdigest() != d["sha256"]:
                raise SystemExit(f"{d['file']} is missing or changed. Run pack.py first.")
            (self.out / "downloads" / d["file"]).write_bytes(data)
        (self.out / "downloads/SHA256SUMS.txt").write_text("".join(f"{d['sha256']}  {d['file']}\n" for d in self.downloads), "utf-8", newline="\n")
        self.gallery(); self.compare(); self.progress(); self.history()
        for a in self.apps:
            self.app(a)
        self.check()

    def check(self):
        """Every link leads somewhere inside, and no page names this computer or its user."""
        faults = []
        for file in self.out.rglob("*"):
            if file.suffix in (".html", ".js", ".css", ".txt"):
                text = file.read_text("utf-8")
                if found := private(text.encode()):
                    faults.append(f"{file.relative_to(self.out)} names {found}")
                if file.suffix == ".html" and "play" not in file.parts:
                    faults += [f"{file.relative_to(self.out)} loads or links {u}" for u in re.findall(r'(?:href|src)="([a-z]+:[^"]*)"', text) if u != "data:," and not (IN_PUBLIC and u.startswith(OUTSIDE["repository"]))]
                    for link in (x for x in re.findall(r'(?:href|src)="([^"#:?]+)["#?]', text)):
                        if not (file.parent / link).is_file():
                            faults.append(f"{file.relative_to(self.out)} leads to {link}, which is not there")
        if faults:
            raise SystemExit("\n".join(sorted(set(faults))))


def export(site):
    """What a public copy needs besides the pages. Publishing it is the owner's step."""
    (site.out / ".nojekyll").write_text("", "utf-8")
    (site.out / "README.md").write_text(f"""# Forge showcase

Twelve small programs, each from one sentence. Open `index.html`, or publish this folder as it is, for example with GitHub Pages.

- Every link is relative. Nothing is loaded from elsewhere.
- `downloads` holds the source, the Windows programs and their check sums. The Windows programs are not signed.
- {site.waiting} pictures are left out because the owner has not looked at them yet.
- No license was chosen yet. Until the owner chooses one, others may look but not reuse.
""", "utf-8", newline="\n")


if __name__ == "__main__":
    public = IN_PUBLIC or "--export" in sys.argv
    site = Site(HERE / ("build/site" if IN_PUBLIC else "build/export" if public else "public"), public)
    site.write()
    if public and not IN_PUBLIC:
        export(site)
    files = [f for f in site.out.rglob("*") if f.is_file()]
    print(f"{site.out}: {len(files)} files, {sum(f.stat().st_size for f in files) / 1e6:.0f} MB" + (f", {site.waiting} places wait for an approved picture" if public else ""))
