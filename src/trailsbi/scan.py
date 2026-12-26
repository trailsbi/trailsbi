# SPDX-License-Identifier: Apache-2.0
"""Looks through a project's files for secrets, and for data that was typed or picked.

It's a search for the known ways to write them, line by line. It changes nothing, and a secret's
value isn't in what it reports: only its first two characters are.
"""

from __future__ import annotations

import json
import re
from bisect import bisect_right
from pathlib import Path

from . import canon, files
from .brand import VERSION
from .snapshot import unpacked
from .utils import is_link

FORMAT = "trailsbi-scan"
SCHEMA_VERSION = "1.0"

# ---------------------------------------------------------------- secrets

_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
_SECRET_WORDS = {
    *("pwd", "password", "passwd", "passphrase", "secret", "token", "sas"),
    *("authorization", "bearer", "credential", "credentials"),
}
_SECRET_KEYS = (
    *("apikey", "accesskey", "accountkey", "subscriptionkey", "clientkey", "functionkey", "functionskey"),
    *("sharedkey", "secretkey", "masterkey", "storagekey", "appkey", "authkey", "consumerkey"),
    *("privatekey", "encryptionkey"),
)
# The letters of a name need one of these to be the name of a secret.
_MAYBE_SECRET = re.compile(r"pwd|passw|passphrase|secret|token|sas|authorization|bearer|credential|key")
_NO_LETTERS = re.compile(r"[^A-Za-z]+")
# A name that ends like this is of something about the secret: TokenUrl, SecretName.
_ABOUT = re.compile(r"(?i)(?:url|uri|endpoint|name|type|kind|title|label|column|status|count)$")
_PASSWORD = r"(?:pwd|password|passwd|passphrase)"
_KEY = (
    r"(?:account|access|sharedaccess|api|subscription|storage|client|functions|master)"
    r"[ _-]?(?:key|secret|token)"
)

