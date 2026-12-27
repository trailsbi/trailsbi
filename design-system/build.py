#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# The preview page is long HTML strings, so line length is not checked here.
# ruff: noqa: E501
"""Builds the TrailsBI 2.0 design system.

    python3 build.py --tool PATH/TO/trailsbi

reads src/tokens.json and src/components.css, and writes:

    assets/trailsbi-tokens.css   the tokens alone, as --tb-* custom properties
    assets/trailsbi.css          tokens + base parts: the one file the tool and the website use
    assets/tool-bridge.css       optional: maps the 1.9.x tool's colour names to the 2.0 tokens
    assets/trailsbi-fonts.css         Inter for the website, linking assets/fonts/
    assets/trailsbi-fonts-inline.css  Inter inside the CSS, for the tool's offline report
    assets/icons.svg             the tool's own icons and logo as an SVG sprite (#tb-i-<name>, #tb-logo)
    preview.html               every token and base part, light and dark side by side

--tool points at a checkout of trailsbi/trailsbi. The icons and the logo are read from
src/trailsbi/icons.py and brand.py there (parsed, never imported), so the 2.0 icons stay the
tool's icons. Without --tool, the sprite and the preview are skipped.
"""

import argparse
import ast
import base64
import html
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC, DIST = HERE / "src", HERE / "assets"

ENTITY_ICON = {  # entity token -> the tool's icon name
    "source": "db",
    "query": "query",
    "table": "table",
    "column": "column",
    "calculated": "calccolumn",
    "measure": "measure",
    "calcgroup": "calcgroup",
    "visual": "v_column",
    "page": "page",
    "model": "ws_model",
    "report": "nav_report",
}
ENTITY_LABEL = {
    "source": "Data sources",
    "query": "Queries",
    "table": "Tables",
    "column": "Columns",
    "calculated": "Calculated",
    "measure": "Measures",
    "calcgroup": "Calculation groups",
    "visual": "Visuals",
    "page": "Pages",
    "model": "Semantic models",
    "report": "Reports",
}


# ---------------------------------------------------------------- tokens to CSS


def css_tokens(t):
    colors = t["color"]
    entities = [c["name"] for c in colors if c["name"].startswith("entity-")]

    def theme(mode):
        out = []
        for c in colors:
            v = f"var(--tb-{c['alias']})" if "alias" in c else c[mode]
            out.append(f"  --tb-{c['name']}: {v};")
        for s in t["shadow"]:
            out.append(f"  --tb-{s['name']}: {s[mode]};")
        return "\n".join(out)

    static = []
    for f in t["font"]:
        static.append(f"  --tb-{f['name']}: {f['value']};")
    for s in t["type"]:
        n = s["name"]
        static += [
            f"  --tb-{n}-size: {s['size']};",
            f"  --tb-{n}-line: {s['line']};",
            f"  --tb-{n}-weight: {s['weight']};",
            f"  --tb-{n}-track: {s['track']};",
        ]
    for group in ("space", "radius", "motion", "size"):
        for s in t[group]:
            static.append(f"  --tb-{s['name']}: {s['value']};")

    mono = [f"  --tb-{e}: var(--tb-text-subtle);" for e in entities]
    mono += ["  --tb-stripe: var(--tb-border);", "  --tb-stripe-selected: var(--tb-text-emphasis);"]

    return (
        f"/* TrailsBI {t['version']} design tokens. Made by build.py from src/tokens.json: edit that file, not this one.\n"
        '   Light is the default. Dark follows the system setting until data-theme="light" or "dark" is set\n'
        "   on <html> (the tool's Appearance switch). data-theme also works on any element, so a page can show\n"
        '   both themes at once. data-icons="mono" turns entity colours grey and card stripes into borders. */\n'
        ":root{\n" + "\n".join(static) + "\n}\n"
        ':root, [data-theme="light"]{\n  color-scheme: light;\n' + theme("light") + "\n}\n"
        '[data-theme="dark"]{\n  color-scheme: dark;\n' + theme("dark") + "\n}\n"
        '@media (prefers-color-scheme: dark){\n  :root:not([data-theme="light"]){\n  color-scheme: dark;\n'
        + theme("dark")
        + "\n  }\n}\n"
        # :root[data-icons] outranks the system-dark block above (:root:not(...)), so Mono also wins in a dark system theme.
        ':root[data-icons="mono"], [data-icons="mono"], [data-icons="mono"] [data-theme]{\n'
        + "\n".join(mono)
        + "\n}\n"
    )


# ---------------------------------------------------------------- icons from the tool


def literal(path, name):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(tg, "id", None) == name for tg in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit(f"{name} not found in {path}")


def sprite(tool):
    pkg = Path(tool) / "src" / "trailsbi"
    icons = literal(pkg / "icons.py", "ICONS")
    logo_vb, logo = literal(pkg / "brand.py", "LOGO_VB"), literal(pkg / "brand.py", "LOGO_SVG")
    mark_vb, mark = literal(pkg / "brand.py", "MARK_VB"), literal(pkg / "brand.py", "MARK_SVG")

    def themed(svg):
        return svg.replace('fill="#13203B"', 'style="fill:var(--tb-logo-ink)"').replace(
            'fill="#1FA79A"', 'style="fill:var(--tb-logo-accent)"'
        )

    parts = [f'<symbol id="tb-i-{n}" viewBox="0 0 24 24">{m}</symbol>' for n, m in icons.items()]
    parts.append(f'<symbol id="tb-logo" viewBox="{logo_vb}">{themed(logo)}</symbol>')
    parts.append(f'<symbol id="tb-mark" viewBox="{mark_vb}">{themed(mark)}</symbol>')
    body = "\n".join(parts)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" style="display:none" aria-hidden="true">\n'
        "<!-- TrailsBI icons and logo, from src/trailsbi/icons.py and brand.py. Made by build.py. -->\n"
        + body
        + "\n</svg>\n"
    ), sorted(icons)


# ---------------------------------------------------------------- fonts

INTER_FILE = "inter-latin-wght-normal.woff2"
INTER_RANGE = (
    "U+0, U+20-7E, U+A0-AC, U+AE-FF, U+131, U+152-153, U+2BB-2BC, U+2C6, U+2DA, U+2DC, U+300-301, U+303-304, "
    "U+308-309, U+323, U+2002, U+2009, U+200B, U+2013-2014, U+2018-201A, U+201C-201E, U+2022, U+2026, "
    "U+2032-2033, U+2039-203A, U+2044, U+20AC, U+2122, U+2191, U+2193, U+2212, U+FEFF"
)


def font_face(src):
    return (
        "@font-face{\n"
        '  font-family: "Inter";\n'
        "  font-style: normal;\n"
        "  font-weight: 100 900;\n"
        "  font-display: swap;\n"
        f'  src: {src} format("woff2");\n'
        f"  unicode-range: {INTER_RANGE};\n"
        "}\n"
    )


