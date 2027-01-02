# SPDX-License-Identifier: Apache-2.0
"""What the pages of ``trailsbi diff`` and ``trailsbi scan`` share. They stand alone: they have no
script and load nothing."""

from __future__ import annotations

import datetime as _dt
from functools import lru_cache
from html import escape

from .brand import FAVICON, LOGO_SVG, LOGO_VB, MARK_SVG, MARK_VB, VERSION
from .icons import ICONS
from .impact_text import one_line
from .render import design_system, theme, web_text

# font-src data: lets Inter, which is inside the page, load (the design system, 26 Dec 2026).
_POLICY = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'"
_STYLES = """
*{box-sizing:border-box}
/* The Scan and Diff boards set text at the font's own line height; only running text (.note) uses 1.5 (2 Jan 2027). */
body.tb-root{margin:0;font:14px/normal var(--tb-font-sans);color:var(--ink);background:var(--tb-surface-ground);overflow-wrap:break-word}
/* One app bar on all three pages, as the 2.0 tool boards draw it (26 Dec 2026): the logo, the tool's name
   ("Scan"), the project, and at the right when it was made, Appearance and About. Under it, one panel with the
   page in it (tb-shell--bare: Scan and Diff have no sidebar). The bar and the panel are the design system's. */
html,body{height:100%}
.tb-shell--bare{grid-template-rows:var(--tb-appbar-height) minmax(0,1fr);height:100%}
.tb-shell--bare > .tb-main{margin-left:8px}
.tb-appbar__brand .logo{height:20px;width:auto;display:block} .logo [fill="#13203B"]{fill:var(--logo-ink)}
h1.tb-appbar__project{margin:0 0 0 10px;line-height:1.3}
.tb-appbar .ic{flex:none;stroke-width:var(--tb-icon-stroke)}
.tb-content__inner{max-width:1128px;padding:28px 24px 48px}
/* About: a panel under the app bar, at the right, as the Scan and Diff boards draw it (26 Dec 2026). A popover
   the button opens, so the page needs no script. */
#about{position:fixed;inset:52px 12px auto auto;width:min(420px,calc(100vw - 24px));margin:0;padding:16px 18px;
  background:var(--tb-surface);border:1px solid var(--tb-border);border-radius:14px;box-shadow:var(--tb-shadow-menu);color:var(--tb-text-emphasis)}
#about .ab-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;font-size:14px;font-weight:600}
#about .ab-x{width:28px;height:28px;margin:-4px -6px -4px 0;color:var(--tb-text-subtle)}
#about dl{margin:0} #about dt{font-size:12px;font-weight:600;color:var(--tb-text-subtle)}
#about dd{margin:0 0 8px;font-size:13px;line-height:1.45;color:var(--tb-text-emphasis)}
#about .ab-foot{margin-top:6px;padding-top:10px;border-top:1px solid var(--tb-border-subtle);display:flex;flex-wrap:wrap;gap:6px 14px;font-size:13px;color:var(--tb-text-subtle)}
#about .ab-foot a{color:var(--tb-accent);text-decoration:none} #about .ab-foot a:hover{text-decoration:underline}
h2{font-size:var(--tb-heading-section-size);margin:28px 0 8px}
h3{font-size:14px;margin:14px 0 4px;font-weight:600}
.sub,.about{color:var(--tb-text-subtle);margin:0} .sub{margin:0 0 10px;font-size:13px} .about{margin:-6px 0 10px}
.where{display:inline-flex;align-items:center;gap:6px} .where .ic{flex:none}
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
.note{margin:10px 0 0;font-size:13px;line-height:1.5;color:var(--tb-text-subtle)} a{color:var(--tb-accent)} a:hover{color:var(--tb-text-emphasis)}
/* On a phone the date goes first, then Appearance's words; a row of a table is a block, with its cells under
   each other. */
/* The view's title row (the Scan and Diff boards): a band over the page with its name and its line; below
   860px the line is behind the info button, and on a phone the app bar names only the project. */
.tb-shell--bare > .tb-main{display:flex;flex-direction:column}
.tb-shell--bare > .tb-main > .tb-content{flex:1 1 auto;min-height:0;background:var(--tb-surface-muted)}
.vh-row{flex:none;display:flex;align-items:center;gap:4px 10px;min-height:57px;margin:0;padding:10px 12px 10px 16px;
  border-bottom:1px solid var(--tb-border);background:var(--tb-surface)}
.vh-row h2.tb-viewhead__title{margin:0;font-size:17px;line-height:24px}
.vh-row .tb-viewhead__desc{flex:1 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.vh-row .vh-info{display:none;width:24px;height:24px;color:var(--tb-text-subtle)}
.vh-pop{position:fixed;inset:104px 12px auto 12px;width:auto;max-width:420px;margin:0;padding:10px 12px;font-size:13px;
  line-height:1.45;color:var(--tb-text);background:var(--tb-surface);border:1px solid var(--tb-border);border-radius:10px;
  box-shadow:var(--tb-shadow-menu)}
.tb-content__inner{margin:0 auto;max-width:1136px}   /* a 1080px column inside the 28px sides, as the boards */
@media screen and (max-width:860px){.vh-row{min-height:45px;padding:10px 12px;gap:4px} .vh-row .tb-viewhead__desc{display:none}
.vh-row .vh-info{display:inline-flex}}
.tb-appbar__brand .logo-mark{display:none;height:20px;width:auto} .logo-mark [fill="#13203B"]{fill:var(--logo-ink)}
@media screen and (max-width:860px){.vh-row{flex-direction:row;align-items:center;justify-content:flex-start;text-align:left}}
@media screen and (max-width:600px){.tb-appbar__product{display:none} .vh-pop{max-width:none}
.tb-appbar__brand .logo{display:none} .tb-appbar__brand .logo-mark{display:block}
h1.tb-appbar__project{margin-left:0}}
/* The date stays in the app bar down to the phone width, as board N04 (2 Jan 2027). */
@media screen and (min-width:601px){.tb-appbar__end .tb-appbar__meta{display:inline}}
@media screen and (max-width:600px){.tb-appbar__meta{display:none}}
@media screen and (max-width:640px){.tb-content__inner{padding:20px 12px 32px} .tb-shell--bare > .tb-main{margin-left:6px;margin-right:6px}
.tb-appbar{gap:8px;padding:0 8px 0 14px}
.appear-btn .appear-label{display:none}
thead,thead tr{display:block} thead th{display:none} thead th.tb-table__title{display:block;width:auto;padding:10px 12px;
border-bottom:1px solid var(--line)} .tb-table-wrap{padding:0}
.tb-table tbody tr{display:grid;gap:4px;padding:10px 12px} .tb-table tbody td{padding:0;border:0}
.tb-table tbody td:first-child:not(:only-child){font-size:12px;font-weight:600;color:var(--tb-text-subtle)}
table,tbody,tr,td{display:block} tr{padding:8px 0} td{padding:1px 14px} tr+tr td,thead+tbody td{border:0}
tr+tr{border-top:1px solid var(--line)} td:first-child{color:var(--muted)} td:only-child{color:inherit}}
@media print{body{background:#fff} tr{break-inside:avoid-page} .tb-appbar__end{display:none}
.tb-shell--bare{display:block;height:auto} .tb-main,.tb-content{overflow:visible;border:0;margin:0}}
"""


