"""An invented newspaper for practice. It answers like a website and uses no network.

Its pages are in the folder `site`. A few of them misbehave on purpose: some are busy, some fail, and the calendar never ends.
"""

import hashlib
import pathlib
from urllib.parse import parse_qs, urlsplit

from articles import Answer

HOME = "https://gazette.example/"  # the ending .example belongs to nobody
FOLDER = pathlib.Path(__file__).with_name("site")


class Site:
    def __init__(self, folder=FOLDER, trouble=None):
        self.folder, self.log = pathlib.Path(folder), []
        # What a page answers first, before it gives its text. A list ends, a single number stays.
        self.trouble = {"/news/storm.html": [503, 503], "/news/market.html": [(429, "2")], "/news/printer-fire.html": 500, **(trouble or {})}
        self.changed = {}  # {path: bytes}, to play a page that was edited

    def ask(self, address, headers):
        self.log.append(address)
        parts = urlsplit(address)
        if parts.netloc != urlsplit(HOME).netloc:
            raise AssertionError(f"The practice site was asked for another site: {address}")
        trouble = self.trouble.get(parts.path)
        if isinstance(trouble, int):
            return Answer(trouble)
        if trouble:
            now = trouble.pop(0)
            return Answer(now[0], headers={"Retry-After": now[1]}) if isinstance(now, tuple) else Answer(now)
        body, kind = self._body(parts)
        if body is None:
            return Answer(404, b"<h1>Not here</h1>", {"Content-Type": "text/html"})
        tag = hashlib.sha256(body).hexdigest()[:16]
        if headers.get("If-None-Match") == tag:
            return Answer(304, headers={"ETag": tag})
        return Answer(200, body, {"Content-Type": kind, "ETag": tag})

    def _body(self, parts):
        if parts.path in self.changed:
            return self.changed[parts.path], "text/html"
        if parts.path == "/calendar":  # every month links to the next one
            month = int(parse_qs(parts.query).get("month", ["1"])[0])
            return f"<title>Month {month}</title><p><a href='/calendar?month={month + 1}'>Next month</a>".encode(), "text/html; charset=utf-8"
        path = (self.folder / parts.path.lstrip("/")).resolve()
        if path.is_dir():
            path = (path / "index.html").resolve()  # it could be a link to a file elsewhere
        if not path.is_relative_to(self.folder.resolve()) or not path.is_file():
            return None, ""
        return path.read_bytes(), {".html": "text/html", ".txt": "text/plain", ".pdf": "application/pdf"}.get(path.suffix, "application/octet-stream")
