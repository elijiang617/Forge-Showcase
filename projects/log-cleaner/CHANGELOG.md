# Changes

## 1.2.0, December 30, 2026

- The second review of Codex found seven faults. All are fixed, with a test:
- Finds that overlap are taken out together. Before, the end of a password could stay readable, for example after a token inside it.
- token=valid and passwords with an older placeholder inside are taken out.
- A folder such as C:\Users\Ana Lopez is taken out as a whole. If a small letter follows, the line is named for a look.
- The window shows exactly what is saved.

## 1.1.0, December 30, 2026

- The review of Codex named eight faults, and each could be repeated. Looking for relatives of them found more. All are fixed, with a test each:
- Local paths go completely. Before, only the user's folder was taken out. A box, or `--file-names`, leaves the names of files readable.
- Sign-in headers: every field of Digest, and the value after any scheme. Cookies: all of them, not only the first.
- Passwords: a value on the next line, a quotation mark that never closes or is escaped, commas inside, values of any length, and one that begins with \\, which stopped the program before.
- Mail addresses with ! and similar signs, long names and letters such as ü in the part after the @.
- An exception stays with its value when your own words change. Before, it could move to another value.
- Saving uses a file with a new name for the time of writing. Before, a log called `x.log.part` could be replaced.

## 1.0.0, December 30, 2026

- First version: thirteen rules, own words, look before saving, window, command.
- Fixed while testing: a log that was cleaned before got a name inside a name. The second look before saving noticed it and wrote nothing.
- Fixed while testing: a long picture name was taken for a password.