def e(text) -> str:
    """Text as HTML: on one line, without control characters, and nothing in it is markup."""
    return escape(one_line(text))


def _icon(name: str, size: int) -> str:
    """One of the tool's icons, drawn as the Lineage page draws it."""
    return (
        f'<svg class="ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>'
    )


def icon(name: str, size: int = 14, kind: str = "") -> str:
    """One of the tool's icons, coloured as its kind of object (`kind`: measure, table, page...) when given."""
    svg = _icon(name, size)
    return svg.replace('class="ic"', f'class="ic tb-entity tb-entity--{kind}"', 1) if kind else svg


# The first word of what a finding or a change is about: the icon and colour of its kind, as Lineage draws them.
KINDS = {
    "query": ("query", "query"),
    "expression": ("query", "query"),
    "parameter": ("parameter", "query"),
    "table": ("table", "table"),
    "column": ("column", "column"),
    "measure": ("measure", "measure"),
    "calculationGroup": ("calcgroup", "calcgroup"),
    "calculationItem": ("calcitem", "calcgroup"),
    "hierarchy": ("table", "table"),
    "level": ("column", "column"),
    "partition": ("query", "query"),
    "page": ("page", "page"),
    "visual": ("v_column", "visual"),
    "visualGroup": ("v_column", "visual"),
    "report": ("nav_report", "visual"),
    "semanticModel": ("nav_model", "table"),
    "source": ("db", "source"),
}