_MOST = 100  # on one line; more than that is no list anyone reads
# A line without any of these has nothing to find.
_HINT = re.compile(
    r"(?i)pwd|passw|passphrase|secret|token|key|code|sig|sas|credential|authorization|bearer|basic|://"
    r"|A[KS]IA|gh[pousr]_|github_pat_|GOCSPX|AIza|xox|_live_|dapi|eyJ|sk-|Q~|ToBinary"
)
# The same for a line in lower case, which is several times faster to look through. It lets more lines
# pass, so _HINT still has the last word.
_QUICK_HINT = re.compile(
    r"pwd|passw|passphrase|secret|token|key|code|sig|sas|credential|authorization|bearer|basic|://"
    r"|a[ks]ia|gh[pousr]_|github_pat_|gocspx|aiza|xox|_live_|dapi|eyj|sk-|q~|tobinary"
)
_SHAPES = [
    ("Private key", re.compile(r"-----BEGIN (?P<v>[A-Z ]{0,20}PRIVATE KEY)-----")),
    ("AWS access key", re.compile(r"\b(?P<v>A[KS]IA[0-9A-Z]{16})\b")),
    ("GitHub token", re.compile(r"\b(?P<v>gh[pousr]_[A-Za-z0-9]{30,255}|github_pat_\w{20,255})")),
    ("Google API key", re.compile(r"\b(?P<v>AIza[0-9A-Za-z_-]{35}|GOCSPX-[\w-]{20,100})")),
    ("Slack token", re.compile(r"\b(?P<v>xox[abprs]-[0-9A-Za-z-]{10,200})")),
    ("Stripe key", re.compile(r"\b(?P<v>[sr]k_live_[0-9A-Za-z]{16,200})")),
    ("OpenAI or Anthropic key", re.compile(r"\b(?P<v>sk-(?:proj|ant)-[\w-]{20,300})")),
    ("Azure client secret", re.compile(r"\b(?P<v>\w{3}\dQ~[\w.~-]{31,100})")),
    ("Databricks token", re.compile(r"\b(?P<v>dapi[0-9a-f]{32})")),
    ("JSON web token", re.compile(r"\b(?P<v>eyJ[\w-]{10,2000}\.[\w-]{10,4000}\.[\w-]{5,1000})")),
    (
        "Login in an address",  # and not a container, an organization or the user of a Git server
        re.compile(
            r"(?<!abfss)(?<!abfs)(?<!wasbs)(?<!wasb)(?<!ssh)://(?P<v>[^/\s\"'?#@<>]{1,300})@"
            r"(?=[^/\s@])(?!dev\.azure\.com)"
        ),
    ),
    ("Login", re.compile(r"Text\.ToBinary\s*\(\s*\"(?P<v>[^\"\s:/{]{1,100}:(?!/)[^\"\s]{2,300})\s?\"")),
    (
        "Key in an address",
        re.compile(
            r"(?i)[?&](?:(?:sig|[\w-]{0,30}(?:token|secret|password|pwd)|(?:api|app|access|account|subscription"
            r"|auth|client)[-_]?key)=(?P<v>[^&#\s\"'{<]{4,2000})|(?:[\w-]{0,30}(?:key|code))="
            r"(?P<w>[^&#\s\"'{<]{16,2000}))"
        ),
    ),
    (
        "Password",
        re.compile(r"(?i)(?:\b|_)" + _PASSWORD + r"=(?:\s?\"|\"\"|['{])?(?P<v>[^;\"'\s&{}<>]{2,300})"),
    ),
    (  # as people write it in comments and descriptions, and in SQL
        "Password",
        re.compile(
            r"(?i)(?:\b" + _PASSWORD + r"\s?:\s{1,3}(?=\S{0,99}\d)(?P<v>[^\s\"'<>{},;]{4,300})"
            r"|" + _PASSWORD + r"\s{0,3}=\s{0,3}'(?P<w>[^'\n]{2,300})'(?!\[))"
        ),
    ),
    (
        "Key",
        re.compile(r"(?i)(?:\b|_|OAuth)(?:" + _KEY + r"|sharedaccesssignature)=(?P<v>[^;\"'\s&<>]{8,2000})"),
    ),
    ("Token", re.compile(r"\b(?i:Bearer|Basic)\s{1,4}(?=\S{0,200}[\d=])(?P<v>[^\s\"'<>]{8,4000})")),
    (
        "Secret joined to a text",
        re.compile(
            r"(?i)(?:\b(?:" + _PASSWORD + "|" + _KEY + r")=|[?&](?:sig|key|code|[\w-]{0,30}token)="
            r"|\b(?:bearer|basic) )\s?\"\s{0,9}&\s{0,9}\"(?P<v>[^\"]{1,2000})\""
        ),
    ),
]
# A name that is given a text: in Power Query, TMDL or JSON.
_NAMED = re.compile(
    r"""(?P<name>\#?"[^"\n]{1,100}"|'[^'\n]{1,100}'|[A-Za-z_][\w.-]{0,100})\s{0,9}[=:]\s{0,9}"""
    r"""(?="(?P<v>[^"\n]{1,2000})\")"""
)
_PARAMETER = re.compile(r"""^\s*expression\s+(?P<name>'[^']+'|\S+)\s*=.*\bmeta\s*\[(?P<meta>.*)""")
_META_TEXT = re.compile(r"""(?P<type>\bType\s*=\s*)?"(?P<v>[^"]+)\"""")
# What is in the place of a secret and isn't one: a name, a placeholder, an address.
_NO_SECRET = re.compile(
    r"[*•.x]+|<[^>]*>?|\{[^}]*\}?|&.*|(?i:bearer|basic)|https?://[^?@]*|@\w+|%\w+%|\$\(.*"
    r"|#?[A-Za-z_.]+(?:\([^()]*\))?(?:\[[\w ]+\][\]),]*|[\]),]+)"
)
# The one text of a parameter or query, on a line of its own.
_ONLY_TEXT = re.compile(
    r"""\s*(?:"expression":\s*)?"?\s*(?:Source\s*=\s*)?"(?P<v>[^"]{1,2000})"\s*(?:meta\b.*|,?"?,?)"""
)
_ESCAPED = re.compile(r'\\+["nrt]')
_EMPTY = re.compile(r'([=:]\s{0,9})""(?=[\s,)\]};]|$)')


