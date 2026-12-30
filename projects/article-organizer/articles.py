"""Reads the public articles of a website in an orderly way: title, date and link, each article once.

This file has no code for the internet. `Crawl` asks a function for each page, and mock_site.py answers from this folder.

    py articles.py --out results        reads the practice site and writes articles.csv and articles.json
"""

import argparse
import codecs
import csv
import hashlib
import json
import os
import pathlib
import re
import sqlite3
import sys
import tempfile
import time
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date, datetime
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

NAME = "ArticleOrganizer"  # how it introduces itself, also to robots.txt
PAGES, TRIES, LONGEST_WAIT, LARGEST = 40, 3, 30, 2_000_000
MONTHS = {m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}


@dataclass
class Answer:
    """What a website says to one question."""
    status: int
    body: bytes = b""
    headers: dict = field(default_factory=dict)


def pages(text):
    """How many pages to read, from 1 to 500, or None if this is no such number."""
    found = re.fullmatch(r"0*([1-9]\d{0,2})", text.strip(), re.A)
    return int(found[1]) if found and int(found[1]) <= 500 else None


# ---- One address for one page ----

def clean(address, base=""):
    """The address without what does not change the page, or None if it is no web address."""
    try:
        parts = urlsplit(urljoin(base, address.strip()))
        port = parts.port
        query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not k.startswith("utm_") and k not in ("fbclid", "gclid")))
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    host = parts.hostname + (f":{port}" if port and port != {"http": 80, "https": 443}[parts.scheme] else "")
    return urlunsplit((parts.scheme, host, re.sub(r"/index\.html?$", "/", parts.path) or "/", query, ""))


# ---- Reading one page ----

def text_of(body, content_type=""):
    """Bytes to text: a byte order mark first, then what the site says, then the page itself, then a guess that never fails."""
    marks = ((codecs.BOM_UTF8, "utf-8-sig"), (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16"))
    said = re.search(r"charset=[\"']?([\w-]+)", content_type, re.I)
    inside = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:2048], re.I)
    names = [n for mark, n in marks if body.startswith(mark)] + [m[1] if isinstance(m[1], str) else m[1].decode("ascii") for m in (said, inside) if m] + ["utf-8"]
    for name in names:
        try:
            return body.decode(name)
        except (LookupError, UnicodeDecodeError):
            pass
    return body.decode("cp1252", "replace")


def day(text):
    """A date as 2026-03-04, or None. A date that does not exist is None and never a guess."""
    text = " ".join((text or "").split())
    try:
        if m := re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", text):
            return date(*map(int, m.groups())).isoformat()
        if m := re.fullmatch(r"(\d{1,2})\.? ([A-Za-z]+),? (\d{4})", text):
            return date(int(m[3]), MONTHS[m[2].lower()], int(m[1])).isoformat()
        if m := re.fullmatch(r"([A-Za-z]+) (\d{1,2}),? (\d{4})", text):
            return date(int(m[3]), MONTHS[m[1].lower()], int(m[2])).isoformat()
    except (ValueError, KeyError):
        pass
    return None


