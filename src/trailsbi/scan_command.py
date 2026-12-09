# SPDX-License-Identifier: Apache-2.0
"""``trailsbi scan PROJECT``: the security check, on the terminal and as a page, Markdown or JSON."""

from __future__ import annotations

import argparse
import json

from . import outputs
from .brand import SCAN
from .impact_page import PARTNERS
from .impact_text import one_line, span
from .pages import e
from .pages import page as shell
from .project import Workspace, expand, resolve
from .scan import hidden, scan
from .utils import warn
from .workspace import labels, select

_SECTIONS = [
    ("secret", "Secrets", "Passwords, keys and tokens. Only the first two characters are shown."),
    ("data", "Typed rows", "Rows typed into queries: data that is in the project's files."),
    ("picked", "Picked values", "Values picked in filters, slicers and bookmarks."),
]
_LIMIT = 50  # lines of a section on the terminal
_CAUTION = "Scan knows the common ways to write these, so finding nothing is no proof that there is nothing."


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="trailsbi scan",
        description="Looks through a project's files for passwords, keys and tokens, rows typed into "
        "queries and values picked in filters, and writes a report. Nothing in the "
        "project is changed, and nothing leaves your machine.",
    )
    ap.add_argument("project", nargs="*", help="the project, as you give it to trailsbi (default: here)")
    outputs.add_flags(ap, "TrailsBI Scan - <project> - <date time>.html")
    for short, name, what in (
        ("-w", "--workspace", "workspace"),
        ("-m", "--model", "semantic model"),
        ("-r", "--report", "report"),
    ):
        ap.add_argument(short, name, action="append", metavar="NAME", help=f"scan this {what}")
    return ap


def scan_command(argv: list) -> int:
    args = build_parser().parse_args(argv)
    kinds = outputs.formats(args) or ["html"]
    targets = expand(args.project or ["."])
    project = resolve(targets)
    places = outputs.places(args, kinds, "Scan", outputs.file_name(hidden(project.name)))
    doc = scan(project.name, _items(project, args))
    print(terminal(doc), end="")
    texts = {
        "html": lambda: page(doc),
        "md": lambda: markdown(doc),
        "json": lambda: json.dumps(doc, ensure_ascii=False, indent=1) + "\n",
    }
    outputs.write(places, texts, args.open)
    return 0


def _items(project, args) -> list:
    """[(folder, its path in the report)] of the models and reports to look through."""
    if not isinstance(project, Workspace):
        if args.model or args.report or args.workspace:
            warn("--model, --report and --workspace choose within a workspace folder; this is one project.")
        folders = [d for d in (project.model_dir, project.report_dir) if d]
        return [(d, project.label(d)[1]) for d in folders]
    project.names = labels(project.models, project.rel)
    project.names.update(labels([r for r, _m, _p in project.reports], project.rel))
    select(
        project,
        {m: project.names[m] for m in project.models},
        {r: project.names[r] for r, _m, _p in project.reports},
        args.model,
        args.report,
        False,
        args.workspace,
    )
    return [(d, project.rel(d)) for d in [*project.models, *(r for r, _m, _p in project.reports)]]


def _in(doc: dict, section: str) -> list:
    return [f for f in doc["findings"] if f["section"] == section]


def _where(f: dict) -> str:
    return f["path"] + (f":{f['line']}" if f["line"] else "")


def _counts(doc: dict) -> str:
    n = len(_in(doc, "secret"))
    return f"{n or 'No'} secret{'' if n == 1 else 's'} found in {doc['files']} files"


# ---------------------------------------------------------------- the terminal


