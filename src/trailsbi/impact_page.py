# SPDX-License-Identifier: Apache-2.0
"""The impact report as a page that stands alone."""

from __future__ import annotations

import re
from html import escape

from .brand import DIFF
from .impact_text import Report, checked, code_lines, first, label, one_line
from .pages import e, icon, kind_icon
from .pages import page as shell

LIMIT = 1000  # lines in a list
_VISUALS = 200  # that a change touches
_EFFECTS = {"breaks": "bad", "security": "warn", "numbers": "warn"}
_SIGNS = {"+": ' class="ins"', "-": ' class="del"'}
PARTNERS = "https://trailsbi.com/design-partners/"

_STYLES = """
/* The Diff board (26 Dec 2026): the headline in a coloured band, Before and After, the numbers, then one card for
   each part. Names carry the icon of their kind, as Lineage draws them. */
.headline{display:flex;align-items:center;gap:10px;margin:0;padding:14px 16px;border-radius:12px;
  background:var(--tb-surface);border:1px solid var(--tb-border);color:var(--tb-text-emphasis);
  font:700 20px/normal var(--tb-font-display);letter-spacing:-0.02em}
@media screen and (max-width:640px){.headline{font-size:17px}}   /* 17px on a phone, as board N07 (2 Jan 2027) */
.headline > .ic{flex:none;width:18px;height:18px}
.headline.bad{background:var(--tb-danger-subtle);border:0;color:var(--tb-danger)}
.headline.warn{background:var(--tb-warning-subtle);border:0;color:var(--tb-warning)}
.headline.ok{background:var(--tb-success-subtle);border:0;color:var(--tb-success)}
.sides{display:grid;grid-template-columns:52px minmax(0,1fr);gap:4px 10px;margin:12px 0 0;font-size:13px;line-height:16px}
.sides dt{color:var(--tb-text-subtle)} .sides dd{margin:0;font-family:var(--tb-font-mono);font-size:12px;color:var(--tb-text-emphasis);overflow-wrap:anywhere}
/* On a phone Before and After each sit over their run, as board VH21. */
@media screen and (max-width:640px){.sides{grid-template-columns:minmax(0,1fr);gap:2px} .sides dd + dt{margin-top:6px}
.changes .tb-table tbody td{padding:0} .changes .tb-table thead th.tb-table__title{width:auto}
.changes .tb-table tbody td:first-child{font-size:12px;font-weight:600;color:var(--tb-text-subtle)}}
.numbers{display:flex;flex-direction:column;gap:4px;margin:12px 0 0;padding-left:18px;font-size:14px;line-height:17px;color:var(--tb-text)}
.numbers li{margin:0}
section.part{margin-top:22px}
.part > .tb-panel{padding:14px 16px}
.part h2{margin:0 0 10px;font-size:var(--tb-heading-section-size);font-weight:600;color:var(--tb-text-emphasis)}
.part h2 > span{font-weight:400;color:var(--tb-text-subtle)}
.part h3{margin:12px 0 6px;font-size:13px;font-weight:500;color:var(--tb-text)} .part h2 + h3{margin-top:0}
.part ul{display:flex;flex-direction:column;gap:5px;margin:0;padding-left:18px;font-size:13px;line-height:1.5;color:var(--tb-text)}
.part li{margin:0}
b.n{unicode-bidi:isolate;font-weight:600;color:var(--tb-text-emphasis);white-space:nowrap}
b.n > .ic{margin-right:4px;vertical-align:-2px}
.changes .tb-table{table-layout:fixed}
.changes .tb-table th:first-child{width:170px} .changes .tb-table th:last-child{width:300px}
@media screen and (max-width:1000px){.changes .tb-table th:first-child{width:20%} .changes .tb-table th:last-child{width:30%}}
.changes .tb-table td{padding:8px 10px;vertical-align:top;color:var(--tb-text)}
.changes .tb-table td:first-child{color:var(--tb-text-emphasis)}
td.effect{font-weight:600} td.effect.bad{color:var(--tb-danger)} td.effect.warn{color:var(--tb-warning)}
td.effect ul{font-weight:400}
.more{margin-top:4px;font-size:12px;color:var(--tb-text-subtle)}
pre.code{margin:8px 0 0;padding:0;border-radius:8px;overflow:hidden;font:12px/1.6 var(--tb-font-mono);
  white-space:pre-wrap;overflow-wrap:anywhere;background:var(--tb-surface-subtle);color:var(--tb-text-emphasis)}
pre.code span{display:block;padding:2px 10px}
.ins{background:var(--tb-success-subtle);color:var(--tb-success)} .del{background:var(--tb-danger-subtle);color:var(--tb-danger)}
details.visuals{margin-top:6px;font-size:12px;color:var(--tb-text-subtle)}
details.visuals > summary{display:inline;cursor:pointer;color:var(--tb-text-subtle)}
details.visuals > summary::before{margin-left:0}
details.visuals .vlist{display:inline} details.visuals::details-content{display:inline}
.findings{display:flex;flex-direction:column;gap:2px}
.finding{display:flex;align-items:center;gap:10px;min-height:30px;font-size:13px;color:var(--tb-text)}
.finding > .tb-badge{flex:none;min-width:44px;justify-content:center}
.readiness{margin:10px 0 0;font-size:13px;color:var(--tb-text-subtle)}
td.more{color:var(--tb-text-subtle)}
@media print{.part{break-inside:avoid-page}}
"""

