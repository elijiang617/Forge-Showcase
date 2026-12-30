"""Takes private things out of a log before you share it. Nothing leaves this computer, and the original file is never changed.

    py clean.py server.log              writes server.safe.log and says what it took out

Each private value gets a name such as [email 1]. The same value always gets the same name, so the log can still be followed.
The name says nothing about the value.
"""

import argparse
import math
import os
import pathlib
import re
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass

LARGEST = 20_000_000
SECRET_NAMES = (r"(?:pass(?:word|wd|phrase|code)?|pwd|secret|token|api[_-]?key|(?:access|private|encryption|signing|account)[_-]?key|auth(?:orization)?|credentials?|session(?:[_-]?id)?|cookie|sig(?:nature)?"
                r"|(?<![A-Za-z])(?:otp|pin|sid|jwt|pat))(?:[_-]?(?:key|value|id|hash|text|string|base|prod|dev|test|live|old|new|\d{1,2})){0,2}")
ALREADY = re.compile(r"\[(key|token|secret|email|path|address|word|random text) (\d+)\]")


@dataclass(frozen=True)
class Rule:
    """`part` is the group that is taken out. The rest of the match stays, so that a reader sees what was there."""
    id: str
    label: str
    pattern: re.Pattern
    part: int = 0
    why: str = ""


def _p(text, flags=0):
    return re.compile(text, flags)


NAMED = rf"(?<![A-Za-z])[\w.-]{{0,40}}?{SECRET_NAMES}[\\\"']{{0,3}}[ \t]*(?:=>|=|:)"
QUOTED = r"""\\"(?:(?!\\")[^\r\n])+\\"|"(?:\\.|[^"\\\r\n])+"|'(?:\\.|[^'\\\r\n])+'|\\?["'](?!["'])[^"'\r\n]+(?=[\r\n]|\Z)"""  # the last one is a quotation mark that never closes
OPEN = r"(?:[^\s\"',;&{}\[\]]|[,;&{}\[\]'](?=\w)(?![\w.%-]*[=:]))+"  # without quotation marks. A comma ends it, unless more of the value follows at once
PAIR = r"[\w-]+=(?:\\?\"[^\"\r\n]*\"|[^\s,\"]+)"
_WORD = r"[^\s\\/\"'<>|:*?]+"
_LAST = r"(?:[^\s\"'<>|:*?,;)\]}]|[,;)\]}](?=[\w.-]))*"


def _way(sep):
    """The folders of a path and what comes last. A folder may have spaces if a separator follows."""
    return rf"(?:{_WORD}(?: (?![\\/]){_WORD}){{0,6}}{sep}{{1,4}})*{_LAST}"


