# SPDX-License-Identifier: Apache-2.0
"""The impact report as a page that stands alone."""

from __future__ import annotations

from html import escape

from .brand import DIFF
from .impact_text import Report, checked, code_lines, first, label, one_line
from .pages import e
from .pages import page as shell

LIMIT = 1000  # lines in a list
_VISUALS = 200  # that a change touches
_EFFECTS = {"breaks": "bad", "security": "warn", "numbers": "warn"}
_SIGNS = {"+": ' class="ins"', "-": ' class="del"'}
PARTNERS = "https://trailsbi.com/design-partners/"

_STYLES = """
.headline{font-size:22px;font-weight:600;line-height:1.3;margin:0 0 10px;padding:14px 18px;border-radius:10px;
  background:var(--card);border:1px solid var(--card-line);border-left:5px solid var(--brand)}
.headline.bad{border-left-color:var(--bad)} .headline.warn{border-left-color:var(--calc)}
.numbers{margin:0 0 16px;padding-left:20px;color:var(--muted)}
dl{display:grid;grid-template-columns:auto minmax(0,1fr);gap:2px 14px;margin:0 0 14px}
dt{color:var(--muted)} dd{margin:0}
b.n{unicode-bidi:isolate;font-weight:600} th:first-child{width:110px} th:last-child{width:30%}
td.bad{color:var(--bad)} td.warn{color:var(--calc)} td ul{color:var(--ink)}
.more{color:var(--muted)} details{margin-top:4px}
summary{cursor:pointer;color:var(--brand-ink);font-size:13px}
pre{font:12.5px/1.45 var(--code);margin:6px 0 2px;padding:8px 10px;background:var(--sunk);border-radius:6px;
  white-space:pre-wrap;overflow-wrap:anywhere} pre span{display:block}
.ins{color:var(--visual)} .del{color:var(--bad)}
"""


class _Names:
    """Names between marks that no name has, because `one_line` takes control characters out. They
    become tags when the sentence they're in has been made safe."""

    least = LIMIT

    @staticmethod
    def name(text: str) -> str:
        return f"\x02{one_line(text) or '(blank)'}\x03"

    text = staticmethod(one_line)


def _html(sentence: str) -> str:
    return escape(sentence).replace("\x02", '<b class="n">').replace("\x03", "</b>")


def _upto(items: list, row, more: str) -> str:
    """The rows of a list, up to the limit, and how many more there are."""
    rest = len(items) - LIMIT
    return "".join(map(row, items[:LIMIT])) + (more.format(f"{rest} more") if rest > 0 else "")


def _list(lines: list) -> str:
    items = _upto(lines, lambda x: f"<li>{_html(x)}</li>", "<li class=more>{}</li>")
    return f"<ul>{items}</ul>"


def _section(title: str, body: str) -> str:
    return f"<section><h2>{e(title)}</h2>{body}</section>\n"


def _box(lines: list) -> str:
    return f'<div class="box list">{_list(lines)}</div>'


def _level(doc: dict) -> str:
    """How bad the headline is: bad, warn or ok."""
    if doc["broken"]:
        return "bad"
    worst = {c["effect"] for c in doc["changes"]} & {"security", "numbers"}
    return "warn" if worst or doc["incomplete"] else "ok"


def page(doc: dict) -> str:
    """The report as HTML."""
    r = Report(doc, _Names)
    numbers = [f"<li>{_html(x)}</li>" for x in r.numbers()]
    out = [
        f'<p class="headline {_level(doc)}">{e(doc["headline"])}</p>\n',
        f"<dl><dt>Before</dt><dd>{e(label(doc['old']))}</dd>"
        f"<dt>After</dt><dd>{e(label(doc['new']))}</dd></dl>\n",
        f'<ul class="numbers">{"".join(numbers)}</ul>\n' if numbers else "",
    ]
    if doc["incomplete"]:
        out.append(_section("Could not be read", _box(r.unread())))
    if doc["broken"]:
        some = [f"<h3>{_html(text)}</h3>{_list(r.broken_lines(b))}" for text, b in r.causes()]
        body = _upto(some, str, "<p class=more>{} causes</p>")
        out.append(_section("Broken by this change", f'<div class="box list">{body}</div>'))
    if doc["changes"]:
        out.append(_section("What changed", _changes(r, doc["changes"])))
    for key, title in (("alreadyBroken", "Already broken before"), ("fixed", "Fixed by this change")):
        if doc[key]:
            out.append(_section(title, _box([r.broken_one(b) for b in doc[key]])))
    if r.findings(LIMIT):
        items = "".join(f"<li>{_html(x)}</li>" for x in r.findings(LIMIT))
        out.append(_section("Health and readiness", f'<div class="box list"><ul>{items}</ul></div>'))
    out.append(_section("What this report checked", _box(checked(r, doc))))
    out.append(
        '<p class="note">Does your team approve changes like this one? '
        f'<a href="{PARTNERS}" target="_blank" rel="noopener noreferrer">Become a design partner</a></p>'
    )
    return shell(f"Impact of {doc['project']}", "What a change does", "".join(out), _STYLES, component=DIFF)


def _changes(r: Report, changes: list) -> str:
    rows = _upto(changes, lambda c: _change(r, c), "<tr><td></td><td class=more>{}</td><td></td></tr>")
    head = "<thead><tr><th>Change</th><th>What</th><th>Effect</th></tr></thead>"
    return f'<div class="box"><table>{head}<tbody>{rows}</tbody></table></div>'


def _change(r: Report, c: dict) -> str:
    details, code, effect = r.details(c), code_lines(c), first(r.effect(c))
    what = _html(r.subject(c)) + (f'<div class="more">{_html(details)}</div>' if details else "")
    if code:
        lines = "".join(f"<span{_SIGNS.get(s, '')}>{escape(f'{s} {t}')}</span>" for s, t in code)
        what += f"<details open><summary>Code</summary><pre>{lines}</pre></details>"
    effect = f'<td class="{_EFFECTS.get(c["effect"], "")}">{_html(effect)}{_visuals(r, c, effect)}</td>'
    return f"<tr><td>{e(first(c['change']))}</td><td>{what}</td>{effect}</tr>"


def _visuals(r: Report, c: dict, effect: str) -> str:
    """The visuals a change touches. Those it breaks are listed above."""
    some = [r.doc["visuals"][v] for v in c["touches"]]
    if not some or not effect or c["effect"] == "breaks":
        return ""
    lines = r.pages(some[:_VISUALS])
    if len(some) > _VISUALS:
        lines.append(f"{len(some) - _VISUALS} more visuals")
    return f"<details><summary>Visuals</summary>{_list(lines)}</details>"
