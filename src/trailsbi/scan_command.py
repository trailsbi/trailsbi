# SPDX-License-Identifier: Apache-2.0
"""``trailsbi scan PROJECT``: the security check, on the terminal and as a page, Markdown or JSON."""

from __future__ import annotations

import argparse
import json

from . import outputs
from .brand import SCAN
from .impact_page import PARTNERS
from .impact_text import one_line, span
from .pages import e, icon, where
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
/* The Scan board (26 Dec 2026): the count on top, three tiles, then one table for each kind of finding with
   its name and count in the first header cell. */
.scan-status{display:flex;align-items:center;gap:8px;margin:0;font-size:var(--tb-heading-section-size);font-weight:600;color:var(--tb-text-emphasis)}
.scan-status.bad{color:var(--tb-danger)} .scan-status.ok{color:var(--tb-success)}
.scan-status .ic{color:currentColor}
.tb-kpis.scan-tiles{margin-top:14px;display:flex;gap:12px}
.scan-tiles > .tb-kpi{flex:1 1 0;min-width:0}
.scan-section{margin-top:22px} .scan-section > .about{margin:0 0 8px;font-size:13px;color:var(--tb-text-subtle)}
.scan-section .tb-table{table-layout:fixed}
/* The same columns in every table, so the page looks clean (the user, 9 Dec 2026), at the board's widths:
   What and Found 190px, Where 250px, and File the rest. */
col.c-what{width:190px} col.c-where{width:250px} col.c-found{width:190px} col.c-file,col.c-file-wide{width:auto}
.scan-section .tb-table .tb-secret{color:var(--tb-danger)}
.scan-section .tb-table td.c-found{font-family:var(--tb-font-mono);font-size:var(--tb-caption-size);overflow-wrap:anywhere}
.scan-section .tb-table td.c-found:not(.tb-secret){color:var(--tb-text-emphasis)}
.scan-section .tb-table td{vertical-align:middle}
.note.first{margin-top:22px}
/* Below the board's width the fixed columns would leave File almost no room, so they share it by percent;
   on a phone each row stacks (pages.py). */