# The order matters: where several rules fit, everything they fit is taken out together and named by the first one.
RULES = (
    Rule("key", "Private key", _p(r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]{0,30}PRIVATE KEY-----|\Z)"), why="Everything from BEGIN to END, also if the end is missing"),
    Rule("token", "Token of a known service", _p(r"(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|xox[abprs]-[A-Za-z0-9-]{10,}|(?:AKIA|ASIA)[A-Z0-9]{16}|AIza[A-Za-z0-9_-]{30,}|glpat-[A-Za-z0-9_-]{16,}|npm_[A-Za-z0-9]{30,})(?![A-Za-z0-9])")),
    Rule("token", "Signed token (JWT)", _p(r"(?<![A-Za-z0-9])eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{4,}(?:\.[A-Za-z0-9_-]*){0,3}")),
    Rule("token", "Sign-in header with fields", _p(rf"\b[A-Za-z][\w-]{{1,30}}[ \t]+((?=(?:username|realm|nonce|credential|keyid|id|oauth_\w+)=){PAIR}(?:[ \t]*,?[ \t]*{PAIR})*)", re.I), 1, "Digest and similar: all of it, not only the name"),
    Rule("token", "Sign-in header", _p(r"\bauthorization[\\\"']{0,3}[ \t]*[:=][ \t]*[\\\"']{0,3}(?:[A-Za-z][\w-]{0,30}[ \t]+)?([^\s\"',;\\]+)", re.I), 1),
    Rule("token", "Bearer or Basic", _p(r"\b(?:Bearer|Basic|Digest)[ \t]+([A-Za-z0-9+/._~=-]{6,})", re.I), 1),
    Rule("secret", "All cookies of a request", _p(r"(?<![\w-])cookie[\\\"']{0,3}[ \t]*[:=][ \t]*[\\\"']{0,3}([^\s\"'][^\r\n\"']*)", re.I), 1),
    Rule("secret", "Cookie that a server sets", _p(r"\bset-cookie[\\\"']{0,3}[ \t]*[:=][ \t]*[\\\"']{0,3}[^\s=;]{1,200}=([^\s;\"',]+)", re.I), 1),
    Rule("secret", "Name and password in an address", _p(r"\b[a-z][a-z0-9+.-]{1,20}://([^\s/]+)@", re.I), 1),
    Rule("secret", "Value with a telling name", _p(rf"{NAMED}[ \t]*({QUOTED}|{OPEN})", re.I), 1, "password=…, \"token\": \"…\" and similar"),
    Rule("secret", "Value on the next line", _p(rf"{NAMED}[ \t]*\r?\n[ \t]*([^\s=:]{{3,}})[ \t]*(?=[\r\n]|\Z)", re.I), 1, "A word alone on the line after password:"),
    Rule("secret", "Password in a sentence", _p(r"\b(?:password|passphrase|passcode|pin)[ \t]+(?:is|was|to)[ \t]+[\"']?([^\s\"',;]{3,})", re.I), 1),
    Rule("email", "Email address", _p(r"(?<![A-Za-z0-9._%+-])(?!')[\w.%+'!#$*^~-]{1,256}(?:@|%40)(?:(?:[\w-]{1,63}\.){1,8}(?:xn--[a-z0-9-]{2,50}|[^\W\d_]{2,24})(?![^\W_])|(?:\d{1,3}\.){3}\d{1,3}(?!\d))")),
    Rule("path", "Local path", _p(rf"(?<![A-Za-z0-9])[A-Za-z]:(?:\\{{1,4}}{_way(r'\\')}|/{{1,4}}{_way('/')})"), why="All of it. A folder or a file can carry a name too"),
    Rule("path", "Local path", _p(rf"(?:/home/|/Users/|(?<![\w.])/(?:root|tmp|var|etc|opt|mnt|media|usr|srv|private|Volumes|Library|Applications)/){_way('/')}", re.I)),
    Rule("path", "Local path", _p(rf"(?<![\w/])(?:~(?:[A-Za-z_][\w.-]{{0,40}})?|%[A-Za-z_]{{3,30}}%|\$(?:\{{\w{{1,30}}\}}|env:\w{{1,30}}|HOME|PWD|USERPROFILE))(?:\\{{1,4}}{_way(r'\\')}|/{{1,4}}{_way('/')})")),
    Rule("path", "Folder on another computer", _p(rf"(?<![\\\w:])\\{{2,4}}(?:\?\\{{1,2}})?[A-Za-z0-9._$-]{{2,60}}\\{{1,2}}(?=[^\s\\]){_way(r'\\')}")),
    Rule("address", "Address of a computer", _p(r"(?<![\w.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\w]|\.\d)")),
    Rule("address", "Address of a computer (IPv6)", _p(r"(?<![\w:.])(?:[0-9a-f]{1,4}:){2,7}(?::?[0-9a-f]{1,4}){1,7}(?![\w:])", re.I)),
    Rule("random text", "Long random text", _p(r"(?<![A-Za-z0-9+/_-])[A-Za-z0-9+/_-]{24,}={0,2}(?![A-Za-z0-9+/_-])"), why="Looks like a password that no person chose"),
)
KINDS = {"key": "Private keys", "token": "Tokens", "secret": "Passwords and secrets", "email": "Email addresses", "path": "Local paths", "address": "Computer addresses", "random text": "Long random text", "word": "Your own words"}
HARMLESS = {"127.0.0.1", "0.0.0.0", "255.255.255.255", "::1"}
NOTHING = {"", "null", "none", "true", "false", "undefined", "***", "****", "*****", "******", "<redacted>", "[redacted]", "redacted"}
STATUS = {"required", "missing", "invalid", "expired", "ok", "failed", "bearer", "basic", "digest", "negotiate", "token", "wrong", "changed", "reset", "incorrect", "correct", "empty", "set", "not", "too", "now", "valid", "weak", "stored", "accepted",
          "rejected", "updated", "saved", "denied"}  # harmless after "password:" and "the password is", but not after password= or in quotation marks