def terminal(doc: dict) -> str:
    out = [f"Scan of {one_line(doc['project'])}", "", f"  {_counts(doc)}"]
    for section, title, _about in _SECTIONS[1:]:
        n = len(_in(doc, section))
        out += [f"  {title}: {n}"] if n else []
    for section, title, _about in _SECTIONS[:1]:  # the secrets; the rest is in the report
        found = _in(doc, section)
        if not found:
            continue
        rows = [[f["kind"], f["object"], _where(f), f["shown"]] for f in found[:_LIMIT]]
        rows = [[one_line(x) for x in row] for row in rows]
        width = [max(len(row[i]) for row in rows) for i in range(4)]
        out += ["", title]
        out += ["  " + "  ".join(x.ljust(w) for x, w in zip(row, width)).rstrip() for row in rows]
        out += [f"  {len(found) - _LIMIT} more"] if len(found) > _LIMIT else []
    if doc["unread"]:
        out += ["", "Could not be read", *("  " + one_line(x) for x in doc["unread"])]
    return "\n".join([*out, "", _CAUTION]) + "\n"


# ---------------------------------------------------------------- Markdown


def markdown(doc: dict) -> str:
    out = [f"## Scan of {span(doc['project'])}: {_counts(doc).lower()}", ""]
    for section, title, about in _SECTIONS:
        found = _in(doc, section)
        if found:
            out += [f"### {title} ({len(found)})", "", about, ""]
            out += ["| What | Where | File | Found |", "|---|---|---|---|"]
            for f in found:
                cells = [f["kind"], *(span(x) if x else "" for x in (f["object"], _where(f), f["shown"]))]
                out.append("| " + " | ".join(cells) + " |")
            out.append("")
    if doc["unread"]:
        out += ["### Could not be read", "", *(f"- {span(x)}" for x in doc["unread"]), ""]
    return "\n".join([*out, _CAUTION]) + "\n"


# ---------------------------------------------------------------- the page

_STYLES = """
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.tile{background:var(--card);border:1px solid var(--card-line);border-radius:10px;padding:14px 16px}
.tile b{display:block;font-size:26px;line-height:1.2} .tile span{color:var(--muted)}
.tile.bad b{color:var(--bad)}
/* The same columns in every table, so the page looks clean (the user, 9 Dec 2026): What, Where,
   File and Found; with nothing to show, File takes Found's room too. */
col.c-what{width:15%} col.c-where{width:30%} col.c-file{width:40%} col.c-found{width:15%}
col.c-file-wide{width:55%}
th:first-child{width:auto}
@media print{.tile{break-inside:avoid-page}}
"""


def page(doc: dict) -> str:
    """The report as a page that stands alone: it has no script and loads nothing."""
    parts = []
    for section, title, about in _SECTIONS:
        found = _in(doc, section)
        if not found:
            continue
        shown = any(f["shown"] for f in found)
        rows = "".join(
            f"<tr><td>{e(f['kind'])}</td><td>{e(f['object'])}</td><td class=file>{e(_where(f))}</td>"
            + (f"<td class=shown>{e(f['shown'])}</td></tr>" if shown else "</tr>")
            for f in found
        )
        parts.append(
            f"<section><h2>{e(title)}</h2><p class=about>{e(about)}</p><div class=box><table>"
            '<colgroup><col class="c-what"><col class="c-where">'
            + ('<col class="c-file"><col class="c-found">' if shown else '<col class="c-file-wide">')
            + "</colgroup><thead><tr><th>What</th><th>Where</th><th>File</th>"
            f"{'<th>Found</th>' if shown else ''}</tr></thead>"
            f"<tbody>{rows}</tbody></table></div></section>"
        )
    if doc["unread"]:
        rows = "".join(f"<tr><td class=file>{e(x)}</td></tr>" for x in doc["unread"])
        parts.append(
            f"<section><h2>Could not be read</h2><div class=box><table>{rows}</table></div></section>"
        )
    tiles = "".join(
        f'<div class="tile{" bad" if s == "secret" and _in(doc, s) else ""}">'
        f"<b>{len(_in(doc, s))}</b><span>{e(title)}</span></div>"
        for s, title, _about in _SECTIONS
    )
    body = (
        f'<div class="tiles">{tiles}</div>\n{"".join(parts)}\n<p class="note">{e(_CAUTION)}</p>\n'
        '<p class="note">Does your team check projects before they are shared? '
        f'<a href="{PARTNERS}" target="_blank" rel="noopener noreferrer">Become a design partner</a></p>'
    )
    return shell(f"Scan of {doc['project']}", _counts(doc), body, _STYLES, component=SCAN)