def fonts():
    """Inter, latin, variable weight. The linked file is for the website; the inline one goes
    inside the tool's report, which is one offline file and loads nothing."""
    src = SRC / "fonts" / INTER_FILE
    head = (
        "/* Inter (latin, weights 100 to 900), SIL Open Font License 1.1: see fonts/OFL.txt.\n"
        "   Made by build.py. Characters outside latin fall back to the system font. */\n"
    )
    (DIST / "fonts").mkdir(exist_ok=True)
    shutil.copyfile(src, DIST / "fonts" / INTER_FILE)
    shutil.copyfile(SRC / "fonts" / "OFL.txt", DIST / "fonts" / "OFL.txt")
    linked = head + font_face(f'url("fonts/{INTER_FILE}")')
    data = base64.b64encode(src.read_bytes()).decode("ascii")
    inline = head + font_face(f'url("data:font/woff2;base64,{data}")')
    (DIST / "trailsbi-fonts.css").write_text(linked, encoding="utf-8")
    (DIST / "trailsbi-fonts-inline.css").write_text(inline, encoding="utf-8")
    return inline


# ---------------------------------------------------------------- preview


def i(name, cls="", k=None, label=None):
    if k:
        cls += f" tb-entity tb-entity--{k}"
    style = ""
    aria = f' role="img" aria-label="{label}"' if label else ' aria-hidden="true"'
    return f'<svg class="tb-icon {cls}"{style}{aria}><use href="#tb-i-{name}"/></svg>'


def esc(s):
    return html.escape(str(s), quote=True)