MAIL_NAMES = re.compile(r"(?:mail|to|from|cc|bcc|user|name|login|sender|recipient|rcpt|account|address|contact|owner|author|client|customer|id|by|for)$", re.I)
LEVELS = {"INFO", "WARN", "WARNING", "ERROR", "DEBUG", "TRACE", "FATAL", "OK"}
SMALL = set("a about after already an and are as at because before but by can cannot could did does exists failed for from had has have if in into is it missing no not now of on opened or read ready removed saved so still that the then this to today too until was were when while will with written".split())


@dataclass
class Find:
    start: int
    end: int
    kind: str
    label: str
    value: str
    name: str = ""
    line: int = 0
    unsure: bool = False  # a path that perhaps goes on after a space


def _random(text):
    """Is this chance and not a word, a path or a checksum?"""
    if re.fullmatch(r"[0-9a-fA-F-]+", text) or not (re.search(r"[a-z]", text) and re.search(r"[A-Z]", text) and re.search(r"\d", text)):
        return False
    if sum(map(len, re.findall(r"[A-Z]?[a-z]{3,}", text))) > len(text) * 0.6:  # mostly words: a path or a long name in code
        return False
    n = len(text)
    return -sum(c / n * math.log2(c / n) for c in Counter(text).values()) > 3.7


def _wanted(rule, text, found):
    """Leave out what fits the pattern but is harmless."""
    value = found[rule.part]
    if rule.id == "secret" or rule.label == "Sign-in header":
        word = value.strip("\"'\\").lower()
        given = rule.label == "Value with a telling name" and (value[:1] in "\"'\\" or text[:found.start(1)].rstrip(" \t")[-1:] in "=>") or rule.label in ("All cookies of a request", "Cookie that a server sets", "Name and password in an address")
        return word not in NOTHING and (given or word not in STATUS)
    if rule.label == "Bearer or Basic":  # "basic settings" is no sign-in
        return not (found[0][:5].lower() == "basic" and re.fullmatch(r"[A-Za-z][a-z]+", value))
    if rule.id == "address":
        before = text[max(0, found.start() - 12):found.start()].lower()
        if value in HARMLESS or re.search(r"(?:version|ver|v|release|build)[ :=]*$", before):
            return False
        return not (":" in value and re.fullmatch(r"\d{1,2}:\d{2}:\d{2}(?::\d+)?", value))  # a time of day
    if rule.id == "random text":
        return _random(value.rstrip("="))
    return True


def _inside(value):
    """How many signs of the value are quotation marks: (before, after). They stay, so that JSON stays JSON."""
    first = re.match(r"\\?[\"']", value)
    return (len(first[0]), len(first[0]) if value.endswith(first[0]) and len(value) > len(first[0]) else 0) if first else (0, 0)


def _mail(text, start):
    """Where a mail address really begins. In to=ana@… it is after the =, but in a=b@… the a belongs to it."""
    before = re.search(r"(?<![\w.%+'!#$*^~?&/-])([\w.%+'!#$*^~-]{1,64})=$", text[max(0, start - 70):start])
    return start if not before or MAIL_NAMES.search(before[1]) else start - len(before[0])


def _path(text, start, end, names):
    """Where a path really ends, and if that is unsure: at its closing quotation mark, or after the last word of a name with spaces. With `names` the file name stays."""
    unsure = False
    line = min((n for n in (text.find("\n", end), text.find("\r", end)) if n >= 0), default=len(text))
    close = text.find(text[start - 1], end, line) if start and text[start - 1] in "\"'" else -1
    if close >= 0:
        end = close
    elif "." not in re.split(r"[\\/]", text[start:end])[-1]:
        more = re.compile(r"(?: [^\s\\/\"'<>|:*?,;]{1,60}){1,6}?(?<=\.\w)\w{0,5}(?![\w.])").match(text, end)
        if more:
            end = more.end()
        else:  # a folder. Words with a capital letter can belong to it: C:\Users\Ana Lopez
            for word in re.compile(r"(?: [^\s\\/\"'<>|:*?,;.]{1,40}){0,3}").match(text, end)[0].split():
                if not word[0].isupper() or word in LEVELS:
                    unsure = word.isalpha() and word not in LEVELS and word not in SMALL
                    break
                end += 1 + len(word)
    if names and (last := re.search(r"[^\\/]+\.\w{1,8}$", text[start:end])):
        end = start + last.start()
    return end, unsure


