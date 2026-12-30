# Log cleaner

**Wish:** "Help me share safe test logs."

**Start it:** double-click `main.pyw`. Python 3 from python.org is enough. **Try the practice log** shows how it works.

It takes out tokens, passwords, email addresses, local paths and computer addresses, and shows the original next to the clean copy. Click a line in the list to leave a value readable. A box above the texts leaves the names of files readable. Add names of people as your own words. **Save** writes a new file.

Without a window: `py clean.py server.log --word Ana` writes `server.safe.log`.

## How it is made

- `clean.py` holds the rules. `main.pyw` is the window. `sample.py` makes an invented log, and nothing in it opens anything.
- The same value always gets the same name, such as `[email 1]`, so the log can still be followed. The name says nothing about the value.
- It looks at the copy again before it writes. If something private is still there, it writes nothing.
- **Good at:** 84 of 84 invented private parts in 50 test lines were found, and 23 of 23 harmless lines stayed as they were. The first version found all 32 of its own examples, and an independent review then named eight faults, so expect that your logs hold something new.
- **Limits, each with a test:** names of people, passwords in free text, text packed in Base64, names it does not know, paths that begin in the middle, names in web addresses, rare signs in mail addresses, phone numbers. It points at phone numbers and checksums, and you decide.
- A number such as 1.2.3.4 counts as a computer address unless the word "version" is before it.
- **Read the copy once before you share it.** No tool finds everything.
- **Tests:** `py -m unittest tests.test_clean tests.test_window`. Result: [test report](TEST_REPORT.md).

## Where it comes from

Codex wrote the specification, and Claude Code built from it in a development session. **It is not a build that Forge ran.** No code was copied, and no real log or secret was used.

**Next:** rules of your own that are saved, and several files at once.
