# SPDX-License-Identifier: Apache-2.0
"""Each page says which TrailsBI component made it: Lineage, Scan or Diff."""

from __future__ import annotations

import datetime as dt
import os
import re
from pathlib import Path

import pytest

import trailsbi
from test_review_snapshot import files_of, project
from trailsbi.brand import VERSION
from trailsbi.cli import default_file_name, main


def _write(tmp_path, *args):
    out = tmp_path / "out.html"
    assert main([*args, "-o", str(out)]) == 0
    return out.read_text(encoding="utf-8")


def test_lineage_page_names_its_component(fixtures, tmp_path, capsys):
    html = _write(tmp_path, str(fixtures / "Shop"))
    assert "<title>out \N{EN DASH} TrailsBI Lineage</title>" in html
    assert re.search(r'<span class="tb-appbar__product component">Lineage</span>', html)
    assert f"TrailsBI Lineage {VERSION}" in html
    assert "Trails for Power BI" not in html


@pytest.mark.parametrize("command, name", [("diff", "TrailsBI Diff"), ("scan", "TrailsBI Scan")])
def test_diff_and_scan_pages_name_theirs(fixtures, tmp_path, capsys, command, name):
    shop = str(fixtures / "Shop")
    html = _write(tmp_path, command, shop, *([shop] if command == "diff" else []))
    assert re.search(rf"<title>[^<]* \N{{EN DASH}} {name}</title>", html)
    assert f"{name} {VERSION}" in html
    assert "Trails for Power BI" not in html


def _page(fixtures, tmp_path, command):
    shop = str(fixtures / "Shop")
    args = {"lineage": [shop], "diff": ["diff", shop, shop], "scan": ["scan", shop]}[command]
    return _write(tmp_path, *args)


def _bar(html: str) -> str:
    body = html[html.index("<body") :]  # the design system's comments in <style> show the markup too
    return re.search(r'<header class="tb-appbar">(.*?)</header>', body, re.S).group(1)


@pytest.mark.parametrize("command, short", [("lineage", "Lineage"), ("diff", "Diff"), ("scan", "Scan")])
def test_every_page_opens_with_the_app_bar(fixtures, tmp_path, capsys, command, short):
    # One app bar on all three pages, as the 2.0 tool boards draw it (26 Dec 2026): the logo and the tool's
    # name, the project, then at the right when it was made, Appearance and About. Lineage's Appearance is in
    # Settings since 30 Dec (the design system's Settings), so its bar ends with the date and About.
    html = _page(fixtures, tmp_path, command)
    bar = _bar(html)
    brand = re.search(
        r'<div class="tb-appbar__brand">(?:<a [^>]*>)?<svg class="logo"[^>]*aria-label="TrailsBI">.*?</svg>'
        rf'(?:<svg class="logo-mark".*?</svg>)?(?:</a>)?<span class="tb-appbar__product component">{short}</span></div>'
        r'\s*<h1 class="tb-appbar__project" title="[^"]*">',
        bar,
        re.S,
    )
    assert brand, "the bar is not the logo, the tool's name and the project"
    end = bar[bar.index('class="tb-appbar__end"') :]
    assert bar.index("<h1") < bar.index('class="tb-appbar__end"')
    if command == "lineage":
        assert "Appearance" not in end
        assert end.index('class="tb-appbar__meta"') < end.index('aria-label="About TrailsBI')
    else:
        assert (
            end.index('class="tb-appbar__meta"')
            < end.index("Appearance")
            < end.index('aria-label="About TrailsBI')
        )
    assert VERSION not in bar, "the version is in About, not in the bar (the user, 8 Dec 2026)"
    if command != "lineage":  # Lineage's page fills the date in from its data
        meta = re.search(r'<span class="tb-appbar__meta">([^<]*)</span>', end).group(1)
        assert re.fullmatch(r"Generated \d{1,2} [A-Z][a-z]{2} \d{4}, \d\d:\d\d", meta), meta


def test_lineage_says_when_it_was_made_like_the_others():
    from trailsbi.pages import when_made

    js = (Path(trailsbi.__file__).parent / "web" / "js" / "01-header.js").read_text(encoding="utf-8")
    assert '$("metaGen").textContent = "Generated " + shownDate(D.meta.generated);' in js
    assert when_made(dt.datetime(2026, 12, 6, 4, 43)) == "6 Dec 2026, 04:43"


def test_every_page_lets_inter_load():
    # Inter is inside the page (the user, 26 Dec 2026), so the policy that keeps the page from loading anything
    # must still let a font come from the page itself, and only from there.
    from trailsbi import pages, render

    for name, head in (("Lineage", render.page_template()[:600]), ("Diff and Scan", pages._POLICY)):
        policy = head[head.index("default-src") :]
        assert "font-src data:;" in policy, f"{name}: Inter is refused"
        assert "default-src 'none'" in policy
    assert '@font-face{\n  font-family: "Inter"' in render.styles()
    assert "url(http" not in render.styles() and "@import" not in render.styles()