def kind_icon(kind: str, size: int = 14) -> str:
    """The icon of a kind of object, or nothing for a kind that has none."""
    found = KINDS.get(kind)
    return icon(found[0], size, found[1]) if found else ""


def where(what: str) -> str:
    """What a Scan finding is in, such as "query of table Rates", with the icon of its kind."""
    word = what.split(" ", 1)[0]
    if " on page " in what and word not in KINDS:
        word = "visual"
    ic = kind_icon(word)
    return f'<span class="where">{ic}<span>{e(what)}</span></span>' if ic else e(what)


def _block(css: str, selector: str) -> str:
    """The declarations of the rule for `selector` in `css` (the first one)."""
    at = css.index(selector + "{") + len(selector) + 1
    return css[at : css.index("}", at)]


@lru_cache(maxsize=1)
def _appearance_css() -> str:
    """Appearance without a script: Light, Dark, Color and Mono are radio buttons, and :has() puts the
    chosen theme's tokens on the page. The tokens are the design system's own (and the 1.9.x ones that the
    page's older styles still use), read from the files, so nothing is written twice. Nothing is
    remembered: the page has no script, so it opens with the system's setting and Color each time."""
    tokens, old = web_text("ds/trailsbi.css"), theme()
    light = _block(tokens, ':root, [data-theme="light"]')
    dark = _block(tokens, '[data-theme="dark"]')
    mono = _block(tokens, ':root[data-icons="mono"], [data-icons="mono"], [data-icons="mono"] [data-theme]')
    old_light, old_dark = _block(old, ":root"), _block(old, ':root[data-theme="dark"]')
    on, off = "{display:inline}", "{display:none}"
    pressed = (
        "{background:var(--tb-surface);color:var(--tb-text-emphasis);"
        "box-shadow:var(--tb-shadow-segment),0 0 0 1px var(--tb-border)}"
    )
    plain = "{background:transparent;color:var(--tb-text-subtle);box-shadow:none}"
    dark_wanted = ":root:has(#tbThemeDark:checked)"
    system_dark = ":root:not(:has(#tbThemeLight:checked))"
    return (
        f":root:has(#tbThemeLight:checked){{{old_light}{light}}}\n"
        f"{dark_wanted}{{{old_dark}{dark}}}\n"
        f":root:has(#tbIconsMono:checked){{{mono}}}\n"
        ".appear-btn .ic{flex:none}\n"
        "#appear{position:fixed;inset:auto 52px auto auto;top:48px;margin:0;width:232px}\n"
        "#appear .appear-x{width:26px;height:26px;margin:-4px -6px -4px 0}\n"
        "#appear fieldset{margin:12px 0 0;padding:0;border:0;min-width:0}\n"
        "#appear legend{padding:0}\n"
        "#appear .tb-segment{margin-top:6px}\n"
        "#appear .tb-segment>label{flex:1;display:inline-flex;align-items:center;justify-content:center;gap:6px;"
        "height:var(--tb-control-height-s);padding:0 12px;border-radius:var(--tb-radius-md);cursor:pointer;"
        "color:var(--tb-text-subtle);font-size:var(--tb-ui-s-size);font-weight:500;white-space:nowrap}\n"
        "#appear .tb-segment>label:hover{color:var(--tb-text-emphasis)}\n"
        "#appear .tb-segment input{position:absolute;opacity:0;width:1px;height:1px;margin:0;pointer-events:none}\n"
        "#appear .tb-segment>label:has(input:focus-visible){outline:2px solid var(--tb-text-emphasis);outline-offset:1px}\n"
        f"#appear .tb-segment>label:has(input:checked),#appear .ap-light,#appear .ap-colour{pressed}\n"
        f"#appear .ap-light:not(:has(input:checked)):has(~ label input:checked){plain}\n"
        f"#appear .ap-colour:not(:has(input:checked)):has(~ label input:checked){plain}\n"
        ".appear-sw{flex:none;width:10px;height:10px;border-radius:3px;background:var(--tb-text-subtle)}\n"
        ".appear-sw--colour{background:linear-gradient(135deg,#C2427F 0 50%,#2F74C8 50%)}\n"
        "#appear .tb-labelrow{display:flex;align-items:center;justify-content:space-between}\n"
        "#appear .appear-hint{position:relative;cursor:pointer}\n"
        "#appear .appear-hint-in{position:absolute;opacity:0;width:1px;height:1px;margin:0;pointer-events:none}\n"
        "#appear .appear-hint:has(input:checked){background:var(--tb-surface-emphasis);color:var(--tb-text-emphasis)}\n"
        "#appear .appear-hint:has(input:focus-visible):not(:has(input:checked)){outline:2px solid var(--tb-text-emphasis);outline-offset:1px}\n"
        "#appear .appear-note{display:none;margin:10px 0 0}\n"
        "#appear:has(.appear-hint-in:checked) .appear-note{display:block}\n"
        "#appear .tb-popover__head{display:flex;align-items:center}\n"
        "@media (max-width:600px){#appear{inset:48px 8px auto 8px;width:auto;max-width:none}}\n"
        f".ap-l-dark,.ap-l-mono{off}\n"
        f"{dark_wanted} .ap-l-light{off} {dark_wanted} .ap-l-dark{on}\n"
        f":root:has(#tbIconsMono:checked) .ap-l-colour{off} :root:has(#tbIconsMono:checked) .ap-l-mono{on}\n"
        "@media (prefers-color-scheme: dark){"
        f"{system_dark} .ap-l-light{off} {system_dark} .ap-l-dark{on}"
        f"#appear fieldset:not(:has(:checked)) .ap-light{plain}"
        f"#appear fieldset:not(:has(:checked)) .ap-dark{pressed}}}\n"
    )