_HEADLINE_ICONS = {"bad": "missing", "warn": "missing", "ok": "ui_check"}


class _Names:
    """Names between marks that no name has, because `one_line` takes control characters out. They
    become tags when the sentence they're in has been made safe. A name may say its kind, between \x1e and
    \x1f after the first mark, so the page can draw its icon."""

    least = LIMIT

    @staticmethod
    def name(text: str) -> str:
        return f"\x02{one_line(text) or '(blank)'}\x03"

    @staticmethod
    def kinded(text: str, kind: str) -> str:
        return f"\x02\x1e{kind}\x1f{one_line(text) or '(blank)'}\x03"

    text = staticmethod(one_line)


def _open(m: re.Match) -> str:
    ic = kind_icon(m.group(1)) if m.group(1) else ""
    return f'<b class="n">{ic}'


def _html(sentence: str) -> str:
    out = re.sub(r"\x02(?:\x1e([A-Za-z]*)\x1f)?", _open, escape(sentence))
    return out.replace("\x03", "</b>")


def _upto(items: list, row, more: str) -> str:
    """The rows of a list, up to the limit, and how many more there are."""
    rest = len(items) - LIMIT
    return "".join(map(row, items[:LIMIT])) + (more.format(f"{rest} more") if rest > 0 else "")


def _list(lines: list) -> str:
    items = _upto(lines, lambda x: f"<li>{_html(x)}</li>", "<li class=more>{}</li>")
    return f"<ul>{items}</ul>"


def _section(title: str, body: str, n: int | None = None) -> str:
    count = f" <span>{n}</span>" if n else ""
    return f'<section class="part"><div class="tb-panel"><h2>{e(title)}{count}</h2>{body}</div></section>\n'


def _level(doc: dict) -> str:
    """How bad the headline is: bad, warn or ok."""
    if doc["broken"]:
        return "bad"
    worst = {c["effect"] for c in doc["changes"]} & {"security", "numbers"}
    return "warn" if worst or doc["incomplete"] else "ok"


def _findings(r: Report, doc: dict) -> str:
    """New and fixed findings, each with its badge."""
    rows = []
    for key, word, badge in (("new", "New", "danger"), ("fixed", "Fixed", "success")):
        found = doc["findings"][key]
        rows += [
            f'<div class="finding"><span class="tb-badge tb-badge--{badge}">{word}</span>'
            f"<span>{_html(r.finding(f, key == 'new'))}</span></div>"
            for f in found[:LIMIT]
        ]
        if len(found) > LIMIT:
            rows.append(f'<div class="finding more">{len(found) - LIMIT} more</div>')
    return f'<div class="findings">{"".join(rows)}</div>' if rows else ""