def demo(t, icon_names):
    """The content of one theme panel."""
    colors = {c["name"]: c for c in t["color"]}
    groups = [
        (
            "Surfaces",
            [
                "surface",
                "surface-ground",
                "surface-subtle",
                "surface-muted",
                "surface-emphasis",
                "surface-inverted",
            ],
        ),
        ("Text", ["text-emphasis", "text", "text-subtle", "text-muted", "text-inverted"]),
        ("Borders", ["border", "border-subtle", "border-control"]),
        ("Brand and accent", ["brand", "brand-text", "accent", "logo-ink", "logo-accent"]),
        (
            "Status",
            [
                "danger-subtle",
                "danger",
                "danger-emphasis",
                "warning-subtle",
                "warning",
                "warning-border",
                "success-subtle",
                "success",
                "info-subtle",
                "info",
            ],
        ),
        ("Entities", [c for c in colors if c.startswith("entity-")]),
        (
            "Lines, hatch, scroll, code",
            [
                "edge-rest",
                "edge-up",
                "edge-down",
                "edge-off",
                "hatch",
                "scrollbar",
                "scrollbar-hover",
                "code-surface",
                "code-text",
            ],
        ),
    ]
    out = []
    S = out.append

    # Colour
    S('<section class="pv-sec" id="colour"><h2 class="pv-h">Colour</h2>')
    hint = '<span class="pv-mono-hint"></span>'
    for title, names in groups:
        S(f'<h3 class="pv-h3">{title}</h3><div class="pv-swatches">')
        for n in names:
            c = colors[n]
            ent = n.startswith("entity-")
            S(
                f'<div class="pv-sw" title="{esc(c["use"])}"><span class="pv-chip{" tb-left-out" if n == "hatch" else ""}" '
                f'style="background-color: {"var(--tb-surface)" if n == "hatch" else f"var(--tb-{n})"}"></span>'
                f'<span class="pv-sw__name">{hint if ent else ""}{n}</span>'
                f'<code class="pv-sw__val" data-var="--tb-{n}"></code></div>'
            )
        S("</div>")
    S("</section>")

    # Type
    S('<section class="pv-sec" id="type"><h2 class="pv-h">Type</h2><div class="pv-type">')
    for s in t["type"]:
        cls = {
            "display-xl": "tb-display-xl",
            "display-l": "tb-display-l",
            "display-m": "tb-display-m",
            "number": "tb-number",
            "title": "tb-title",
            "heading": "tb-heading",
            "heading-section": "tb-heading-section",
            "lead": "tb-lead",
            "body-l": "tb-body-l",
            "body": "tb-body",
            "ui": "tb-ui",
            "ui-s": "tb-ui-s",
            "caption": "tb-caption",
            "overline": "tb-overline",
            "code": "tb-mono",
        }[s["name"]]
        extra = (
            ' style="font-size: var(--tb-code-size); line-height: var(--tb-code-line)"'
            if s["name"] == "code"
            else ""
        )
        scale = " pv-shrink" if s["name"].startswith("display") else ""
        S(
            f'<div class="pv-trow"><div class="pv-tmeta"><b>{s["name"]}</b><span>{s["size"]} · {s["weight"]}</span></div>'
            f'<div class="{cls}{scale}"{extra}>{esc(s["sample"])}</div></div>'
        )
    S("</div></section>")

    # Space, radius, shadow
    S(
        '<section class="pv-sec" id="shape"><h2 class="pv-h">Space, radius and shadow</h2><div class="pv-scale">'
    )
    for s in t["space"]:
        S(
            f'<div class="pv-srow"><code>{s["name"]}</code><span class="pv-bar" style="width: var(--tb-{s["name"]})"></span><span class="tb-caption">{s["value"]}</span></div>'
        )
    S('</div><div class="pv-radii">')
    for r in t["radius"]:
        S(
            f'<div class="pv-rad"><span style="border-radius: var(--tb-{r["name"]})"></span><code>{r["name"]}</code><span class="tb-caption">{r["value"]}</span></div>'
        )
    S('</div><div class="pv-shadows">')
    for s in t["shadow"]:
        S(f'<div class="pv-shadow" style="box-shadow: var(--tb-{s["name"]})"><code>{s["name"]}</code></div>')
    S("</div></section>")

    # Icons
    S(
        '<section class="pv-sec" id="icons"><h2 class="pv-h">Icons</h2>'
        '<p class="pv-p">The tool\'s own icons, drawn at the 2.0 stroke width (1.75). Entity colour lives only in the icon and the card stripe.</p>'
        '<div class="pv-ents">'
    )
    for k, n in ENTITY_ICON.items():
        S(f'<div class="pv-ent">{i(n, "tb-icon--l tb-entity", k)}<span>{ENTITY_LABEL[k]}</span></div>')
    S('</div><div class="pv-icons">')
    for n in icon_names:
        S(f'<span class="pv-ic" title="{n}">{i(n)}<code>{n}</code></span>')
    S("</div></section>")

    # Controls
    S('<section class="pv-sec" id="controls"><h2 class="pv-h">Buttons and switches</h2><div class="pv-row">')
    S(
        f'<button class="tb-btn" type="button">{i("ui_scope")}View options{i("ui_chev", "tb-icon--s tb-chev")}</button>'
    )
    S(
        '<button class="tb-btn" type="button" aria-expanded="true">View options'
        + i("ui_chev", "tb-icon--s tb-chev")
        + "</button>"
    )
    S('<button class="tb-btn tb-btn--primary" type="button">Save Filters</button>')
    S('<button class="tb-btn" type="button" disabled>Clear Marks</button>')
    S(
        f'<button class="tb-btn tb-btn--narrowed" type="button">{i("ui_scope")}<span class="tb-dot"></span>Scope: 5 models, 5 reports{i("ui_chev", "tb-icon--s tb-chev")}</button>'
    )
    S('</div><div class="pv-row">')
    S(f'<button class="tb-btn tb-btn--quiet" type="button">{i("ui_sun")}Light · Colour</button>')
    S(
        '<button class="tb-btn tb-btn--soft" type="button">Select all</button><button class="tb-btn tb-btn--link" type="button">Restore defaults</button>'
    )
    S('<button class="tb-btn tb-btn--danger" type="button">Delete saved run</button>')
    S(
        f'<button class="tb-btn tb-btn--icon" type="button" aria-label="Copy">{i("ui_copy")}</button><button class="tb-btn tb-btn--icon" type="button" aria-label="Hide details pane">{i("ui_hide")}</button>'
    )
    S('</div><div class="pv-row">')
    S(
        '<div class="tb-segment" role="group" aria-label="Lineage view"><button type="button" aria-pressed="true">Map</button><button type="button" aria-pressed="false">Graph</button></div>'
    )
    S(
        '<div class="tb-segment" role="group" aria-label="Card detail"><button type="button" aria-pressed="false">Compact</button><button type="button" aria-pressed="true">Detailed</button></div>'
    )
    S('<label class="tb-check"><input type="checkbox" checked>Local</label>')
    S(
        '<div class="tb-segment" role="group" aria-label="Steps"><button class="tb-segment__step" type="button" aria-pressed="false">1</button><button class="tb-segment__step" type="button" aria-pressed="true">2</button><button class="tb-segment__step" type="button" aria-pressed="false">3</button></div>'
    )
    S('</div><div class="pv-row">')
    chips = [
        ("parameter", "Parameters"),
        ("query", "Queries"),
        ("db", "Data sources"),
        ("table", "Tables"),
        ("column", "Columns"),
        ("measure", "Measures"),
        ("v_column", "Visuals"),
        ("page", "Pages"),
    ]
    kmap = {
        "parameter": "query",
        "query": "query",
        "db": "source",
        "table": "table",
        "column": "column",
        "measure": "measure",
        "v_column": "visual",
        "page": "page",
    }
    S(
        '<div class="tb-segment" role="group" aria-label="Show types"><button type="button" aria-pressed="false">All</button>'
    )
    for n, lab in chips:
        S(
            f'<button class="tb-segment__icon" type="button" aria-pressed="{"true" if n == "measure" else "false"}" aria-label="{lab}" title="{lab}">{i(n, "tb-entity", kmap[n])}</button>'
        )
    S("</div></div></section>")

    # Badges
    S('<section class="pv-sec" id="badges"><h2 class="pv-h">Badges, counts and keys</h2><div class="pv-row">')
    S(
        '<span class="tb-badge tb-badge--danger tb-badge--severity">Error</span><span class="tb-badge tb-badge--warning tb-badge--severity">Warning</span>'
        '<span class="tb-badge tb-badge--info tb-badge--severity">Info</span><span class="tb-badge tb-badge--success">Pass</span><span class="tb-badge">Inactive</span>'
        '<span class="tb-badge tb-badge--kind tb-entity--measure">Measure</span><span class="tb-badge tb-badge--kind tb-entity--table">Table</span>'
    )
    S(
        f'<span class="tb-count" title="10 items feed this">{i("ui_up", "tb-icon--xs")}10</span><span class="tb-count" title="20 items depend on this">{i("ui_down", "tb-icon--xs")}20</span>'
        '<span class="tb-dot"></span><kbd class="tb-kbd">/</kbd>'
    )
    S("</div></section>")

    # Inputs and menus
    S(
        '<section class="pv-sec" id="inputs"><h2 class="pv-h">Search, menus and popovers</h2><div class="pv-col">'
    )
    S(
        f'<label class="tb-search">{i("ui_search")}<input type="search" aria-label="Search" placeholder="Search tables, columns, measures and visuals"><kbd class="tb-kbd">/</kbd></label>'
    )
    S(
        f'<label class="tb-search" style="border-color: var(--tb-text-emphasis); box-shadow: 0 0 0 3px color-mix(in srgb, var(--tb-accent) 20%, transparent)">{i("ui_search")}<input type="search" aria-label="Search" value="sales"><span class="tb-search__status">12 found</span></label>'
    )
    S(
        f'<label class="tb-search">{i("ui_search")}<input type="search" aria-label="Search" value="salez"><span class="tb-search__status is-none">No matches</span></label>'
    )
    S('</div><div class="pv-row" style="align-items: flex-start">')
    S(
        '<div class="tb-menu" role="dialog" aria-label="View options" style="width: 300px"><h3 class="tb-menu__title">View options</h3>'
    )
    for on, lab in [
        (1, "Hide auto date tables"),
        (0, "Hide unused data columns"),
        (0, "Hide hidden objects"),
        (0, "Show measures under their home table"),
    ]:
        S(f'<label class="tb-menu__item"><input type="checkbox"{" checked" if on else ""}>{lab}</label>')
    S("</div>")
    S(
        '<div class="tb-popover" role="dialog" aria-label="Appearance" style="width: 232px"><div class="tb-popover__head">Appearance</div>'
        f'<div style="margin-top: 12px"><div class="tb-label tb-label--s">Theme</div><div class="tb-segment tb-segment--fill" role="group" style="margin-top: 6px"><button type="button" aria-pressed="true">{i("ui_sun", "tb-icon--s")}Light</button><button type="button" aria-pressed="false">{i("ui_moon", "tb-icon--s")}Dark</button></div></div>'
        '<div style="margin-top: 12px"><div class="tb-label tb-label--s">Icons</div><div class="tb-segment tb-segment--fill" role="group" style="margin-top: 6px"><button type="button" aria-pressed="true">Colour</button><button type="button" aria-pressed="false">Mono</button></div></div>'
        '<p class="tb-caption" style="margin: 10px 0 0">Mono turns entity icons grey and removes the colour stripe on cards.</p></div>'
    )
    S("</div></section>")

    # Cards and rows
    def dcard(state="", name="Total Sales Var", sub="Sales", k="measure", n="measure"):
        return (
            f'<button type="button" class="tb-node tb-node--detailed tb-entity--{k} {state}" aria-label="{name}">'
            f'<span class="tb-node__head">{i(n, "tb-entity")}<span class="tb-node__name">{name}</span></span>'
            f'<span class="tb-node__sub">{sub}</span>'
            f'<span class="tb-node__foot"><span class="tb-count">{i("ui_up", "tb-icon--xs")}10</span><span class="tb-count">{i("ui_down", "tb-icon--xs")}20</span>'
            f'<span class="tb-node__sep"></span><span class="tb-count">{i("measure", "tb-icon--xs")}3</span><span class="tb-count">{i("v_column", "tb-icon--xs")}10</span>'
            f'<span class="tb-node__open" title="Show in Model">{i("nav_model", "tb-icon--s")}</span></span></button>'
        )

    def ccard(state="", name="Total Sales Var", k="measure", n="measure"):
        return f'<button type="button" class="tb-node tb-node--compact tb-entity--{k} {state}">{i(n, "tb-entity")}<span class="tb-node__name">{name}</span></button>'

    S('<section class="pv-sec" id="cards"><h2 class="pv-h">Cards, rows and chips</h2>')
    S(
        '<div class="pv-grid">'
        + "".join(
            f"<figure><figcaption>{c}</figcaption>{dcard(s)}</figure>"
            for c, s in [
                ("Rest", ""),
                ("Selected", "tb-node--selected"),
                ("Dimmed", "tb-node--dimmed"),
                ("Left out", "tb-left-out"),
            ]
        )
        + "</div>"
    )
    S(
        '<div class="pv-grid">'
        + "".join(
            f"<figure><figcaption>{c}</figcaption>{x}</figure>"
            for c, x in [
                ("Table", ccard("", "Sales", "table", "table")),
                ("Column", ccard("", "Sum_GrossMarginAmount", "column", "column")),
                ("Calculated", ccard("", "Store Type", "calculated", "calccolumn")),
                ("Hidden", ccard("tb-node--hidden")),
                ("Source", ccard("", "SQL Server: . / RetailBIDW", "source", "db")),
                ("Query", ccard("", "Sales", "query", "query")),
                ("Visual", ccard("", "Line chart 1", "visual", "v_line")),
                ("Page", ccard("", "New Stores", "page", "page")),
            ]
        )
        + "</div>"
    )
    S('<div class="pv-col" style="max-width: 360px">')
    S(
        f'<div class="tb-row tb-entity--source">{i("db", "tb-entity")}<span class="tb-row__name">SQL Server: . / RetailBIDW</span></div>'
    )
    S(
        f'<div class="tb-row tb-entity--measure">{i("measure", "tb-entity")}<span class="tb-row__name">Sales LY</span><span class="tb-row__meta">Sales</span></div>'
    )
    S(
        f'<a href="#cards" class="tb-row tb-row--two tb-entity--calculated">{i("calccolumn", "tb-entity")}<span class="tb-row__lines"><span class="tb-row__name">Store type</span><span class="tb-row__line2">Store · <i>All</i></span></span></a>'
    )
    S(
        f'<a href="#cards" class="tb-row tb-row--two tb-entity--calculated tb-row--filtering">{i("calccolumn", "tb-entity")}<span class="tb-row__lines"><span class="tb-row__name">Store type</span><span class="tb-row__line2">Store · is New Store</span></span><span class="tb-dot"></span>{i("hidden", "tb-icon--s tb-subtle")}</a>'
    )
    S('</div><div class="pv-row">')
    S(
        f'<span class="tb-chip tb-entity--table">{i("column", "tb-icon--s tb-entity", "column")}<span class="tb-chip__name">District</span><span class="tb-chip__table">District</span></span>'
    )
    S(
        f'<span class="tb-chip">{i("measure", "tb-icon--s tb-entity", "measure")}<span class="tb-chip__name">Total Sales Var %</span><span class="tb-chip__table">Sales</span></span>'
    )
    S(
        f'<span class="tb-chip tb-chip--missing">{i("missing", "tb-icon--s")}<span class="tb-chip__name">Category</span><span class="tb-chip__table">Product</span></span>'
    )
    S('<span class="tb-colhead">Measures <span>32</span></span>')
    S("</div>")
    S(
        '<svg class="pv-edges" viewBox="0 0 520 120" role="img" aria-label="Line states">'
        + "".join(
            f'<path class="tb-edge {c}" d="M10 {y} H150"/><text x="164" y="{y + 4}">{lab}</text>'
            for c, y, lab in [
                ("", 12, "Rest, nothing selected"),
                ("tb-edge--up", 32, "Feeds the selected item directly"),
                ("tb-edge--up tb-edge--far", 52, "Feeds it through other items"),
                ("tb-edge--down", 72, "Uses the selected item directly"),
                ("tb-edge--down tb-edge--far", 92, "Uses it through other items"),
                ("tb-edge--off", 112, "Not linked to the selection"),
            ]
        )
        + "</svg>"
    )
    S("</section>")

    # Details pane
    S(
        '<section class="pv-sec" id="pane"><h2 class="pv-h">Details pane</h2><div class="pv-row" style="align-items: flex-start">'
    )
    S(
        '<aside class="tb-pane" aria-label="Details" style="max-width: 100%; height: 520px; border: 1px solid var(--tb-border); border-radius: var(--tb-radius-xl); overflow: hidden">'
        f'<div class="tb-pane__head">Details<button class="tb-btn tb-btn--icon" type="button" aria-label="Hide details pane">{i("ui_hide")}</button></div>'
        '<div class="tb-pane__body"><span class="tb-badge tb-badge--kind tb-entity--measure">Measure</span>'
        f'<h2 class="tb-pane__title">{i("measure", "tb-icon--l tb-entity", "measure")}Total Sales Var</h2>'
        '<dl class="tb-facts"><dt>Table</dt><dd>Sales</dd><dt>Kind</dt><dd>Measure</dd><dt>Format</dt><dd class="tb-mono" style="font-size: 12px">$#,0;($#,0);$#,0</dd></dl>'
        f'<details class="tb-group" open><summary>{i("ui_chev", "tb-icon--s tb-chev")}DAX</summary><pre class="tb-codeblock tb-codeblock--s">[Sales TY] - [Sales LY]</pre></details>'
        f'<div class="tb-section-head">{i("ui_up")}Upstream: what feeds it<span class="tb-num">10</span></div>'
        f'<details class="tb-group" open><summary>{i("ui_chev", "tb-icon--s tb-chev")}Data sources <span class="tb-subtle">1</span></summary><div class="tb-group__list">'
        f'<div class="tb-row tb-entity--source">{i("db", "tb-entity")}<span class="tb-row__name">SQL Server: . / RetailBIDW</span></div></div></details>'
        f'<details class="tb-group" open><summary>{i("ui_chev", "tb-icon--s tb-chev")}Measures <span class="tb-subtle">2</span></summary><div class="tb-group__list">'
        f'<div class="tb-row tb-entity--measure">{i("measure", "tb-entity")}<span class="tb-row__name">Sales TY</span></div>'
        f'<div class="tb-row tb-entity--measure">{i("measure", "tb-entity")}<span class="tb-row__name">Sales LY</span></div></div></details>'
        "</div></aside>"
    )
    S('<div class="pv-col" style="max-width: 340px">')
    S(
        f'<div class="tb-callout" role="note">{i("ui_scope", "tb-icon--s")}<span>Out of scope: the other views leave it out until you add it under <b>Scope</b>.</span></div>'
    )
    S(
        f'<div class="tb-callout tb-callout--danger" role="note">{i("missing", "tb-icon--s")}<span>4 fields used in this report are missing from its semantic model. See Health.</span></div>'
    )
    S(
        '<div class="tb-callout tb-callout--impact">Renaming Product[Category] breaks 2 visuals and 1 report filter.</div>'
    )
    S(
        '<div class="tb-actionbar"><span class="tb-ui-s">2 visuals marked</span><span style="flex: 1"></span><button class="tb-btn" type="button">Clear Marks</button><button class="tb-btn tb-btn--primary" type="button">Save Filters</button></div>'
    )
    S('<span class="tb-toast">Summary copied</span>')
    S("</div></div></section>")

    # Map furniture
    S('<section class="pv-sec" id="map"><h2 class="pv-h">Map furniture</h2><div class="pv-row">')
    S(
        f'<div class="tb-zoom" role="group" aria-label="Zoom"><button class="tb-btn tb-btn--icon" type="button" aria-label="Fit to screen">{i("ui_scope")}</button><button class="tb-btn tb-btn--icon" type="button" aria-label="Zoom out">−</button><button class="tb-zoom__level" type="button">100%</button><button class="tb-btn tb-btn--icon" type="button" aria-label="Zoom in">+</button></div>'
    )
    S('<span class="tb-pill">Scroll to zoom · drag to move · click an item to trace it</span>')
    S('<div class="tb-empty" style="width: 300px">Nothing to show with the current filters.</div>')
    S(
        '<div class="tb-left-out" style="width: 120px; height: 64px; border: 1px solid var(--tb-border); border-radius: var(--tb-radius-md); background-color: var(--tb-surface)"></div>'
    )
    S("</div></section>")

    # Tiles, tables, rules
    S('<section class="pv-sec" id="data"><h2 class="pv-h">Tiles, tables and rule rows</h2>')
    S(
        '<div class="tb-kpis">'
        + "".join(
            f'<div class="tb-kpi {c}"><div class="tb-kpi__value">{v}</div><div class="tb-kpi__label">{lab}</div></div>'
            for c, v, lab in [
                ("tb-kpi--danger", 12, "errors"),
                ("tb-kpi--warning", 132, "warnings"),
                ("", 6, "info"),
                ("tb-kpi--success", 52, "rules passed"),
            ]
        )
        + "</div>"
    )
    S(
        '<div class="tb-kpis" style="margin-top: 10px">'
        + "".join(
            f'<div class="tb-kpi tb-kpi--count"><div class="tb-kpi__top"><span class="tb-kpi__value">{v}</span>{i(n, "tb-entity", k) if k else i(n, "tb-subtle")}</div><div class="tb-kpi__label">{lab}</div></div>'
            for v, n, k, lab in [
                (1, "ws_model", "model", "semantic model"),
                (7, "table", "table", "tables"),
                (62, "column", "column", "data columns"),
                (32, "measure", "measure", "measures"),
                (5, "relationship", None, "relationships"),
                (13, "v_column", "visual", "data visuals"),
            ]
        )
        + "</div>"
    )
    S(
        '<div class="tb-kpis" style="margin-top: 10px"><div class="tb-kpi tb-kpi--alarm"><div class="tb-kpi__value">2</div><div class="tb-kpi__label">Secrets</div></div>'
        '<div class="tb-kpi"><div class="tb-kpi__value">2</div><div class="tb-kpi__label">Typed rows</div></div>'
        '<div class="tb-kpi"><div class="tb-kpi__value">1</div><div class="tb-kpi__label">Picked values</div></div></div>'
    )
    S(
        '<div class="tb-table-wrap" style="margin-top: 14px"><table class="tb-table"><thead><tr><th class="tb-table__title" scope="col">Secrets <span>2</span></th><th scope="col">Where</th><th scope="col">File</th><th scope="col">Found</th></tr></thead><tbody>'
        f'<tr><td>Password</td><td><span style="display:inline-flex;align-items:center;gap:6px">{i("query", "tb-icon--s tb-entity", "query")}query WarehouseConnection</span></td><td class="tb-path">Shop.SemanticModel/definition/expressions.tmdl:1</td><td class="tb-secret">hu*****</td></tr>'
        f'<tr><td>Key in an address</td><td><span style="display:inline-flex;align-items:center;gap:6px">{i("query", "tb-icon--s tb-entity", "query")}query of table Rates</span></td><td class="tb-path">Shop.SemanticModel/definition/tables/Rates.tmdl:20</td><td class="tb-secret">kJ*****</td></tr>'
        "</tbody></table></div>"
    )
    S(
        '<div class="tb-table-wrap" style="margin-top: 14px"><table class="tb-table"><thead><tr><th class="tb-table__title" scope="col">Semantic models</th><th class="tb-num" scope="col">Tables</th><th class="tb-num" scope="col">Data columns</th><th class="tb-num" scope="col">Measures</th></tr></thead>'
        '<tbody><tr><td>Store Sales Sample</td><td class="tb-num">7</td><td class="tb-num">62</td><td class="tb-num">32</td></tr></tbody></table></div>'
    )
    S(
        f'<div class="tb-rule" style="margin-top: 14px"><div class="tb-rule__head">{i("ui_chev", "tb-icon--s tb-chev")}<span class="tb-badge tb-badge--danger tb-badge--severity">Error</span>'
        '<span class="tb-rule__name">Column references should be fully qualified</span><span class="tb-rule__count">12</span><a href="#data" class="tb-ui-s">How to fix</a></div>'
        "<div class=\"tb-rule__body\">Write column references as 'Table'[Column] so they can't be confused with measures.</div></div>"
    )
    S("</section>")

    # Website
    S(
        '<section class="pv-sec" id="site"><h2 class="pv-h">Website</h2><p class="pv-p">The parts of trailsbi.com, at reduced size where they are wide.</p>'
    )
    S(
        '<nav class="tb-topnav" aria-label="Main"><a class="tb-topnav__logo" href="#site" aria-label="TrailsBI home"><svg viewBox="0 0 509 125" role="img" aria-label="TrailsBI"><use href="#tb-logo"/></svg></a>'
        '<span class="tb-topnav__links"><a href="#site" aria-current="page">Scan</a><a href="#site">Lineage</a><a href="#site">Diff</a><a href="#site">Docs</a><a href="#site">Articles</a></span>'
        '<span class="tb-topnav__gap"></span><a href="#site">GitHub</a><a class="tb-btn tb-btn--primary tb-btn--nav" href="#site">Install</a></nav>'
    )
    S(
        f'<div style="padding: 36px 8px 8px; text-align: center"><span class="tb-eyebrow">{i("ui_search")}TrailsBI Scan</span>'
        '<h3 class="tb-display-m" style="margin: 14px auto 0; max-width: 560px">Find passwords, keys and typed data before you share a project.</h3>'
        '<p class="tb-lead" style="margin: 14px auto 0; max-width: 520px; font-size: 17px">Scan looks through every file of a Power BI project and writes a report for a security check.</p>'
        '<div class="pv-row" style="justify-content: center; margin-top: 22px"><span class="tb-code"><span class="tb-code__prompt">$</span>trailsbi scan "D:\\Reports\\Shop"</span>'
        '<a class="tb-btn tb-btn--lg" href="#site">Read the docs</a></div></div>'
    )
    S('<div class="pv-grid" style="align-items: stretch">')
    S(
        f'<div class="tb-card" style="width: 300px"><div class="tb-card__inset"><button type="button" class="tb-node tb-node--compact tb-entity--measure">{i("measure", "tb-entity")}<span class="tb-node__name">Total Sales Var</span></button></div>'
        '<div class="tb-card__body"><h3 class="tb-card__title">Lineage</h3><p class="tb-card__text">Where every number comes from, and what is built on it.</p></div></div>'
    )
    S(
        '<div class="tb-card tb-card--plain" style="width: 280px"><span class="tb-card__label">GitHub Issues</span><h3 class="tb-card__title">Ideas and feature requests</h3>'
        '<p class="tb-card__text" style="margin: 0">Ideas go to GitHub Issues with the feature request form.</p><a class="tb-card__link" href="#site">Suggest a feature →</a></div>'
    )
    S("</div>")
    S(
        '<div class="tb-callout tb-callout--l" style="margin: 12px 0">A small project that shows the problem is the most useful thing you can send.</div>'
    )
    S(
        '<div class="tb-callout tb-callout--l tb-callout--warning" style="margin: 12px 0">Security problems go through private vulnerability reporting, never a public issue.</div>'
    )
    S(
        '<div class="tb-band" style="margin: 16px 0"><div><h2>Bring the Power BI task you dread.</h2><p>Half an hour with the TrailsBI team.</p></div>'
        '<div class="pv-row" style="margin: 0"><a class="tb-btn tb-btn--primary" href="#site">Book 30 minutes</a><a class="tb-btn" href="#site">Become a design partner</a></div></div>'
    )
    S(
        '<div class="pv-docs"><nav class="tb-docnav" aria-label="Docs" style="position: static">'
        f'<label class="tb-search tb-search--s">{i("ui_search")}<input type="search" aria-label="Search docs" placeholder="Search docs"><kbd class="tb-kbd">/</kbd></label>'
        '<div><div class="tb-docnav__group">Get started</div><div class="tb-docnav__links"><a class="tb-docnav__item" href="#site">Installation</a><a class="tb-docnav__item" href="#site" aria-current="page">Your first report</a></div></div>'
        '<div><div class="tb-docnav__group">Lineage</div><div class="tb-docnav__links"><a class="tb-docnav__item" href="#site">Lineage view</a><a class="tb-docnav__item" href="#site">Model view</a></div></div></nav>'
        '<article class="tb-prose"><div class="tb-crumbs">Docs / Get started</div><h1>Your first report</h1><p>You need a Power BI report saved as a project, and TrailsBI <a href="#site">installed</a>.</p>'
        "<h2>1. Save the report as a project</h2><p>In Power BI Desktop: <strong>File &gt; Save as &gt; Power BI project (.pbip)</strong>. If you only have a <code>.pbix</code> file, save it this way.</p>"
        f'<div class="tb-codeblock-wrap"><pre class="tb-codeblock">trailsbi lineage "D:\\Reports\\Sales\\Sales.pbip" --open</pre><button class="tb-codeblock__copy" type="button" aria-label="Copy">{i("ui_copy", "tb-icon--s")}</button></div>'
        '<div class="tb-table-wrap tb-table-wrap--doc" style="margin-top: 18px"><table class="tb-table tb-table--doc"><thead><tr><th scope="col">View</th><th scope="col">What it answers</th></tr></thead>'
        '<tbody><tr><td><a href="#site">Lineage</a></td><td>Where a number comes from, and everything that is built on it</td></tr><tr><td><a href="#site">Health</a></td><td>What to fix</td></tr></tbody></table></div></article></div>'
    )
    S(
        '<footer class="tb-footer" style="margin-top: 20px"><div class="tb-footer__inner" style="padding: 28px 0"><div class="tb-footer__col"><svg class="tb-footer__logo" viewBox="0 0 509 125" role="img" aria-label="TrailsBI"><use href="#tb-logo"/></svg><span style="font-weight: 400; color: var(--tb-text-subtle)">TrailsBI 2.0 · Apache License 2.0</span></div>'
        '<div class="tb-footer__cols"><div class="tb-footer__col"><span>Product</span><a href="#site">Scan</a><a href="#site">Lineage</a><a href="#site">Diff</a></div>'
        '<div class="tb-footer__col"><span>Learn</span><a href="#site">Docs</a><a href="#site">Articles</a></div></div></div></footer>'
    )
    S("</section>")

    # Shell
    S(
        '<section class="pv-sec" id="shell"><h2 class="pv-h">App shell</h2><p class="pv-p">App bar, sidebar and the floating content panel, shown at 60%. The scroll areas use the thin scrollbar.</p>'
        '<div class="pv-shellbox"><div class="tb-shell pv-shell">'
        '<header class="tb-appbar"><span class="tb-appbar__brand"><svg viewBox="0 0 509 125" role="img" aria-label="TrailsBI"><use href="#tb-logo"/></svg>'
        '<span class="tb-appbar__product">Lineage</span></span><span class="tb-appbar__project">Store Sales</span>'
        f'<span class="tb-appbar__end"><span class="tb-appbar__meta">Generated 26 Dec 2026, 04:43</span><button class="tb-btn tb-btn--quiet" type="button">{i("ui_sun")}Light · Colour</button></span></header>'
        '<aside class="tb-sidebar"><nav class="tb-nav" aria-label="Views">'
        f'<a class="tb-nav__item" href="#shell">{i("nav_lineage")}Lineage</a><a class="tb-nav__item" href="#shell">{i("nav_model")}Model</a>'
        f'<a class="tb-nav__item" href="#shell">{i("nav_report")}Reports</a>'
        f'<a class="tb-nav__item" href="#shell" aria-current="page">{i("nav_health")}Health<span class="tb-badge tb-badge--danger">12</span></a>'
        f'<a class="tb-nav__item" href="#shell"><span class="tb-nav__dot"></span>{i("nav_ai")}AI readiness<span class="tb-nav__aside">67%</span></a></nav>'
        f'<span class="tb-sidebar__spacer"></span><a class="tb-nav__item tb-nav__item--s" href="#shell">{i("nav_summary")}Summary</a></aside>'
        '<main class="tb-main"><div class="tb-page-header"><h1>Health</h1>'
        f'<label class="tb-search">{i("ui_search")}<input type="search" aria-label="Search" placeholder="Search rules, models, tables, columns and measures"><kbd class="tb-kbd">/</kbd></label><span style="width: 1px"></span></div>'
        f'<div class="tb-toolbar"><span class="tb-toolbar__gap"></span><button class="tb-btn" type="button">View options{i("ui_chev", "tb-icon--s tb-chev")}</button>'
        '<div class="tb-segment" role="group"><button type="button" aria-pressed="true">By rule</button><button type="button" aria-pressed="false">By item</button></div></div>'
        '<div class="tb-view"><div class="tb-content"><div class="tb-content__inner"><div class="tb-kpis">'
        + "".join(
            f'<div class="tb-kpi {c}"><div class="tb-kpi__value">{v}</div><div class="tb-kpi__label">{lab}</div></div>'
            for c, v, lab in [
                ("tb-kpi--danger", 12, "errors"),
                ("tb-kpi--warning", 132, "warnings"),
                ("", 6, "info"),
                ("tb-kpi--success", 52, "rules passed"),
            ]
        )
        + '</div><div style="height: 480px"></div></div></div></div></main></div></div></section>'
    )
    return "\n".join(out)