def _appearance() -> str:
    """The Appearance button and its popover, as on the Lineage page."""
    return (
        '<button class="tb-btn tb-btn--quiet appear-btn" type="button" popovertarget="appear" title="Appearance">'
        f'{_icon("ui_appearance", 16)}<span class="appear-label"><span class="ap-l-light">Light</span>'
        '<span class="ap-l-dark">Dark</span> · <span class="ap-l-colour">Color</span><span class="ap-l-mono">Mono</span>'
        "</span></button>"
    )


def _appearance_pop() -> str:
    return (
        '<div id="appear" class="tb-popover" popover aria-label="Appearance">'
        '<div class="tb-popover__head"><span>Appearance</span><button class="tb-btn tb-btn--icon tb-popover__close appear-x" type="button" '
        f'popovertarget="appear" popovertargetaction="hide" aria-label="Close">{_icon("ui_close", 14)}</button></div>'
        '<fieldset><legend class="tb-label--s">Theme</legend><div class="tb-segment tb-segment--fill">'
        f'<label class="ap-light"><input type="radio" name="tb-theme" id="tbThemeLight">{_icon("ui_sun", 14)}Light</label>'
        f'<label class="ap-dark"><input type="radio" name="tb-theme" id="tbThemeDark">{_icon("ui_moon", 14)}Dark</label>'
        "</div></fieldset>"
        '<fieldset aria-labelledby="appearIcons"><div class="tb-labelrow"><span class="tb-label--s" id="appearIcons">Icons</span>'
        '<label class="tb-hint appear-hint" title="About Icons"><input type="checkbox" class="appear-hint-in" '
        f'aria-label="About Icons">{_icon("ui_info", 14)}</label></div><div class="tb-segment tb-segment--fill">'
        '<label class="ap-colour"><input type="radio" name="tb-icons" id="tbIconsColour" checked>'
        '<span class="appear-sw appear-sw--colour" aria-hidden="true"></span>Color</label>'
        '<label class="ap-mono"><input type="radio" name="tb-icons" id="tbIconsMono">'
        '<span class="appear-sw" aria-hidden="true"></span>Mono</label>'
        "</div></fieldset>"
        '<p class="tb-hint__text appear-note">Mono turns entity icons gray.</p></div>'
    )