def page(doc: dict) -> str:
    """The report as HTML."""
    r = Report(doc, _Names)
    level = _level(doc)
    # Readiness has its line under Health and readiness, as the board has it.
    lines = [x.partition(". Structural readiness ")[0] for x in r.numbers()]
    numbers = [f"<li>{_html(x)}</li>" for x in lines if not x.startswith("Structural readiness ")]
    out = [
        f'<p class="headline {level}">{icon(_HEADLINE_ICONS[level], 18)}<span>{e(doc["headline"])}</span></p>\n',
        f'<dl class="sides"><dt>Before</dt><dd>{e(label(doc["old"]))}</dd>'
        f"<dt>After</dt><dd>{e(label(doc['new']))}</dd></dl>\n",
        f'<ul class="numbers">{"".join(numbers)}</ul>\n' if numbers else "",
    ]
    if doc["incomplete"]:
        out.append(_section("Could not be read", _list(r.unread()), len(doc["incomplete"])))
    if doc["broken"]:
        causes = r.causes()
        some = [f"<h3>{_html(text)}</h3>{_list(r.broken_lines(b))}" for text, b in causes]
        body = _upto(some, str, "<p class=more>{} causes</p>")
        out.append(_section("Broken by this change", body, len(causes)))
    if doc["changes"]:
        out.append(_changes(r, doc["changes"]))
    for key, title in (("alreadyBroken", "Already broken before"), ("fixed", "Fixed by this change")):
        if doc[key]:
            out.append(_section(title, _list([r.broken_one(b) for b in doc[key]]), len(doc[key])))
    findings = _findings(r, doc)
    health = r.health().rpartition("Structural readiness ")[2] if "Structural readiness" in r.health() else ""
    if findings or health:
        ready = f'<p class="readiness">Structural readiness {e(health)}</p>' if health else ""
        out.append(_section("Health and readiness", findings + ready))
    out.append(_section("What this report checked", _list(checked(r, doc))))
    out.append(
        '<p class="note">Does your team approve changes like this one? '
        f'<a href="{PARTNERS}" target="_blank" rel="noopener noreferrer">Become a design partner</a></p>'
    )
    return shell(
        f"Impact of {doc['project']}",
        "What a change does",
        "".join(out),
        _STYLES,
        component=DIFF,
        heading=doc["project"],
    )


def _changes(r: Report, changes: list) -> str:
    rows = _upto(changes, lambda c: _change(r, c), "<tr><td></td><td class=more>{}</td><td></td></tr>")
    head = (
        f'<thead><tr><th scope="col" class="tb-table__title">What changed <span>{len(changes)}</span></th>'
        '<th scope="col">What</th><th scope="col">Effect</th></tr></thead>'
    )
    return (
        '<section class="part changes"><div class="tb-table-wrap"><table class="tb-table">'
        f"{head}<tbody>{rows}</tbody></table></div></section>\n"
    )


def _change(r: Report, c: dict) -> str:
    details, code, effect = r.details(c), code_lines(c), first(r.effect(c))
    what = _html(r.subject(c)) + (f'<div class="more">{_html(details)}</div>' if details else "")
    if code:
        lines = "".join(f"<span{_SIGNS.get(s, '')}>{escape(f'{s} {t}')}</span>" for s, t in code)
        what += f'<pre class="code">{lines}</pre>'
    what += _visuals(r, c, effect)
    effect = f'<td class="effect {_EFFECTS.get(c["effect"], "")}">{_html(effect)}</td>'
    return f"<tr><td>{e(first(c['change']))}</td><td>{what}</td>{effect}</tr>"


def _visuals(r: Report, c: dict, effect: str) -> str:
    """The visuals a change touches. Those it breaks are listed above."""
    some = [r.doc["visuals"][v] for v in c["touches"]]
    if not some or not effect or c["effect"] == "breaks":
        return ""
    lines = r.pages(some[:_VISUALS])
    if len(some) > _VISUALS:
        lines.append(f"{len(some) - _VISUALS} more visuals")
    shown = " · ".join(_html(x[:1].lower() + x[1:]) for x in lines)
    return f'<details class="visuals" open><summary>Visuals:</summary> <span class="vlist">{shown}</span></details>'
