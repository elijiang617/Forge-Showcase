import csv, json, pathlib, random, sqlite3, tempfile, unittest, unittest.mock

import articles as app
import mock_site
from articles import Answer, Page, clean, day, text_of

HOME = mock_site.HOME


class Case(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out, self.waits = pathlib.Path(self.temp.name), []
        self.store = app.Store(self.out / "a.db")

    def crawl(self, site, pages=40, **more):
        return app.Crawl(getattr(site, "ask", site), self.store, pages, wait=self.waits.append, **more).run(HOME)

    def pages(self, robots=None, **pages):
        """A tiny site: {name: text or a list of answers}. The page `start` is the first one."""
        self.log = []

        def ask(address, headers):
            name = address.removeprefix(HOME) or "start"
            self.log.append(name)
            if name == "robots.txt":
                return robots or Answer(404)
            found = pages.get(name.removesuffix(".html"))
            if isinstance(found, list):
                found = found.pop(0) if len(found) > 1 else found[0]
            if isinstance(found, Exception):
                raise found
            return found if isinstance(found, Answer) else Answer(200, found.encode()) if found is not None else Answer(404)
        return ask


class OnePage(unittest.TestCase):
    def found(self, html, address=HOME + "a.html"):
        return Page(html, address).found()

    def test_addresses_of_one_page_become_one(self):
        for given in ("HTTPS://Gazette.Example:443/news/index.html#top", "https://gazette.example/news/?utm_source=x", "/news/", "../news/?fbclid=1"):
            with self.subTest(given):
                self.assertEqual(clean(given, HOME + "about/x.html"), HOME + "news/")
        self.assertEqual(clean("?b=2&a=1", HOME + "s"), HOME + "s?a=1&b=2")
        for given in ("mailto:a@b.example", "javascript:alert(1)", "http://[broken", "ftp://gazette.example/", "https://x.example:99999/"):
            with self.subTest(given):
                self.assertIsNone(clean(given, HOME))

    def test_dates(self):
        for given, wanted in (("2026-04-02T08:30:00+02:00", "2026-04-02"), ("2 April 2026", "2026-04-02"), ("April 2, 2026", "2026-04-02"), (" 9.  march 2026 ", "2026-03-09"), ("2024-02-29", "2024-02-29")):
            with self.subTest(given):
                self.assertEqual(day(given), wanted)
        for given in ("2026-02-30", "2023-02-29", "31 April 2026", "4/5/2026", "yesterday", "", None, "12026-01-01", "2 Smarch 2026"):  # 4/5 may be May or April, so it stays open
            with self.subTest(given):
                self.assertIsNone(day(given))

    def test_letters_of_other_encodings(self):
        said = "Café “Möwe” – 5 €"
        cases = ((said.encode("cp1252"), "text/html; charset=windows-1252"), (b"<meta charset=windows-1252>" + said.encode("cp1252"), ""), (said.encode(), ""), (said.encode("utf-16"), ""), ("\ufeff".encode() + said.encode(), "text/html; charset=latin-1"),
                 (said.encode("cp1252"), "text/html; charset=utf-8"), (said.encode(), "text/html; charset=no-such-thing"))  # the last two say something wrong
        for body, kind in cases:
            with self.subTest(kind, body=body[:20]):
                self.assertIn(said, text_of(body, kind))
        self.assertTrue(text_of(bytes(range(256)), ""))

    def test_broken_pages(self):
        self.assertEqual(self.found("<article><h1>One <b>two<p class=date>1 May 2026<div>rest</div></h1>"), ("One two", "2026-05-01", HOME + "a.html"))
        self.assertEqual(self.found("<article><h1>A &amp; B &unknown; <  C</h1>")[0], "A & B &unknown; < C")
        self.assertEqual(self.found("<article><h1>News from <a href='/town'>Town <code>Hall</code></a> <sup>new</sup></h1><p>rest")[0], "News from Town Hall new")
        self.assertEqual(self.found("<article><span class=date>1 May 2026</span> by Ann<h1>T")[1], "2026-05-01")
        self.assertEqual(self.found("<article>" * 3000 + "<h1>Deep")[0], "Deep")
        self.assertEqual(self.found("<article><p>no name")[0], "(no title)")
        self.assertEqual(self.found("<article><h1></h1><title>From the title</title>")[0], "From the title")
        self.assertEqual(self.found("<article><h1>First</h1><h1>Second</h1>")[0], "First")
        self.assertIsNone(self.found(""))
        self.assertIsNone(self.found("<h1>A list</h1><a href=x>x</a>"))

    def test_ten_thousand_random_pages_stop_nothing(self):
        bits, r = ["<h1>", "</h1>", "<article>", "<a href='", "'>", "<base href='", "<![", "CDATA[", "]]>", "<!--", "-->", "<!DOCTYPE", "<?x", "&#x110000;", "&#99999999999;", "\0", "<script>", "</script", "http://[", "]", "<time datetime='", "2026-13-40", "<link rel=canonical href='", "<title>", "<p", "<", ">", '"', "x", " ", "//"], random.Random(1)
        for _ in range(10_000):
            page = Page("".join(r.choice(bits) for _ in range(r.randint(1, 14))), HOME); page.found(); [clean(link, page.base) for link in page.links]

    def test_a_script_on_the_page_is_no_text_and_no_link(self):
        page = Page("<article><h1>Real</h1><script>document.write('<h1>Fake</h1><a href=trap>x</a>')</script><!-- <a href=trap2>x</a> -->", HOME)
        self.assertEqual((page.found()[0], page.links), ("Real", []))

    def test_a_script_inside_a_heading_is_no_text(self):
        """Found by the second review of Codex: the title was "Realdemo() News"."""
        for inside in ("<script>demo()</script>", "<style>b{color:red}</style>", "<script>'</h1>'</script>", "<script src=x></script>"): self.assertEqual(self.found(f"<article><h1>Real{inside} News</h1><time>1 May{inside} 2026</time>")[:2], ("Real News", "2026-05-01"))

    def test_the_canonical_link(self):
        for link, wanted in (("/b.html", HOME + "b.html"), ("https://elsewhere.example/b", HOME + "a.html"), ("javascript:1", HOME + "a.html"), ("", HOME + "a.html")):
            with self.subTest(link):
                self.assertEqual(self.found(f'<link rel="canonical" href="{link}"><article><h1>T')[2], wanted)

    def test_a_page_that_asks_not_to_be_listed(self):
        self.assertIsNone(self.found('<meta name="robots" content="NONE"><article><h1>T')); self.assertIsNotNone(self.found('<meta name="robots" content="max-snippet:none, all"><article><h1>T'))
        self.assertIsNone(self.found('<meta name="robots" content="noindex"><article><h1>T'))


class WholeSite(Case):
    def test_the_practice_site(self):
        site = mock_site.Site()
        c = self.crawl(site)
        self.assertEqual([(a["date"], a["title"]) for a in self.store.articles()], [("2026-04-02", "New ferry starts in May"), ("2026-03-14", "Café “Möwe” opens again – at last"), ("2026-03-09", "The bells ring twice a day"), ("2026-01-20", "=Market day moves to Friday"),
                         ("2025-12-01", "Lighthouse gets a new lamp"), ("2025-11-05", "Tides, explained"), (None, "Storm took three umbrellas")])
        self.assertEqual(c.read, 40)
        self.assertEqual({why.split(" (")[0].split(".")[0] for _, why in c.problems}, {"This article has no date that can be read", "The site answered 500", "This page does not exist", "Stopped after 40 pages"})
        self.assertFalse([a for a in site.log if "members" in a or "advert" in a or "elsewhere" in a])
        self.assertEqual(site.log.count(HOME + "news/storm.html"), 3)          # two mistakes, then the page
        self.assertEqual(site.log.count(HOME + "news/printer-fire.html"), 3)   # never more
        self.assertIn(2.0, self.waits)                                         # what the busy page asked for
        self.assertGreaterEqual(self.waits.count(1.0), 38)                     # the rest between pages that robots.txt asks for

    def test_the_second_time_reads_only_what_changed(self):
        site = mock_site.Site()
        self.crawl(site)
        before = {a["link"]: a for a in self.store.articles()}
        self.assertEqual(set(self.crawl(site).states.values()), {"same"})
        site.changed["/news/ferry.html"] = b"<article><h1>New ferry starts in June</h1><time datetime=2026-04-05></time></article>"
        c = self.crawl(site)
        self.assertEqual({k: v for k, v in c.states.items() if v != "same"}, {HOME + "news/ferry.html": "changed"})
        after = {a["link"]: a for a in self.store.articles()}
        self.assertEqual((len(after), after[HOME + "news/ferry.html"]["title"]), (7, "New ferry starts in June"))
        self.assertEqual(before[HOME + "news/cafe.html"], after[HOME + "news/cafe.html"])

    def test_a_copy_never_replaces_its_original(self):
        original, copy = "<article><h1>Right</h1>", '<link rel=canonical href="a.html"><article><h1>PRINT Right</h1>'
        for name, start in (("the original first", "<a href=a.html>a</a><a href=b.html>b</a>"), ("the copy first", "<a href=b.html>b</a><a href=a.html>a</a>")):
            with self.subTest(name):
                self.store = app.Store(self.out / f"{len(name)}.db")
                for _ in range(2):
                    self.crawl(self.pages(start=start, a=original, b=copy))
                    self.assertEqual([(a["link"], a["title"]) for a in self.store.articles()], [(HOME + "a.html", "Right")])

    def test_an_article_that_moves_or_leaves_the_list_is_not_kept_twice(self):
        """Found by the review of Codex: the old entry stayed for ever."""
        own, moved, hidden = "<article><h1>Story</h1>", '<link rel=canonical href="b.html"><article><h1>Story</h1>', '<meta name=robots content=noindex><article><h1>Story</h1>'
        for page, links in ((own, ["a.html"]), (moved, ["b.html"]), (own, ["a.html"]), (hidden, []), (own, ["a.html"])):
            self.crawl(self.pages(start="<a href=a.html>a</a>", a=page)); self.assertEqual([a["link"] for a in self.store.articles()], [HOME + x for x in links])
        self.crawl(self.pages(start="<a href=a.html>a</a><a href=c.html>c</a>", a=moved, c=moved)); self.crawl(self.pages(start="<a href=a.html>a</a><a href=c.html>c</a>", a=own, c=moved))
        self.assertEqual({a["link"] for a in self.store.articles()}, {HOME + "a.html", HOME + "b.html"})  # c still names b

    def test_a_page_that_is_gone_takes_its_article_along(self):
        """Found by the second review of Codex: the article stayed in the table and in both files."""
        start, own, copy = "<a href=a.html>a</a><a href=b.html>b</a>", "<article><h1>Story</h1>", '<link rel=canonical href="a.html"><article><h1>Copy</h1>'; seen = lambda: [(a["link"], a["title"]) for a in self.store.articles()]
        for status in (404, 410):
            self.crawl(self.pages(start=start, a=own)); self.assertEqual(seen(), [(HOME + "a.html", "Story")])
            for short in (500, 503, 403, 0): self.crawl(self.pages(start=start, a=Answer(short))); self.assertEqual(len(seen()), 1)  # perhaps only for today
            c = self.crawl(self.pages(start=start, a=Answer(status))); self.assertEqual(seen(), []); self.assertIn("does not exist", str(c.problems)); self.assertIsNone(self.store.page(HOME + "a.html"))
        self.crawl(self.pages(start=start, a=own, b=copy)); self.crawl(self.pages(start=start, a=Answer(404), b=copy)); self.assertEqual(seen(), [(HOME + "a.html", "Copy")])  # the copy is all that is left
        self.crawl(self.pages(start=start, a=Answer(404), b=copy.replace("Copy", "Newer"))); self.assertEqual(seen(), [(HOME + "a.html", "Newer")]); self.crawl(self.pages(start=start)); self.assertEqual(seen(), [])

    def test_an_original_that_hides_itself_hides_its_copies(self):
        """Found by the second review of Codex: a print copy kept the hidden article in the list."""
        site = mock_site.Site(); link = HOME + "news/ferry.html"; listed = lambda: link in {a["link"] for a in self.store.articles()}
        self.crawl(site); self.assertTrue(listed()); hidden = b"<meta name=robots content=noindex><article><h1>New ferry</h1></article>"; site.changed["/news/ferry.html"] = hidden
        for _ in range(2): self.crawl(site); self.assertFalse(listed())
        site.changed["/news/ferry-print.html"] = b'<link rel=canonical href="/news/ferry.html"><article><h1>PRINT ferry 2</h1></article>'; self.crawl(site); self.assertFalse(listed())
        del site.changed["/news/ferry.html"]; self.crawl(site); self.assertTrue(listed())
        db = sqlite3.connect(self.out / "a.db"); db.execute("UPDATE pages SET hidden = 0"); db.execute("ALTER TABLE pages DROP COLUMN hidden"); db.commit(); db.close(); site.changed["/news/ferry.html"] = hidden; self.store = app.Store(self.out / "a.db"); self.crawl(site); self.assertFalse(listed())  # a file of version 1.1

    def test_the_practice_site_stays_in_its_folder(self):
        """Found by the second review of Codex: index.html could be a link to a file elsewhere."""
        folder, outside = self.out / "site", self.out / "outside.html"; (folder / "sub").mkdir(parents=True); index = folder / "sub" / "index.html"; index.write_text("here"); outside.write_text("private"); real = pathlib.Path.resolve
        self.assertEqual(mock_site.Site(folder).ask(HOME + "sub/", {}).body, b"here")
        with unittest.mock.patch.object(pathlib.Path, "resolve", lambda path, *a: real(outside if path.name == "index.html" else path, *a)): self.assertEqual(mock_site.Site(folder).ask(HOME + "sub/", {}).status, 404)  # as if it were a link: making a real one needs special rights in Windows
        for way in ("../outside.html", "..%5Coutside.html", "/" + str(outside)): self.assertEqual(mock_site.Site(folder).ask(HOME + way, {}).status, 404)

    def test_one_broken_page_or_rule_does_not_stop_the_rest(self):
        c = self.crawl(self.pages(start="<a href=a.html>a</a><a href=b.html>b</a>", a="<base href='http://[broken'><article><h1>A</h1><a href=c.html>c</a>", b="<article><h1>B", c="<article><h1>C"))
        self.assertEqual({a["title"] for a in self.store.articles()}, {"A", "B", "C"}); self.assertIn("base address that is broken", str(c.problems))
        c = self.crawl(self.pages(robots=Answer(200, b"User-agent: *\nDisallow: http://[broken\n"), start="x")); self.assertEqual(c.read, 0); self.assertIn("a broken line", c.problems[0][1])

    def test_what_was_wrong_is_said_again_when_the_page_did_not_change(self):
        site = mock_site.Site(); first = self.crawl(site); second = self.crawl(site); self.assertIn("no date", str(first.problems)); self.assertEqual(sorted(first.problems), sorted(second.problems))

    def test_a_file_of_version_1_0_is_brought_forward(self):
        db = sqlite3.connect(self.out / "old.db"); db.executescript("CREATE TABLE pages (address TEXT PRIMARY KEY, tag TEXT NOT NULL, links TEXT NOT NULL, article TEXT); INSERT INTO pages VALUES ('x', 't', '[]', NULL);"); db.close()
        for _ in range(2): self.assertEqual(app.Store(self.out / "old.db").page("x"), {"tag": "t", "links": [], "article": None, "faults": []} | {"tag": ""})

    def test_circles_end(self):
        self.crawl(self.pages(start="<a href=a.html>a</a>", a="<a href=b.html>b</a><a href=/>home</a>", b="<a href=a.html#x>a</a><a href=b.html?utm_medium=y>me</a>"))
        self.assertEqual(self.log, ["robots.txt", "start", "a.html", "b.html"])

    def test_the_budget_counts_pages_and_is_never_passed(self):
        endless = lambda address, headers: Answer(404) if address.endswith("robots.txt") else Answer(200, f"<a href='{address}x'>on</a><a href='{address}y'>on</a>".encode())
        for most in (1, 2, 7):
            with self.subTest(most):
                self.store = app.Store(self.out / f"{most}.db")
                c = self.crawl(endless, most)
                self.assertEqual((c.read, c.asked), (most, most + 1))  # and robots.txt
                self.assertIn(f"Stopped after {most} pages", c.problems[-1][1])

    def test_waiting_has_an_end(self):
        c = self.crawl(self.pages(start=[Answer(429, headers={"Retry-After": "3600"})]))
        self.assertEqual((self.waits, c.asked), ([], 2))
        self.assertIn("too busy", c.problems[0][1])
        c = self.crawl(self.pages(start=[Answer(429, headers={"Retry-After": "soon"})]))
        self.assertEqual((self.waits, c.asked), ([1.0, 2.0], 4)); self.waits.clear()
        self.crawl(self.pages(start=[Answer(429, headers={"Retry-After": "²"})])); self.assertEqual(self.waits, [1.0, 2.0])

    def test_no_answer_is_tried_again_and_then_reported(self):
        self.crawl(self.pages(start=[TimeoutError("slow"), "<article><h1>Late"]))
        self.assertEqual(self.store.articles()[0]["title"], "Late")
        c = self.crawl(self.pages(start=ConnectionResetError("gone")))
        self.assertEqual(c.problems, [(HOME, "No answer")])

    def test_rules_that_cannot_be_read_stop_everything(self):
        for status in (500, 403, 0):
            with self.subTest(status):
                c = self.crawl(self.pages(robots=Answer(status), start="<article><h1>T"))
                self.assertEqual((c.read, self.store.articles()), (0, []))
                self.assertIn("nothing was read", c.problems[0][1])

    def test_a_page_for_this_program_only_is_respected(self):
        c = self.crawl(self.pages(robots=Answer(200, b"User-agent: ArticleOrganizer\nDisallow: /a\n\nUser-agent: *\nDisallow:\n"), start="<a href=a.html>a</a><a href=b.html>b</a>", a="<article><h1>A", b="<article><h1>B"))
        self.assertEqual([a["title"] for a in self.store.articles()], ["B"])
        self.assertEqual(len(c.skipped), 1)

    def test_other_files_and_huge_pages(self):
        c = self.crawl(self.pages(start="<a href=a.html>a</a><a href=b.html>b</a><a href=c.html>c</a>", a=Answer(200, b"x", {"Content-Type": "image/png"}), b=Answer(200, b"<article><h1>" + b"x" * app.LARGEST), c="<title>never closed <article><h1>Lost"))
        self.assertEqual(([w for _, w in c.skipped], [w for _, w in c.problems]), (["Not a web page (image/png)"], ["The page is too large"]))
        self.assertEqual(self.store.articles(), [])

    def test_stop(self):
        seen = []
        c = self.crawl(mock_site.Site(), tell=seen.append, stop=lambda: len(seen) >= 3)
        self.assertEqual((c.read, len(seen)), (3, 3))


class Saved(Case):
    def test_both_files(self):
        self.crawl(mock_site.Site())
        for name in ("a.csv", "a.json"):
            app.save(self.store.articles(), self.out / name)
        rows = list(csv.DictReader((self.out / "a.csv").read_text("utf-8-sig").splitlines()))
        kept = json.loads((self.out / "a.json").read_text("utf-8"))
        self.assertEqual((len(rows), len(kept)), (7, 7))
        self.assertIn("'=Market day moves to Friday", [r["title"] for r in rows])  # harmless in a spreadsheet
        self.assertIn("=Market day moves to Friday", [k["title"] for k in kept])   # and unchanged as data
        self.assertEqual((rows[-1]["date"], kept[-1]["date"]), ("", None))
        self.assertEqual(list(self.out.glob("*.part")), [])

    def test_a_file_never_replaces_the_database(self):
        """Found by the review of Codex: saving under the name articles.db deleted everything that was read."""
        self.crawl(mock_site.Site()); self.assertRaisesRegex(ValueError, "is a database", app.save, self.store.articles(), self.out / "a.db"); self.assertEqual(len(self.store.articles()), 7)
        mine = self.out / "x.csv.part"; mine.write_text("mine"); app.save(self.store.articles(), self.out / "x.csv"); self.assertEqual(mine.read_text(), "mine")
        with self.assertRaises(KeyError): app.save([{}], self.out / "x.csv")
        self.assertEqual({f.name for f in self.out.iterdir()}, {"a.db", "x.csv", "x.csv.part"})

    def test_words_that_look_like_sql(self):
        self.crawl(self.pages(start="<article><h1>x'); DROP TABLE articles; --</h1>"))
        self.assertEqual(self.store.articles()[0]["title"], "x'); DROP TABLE articles; --")

    def test_a_failure_while_saving_keeps_the_page_and_the_article_together(self):
        with self.assertRaises(sqlite3.Error):
            self.store.keep(HOME, None, [], ("T", None, HOME), "now")  # a page without a mark is refused, after its article was written
        self.assertEqual((self.store.articles(), self.store.page(HOME)), ([], None))

    def test_the_command(self):
        with self.assertRaises(SystemExit):
            app.main(["--pages", "0"])
        import contextlib, io
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            app.main(["--out", str(self.out / "new" / "folder")])
        self.assertIn("7 articles from 40 pages", said.getvalue())
        self.assertTrue((self.out / "new" / "folder" / "articles.json").is_file())


class Offline(unittest.TestCase):
    def test_there_is_no_code_for_the_internet(self):
        import ast
        for file in pathlib.Path(app.__file__).parent.glob("*.py*"):
            names = {n for node in ast.walk(ast.parse(file.read_text("utf-8"))) for n in ([a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) else [])}
            self.assertFalse(names & {"socket", "http.client", "urllib.request", "requests", "ssl", "ftplib", "asyncio"}, file.name)