class Page(HTMLParser):
    """Takes what is needed from a page, also when its tags are not closed or not in order."""

    QUIET = {"script", "style"}  # what is inside is no text for people
    ENDS = {"p", "div", "h1", "h2", "h3", "article", "section", "header", "body", "main", "ul", "li", "time"}  # a block ends a heading that nobody closed. A link or bold words inside it do not

    def __init__(self, text, address):
        super().__init__(convert_charrefs=True)
        self.address, self.base = address, address
        self.links, self.meta, self.texts = [], {}, {"title": [], "h1": [], "date": []}
        self.canonical, self.article, self.robots, self.into, self.time = None, False, "", None, None
        self.opened, self.faults, self.quiet = "", [], False
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, found):
        a = {k: v or "" for k, v in found}
        self.quiet = tag in self.QUIET
        if self.into and tag in self.ENDS:
            self.into = None
        if tag == "base" and a.get("href"):
            if clean(a["href"], self.address):
                self.base = urljoin(self.address, a["href"])
            else:
                self.faults.append("This page names a base address that is broken, so its own address was used")
        elif tag == "a" and a.get("href"):
            if "nofollow" not in a.get("rel", "").lower():
                self.links.append(a["href"])
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonical = a.get("href")
        elif tag == "meta":
            name = (a.get("property") or a.get("name") or "").lower()
            if name == "robots":
                self.robots = a.get("content", "").lower()
            elif name:
                self.meta.setdefault(name, a.get("content", ""))
        elif tag == "article":
            self.article = True
        elif tag == "time" and self.time is None:
            self.time, self.into, self.opened = a.get("datetime", ""), "date", tag
        if tag in ("title", "h1") and not self.texts[tag]:
            self.into = self.opened = tag
        elif "date" in a.get("class", "").lower().split() and not self.texts["date"]:
            self.into, self.opened = "date", tag

    def handle_endtag(self, tag):
        self.quiet = False
        if self.into and (tag == self.opened or tag in self.ENDS):
            self.into = None

    def handle_data(self, data):
        if self.into and not self.quiet:
            self.texts[self.into].append(data)

    def said(self, name):
        return " ".join("".join(self.texts[name]).split())

    def asks(self, word):
        """Does the page ask robots for this? "none" means noindex and nofollow."""
        return bool({word, "none"} & set(re.split(r"[\s,]+", self.robots)))

    def found(self):
        """(title, date, canonical address) of an article, or None if this page is not one."""
        if not (self.article or self.meta.get("og:type", "").lower() == "article") or self.asks("noindex"):
            return None
        title = " ".join(self.meta.get("og:title", "").split()) or self.said("h1") or self.said("title")
        when = day(self.meta.get("article:published_time")) or day(self.time) or day(self.said("date"))
        own, home = clean(self.address), clean(self.canonical, self.base) if self.canonical else None
        same = home and urlsplit(home).netloc == urlsplit(own).netloc  # a page may not claim to be a page of another site
        return title[:300] or "(no title)", when, home if same else own


# ---- What is kept ----