def test_the_package_carries_the_design_system_as_built():
    from trailsbi import render

    web = Path(render.__file__).parent / "web" / "ds"
    # The design system is its own repository (trailsbi/trailsbi-design-system). Next to this checkout,
    # or where TRAILSBI_DESIGN_SYSTEM points, its built files must match the copies the package ships.
    built = Path(
        os.environ.get("TRAILSBI_DESIGN_SYSTEM")
        or Path(__file__).resolve().parents[2] / "trailsbi-design-system"
    )
    assert (web / "OFL.txt").read_text(encoding="utf-8").startswith("Copyright"), (
        "Inter's licence is not shipped"
    )
    if not (built / "assets").is_dir():  # no checkout of the design system here
        return
    for name in ("trailsbi.css", "trailsbi-fonts-inline.css", "tool-bridge.css"):
        assert (web / name).read_bytes() == (built / "assets" / name).read_bytes(), (
            f"web/ds/{name} differs from the design system's assets/{name}: run its build.py --tool again"
        )


def test_default_file_name():
    assert (
        default_file_name("Shop", dt.datetime(2026, 12, 2, 9, 5))
        == "TrailsBI Lineage - Shop - 2026-12-02 09-05.html"
    )


def test_version(capsys):
    for args in (["--version"], ["lineage", "--version"]):
        with pytest.raises(SystemExit):
            main(args)
        assert capsys.readouterr().out.strip() == f"TrailsBI {VERSION}"


@pytest.mark.parametrize("title", ["Shop \N{EN DASH} Trails for Power BI", "Shop \N{EN DASH} TrailsBI Lineage",
                                   "Impact of A \N{EN DASH} TrailsBI Diff", "Scan of A \N{EN DASH} TrailsBI Scan"])  # fmt: skip
def test_own_pages_are_skipped_old_and_new(tmp_path, title):
    root = project(tmp_path / "S")
    page = root / "S.SemanticModel" / "page.html"
    page.write_text(
        f"<!DOCTYPE html>\n<html><head><title>{title}</title></head><body>Ann</body></html>\n",
        encoding="utf-8",
    )
    assert "page.html" not in files_of(root, "semanticModel")


def test_lineage_has_about_in_the_bar_and_settings_under_summary(fixtures, tmp_path, capsys):
    # The 2.0 tool boards (26 Dec 2026): About in the app bar; the views down the sidebar, with Summary at its
    # foot. Settings (30 Dec) sits under Summary, and its own nav waits in the sidebar until it opens.
    html = _page(fixtures, tmp_path, "lineage")
    bar = _bar(html)
    body = html[html.index("<body") :]
    side = body[body.index('<aside class="tb-sidebar rail">') : body.index("</aside>")]
    assert 'id="aboutBtn"' in bar and 'id="aboutBtn"' not in side
    assert 'id="themeBtn"' not in html and 'id="appearPop"' not in html
    tabs = re.findall(r'data-tab="(\w+)"', side)
    assert tabs == ["ws", "graph", "model", "report", "health", "ai", "sum"]
    assert side.index("tb-sidebar__spacer") < side.index('data-tab="sum"') < side.index('id="setOpen"')
    assert side.index('id="setOpen"') < side.index('id="setNav" aria-label="Settings" hidden')
    nav = side[side.index('id="setNav"') :]
    assert re.findall(r'data-set="(\w+)"', nav) == [
        "overview",
        "appearance",
        "rows",
        "lineage",
        "model",
        "reports",
    ]
    js = (Path(trailsbi.__file__).parent / "web" / "js" / "01-header.js").read_text(encoding="utf-8")
    assert 'querySelectorAll(".rail button")' not in js, "buttons that are not views would switch tabs"


def test_appearance_picks_the_theme_and_the_icons_and_remembers_both(fixtures, tmp_path, capsys):
    # Settings > Appearance (the Settings boards, 30 Dec): Theme is System, Light or Dark, and Icons is Color
    # or Mono, each a preview with a radio under it. The choices are kept as before.
    html = _page(fixtures, tmp_path, "lineage")
    body = html[html.index("<body") :]
    page = body[body.index('data-page="appearance"') : body.index('data-page="rows"')]
    assert re.findall(r'name="setTheme" value="(\w+)"', page) == ["system", "light", "dark"]
    assert re.findall(r'name="setIcons" value="(\w+)"', page) == ["colour", "mono"]
    for words in ("Theme", "System", "Light", "Dark", "Icons", "Color", "Mono"):
        assert words in re.sub(r"<[^>]+>", " ", page), f"Appearance has no {words}"
    js = (Path(trailsbi.__file__).parent / "web" / "js" / "01-header.js").read_text(encoding="utf-8")
    assert '"trailsbi.theme"' in js and '"trailsbi.icons"' in js
    assert 'setAttribute("data-icons", "mono")' in js
    settings = (Path(trailsbi.__file__).parent / "web" / "js" / "22-settings.js").read_text(encoding="utf-8")
    assert 'setTheme(r.value === "system" ? null : r.value, true)' in settings


