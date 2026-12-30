# Article organizer

**Wish:** "Organize a website's public articles."

**Start it:** double-click `main.pyw`. Python 3 from python.org is enough. Press **Read the site**.

It goes through an invented newspaper that lies in this folder and lists each article once, with date, title and link. Below the table it says what it did not read and why. A second run asks only for what changed. **Save** writes a CSV or JSON file.

Without a window: `py articles.py --out results`

## How it is made

- `articles.py` reads the pages, goes from link to link and stores the result in SQLite.
- `mock_site.py` plays the website from the folder `site`. Some pages are busy, one is broken, and a calendar never ends.
- **Good at:** old text encodings, unclosed tags, circles of links, print versions, dates that do not exist. It keeps to `robots.txt`, rests between pages, asks at most three times and stops after 40 pages.
- **Limits:** the practice site only. **There is no code for the internet in it.** For a real site you need its permission and its rules first. It finds no articles that a page builds with JavaScript. A date such as 4/5/2026 stays open, because it can mean two days. An article leaves the list when its page is gone or asks not to be listed. If only the link to it is gone, it stays.
- **Tests:** `py -m unittest tests.test_articles tests.test_window`. Result: [test report](TEST_REPORT.md).

## Where it comes from

Codex wrote the specification, and Claude Code built from it in a development session. **It is not a build that Forge ran.** Everything on the practice site is invented. No code was copied.

**Next:** a search over the articles, and a list of what changed since a chosen day.
