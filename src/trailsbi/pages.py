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
/* One header on all three pages, as on trailsbi.com (the user, 7 Dec 2026): the logo, a divider and the
   component's name ("TrailsBI | Scan"), the page's title next to it, and when it was made at the right end,
   before the About button (the version is in About: the user, 8 Dec 2026). The name's capitals are as tall as the logo's TrailsBI (58% of the logo's 24px;
   Segoe UI's capitals are 0.7em), on its baseline. */
header{display:flex;align-items:center;gap:20px;margin-bottom:6px}
.lockup{flex:1 1 auto;min-width:0;display:flex;align-items:center;gap:10px}
.logo{flex:none;height:24px;width:auto} .logo [fill="#13203B"]{fill:var(--logo-ink)}
.bar{flex:none;width:1px;height:24px;background:var(--line)}
.component{flex:none;position:relative;top:-1px;font-size:20px;font-weight:700;line-height:1;letter-spacing:-.01em;color:var(--ink)}
.lockup h1{min-width:0;margin:0 0 0 12px;font-size:16px;font-weight:600;line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.meta{flex:none;margin:0;display:flex;flex-direction:column;align-items:flex-end;color:var(--muted);font-size:11px;line-height:1.2;white-space:nowrap}
.hbtn{flex:none;display:flex;align-items:center;justify-content:center;width:28px;height:28px;padding:0;border:1px solid var(--line);border-radius:50%;background:var(--card);color:var(--muted);cursor:pointer}
.hbtn:hover{color:var(--ink)}
/* About, as on the Lineage page: a popover the button opens, so the page needs no script. */
#about{width:min(520px,92vw);margin:auto;padding:0;background:var(--card);border:1px solid var(--card-line);border-radius:12px;color:var(--ink)}
#about::backdrop{background:rgba(0,0,0,.35)}
#about .ab-head{display:flex;align-items:center;justify-content:space-between;padding:18px 20px 14px}
#about .ab-head .logo{height:30px}
#about .ab-x{border:0;background:none;font-size:22px;line-height:1;color:var(--muted);cursor:pointer;padding:4px 6px}
#about dl{margin:0;padding:14px 20px;display:grid;grid-template-columns:110px 1fr;gap:10px 14px;font-size:13px;border-top:1px solid var(--line)}
#about dt{color:var(--muted)} #about dd{margin:0;line-height:1.45}
#about .ab-foot{padding:12px 20px 16px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);display:flex;gap:14px;flex-wrap:wrap}
h2{font-size:16px;margin:28px 0 8px}
h3{font-size:14px;margin:14px 0 4px;font-weight:600}
.sub,.about{color:var(--muted);margin:0} .sub{margin-bottom:20px} .about{margin:-6px 0 10px}
.box{background:var(--card);border:1px solid var(--card-line);border-radius:10px}
.box.list{padding:6px 16px 12px} ul{margin:4px 0;padding-left:20px} li{margin:2px 0;overflow-wrap:anywhere}
table{border-collapse:collapse;width:100%;table-layout:fixed}
th,td{text-align:left;padding:8px 14px;vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:12px} th:first-child{width:18%}
tr+tr td,thead+tbody td{border-top:1px solid var(--line)}
td.file{font-family:var(--code);font-size:12.5px} td.shown{font-family:var(--code)}
summary{cursor:pointer;list-style:none}
/* Folding sections: a small grey chevron that turns when open, not the browser's black triangle (the user,
   8 Dec 2026). */
summary::-webkit-details-marker{display:none}
summary::before{content:"";display:inline-block;flex:none;width:5px;height:5px;margin:0 9px 0 2px;border:solid var(--faint);border-width:0 1.5px 1.5px 0;transform:translateY(-2px) rotate(-45deg);transition:transform .15s ease}
details[open]>summary::before{transform:translateY(-3px) rotate(45deg)}
.note{color:var(--muted);margin-top:28px} a{color:var(--brand-ink)}
/* On a phone a row of a table is a block, with its cells under each other. */
@media screen and (max-width:640px){main{padding:20px 14px 32px} header{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:start;gap:8px 12px}
.lockup{grid-column:1;grid-row:1;flex-wrap:wrap;row-gap:8px} .lockup h1{flex-basis:100%;margin:0;white-space:normal}
.hbtn{grid-column:2;grid-row:1;margin-top:-2px} .meta{grid-column:1/-1;grid-row:2;align-items:flex-start} thead{display:none}
table,tbody,tr,td{display:block} tr{padding:8px 0} td{padding:1px 14px} tr+tr td,thead+tbody td{border:0}
tr+tr{border-top:1px solid var(--line)} td:first-child{color:var(--muted)} td:only-child{color:inherit}}
@media print{body{background:#fff} tr{break-inside:avoid-page} .hbtn{display:none}}
"""


def e(text) -> str:
    """Text as HTML: on one line, without control characters, and nothing in it is markup."""
    return escape(one_line(text))


_INFO = (
    '<svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true"><circle cx="8" cy="8" r="6.6" fill="none" '
    'stroke="currentColor" stroke-width="1.4"/><rect x="7.25" y="7" width="1.5" height="4.6" rx=".7" fill="currentColor"/>'
    '<circle cx="8" cy="4.9" r=".95" fill="currentColor"/></svg>'
)


def _about(component: str, when: str) -> str:
    """What the Lineage page's About says, for a Diff or Scan page."""
    return (
        f'<div id="about" popover aria-label="About {component}"><div class="ab-head">'
        f'<svg class="logo" viewBox="{LOGO_VB}" role="img" aria-label="TrailsBI">{LOGO_SVG}</svg>'
        '<button class="ab-x" type="button" popovertarget="about" popovertargetaction="hide" aria-label="Close">&times;</button></div>'
        f"<dl><dt>Version</dt><dd>{component} {VERSION}</dd><dt>Generated</dt><dd>{when}</dd>"
        "<dt>Licence</dt><dd>Apache License 2.0. Provided as is, without warranty of any kind.</dd>"
        "<dt>Your data</dt><dd>Runs entirely on your machine. Nothing is uploaded, collected or sent anywhere.</dd>"
        "<dt>Sharing</dt><dd>This page contains names, file paths and code from your project. Share it only where that is allowed.</dd>"
        "<dt>Trademarks</dt><dd>Power BI is a trademark of Microsoft. TrailsBI is not affiliated with or endorsed by Microsoft.</dd></dl>"
        '<div class="ab-foot"><a href="https://trailsbi.com" target="_blank" rel="noopener noreferrer">trailsbi.com</a>'
        '<a href="https://github.com/trailsbi" target="_blank" rel="noopener noreferrer">github.com/trailsbi</a>'
        '<a href="https://trailsbi.com/design-partners/" target="_blank" rel="noopener noreferrer">Become a Design Partner</a>'
        "<span>&copy; 2026 TrailsBI</span></div></div>"
    )


def page(title: str, sub: str, body: str, styles: str = "", *, component: str) -> str:
    """A Diff or Scan page. It opens with the header all three pages share: the logo, a divider, the
    component's own name ("Diff") and the title, then when it was made and the About button; the sub-line
    follows. About says which component and version (such as "TrailsBI Diff 1.8.0") made it."""
    when = f"{_dt.datetime.now():%Y-%m-%d %H:%M}"  # as Lineage writes it
    short = component.rsplit(maxsplit=1)[-1]
    return (
        f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{_POLICY}">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{e(title)} – {component}</title>\n"
        f'<link rel="icon" href="{FAVICON}">\n<style>{theme()}{_STYLES}{styles}</style>\n'
        "</head>\n<body><main>\n"
        f'<header><div class="lockup"><svg class="logo" viewBox="{LOGO_VB}" role="img" aria-label="TrailsBI">{LOGO_SVG}</svg>'
        f'<span class="bar" aria-hidden="true"></span><span class="component">{e(short)}</span><h1>{e(title)}</h1></div>'
        f'<p class="meta"><span>Generated on {when}</span></p>'
        f'<button class="hbtn" type="button" popovertarget="about" title="About {component}" aria-label="About {component}">{_INFO}</button>'
        "</header>\n"
        f'<p class="sub">{e(sub)}</p>\n'
        f"{body}\n{_about(component, when)}\n</main></body>\n</html>\n"
    )
