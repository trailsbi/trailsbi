# SPDX-License-Identifier: Apache-2.0
"""Where ``trailsbi diff`` and ``trailsbi scan`` write their report: -o, --md, --json and --open."""

from __future__ import annotations

import datetime as _dt
import os
import re
import webbrowser
from pathlib import Path

from .brand import PARTNER_LINE

_KINDS = {".html": "html", ".htm": "html", ".md": "md", ".json": "json"}


# What a command's own reports start with: an earlier one may be replaced, and no other file.
_OWN = {
    "Diff": re.compile(
        rb'\A\s*\{\s*"format":\s*"trailsbi-impact"|\A## Impact of [^\n]{0,900}? ' + "→".encode() + rb" "
        rb"|<title>Impact of [^<]{0,900} " + "–".encode() + rb" (?:Trails for Power BI|TrailsBI Diff)</title>"
    ),
    "Scan": re.compile(
        rb'\A\s*\{\s*"format":\s*"trailsbi-scan"|\A## Scan of [^\n]{0,900}?: (?:\d+|no) secrets? found in '
        rb"|<title>Scan of [^<]{0,900} " + "–".encode() + rb" (?:Trails for Power BI|TrailsBI Scan)</title>"
    ),
}


class OutputError(Exception):
    """A report can't be written where it was asked for."""


def add_flags(ap, default: str) -> None:
    ap.add_argument(
        "-o",
        "--output",
        metavar="PATH",
        help="where to write the report: a file, whose extension (.md or .json) can say the format, or a "
        f"folder (default: {default} in the current folder)",
    )
    ap.add_argument("--html", action="store_true", help="write the HTML page too, with --md or --json")
    ap.add_argument("--md", action="store_true", help="write Markdown")
    ap.add_argument("--json", action="store_true", help="write JSON")
    ap.add_argument("--open", action="store_true", help="open what is written")


def file_name(name: str) -> str:
    """A name as Windows accepts it in a file's name."""
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "-", name).strip(" .-") or "project"


def formats(args) -> list:
    """The formats asked for, or [] when it isn't said."""
    found = [k for k in ("html", "md", "json") if getattr(args, k, False)]
    if found or not args.output:
        return found
    kind = _KINDS.get(Path(args.output).suffix.lower())
    return [kind] if kind and not Path(args.output).expanduser().is_dir() else []


def places(args, kinds: list, command: str, name: str) -> list:
    """[(format, where to write it)]. Refuses a file that is there and isn't a report of this command."""
    given = Path(args.output).expanduser() if args.output else Path.cwd()
    default = stem = f"TrailsBI {command} - {name} - {_dt.datetime.now():%Y-%m-%d %H-%M}"
    n, out = 1, []
    while any((given / f"{default}.{kind}").exists() for kind in kinds):
        n += 1  # a report made in the same minute, maybe of another project
        default = f"{stem} ({n})"
    for kind in kinds:
        if given.is_dir() or str(args.output or "").endswith(("/", os.sep)):
            path = given / f"{default}.{kind}"
        elif _KINDS.get(given.suffix.lower()) == kind:
            path = given
        else:
            stem = given.stem if given.suffix.lower() in _KINDS else given.name
            path = given.with_name(f"{stem}.{kind}")
        if path.is_dir():
            raise OutputError(f"{path.name} is a folder. Give -o another name.")
        if path.exists() and not _OWN[command].search(path.read_bytes()[:4000]):
            raise OutputError(
                f"{path.name} is not a report of trailsbi {command.lower()}, so it was left as it is. "
                "Give -o another name."
            )
        out.append((kind, path))
    return out


def write(files: list, texts: dict, open_it: bool) -> None:
    """Writes each file with its format's text, and says so."""
    for kind, path in files:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(texts[kind]().encode("utf-8", "backslashreplace"))
    if files:
        print()
    for _kind, path in files:
        print(f"Wrote {path}")
    if files:
        print(PARTNER_LINE)
    if open_it and files:
        webbrowser.open(files[0][1].resolve().as_uri())