@media screen and (max-width:1000px){col.c-what{width:20%} col.c-where{width:28%} col.c-found{width:16%}}
@media screen and (max-width:640px){.tb-kpis.scan-tiles{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.scan-tiles > .tb-kpi{min-width:0;padding:10px 12px} .scan-tiles .tb-kpi__value{font-size:22px}
col.c-what,col.c-where,col.c-found{width:auto}}
/* Phones, as board VH19 (1 Jan 2027): each table keeps its "Secrets 2" heading, with the section's line
   behind an info button beside it; a finding is its kind with what was found at the right, then where, then
   the file. */
.sec-info{display:none;width:22px;height:22px;margin:-3px 0 -3px 4px;vertical-align:middle;color:var(--tb-text-subtle)}
.sec-pop{position:fixed;inset:auto 12px 12px 12px;width:auto;margin:0;padding:10px 12px;font-size:13px;font-weight:400;
  line-height:1.45;color:var(--tb-text);background:var(--tb-surface);border:1px solid var(--tb-border);border-radius:10px;
  box-shadow:var(--tb-shadow-menu);white-space:normal}
@media screen and (max-width:640px){
.scan-section > .about{display:none} .sec-info{display:inline-flex} .scan-section .tb-table-wrap{padding:0}
.scan-section thead{display:block} .scan-section thead tr{display:block;padding:0}
.scan-section thead th{display:none} .scan-section thead th.tb-table__title{display:block;width:auto;padding:10px 12px}
.scan-section .tb-table tbody tr{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 10px;padding:10px 12px}
.scan-section .tb-table tbody td{padding:0;border:0}
.scan-section .tb-table tbody td:first-child{grid-column:1;font-size:13px;font-weight:600;color:var(--tb-text-emphasis)}
.scan-section .tb-table.has-found tbody td.c-found{grid-column:2;grid-row:1;text-align:right}
.scan-section .tb-table tbody td:nth-child(2),.scan-section .tb-table tbody td.tb-path{grid-column:1 / -1}
.scan-section .tb-table tbody td.tb-path{font-size:12px;overflow-wrap:anywhere}
.scan-section .tb-table tbody td:only-child{grid-column:1 / -1;font-weight:400}}
/* Between a phone and a laptop, as board N04 (2 Jan 2027): the file goes under where it was found, in the Where
   column, and the File column goes. */
.where-file{display:none}
@media screen and (min-width:641px) and (max-width:860px){
.scan-section .where-file{display:block;margin-top:2px;font-family:var(--tb-font-mono);font-size:12px;
  color:var(--tb-text-subtle);overflow-wrap:anywhere}
.scan-section thead th:nth-child(3),.scan-section .tb-table tbody td.tb-path{display:none}
col.c-what{width:30%} col.c-where{width:auto} col.c-file{width:25%} col.c-found,col.c-file-wide{width:0}}
@media print{.tb-kpi{break-inside:avoid-page}}
"""


def page(doc: dict) -> str:
    """The report as a page that stands alone: it has no script and loads nothing."""
    parts = []
    for section, title, about in _SECTIONS:
        found = _in(doc, section)
        if not found:
            continue
        shown = any(f["shown"] for f in found)
        found_cls = "c-found tb-secret" if section == "secret" else "c-found"
        rows = "".join(
            f"<tr><td>{e(f['kind'])}</td><td>{where(f['object'])}<span class=where-file>{e(_where(f))}</span></td>"
            f"<td class=tb-path>{e(_where(f))}</td>"
            + (f'<td class="{found_cls}">{e(f["shown"])}</td></tr>' if shown else "</tr>")
            for f in found
        )
        parts.append(
            f'<section class="scan-section"><p class=about>{e(about)}</p><div class="tb-table-wrap"><table class="tb-table{" has-found" if shown else ""}">'
            '<colgroup><col class="c-what"><col class="c-where">'
            + ('<col class="c-file"><col class="c-found">' if shown else '<col class="c-file-wide">')
            + f'</colgroup><thead><tr><th scope="col" class="tb-table__title">{e(title)} <span>{len(found)}</span>'
            # on a phone the section's line is behind this button, a popover (the page has no script)
            f'<button class="tb-btn tb-btn--icon sec-info" type="button" popovertarget="about-{section}" '
            f'title="{e(about)}" aria-label="About {e(title)}: {e(about)}">{icon("ui_info", 14)}</button>'
            f'<span class="sec-pop" id="about-{section}" popover>{e(about)}</span></th>'
            '<th scope="col">Where</th><th scope="col">File</th>'
            f"{'<th scope=col>Found</th>' if shown else ''}</tr></thead>"
            f"<tbody>{rows}</tbody></table></div></section>"
        )
    if doc["unread"]:
        rows = "".join(f"<tr><td class=tb-path>{e(x)}</td></tr>" for x in doc["unread"])
        parts.append(
            '<section class="scan-section"><div class="tb-table-wrap"><table class="tb-table"><thead><tr>'
            f'<th scope="col" class="tb-table__title">Could not be read <span>{len(doc["unread"])}</span></th>'
            f"</tr></thead><tbody>{rows}</tbody></table></div></section>"
        )
    secrets = len(_in(doc, "secret"))
    tiles = "".join(
        f'<div class="tb-kpi{" tb-kpi--alarm" if s == "secret" and secrets else ""}">'
        f'<p class="tb-kpi__value">{len(_in(doc, s))}</p><p class="tb-kpi__label">{e(title)}</p></div>'
        for s, title, _about in _SECTIONS
    )
    status = (
        f'<p class="scan-status bad">{e(_counts(doc))}</p>'
        if secrets
        else f'<p class="scan-status ok">{icon("ui_check", 16)}{e(_counts(doc))}</p>'
    )
    body = (
        f'{status}\n<div class="tb-kpis scan-tiles">{tiles}</div>\n{"".join(parts)}\n'
        f'<p class="note first">{e(_CAUTION)}</p>\n'
        '<p class="note">Does your team check projects before they are shared? '
        f'<a href="{PARTNERS}" target="_blank" rel="noopener noreferrer">Become a design partner</a></p>'
    )
    return shell(f"Scan of {doc['project']}", "", body, _STYLES, component=SCAN, heading=doc["project"])