PREVIEW_CSS = """
body{margin:0}
.pv{min-height:100vh;padding:28px clamp(16px,3vw,40px) 64px;background:var(--tb-surface-ground)}
.pv-top{max-width:1500px;margin:0 auto 20px;display:flex;flex-wrap:wrap;align-items:flex-end;gap:16px 28px}
.pv-top h1{font:800 clamp(30px,4vw,46px)/1.05 var(--tb-font-display);letter-spacing:-.03em;color:var(--tb-text-emphasis);margin:0}
.pv-top p{margin:8px 0 0;max-width:720px;font-size:15px;line-height:1.5;color:var(--tb-text)}
.pv-top .tb-segment{margin-left:auto}
.pv-nav{max-width:1500px;margin:0 auto 18px;display:flex;flex-wrap:wrap;gap:6px}
.pv-nav a{font-size:13px;padding:4px 10px;border-radius:999px;background:var(--tb-surface);border:1px solid var(--tb-border);color:var(--tb-text);text-decoration:none}
.pv-nav a:hover{color:var(--tb-text-emphasis);border-color:var(--tb-border-control)}
.pv-cols{max-width:1500px;margin:0 auto;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,640px),1fr));gap:16px}
.pv-panel{border:1px solid var(--tb-border);border-radius:var(--tb-radius-2xl);background:var(--tb-surface);color:var(--tb-text);padding:6px 24px 28px;min-width:0}
.pv-tag{position:sticky;top:0;z-index:5;margin:0 -24px;padding:12px 24px;background:var(--tb-surface);border-bottom:1px solid var(--tb-border-subtle);border-radius:16px 16px 0 0;font:600 13px var(--tb-font-sans);color:var(--tb-text-emphasis)}
.pv-sec{padding:22px 0 6px;border-bottom:1px solid var(--tb-border-subtle);scroll-margin-top:60px}
.pv-sec:last-child{border-bottom:0}
.pv-h{margin:0 0 12px;font:700 20px/1.2 var(--tb-font-display);letter-spacing:-.02em;color:var(--tb-text-emphasis)}
.pv-h3{margin:16px 0 8px;font-size:13px;font-weight:600;color:var(--tb-text-subtle)}
.pv-p{margin:-4px 0 14px;font-size:13px;color:var(--tb-text-subtle)}
.pv-swatches{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:8px}
.pv-sw{display:grid;grid-template-columns:36px minmax(0,1fr);grid-template-rows:auto auto;column-gap:10px;align-items:center;padding:6px;border-radius:10px;border:1px solid var(--tb-border-subtle)}
.pv-chip{grid-row:1/3;width:36px;height:36px;border-radius:8px;box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--tb-text-emphasis) 12%,transparent)}
.pv-sw__name{font-size:12.5px;font-weight:500;color:var(--tb-text-emphasis);overflow-wrap:anywhere}
.pv-sw__val{font:11px var(--tb-font-mono);color:var(--tb-text-subtle);overflow-wrap:anywhere}
.pv-type{display:flex;flex-direction:column;gap:12px}
.pv-trow{display:grid;grid-template-columns:120px minmax(0,1fr);gap:14px;align-items:baseline}
.pv-tmeta{display:flex;flex-direction:column;font-size:12px;color:var(--tb-text-subtle)} .pv-tmeta b{color:var(--tb-text-emphasis);font-weight:600}
.pv-shrink{zoom:.6}
.pv-scale{display:flex;flex-direction:column;gap:6px}
.pv-srow{display:grid;grid-template-columns:76px auto 1fr;align-items:center;gap:10px} .pv-srow code{font:11.5px var(--tb-font-mono);color:var(--tb-text-subtle)}
.pv-bar{height:10px;border-radius:3px;background:var(--tb-accent)}
.pv-radii,.pv-shadows{display:flex;flex-wrap:wrap;gap:14px;margin-top:18px}
.pv-rad{display:flex;flex-direction:column;align-items:center;gap:4px} .pv-rad span:first-child{width:56px;height:56px;border:1.5px solid var(--tb-border-control);background:var(--tb-surface-subtle)}
.pv-rad code,.pv-shadow code{font:11px var(--tb-font-mono);color:var(--tb-text-subtle)}
.pv-shadow{width:150px;height:64px;display:flex;align-items:flex-end;padding:8px;border-radius:12px;background:var(--tb-surface);border:1px solid var(--tb-border-subtle)}
.pv-ents{display:flex;flex-wrap:wrap;gap:8px}
.pv-ent{display:inline-flex;align-items:center;gap:8px;padding:6px 10px;border:1px solid var(--tb-border);border-radius:8px;font-size:13px;color:var(--tb-text-emphasis)}
.pv-icons{margin-top:14px;display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:6px}
.pv-ic{display:flex;flex-direction:column;align-items:center;gap:6px;padding:10px 4px;border-radius:8px;color:var(--tb-text-emphasis)} .pv-ic:hover{background:var(--tb-surface-subtle)}
.pv-ic .tb-icon{width:20px;height:20px} .pv-ic code{font:10.5px var(--tb-font-mono);color:var(--tb-text-subtle);overflow-wrap:anywhere;text-align:center}
.pv-row{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin:12px 0}
.pv-col{display:flex;flex-direction:column;gap:10px;margin:12px 0}
.pv-grid{display:flex;flex-wrap:wrap;gap:16px 18px;margin:10px 0}
.pv-grid figure{margin:0;display:flex;flex-direction:column;gap:6px}
.pv-grid figcaption{font-size:11px;font-weight:600;color:var(--tb-text-subtle)}
.pv-docs{display:grid;grid-template-columns:200px minmax(0,1fr);gap:28px;margin-top:16px}.pv-docs .tb-prose h1{font-size:32px}
@media (max-width:760px){.pv-docs{grid-template-columns:1fr}}
.pv-edges{width:100%;max-width:520px;height:auto;margin-top:10px}
.pv-edges text{font:12.5px var(--tb-font-sans);fill:var(--tb-text)}
.pv-shellbox{height:400px;overflow:hidden;border:1px solid var(--tb-border);border-radius:14px}
.pv-shell{transform:scale(.6);transform-origin:0 0;height:666px!important;width:166.667%}
[data-icons="mono"] .pv-mono-hint::before{content:"mono · "}
@media (max-width:600px){.pv-trow{grid-template-columns:1fr;gap:2px}.pv-shell{transform:scale(.45);width:222.2%;height:888px!important}.pv-shellbox{height:400px}}
"""