def key(find):
    """The same for two finds with the same value, however they are written."""
    value = find.value
    if find.kind == "path":
        value = re.sub(r"[\\/]+", "/", value)
    return find.kind, value.lower().replace("%40", "@") if find.kind in ("email", "path", "word") else value


def _hide(text, spans, sign=""):
    """The text with [xxx] in every one of these places. It has the same length, and a rule sees what it will see in the clean copy."""
    out, at = [], 0
    for start, end in spans:
        out += [text[at:start], sign * (end - start) or "[" * (end - start > 1) + "x" * (end - start - 2) + "]"]
        at = end
    return "".join([*out, text[at:]])


def _look(text, words, off, names):
    """What every rule finds by itself, the strongest rule first. The finds can overlap."""
    found, signs = [], set()
    for rule in RULES:
        if rule.id in off:
            continue
        for m in rule.pattern.finditer(text):
            if not _wanted(rule, text, m):
                continue
            start, end = m.span(rule.part)
            unsure = False
            if rule.id == "secret":
                before, after = _inside(text[start:end])
                start, end = start + before, end - after
                if rule.label == "Name and password in an address":
                    signs.add(end)
            if rule.id == "email":
                if start + re.search("@|%40", m[0]).start() in signs:  # ana:secret@shop.example is no mail address. The name of the computer stays
                    continue
                start = _mail(text, start)
            if rule.id == "path":
                end, unsure = _path(text, start, end, names)
            if start < end:
                found.append(Find(start, end, rule.id, rule.label, "", unsure=unsure))
    if "word" not in off:
        for word in sorted({w.strip() for w in words if len(w.strip()) >= 2}, key=len, reverse=True):
            found += [Find(*m.span(), "word", "Your own word", "") for m in re.finditer(rf"(?<!\w){re.escape(word)}(?!\w)", text, re.I)]
    return found


def _join(text, finds):
    """Finds that overlap become one, so that no end of a longer one stays readable. The earlier one in the list gives the name."""
    out = []
    for n, f in sorted(enumerate(finds), key=lambda pair: (pair[1].start, -pair[1].end)):
        if out and f.start < out[-1][1].end:
            last = out.pop()
            n, best = min((last, (n, f)), key=lambda pair: (not pair[1].kind, pair[0]))
            longer = f if f.end > last[1].end else last[1]
            f = Find(last[1].start, longer.end, best.kind, best.label, "", unsure=longer.unsure)
        out.append((n, f))
    for _, f in out:
        f.value = text[f.start:f.end]
    return [f for _, f in out]


def find(text, words=(), off=(), names=False):
    """Every private thing in the text, in order and without overlaps. `words` are the user's own, `off` are kinds to leave alone, `names` keeps the names of files."""
    before, highest = [], Counter()
    for m in ALREADY.finditer(text):  # what was taken out before stays as it is, and its number is not used again
        before.append(Find(*m.span(), "", "", m[0]))
        highest[m[1]] = max(highest[m[1]], int(m[2]))
    found = _join(text, before)
    for _ in range(6):  # taking one thing out can uncover another, so look until nothing new comes
        hidden = _hide(text, [(f.start, f.end) for f in found])
        bare = _hide(text, [(f.start, f.end) for f in found], " ")
        new = [f for f in _look(hidden, words, off, names) if bare[f.start:f.end] == text[f.start:f.end] or re.search(r"[^\s\"'\\,;\[\](){}<>]", bare[f.start:f.end])]  # only brackets around a hidden place are nothing new
        more = _join(text, found + new)
        if [(f.start, f.end) for f in more] == [(f.start, f.end) for f in found]:
            break
        found = more
    found = [f for f in found if f.kind]
    given, line, at = {}, 1, 0
    for f in found:
        if key(f) not in given:
            highest[f.kind] += 1
            given[key(f)] = f"[{f.kind} {highest[f.kind]}]"
        f.name = given[key(f)]
        line += text.count("\n", at, f.start)
        f.line, at = line, f.start
    return found