class Store:
    """The articles in SQLite. A page that did not change since the last time is not read again."""

    def __init__(self, path):
        self.path = str(path)
        with self._open() as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS pages (address TEXT PRIMARY KEY, tag TEXT NOT NULL, links TEXT NOT NULL, article TEXT);
                CREATE TABLE IF NOT EXISTS articles (link TEXT PRIMARY KEY, title TEXT NOT NULL, date TEXT, found_on TEXT NOT NULL, first_seen TEXT NOT NULL, changed TEXT NOT NULL);""")
            if "faults" not in {row["name"] for row in db.execute("PRAGMA table_info(pages)")}:  # a file of version 1.0
                db.execute("ALTER TABLE pages ADD COLUMN faults TEXT NOT NULL DEFAULT '[]'")
            if "hidden" not in {row["name"] for row in db.execute("PRAGMA table_info(pages)")}:  # version 1.1 did not know this, so such pages are read once more
                db.execute("ALTER TABLE pages ADD COLUMN hidden INTEGER NOT NULL DEFAULT 0")
                db.execute("UPDATE pages SET tag = '' WHERE article IS NULL")

    def _open(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return _Done(db)

    def page(self, address):
        with self._open() as db:
            row = db.execute("SELECT * FROM pages WHERE address = ?", (address,)).fetchone()
        return row and {"tag": row["tag"], "links": json.loads(row["links"]), "article": row["article"], "faults": json.loads(row["faults"])}

    def gone(self, address):
        """This page does not exist any more. Its article goes too, unless a copy of it is still there."""
        with self._open() as db:
            before = db.execute("SELECT article FROM pages WHERE address = ?", (address,)).fetchone()
            db.execute("DELETE FROM pages WHERE address = ?", (address,))
            if before and before["article"]:
                self._tidy(db, before["article"])
                db.execute("UPDATE articles SET found_on = (SELECT address FROM pages WHERE article = link ORDER BY address LIMIT 1) WHERE link = ? AND found_on = ?", (before["article"], address))

    @staticmethod
    def _tidy(db, link):
        db.execute("DELETE FROM articles WHERE link = ? AND NOT EXISTS (SELECT 1 FROM pages WHERE article = link)", (link,))

    def keep(self, address, tag, links, article, now, faults=(), hidden=False):
        """Save one page and its article together. Returns 'new', 'changed' or 'same'. `hidden`: the page asks not to be listed, and that counts for its copies too."""
        with self._open() as db:
            state, before = "same", db.execute("SELECT article FROM pages WHERE address = ?", (address,)).fetchone()
            if hidden:
                db.execute("DELETE FROM articles WHERE link = ?", (address,))
            if article and not db.execute("SELECT 1 FROM pages WHERE address = ? AND address != ? AND hidden", (article[2], address)).fetchone():
                title, when, link = article
                old = db.execute("SELECT * FROM articles WHERE link = ?", (link,)).fetchone()
                if not old:
                    state = "new"
                    db.execute("INSERT INTO articles VALUES (?, ?, ?, ?, ?, ?)", (link, title, when, address, now, now))
                elif address == link or old["found_on"] == address or old["found_on"] != link:  # a copy never overwrites its original
                    if (old["title"], old["date"]) != (title, when):
                        state = "changed"
                    db.execute("UPDATE articles SET title = ?, date = ?, found_on = ?, changed = ? WHERE link = ?", (title, when, address, now if state == "changed" else old["changed"], link))
            db.execute("INSERT OR REPLACE INTO pages (address, tag, links, article, faults, hidden) VALUES (?, ?, ?, ?, ?, ?)", (address, tag, json.dumps(links), article[2] if article else None, json.dumps(list(faults)), hidden))
            if before and before["article"]:  # the page may name another address for its article now, or ask not to be listed
                self._tidy(db, before["article"])
        return state

    def articles(self):
        with self._open() as db:
            return [dict(r) for r in db.execute("SELECT * FROM articles ORDER BY date IS NULL, date DESC, title")]


class _Done:
    """A connection that commits or takes back, and always closes."""

    def __init__(self, db):
        self.db = db

    def __enter__(self):
        self.db.__enter__()
        return self.db

    def __exit__(self, *problem):
        with closing(self.db):
            self.db.__exit__(*problem)


# ---- Going through the site ----

class Crawl:
    """Goes from page to page of one site. `ask(address, headers)` gives an Answer. It never leaves the site, and it keeps to robots.txt."""

    def __init__(self, ask, store, pages=PAGES, wait=time.sleep, tell=lambda _: None, stop=lambda: False):
        self.ask, self.store, self.most, self.wait, self.tell, self.stop = ask, store, pages, wait, tell, stop
        self.read, self.asked, self.waited = 0, 0, 0.0
        self.problems, self.skipped, self.states = [], [], {}

    def _ask(self, address, headers=None):
        """Ask for one page. A busy site gets time, a mistake of the site gets another try, and there is an end to both."""
        for number in range(1, TRIES + 1):
            self.asked += 1
            try:
                answer = self.ask(address, {"User-Agent": NAME, **(headers or {})})
            except OSError as error:
                answer = Answer(0, str(error).encode())
            if answer.status not in (0, 429, 500, 502, 503, 504) or number == TRIES or self.stop():
                return answer
            after = answer.headers.get("Retry-After", "")
            pause = float(after) if after.isascii() and after.isdigit() else 2.0 ** (number - 1)
            if pause > LONGEST_WAIT:
                return answer
            self.waited += pause
            self.wait(pause)

    def _rules(self, start):
        robots = RobotFileParser()
        answer = self._ask(urljoin(start, "/robots.txt"))
        why = answer.status or "no answer"
        try:
            if answer.status == 200:
                robots.parse(text_of(answer.body).splitlines())
                return robots
            if answer.status in (404, 410):
                robots.parse([])  # the site has no rules
                return robots
        except ValueError:
            robots, why = RobotFileParser(), "a broken line"
        robots.parse(["User-agent: *", "Disallow: /"])  # its rules cannot be read, so nothing is
        self.problems.append((start, f"robots.txt could not be read ({why}), so nothing was read"))
        return robots

    def run(self, start):
        start = clean(start)
        home, robots = urlsplit(start).netloc, self._rules(start)
        delay = min(float(robots.crawl_delay(NAME) or 0), LONGEST_WAIT)
        queue, known = [start], {start}
        while queue and not self.stop():
            if self.read >= self.most:
                self.problems.append((queue[0], f"Stopped after {self.most} pages. At least {len(queue)} more were not read"))
                break
            address = queue.pop(0)
            if not robots.can_fetch(NAME, address):
                self.skipped.append((address, "The site asks not to read it (robots.txt)"))
                continue
            if self.read and delay:
                self.waited += delay
                self.wait(delay)
            self.read += 1
            self.tell(address)
            for link in self._page(address):
                link = clean(link)
                if link and urlsplit(link).netloc == home and link not in known:
                    known.add(link)
                    queue.append(link)
        return self

    def _page(self, address):
        """Read one page and return its links."""
        before = self.store.page(address)
        answer = self._ask(address, {"If-None-Match": before["tag"]} if before and before["tag"] else None)
        if answer.status == 304 and before:
            if before["article"]:
                self.states.setdefault(before["article"], "same")
            self.problems += [(address, why) for why in before["faults"]]  # what was wrong with it is still wrong
            return before["links"]
        kind = answer.headers.get("Content-Type", "text/html")
        if answer.status in (404, 410):  # any other status can be over tomorrow, so it changes nothing
            self.store.gone(address)
        if answer.status != 200:
            self.problems.append((address, {0: "No answer", 404: "This page does not exist (404)", 410: "This page does not exist any more (410)", 429: "The site is too busy (429)"}.get(answer.status, f"The site answered {answer.status}")))
            return []
        if "html" not in kind.lower():
            self.skipped.append((address, f"Not a web page ({kind.split(';')[0]})"))
            return []
        if len(answer.body) > LARGEST:
            self.problems.append((address, "The page is too large"))
            return []
        page = Page(text_of(answer.body, kind), address)
        links = [] if page.asks("nofollow") else list(dict.fromkeys(filter(None, (clean(x, page.base) for x in page.links))))
        found = page.found()
        faults = list(page.faults)
        if not found and not links and not page.said("h1") and not page.said("title"):
            faults.append("Nothing on this page could be read")
        if found and not found[1]:
            faults.append("This article has no date that can be read")
        self.problems += [(address, why) for why in faults]
        tag = answer.headers.get("ETag") or hashlib.sha256(answer.body).hexdigest()
        state = self.store.keep(address, tag, links, found, datetime.now().isoformat(timespec="seconds"), faults, page.asks("noindex"))
        if found and self.states.get(found[2]) in (None, "same"):
            self.states[found[2]] = state
        return links


# ---- Taking it elsewhere ----

FIELDS = ("date", "title", "link", "first_seen", "changed")


def plain(value):
    """A spreadsheet must not run a title that looks like a formula."""
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def save(articles, path):
    """Write .csv or .json. The file appears when it is complete, and it never replaces a database, such as the one of this program."""
    path = pathlib.Path(path)
    if path.is_file() and path.open("rb").read(16) == b"SQLite format 3\0":
        raise ValueError("this file is a database, such as the one that holds your articles. Choose another name")
    handle, part = tempfile.mkstemp(dir=path.parent, suffix=".part")
    try:
        if path.suffix.lower() == ".json":
            with open(handle, "w", encoding="utf-8", newline="\n") as file:
                file.write(json.dumps([{k: a[k] for k in FIELDS} for a in articles], ensure_ascii=False, indent=1) + "\n")
        else:
            with open(handle, "w", encoding="utf-8-sig", newline="") as file:
                rows = csv.writer(file)
                rows.writerow(FIELDS)
                rows.writerows([plain(a[k]) or "" for k in FIELDS] for a in articles)
        os.replace(part, path)
    except BaseException:
        pathlib.Path(part).unlink(missing_ok=True)
        raise


def main(args=None):
    import mock_site
    options = argparse.ArgumentParser(prog="articles.py", description="Reads the practice site in this folder. It never uses the internet.")
    options.add_argument("--out", default="results", help="folder for articles.csv, articles.json and articles.db")
    options.add_argument("--pages", type=int, default=PAGES, help="most pages to read")
    chosen = options.parse_args(args)
    if chosen.pages < 1:
        options.error("--pages must be at least 1")
    out = pathlib.Path(chosen.out)
    out.mkdir(parents=True, exist_ok=True)
    store = Store(out / "articles.db")
    crawl = Crawl(mock_site.Site().ask, store, chosen.pages, wait=lambda _: None).run(mock_site.HOME)
    for a in store.articles():
        print(f"{a['date'] or '----------'}  {crawl.states.get(a['link'], ''):8} {a['title']}")
    for address, why in crawl.problems + crawl.skipped:
        print(f"! {why}: {address}")
    save(store.articles(), out / "articles.csv")
    save(store.articles(), out / "articles.json")
    print(f"{len(store.articles())} articles from {crawl.read} pages. Saved in {out.resolve()}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