def is_secret_name(name: str) -> bool:
    if not _MAYBE_SECRET.search(_NO_LETTERS.sub("", name).lower()):
        return False
    if _ABOUT.search(name.strip()):
        return False
    words = [w.lower() for w in _WORD.findall(name)]
    return (
        not _SECRET_WORDS.isdisjoint(words)
        or any(w.endswith(("pwd", "password", "secret", "token")) for w in words)
        or any(k in "".join(words) for k in _SECRET_KEYS)
    )


def _plain(line: str) -> str:
    """A line without JSON's escapes, as long as it was: so every place in it stays the same."""
    if "\\" not in line:
        return line
    return _ESCAPED.sub(lambda m: " " * (len(m[0]) - 1) + ('"' if m[0][-1] == '"' else " "), line)


def secrets_in(line: str) -> list:
    """(kind, value) of the secrets written in a line of code, text or JSON."""
    return [(kind, value) for kind, value, _at in _secrets(line)]


def _secrets(line: str) -> list:
    """(kind, value, where it starts)"""
    if line.isascii() and not _QUICK_HINT.search(line.lower()):
        return []
    if not _HINT.search(line):
        return []
    line = _plain(line)
    out, taken = [], []

    def add(kind, value, start, end):
        value = value.strip()
        if not value or len(out) >= _MOST or _NO_SECRET.fullmatch(value):
            return
        if all(end <= a or start >= b for a, b in taken):
            out.append((kind, value, start))
            taken.append((start, end))

    for kind, shape in _SHAPES:
        for x in shape.finditer(line):
            group = "w" if x.groupdict().get("w") else "v"
            add(kind, x.group(group), *x.span(group))
    text = line
    if '""' in line:  # texts inside a text: the same length, so nothing is found twice
        text = _EMPTY.sub(r"\1  ", line).replace('""', ' "')
    for x in _NAMED.finditer(text):
        name = x.group("name").strip("#\"' ")
        if is_secret_name(name):
            kind = "Password" if re.search(_PASSWORD, name, re.I) else "Key or token"
            add(kind, x.group("v"), *x.span("v"))
    x = _PARAMETER.match(line)
    if x and is_secret_name(x.group("name").strip("'")):
        known = {v for _k, v, _s in out}
        for y in _META_TEXT.finditer(x.group("meta")):
            if not y.group("type") and y.group("v") not in known:
                known.add(y.group("v"))
                add("Key or token", y.group("v"), len(line) + y.start(), len(line) + y.end())
    return sorted(out, key=lambda f: f[2])


def hidden(text: str) -> str:
    """A name or path without the secret that may be in it."""
    for _kind, value in secrets_in(text):
        text = text.replace(value, masked(value))
    return text


def masked(value: str) -> str:
    return (value[:2] if len(value) > 5 else "") + "*****"


# ---------------------------------------------------------------- data

_VALUE = r"""(?:"|-?\d|#date|null\b)(?!\d*\s*\.\.)"""
_ROWS = re.compile(
    r"""#table\s*\(\s*(?:\{[^{}]{0,2000}\}|type\s+table\s*\[[^\]]{0,2000}\]|[\w#". ]{1,200}),\s*\{\s*\{"""
    r"""|\bTable\.From(?:Rows|List|Columns)\s*\(\s*\{\s*(?:\{\s*)?"""
    + _VALUE
    + r"""|\bTable\.FromRecords\s*\(\s*\{\s*\["""
    r"""|\bJson\.Document\s*\(\s*Binary\.Decompress\s*\(\s*Binary\.FromText\s*\(\s*"(?!i44FAA==)|\bDATATABLE\s*\(""",
    re.I,
)
_NEXT_LINE = re.compile(r'",\s*\n\s*"')  # between two lines of code in model.bim