def mask(text, found, keep=()):
    """The text without what was found. `keep` holds names that the user looked at and wants to leave readable."""
    out, at = [], 0
    for f in found:
        if f.name not in keep:
            out += [text[at:f.start], f.name]
            at = f.end
    return "".join([*out, text[at:]])


def doubtful(text, found):
    """What was left in and deserves a look: (line, reason, a short piece)."""
    said, taken = [], [(f.start, f.end) for f in found]
    free = lambda m: not any(m.start() < e and s < m.end() for s, e in taken)
    said += [(text.count("\n", 0, f.end) + 1, "Could be the rest of the name of a folder", text[f.end:f.end + 40].split("\n")[0]) for f in found if f.unsure][:50]
    for pattern, why in ((r"(?<![0-9A-Za-z])[0-9a-fA-F]{32,128}(?![0-9A-Za-z])", "A checksum or a secret. Only you know"), (r"(?<![\w.+-])\+?\d[\d ()/-]{8,18}\d(?![\w.])", "Could be a phone number"), (r"\b(?:Mr|Mrs|Ms|Dr)\.? [A-Z][a-z]+", "Could be the name of a person")):
        for m in re.finditer(pattern, text):
            if free(m) and not re.match(r"\d{4}-\d\d-\d\d", m[0]):
                said.append((text.count("\n", 0, m.start()) + 1, why, m[0][:40]))
                if len(said) >= 50:
                    return said
    return sorted(said)


def read(path):
    """The text of a log, with its line ends as they are."""
    path = pathlib.Path(path)
    if path.stat().st_size > LARGEST:
        raise ValueError(f"This file is larger than {LARGEST // 1_000_000} MB.")
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    if b"\0" in data:
        raise ValueError("This is no text file.")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def save(text, source, target, words=(), off=(), keep=(), names=False):
    """Clean, look again, and only then write. Returns (what was found, what still needs a look)."""
    source, target = pathlib.Path(source) if source else None, pathlib.Path(target)
    if source and target.exists() and source.exists() and target.samefile(source):
        raise ValueError("Choose another name. The original is never overwritten.")
    found = find(text, words, off, names)
    safe = mask(text, found, keep)
    allowed = [f.value for f in found if f.name in keep]
    if any(not any(f.value in value for value in allowed) for f in find(safe, words, off, names)):
        raise ValueError("Something private is still in the text, so nothing was saved.")
    handle, part = tempfile.mkstemp(dir=target.parent, suffix=".part")  # a new name every time, so it can never be a file of yours
    try:
        with open(handle, "w", encoding="utf-8", newline="") as file:
            file.write(safe)
        os.replace(part, target)
    except BaseException:
        pathlib.Path(part).unlink(missing_ok=True)
        raise
    return found, doubtful(text, found)


def summary(found, keep=()):
    """Numbers only. A report must not repeat what was taken out."""
    gone = Counter(f.kind for f in found if f.name not in keep)
    lines = [f"{KINDS[k]}: {n} times, {len({f.name for f in found if f.kind == k and f.name not in keep})} different" for k, n in gone.most_common()]
    left = {f.name for f in found if f.name in keep}
    return lines + ([f"Left readable because you said so: {len(left)}"] if left else []) or ["Nothing private was found. That is no proof that there is none."]


def main(args=None):
    options = argparse.ArgumentParser(prog="clean.py", description="Writes a copy of a log without tokens, passwords, email addresses and local paths.")
    options.add_argument("log")
    options.add_argument("--out", help="the new file. Without it: name.safe.log next to the original")
    options.add_argument("--word", action="append", default=[], help="another word to take out, such as a name. Can be used several times")
    options.add_argument("--file-names", action="store_true", help="leave the names of files readable, and take out only their folders")
    chosen = options.parse_args(args)
    source = pathlib.Path(chosen.log)
    target = pathlib.Path(chosen.out) if chosen.out else source.with_name(f"{source.stem}.safe{source.suffix or '.log'}")
    if not chosen.out and target.exists():
        sys.exit(f"{target.name} is there already. Choose a name with --out.")
    try:
        found, look = save(read(source), source, target, chosen.word, names=chosen.file_names)
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    print("\n".join(summary(found)))
    for line, why, _ in look:  # the piece itself is not repeated here either
        print(f"Look at line {line} of the original: {why}")
    print(f"Saved in {target.resolve()}. Read it once before you share it.")


if __name__ == "__main__":
    main()