@pytest.mark.parametrize("command", ["diff", "scan"])
def test_diff_and_scan_switch_appearance_without_a_script(fixtures, tmp_path, capsys, command):
    # They run no script: the choices are radio buttons, and :has() puts the chosen theme's tokens on the page.
    from trailsbi import pages

    html = _page(fixtures, tmp_path, command)
    assert "<script" not in html
    assert re.search(
        r'<button class="tb-btn tb-btn--quiet appear-btn" type="button" popovertarget="appear"', _bar(html)
    )
    for radio in ("tbThemeLight", "tbThemeDark", "tbIconsColour", "tbIconsMono"):
        assert f'id="{radio}"' in html
    css = pages._appearance_css()
    dark = re.search(r":root:has\(#tbThemeDark:checked\)\{([^}]*)\}", css).group(1)
    assert "--tb-surface:" in dark and "--paper:" in dark, "Dark does not set the 2.0 and the older colours"
    assert re.search(
        r":root:has\(#tbIconsMono:checked\)\{[^}]*--tb-entity-measure: var\(--tb-text-subtle\)", css
    )


def test_folding_sections_open_with_a_small_grey_chevron_not_the_browsers_triangle():
    # The user, 8 Dec 2026: the black triangles looked broken; a subtle chevron instead, on every page.
    from trailsbi import pages

    lineage = (Path(trailsbi.__file__).parent / "web" / "styles.css").read_text(encoding="utf-8")
    for name, css in (("Lineage", lineage), ("Diff and Scan", pages._STYLES)):
        assert re.search(r"(?:^|[}\s])summary\{[^}]*list-style:none", css), (
            f"{name}: the browser's triangle is still drawn"
        )
        assert "summary::-webkit-details-marker{display:none}" in css, (
            f"{name}: Safari's triangle is still drawn"
        )
        chevron = re.search(r"(?:^|[}\s])summary::before\{([^}]*)\}", css)
        assert chevron and "var(--faint)" in chevron.group(1) and "rotate(-45deg)" in chevron.group(1), name
        assert re.search(r"details\[open\]>summary::before\{[^}]*rotate\(45deg\)", css), (
            f"{name}: it does not turn when open"
        )


@pytest.mark.parametrize("command, name", [("diff", "TrailsBI Diff"), ("scan", "TrailsBI Scan")])
def test_diff_and_scan_have_an_about_like_lineage(fixtures, tmp_path, capsys, command, name):
    # The user, 8 Dec 2026: the version moved out of the header into an About, as on the Lineage page. The
    # pages run no script, so it is a popover the button opens.
    html = _page(fixtures, tmp_path, command)
    head = _bar(html)
    assert re.search(
        rf'<button class="tb-btn tb-btn--icon"[^>]*popovertarget="about"[^>]*aria-label="About {name}"', head
    )
    about = re.search(r'<div id="about" popover[^>]*>(.*?)</div>\s*<div id="appear"', html, re.S)
    assert about, "no About"
    text = re.sub(r"<[^>]+>", " ", about.group(1))
    for words in (
        "Version",
        f"{name} {VERSION}",
        "Generated",
        "Licence",
        "Apache License 2.0",
        "Your data",
        "Nothing is uploaded",
        "Sharing",
        "Trademarks",
        "Power BI is a trademark of Microsoft",
        "trailsbi.com",
    ):
        assert words in text, f"About does not say {words!r}"
    assert 'popovertargetaction="hide"' in about.group(1), "About cannot be closed"


def test_on_a_phone_the_bar_gives_up_the_date_first():
    # The user, 8 Dec 2026: on a narrow screen the title was cut off. In 2.0 the bar keeps one row: the date goes
    # first (it is in About too), then Appearance's words; the title takes the rest and ends in "…".
    from trailsbi import pages, render

    shell = (Path(render.__file__).parent / "web" / "shell.css").read_text(encoding="utf-8")
    # The design system hides the date under 1100px, where the toolbar's switches drop to icons (the user, 28 Dec).
    assert "@media (max-width: 1100px){ .tb-appbar__meta{ display: none } }" in render.design_system()
    assert "#appearLabel{ display: none }" in shell
    # Scan and Diff keep the date down to the phone width, as board N04 (2 Jan 2027).
    assert re.search(
        r"@media screen and \(max-width:600px\)\{\.tb-appbar__meta\{display:none\}\}", pages._STYLES
    )
    assert ".appear-btn .appear-label{display:none}" in pages._STYLES
    project = re.search(r"\.tb-appbar__project\{([^}]*)\}", render.design_system()).group(1)
    assert "text-overflow: ellipsis" in project and "min-width: 0" in project