# ---------------------------------------------------------------- which object it is in

_DECLARED = re.compile(
    r"^(?P<indent>[ \t]*)(?P<kw>table|measure|column|calculationItem|partition|expression|function|role"
    r"|hierarchy|calendar|perspective|cultureInfo|dataSource)[ \t]+(?P<name>'(?:[^'\n]|'')*'|[^\s=]+)",
    re.M,
)
_NAME = re.compile(r'"name":\s*("(?:[^"\\]|\\.)*")')
_IN_A_TABLE = {"measure", "column", "calculationItem", "hierarchy", "calendar"}


def _deepest(kw: str) -> int:
    """How far a declaration can be indented; further in, it's a line of code."""
    if kw in _IN_A_TABLE or kw == "partition":
        return 3 if kw == "calculationItem" else 2
    return 1


class _Place:
    """Says which line and object a position in a file's text is in."""

    def __init__(self, rel: str, text: str):
        self.starts = [0, *(m.end() for m in re.finditer("\n", text))]
        self.at, self.what = [], []  # where each object starts, and what it is
        self.secret = []  # whether it's a query that is called like a secret
        self.whole = ""
        self.bim = rel.endswith(".bim")
        if rel.endswith(".tmdl"):
            table = ""
            for m in _DECLARED.finditer(text):
                kw, name = m.group("kw"), m.group("name").strip("'").replace("''", "'")
                depth = len(m.group("indent").expandtabs(4)) // 4
                if depth > _deepest(kw):
                    continue
                table = name if kw == "table" else table
                if kw == "partition":
                    what = f"query of table {table}"
                elif kw in _IN_A_TABLE:
                    what = f"{kw} {name} in table {table}"
                else:
                    what = f"query {name}" if kw == "expression" else f"{kw} {name}"
                self._add(m.start("kw"), what, kw == "expression" and is_secret_name(name))
        elif self.bim:
            for m in _NAME.finditer(text):
                try:
                    name = json.loads(m.group(1))
                except ValueError:
                    name = m.group(1)
                self._add(m.start(), name, is_secret_name(name))

    def _add(self, at: int, what: str, secret: bool) -> None:
        self.at.append(at)
        self.what.append(what)
        self.secret.append(secret)

    def line(self, at: int) -> int:
        return bisect_right(self.starts, at)

    def object(self, at: int, description=False) -> str:
        i = bisect_right(self.at, at) - 1
        if description:  # it comes before what it describes
            i = min(i + 1, len(self.at) - 1)
        return self.whole or (self.what[i] if i >= 0 else "")

    def is_secret(self, at: int) -> bool:
        i = bisect_right(self.at, at) - 1
        return i >= 0 and self.secret[i]


def _page_name(folder: Path) -> str:
    page = _json(folder / "page.json")
    return str(page.get("displayName") or folder.name)


