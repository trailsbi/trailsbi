# SPDX-License-Identifier: Apache-2.0
"""What the pages of ``trailsbi diff`` and ``trailsbi scan`` share. They stand alone: they have no
script and load nothing."""

from __future__ import annotations

import datetime as _dt
from html import escape

from .brand import FAVICON, LOGO_SVG, LOGO_VB, VERSION
from .impact_text import one_line
from .render import theme

_POLICY = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'"
_STYLES = """
*{box-sizing:border-box}
body{margin:0;font:14px/1.5 var(--font);color:var(--ink);background:var(--ground);overflow-wrap:break-word}
main{max-width:1080px;margin:0 auto;padding:28px 24px 48px}
header{display:flex;align-items:center;gap:20px;flex-wrap:wrap;margin-bottom:20px}
header>div{min-width:0}
.logo{height:30px;width:auto} .logo [fill="#13203B"]{fill:var(--logo-ink)}
h1{font-size:20px;margin:0} h2{font-size:16px;margin:28px 0 8px}
h3{font-size:14px;margin:14px 0 4px;font-weight:600}
.sub,.about{color:var(--muted);margin:0} .about{margin:-6px 0 10px}
.box{background:var(--card);border:1px solid var(--card-line);border-radius:10px}
.box.list{padding:6px 16px 12px} ul{margin:4px 0;padding-left:20px} li{margin:2px 0;overflow-wrap:anywhere}
table{border-collapse:collapse;width:100%;table-layout:fixed}
th,td{text-align:left;padding:8px 14px;vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:12px} th:first-child{width:18%}
tr+tr td,thead+tbody td{border-top:1px solid var(--line)}
td.file{font-family:var(--code);font-size:12.5px} td.shown{font-family:var(--code)}
.note{color:var(--muted);margin-top:28px} a{color:var(--brand-ink)}
/* On a phone a row of a table is a block, with its cells under each other. */
@media screen and (max-width:640px){main{padding:20px 14px 32px} thead{display:none}
table,tbody,tr,td{display:block} tr{padding:8px 0} td{padding:1px 14px} tr+tr td,thead+tbody td{border:0}
tr+tr{border-top:1px solid var(--line)} td:first-child{color:var(--muted)} td:only-child{color:inherit}}
@media print{body{background:#fff} tr{break-inside:avoid-page}}
"""


def e(text) -> str:
    """Text as HTML: on one line, without control characters, and nothing in it is markup."""
    return escape(one_line(text))


def page(title: str, sub: str, body: str, styles: str = "") -> str:
    when = f"{_dt.datetime.now():%d %b %Y %H:%M}"
    return (
        f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{_POLICY}">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{e(title)} – Trails for Power BI</title>\n"
        f'<link rel="icon" href="{FAVICON}">\n<style>{theme()}{_STYLES}{styles}</style>\n'
        "</head>\n<body><main>\n"
        f'<header><svg class="logo" viewBox="{LOGO_VB}" role="img" aria-label="TrailsBI">{LOGO_SVG}</svg>'
        f'<div><h1>{e(title)}</h1><p class="sub">{e(sub)} · {when} · TrailsBI {VERSION}</p></div></header>\n'
        f"{body}\n</main></body>\n</html>\n"
    )