PREVIEW_JS = r"""
{
  const root = document.documentElement;
  const fill = () => document.querySelectorAll('[data-var]').forEach(el => {
    el.textContent = getComputedStyle(el).getPropertyValue(el.dataset.var).trim();
  });
  const btns = document.querySelectorAll('#pv-icons button');
  const set = mode => {
    if (mode === 'mono') root.setAttribute('data-icons', 'mono'); else root.removeAttribute('data-icons');
    btns.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.mode === mode)));
    fill();
    try { localStorage.setItem('tb-ds-icons', mode); } catch (e) {}
  };
  btns.forEach(b => b.addEventListener('click', () => set(b.dataset.mode)));
  let saved = 'colour';
  try { saved = localStorage.getItem('tb-ds-icons') || 'colour'; } catch (e) {}
  set(saved);
  document.querySelectorAll('.pv-panel a[href^="#"], .pv-panel form').forEach(a => a.addEventListener('click', e => e.preventDefault()));
}
"""


def preview(t, css, svg, icon_names, font_css=""):
    body = demo(t, icon_names)
    sections = [
        ("colour", "Colour"),
        ("type", "Type"),
        ("shape", "Space and radius"),
        ("icons", "Icons"),
        ("controls", "Buttons"),
        ("badges", "Badges"),
        ("inputs", "Search and menus"),
        ("cards", "Cards and rows"),
        ("pane", "Details pane"),
        ("map", "Map"),
        ("data", "Tiles and tables"),
        ("site", "Website"),
        ("shell", "App shell"),
    ]
    nav = "".join(f'<a href="#{a}">{b}</a>' for a, b in sections)
    # ids must be unique: the light panel keeps them, the dark one drops them.
    dark = re.sub(r' id="[a-z]+"', "", body)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TrailsBI 2.0 design system</title>