def _json(f: Path) -> dict:
    try:
        found = json.loads(f.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return {}
    return found if isinstance(found, dict) else {}


def _report_object(f: Path, doc) -> str:
    """The page or visual a report's file is of."""
    if f.name == "page.json":
        return f"page {_page_name(f.parent)}"
    if f.name in ("visual.json", "mobile.json"):
        visual = doc.get("visual") if isinstance(doc, dict) else None
        kind = visual.get("visualType") if isinstance(visual, dict) else None
        return f"{kind or 'visual'} on page {_page_name(f.parents[2])}"
    if f.name.endswith(".bookmark.json") and isinstance(doc, dict):
        return f"bookmark {doc.get('displayName') or f.name.partition('.')[0]}"
    return ""


# ---------------------------------------------------------------- the report


# Text files: one that can't be read is listed.
_TEXT = {".tmdl", ".dax", ".md", ".txt", ".m", ".sql", ".pbip", *files.JSON_FILES}


def scan(name: str, items: list) -> dict:
    """The report. `items` is [(folder, its path as the report shows it)]."""
    findings, unread, n = [], [], 0
    for f, rel, shown in _files(items):
        raw = f.read_bytes()
        if files.is_ours(raw):
            continue
        text = _decoded(raw)
        if text is None:
            unread += [hidden(shown)] if f.suffix.lower() in _TEXT or f.name in _TEXT else []
            continue
        n += 1
        findings += [{**x, "path": hidden(shown)} for x in _file(f, rel, text)]
    order = ["secret", "data", "picked"]
    findings.sort(key=lambda x: (order.index(x["section"]), x["path"], x["line"] or 0, x["kind"]))
    return {
        "format": FORMAT,
        "schemaVersion": SCHEMA_VERSION,
        "generator": {"name": "TrailsBI", "version": VERSION},
        "project": hidden(name),
        "files": n,
        "unread": sorted(unread),
        "findings": findings,
    }


def _files(items: list):
    """(file, its path in the item, its path as the report shows it) of everything to look through."""
    around = {}  # the folder around an item: its .pbip files aren't in one
    for folder, shown in items:
        around.setdefault(folder.parent, shown.rpartition("/")[0])
        for f in files.item_files(folder):
            rel = f.relative_to(folder).as_posix()
            if not rel.startswith("CustomVisuals/"):  # somebody else's code
                yield f, rel, f"{shown}/{rel}"
        # what was changed in Power Query and not applied yet: Power BI lets it into Git
        pending = folder / ".pbi" / "unappliedChanges.json"
        if pending.is_file() and not is_link(pending):
            yield pending, "", f"{shown}/.pbi/{pending.name}"
    for folder, shown in around.items():
        for f in sorted(folder.glob("*.pbip")):
            if f.is_file() and not is_link(f):
                yield f, f.name, f"{shown}/{f.name}" if shown else f.name


def _decoded(raw: bytes) -> str | None:
    """A file's text in any of the encodings that editors write, or None when it isn't text."""
    text = files.as_text(raw)
    if text is None and raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16", "replace")
    elif text is None and b"\0" not in raw:
        text = raw.decode("latin-1")
    return text and text.replace("\r\n", "\n").replace("\r", "\n")


def _file(f: Path, rel: str, text: str) -> list:
    place, out, seen = _Place(rel, text), [], set()
    doc = None
    if files.is_json(f) and not place.bim:
        try:
            doc = json.loads(text)
        except (ValueError, RecursionError):
            doc = None
        place.whole = _report_object(f, doc)

    def add(section, kind, at, shown, description=False):
        line = place.line(at) if at is not None else None
        if (section, line, shown) not in seen or section == "secret":
            found = {"section": section, "kind": kind, "object": hidden(place.object(at or 0, description))}
            out.append({**found, "path": "", "line": line, "shown": shown})
        seen.add((section, line, shown))

    for i, line in enumerate(text.split("\n")):
        at = place.starts[i]
        some = _secrets(line)
        if not some and ('\\"' if place.bim else '"') in line and place.is_secret(at):
            m = _ONLY_TEXT.fullmatch(_plain(line))
            some = (
                [("Key or token", m.group("v").strip(), m.start("v"))] if m and m.group("v").strip() else []
            )
        for kind, value, start in some:
            if not _NO_SECRET.fullmatch(value):
                described = line.lstrip().startswith("///")
                add("secret", kind, at + min(start, len(line)), masked(value), described)
    code = _NEXT_LINE.sub(lambda m: " " * len(m[0]), text) if place.bim else text
    for m in _ROWS.finditer(_plain(code)):
        add("data", "Typed rows", m.start(), "")
    if doc is not None:
        for field, values in canon.picked(unpacked(doc)).items():
            n = len(set(values))
            add("picked", "Picked values", None, hidden(f"{field}: {n} value{'' if n == 1 else 's'}"))
    return out