def when_made(now: _dt.datetime) -> str:
    """When a page was made, as the app bar and About say it: "26 Dec 2026, 18:15"."""
    return f"{now.day} {now:%b %Y, %H:%M}"


def _about(component: str, when: str) -> str:
    """What the Lineage page's About says, for a Diff or Scan page."""
    return (
        f'<div id="about" popover aria-label="About {component}"><div class="ab-head"><span>About {component}</span>'
        '<button class="tb-btn tb-btn--icon ab-x" type="button" popovertarget="about" popovertargetaction="hide" '
        f'aria-label="Close">{_icon("ui_close", 14)}</button></div>'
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


_VIEW_DESC = {
    "Scan": "Passwords, keys and typed data in this project, found before you share it.",
    "Diff": "What changed since the saved run, and what it breaks.",
}


def _viewhead(short: str) -> str:
    """The view's title row, as the Scan and Diff boards draw it (1 Jan 2027): its name and its line on
    laptops; below 860px the line moves behind an info button, a popover, so the page still needs no script."""
    desc = _VIEW_DESC.get(short, "")
    info = (
        f'<button class="tb-btn tb-btn--icon vh-info" type="button" popovertarget="viewDesc" '
        f'title="{e(desc)}" aria-label="About this view: {e(desc)}">{_icon("ui_info", 16)}</button>'
        f'<div id="viewDesc" class="vh-pop" popover>{e(desc)}</div>'
        if desc
        else ""
    )
    return (
        f'<div class="tb-viewhead vh-row"><h2 class="tb-viewhead__title">{e(short)}</h2>'
        + (f'<p class="tb-viewhead__desc">{e(desc)}</p>' if desc else "")
        + f"{info}</div>\n"
    )


def page(title: str, sub: str, body: str, styles: str = "", *, component: str, heading: str = "") -> str:
    """A Diff or Scan page. It opens with the app bar all three pages share: the logo, the component's own
    name ("Diff") and the title, then when it was made, Appearance and About; the panel under it holds the
    sub-line and the page. About says which component and version (such as "TrailsBI Diff 1.8.0") made it.
    `heading` is what the app bar names (the project); `title` stays the tab's title, which tells a report of
    the command apart when it is written over (outputs._OWN)."""
    when = when_made(_dt.datetime.now())
    heading = heading or title
    short = component.rsplit(maxsplit=1)[-1]
    css = theme() + design_system() + web_text("ds/tool-bridge.css") + _STYLES + _appearance_css() + styles
    return (
        f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{_POLICY}">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{e(title)} – {component}</title>\n"
        f'<link rel="icon" href="{FAVICON}">\n<style>{css}</style>\n'
        '</head>\n<body class="tb-root"><div class="tb-shell tb-shell--bare">\n'
        f'<header class="tb-appbar"><div class="tb-appbar__brand"><svg class="logo" viewBox="{LOGO_VB}" role="img" aria-label="TrailsBI">{LOGO_SVG}</svg>'
        f'<svg class="logo-mark" viewBox="{MARK_VB}" aria-hidden="true">{MARK_SVG}</svg>'
        f'<span class="tb-appbar__product component">{e(short)}</span></div><h1 class="tb-appbar__project" title="{e(heading)}">{e(heading)}</h1>'
        f'<div class="tb-appbar__end"><span class="tb-appbar__meta">Generated {when}</span>{_appearance()}'
        f'<button class="tb-btn tb-btn--icon" type="button" popovertarget="about" title="About {component}" aria-label="About {component}">{_icon("ui_info", 17)}</button></div>'
        "</header>\n"
        '<main class="tb-main">'
        + _viewhead(short)
        + '<div class="tb-content"><div class="tb-content__inner">\n'
        + (f'<p class="sub">{e(sub)}</p>\n' if sub else "")
        + f"{body}\n</div></div></main>\n</div>\n{_about(component, when)}\n{_appearance_pop()}\n</body>\n</html>\n"
    )