<meta name="claude:search" content="The TrailsBI 2.0 design system in code: every colour, type style, spacing step, radius, shadow and icon, and the base parts of the tool and website (buttons, switches, badges, search, menus, cards, rows, details pane, tiles, tables and the app shell), shown in the light and dark themes side by side, with a Colour and Mono icon switch. A component library and style guide page.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
{font_css}
{css}
{PREVIEW_CSS}
</style>
</head>
<body class="tb-root">
{svg}
<div class="pv">
<div class="pv-top"><div><h1>TrailsBI 2.0 design system</h1>
<p>One style file for the 2.0 tool and trailsbi.com. Every token and base part below comes from <code>trailsbi.css</code>, drawn in both themes. Hover a colour to see what it is for.</p></div>
<div class="tb-segment" role="group" aria-label="Icons" id="pv-icons"><button type="button" data-mode="colour" aria-pressed="true">Colour icons</button><button type="button" data-mode="mono" aria-pressed="false">Mono icons</button></div></div>
<nav class="pv-nav" aria-label="Sections">{nav}</nav>
<div class="pv-cols">
<div class="pv-panel tb-root" data-theme="light"><div class="pv-tag">Light</div>
{body}
</div>
<div class="pv-panel tb-root" data-theme="dark"><div class="pv-tag">Dark</div>
{dark}
</div>
</div>
</div>
<script>{PREVIEW_JS}</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tool", help="a checkout of trailsbi/trailsbi, for its icons and logo")
    a = ap.parse_args()
    t = json.loads((SRC / "tokens.json").read_text(encoding="utf-8"))
    DIST.mkdir(exist_ok=True)
    tokens = css_tokens(t)
    comps = (SRC / "components.css").read_text(encoding="utf-8")
    (DIST / "trailsbi-tokens.css").write_text(tokens, encoding="utf-8")
    full = tokens + "\n" + comps
    (DIST / "trailsbi.css").write_text(full, encoding="utf-8")
    (DIST / "tool-bridge.css").write_text(
        (SRC / "tool-bridge.css").read_text(encoding="utf-8"), encoding="utf-8"
    )
    print(f"assets/trailsbi.css  {len(full.encode()):,} bytes")
    inline = fonts()
    print(f"assets/trailsbi-fonts-inline.css  {len(inline.encode()):,} bytes")
    if a.tool:
        svg, names = sprite(a.tool)
        (DIST / "icons.svg").write_text(svg, encoding="utf-8")
        page = preview(t, full, svg, names, inline)
        (HERE / "preview.html").write_text(page, encoding="utf-8")
        print(f"assets/icons.svg     {len(names)} icons + logo")
        print(f"preview.html       {len(page.encode()):,} bytes")
        # The tool's page inlines these from its package (render.styles()); a test checks they match.
        ds = Path(a.tool) / "src" / "trailsbi" / "web" / "ds"
        if ds.parent.is_dir():
            ds.mkdir(exist_ok=True)
            for name in ("trailsbi.css", "trailsbi-fonts-inline.css", "tool-bridge.css"):
                (ds / name).write_bytes((DIST / name).read_bytes())
            (ds / "OFL.txt").write_bytes((SRC / "fonts" / "OFL.txt").read_bytes())
            print(f"copied into {ds}")


if __name__ == "__main__":
    main()
