# SPDX-License-Identifier: Apache-2.0
"""Each page says which TrailsBI component made it: Lineage, Scan or Diff."""

from __future__ import annotations

import datetime as dt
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
    assert re.search(r'<span class="component">Lineage</span>', html)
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


@pytest.mark.parametrize("command, short", [("lineage", "Lineage"), ("diff", "Diff"), ("scan", "Scan")])
def test_every_page_opens_with_the_logo_a_divider_their_name_then_the_title(
    fixtures, tmp_path, capsys, command, short
):
    # As on trailsbi.com, one header for all three (the user, 7 Dec 2026): "[TrailsBI logo] | Scan", the
    # page's title next to it, and when it was made at the right end.
    html = _page(fixtures, tmp_path, command)
    head = re.search(r"<header>(.*?)</header>", html, re.S).group(1)
    lockup = re.search(
        r'<svg class="logo"[^>]*aria-label="TrailsBI">.*?</svg>(?:<svg class="logo-mark".*?</svg>)?(?:</a>)?'
        rf'<span class="bar" aria-hidden="true"></span><span class="component">{short}</span><h1[^>]*>',
        head,
        re.S,
    )
    assert lockup, "the header is not the logo, a divider, the component's name and the title"
    # The version is in About, not in the header (the user, 8 Dec 2026).
    meta = re.search(r'<p (?:id="meta" )?class="meta"><span[^>]*>([^<]*)</span></p>', head)
    assert meta, "no line saying when the page was made"
    assert VERSION not in head, "the version is still in the header"
    if command != "lineage":  # Lineage's page fills the date in from its data
        assert re.fullmatch(r"Generated on \d{4}-\d\d-\d\d \d\d:\d\d", meta.group(1)), meta.group(1)
    assert head.index('class="meta"') > head.index("<h1"), "the date and version come after the title"


def test_lineage_says_when_it_was_made_like_the_others():
    js = (Path(trailsbi.__file__).parent / "web" / "js" / "01-header.js").read_text(encoding="utf-8")
    assert '$("metaGen").textContent = "Generated on " + D.meta.generated;' in js


def _rule(css: str, selector: str, prop: str) -> float:
    m = re.search(rf"(?:^|[}}\s]){re.escape(selector)}\{{[^}}]*?{prop}:([\d.]+)px", css)
    assert m, f"no {prop} for {selector}"
    return float(m.group(1))


def test_the_name_is_the_size_of_the_logos_trailsbi_on_every_page():
    # The name's capitals as tall as the wordmark's: 58% of the logo's height (brand.LOGO_VB), at the reports'
    # font (Segoe UI, capitals 0.7em). The same sizes on all three pages.
    from trailsbi import pages

    lineage = (Path(trailsbi.__file__).parent / "web" / "styles.css").read_text(encoding="utf-8")
    shared = pages._STYLES
    for css, logo, name in ((lineage, ".brand .logo", ".brand .component"), (shared, ".logo", ".component")):
        h, size = _rule(css, logo, "height"), _rule(css, name, "font-size")
        assert h == 24, f"{logo} is {h}px, not 24px"
        assert abs(size * 0.7 - h * 72.7 / 125) <= 0.4, (
            f"{name} at {size}px does not match the logo's TrailsBI"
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


def test_lineage_keeps_the_theme_and_about_buttons_at_the_bottom_of_the_rail(fixtures, tmp_path, capsys):
    # The user, 8 Dec 2026: the light/dark switch above About, at the bottom of the left rail.
    html = _page(fixtures, tmp_path, "lineage")
    head = re.search(r"<header>(.*?)</header>", html, re.S).group(1)
    rail = re.search(r'<nav class="rail"[^>]*>(.*?)</nav>', html, re.S).group(1)
    assert 'id="themeBtn"' not in head and 'id="aboutBtn"' not in head
    end = re.search(r'<div class="rail-end">(.*?)</div>\s*$', rail, re.S)
    assert end, "the buttons are not at the end of the rail"
    assert end.group(1).index('id="themeBtn"') < end.group(1).index('id="aboutBtn"')
    js = (Path(trailsbi.__file__).parent / "web" / "js" / "01-header.js").read_text(encoding="utf-8")
    assert 'querySelectorAll(".rail button")' not in js, "the theme and About buttons would switch tabs"


def test_the_date_and_version_add_no_height_to_the_header():
    # The user, 8 Dec 2026: the two rows were taller than the rest of the header. They fit in the 24px logo's
    # row, give or take the line's own spacing: two lines of at most 27px together.
    from trailsbi import pages

    lineage = (Path(trailsbi.__file__).parent / "web" / "styles.css").read_text(encoding="utf-8")
    for css, sel in ((lineage, "#meta"), (pages._STYLES, ".meta")):
        m = re.search(
            rf"(?:^|[}}\s]){re.escape(sel)}\{{[^}}]*?font-size:([\d.]+)px;line-height:([\d.]+)", css
        )
        assert m, f"no font-size and line-height for {sel}"
        assert 2 * float(m.group(1)) * float(m.group(2)) <= 27, f"{sel} is taller than the header's row"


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
    head = re.search(r"<header>(.*?)</header>", html, re.S).group(1)
    assert re.search(rf'<button class="hbtn"[^>]*popovertarget="about"[^>]*aria-label="About {name}"', head)
    about = re.search(r'<div id="about" popover[^>]*>(.*?)</div>\s*</main>', html, re.S)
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


def test_on_a_phone_the_title_gets_its_own_line_and_is_not_cut_off():
    # The user, 8 Dec 2026: on a narrow screen "Impact of Store Sales" was cut off next to the name.
    from trailsbi import pages

    phone = re.search(
        r"@media screen and \(max-width:640px\)\{(.*?)\n@media print", pages._STYLES, re.S
    ).group(1)
    assert re.search(r"\.lockup\{[^}]*flex-wrap:wrap", phone), "the title cannot go under the name"
    h1 = re.search(r"\.lockup h1\{([^}]*)\}", phone)
    assert h1 and "flex-basis:100%" in h1.group(1) and "white-space:normal" in h1.group(1), (
        "the title is still cut off"
    )
    # The About button stays in the top row, at the right (the user, 8 Dec 2026); the date goes under.
    assert re.search(r"header\{[^}]*display:grid", phone), "the header is not a grid on a phone"
    assert re.search(r"\.hbtn\{[^}]*grid-column:2;grid-row:1", phone), "About is not top right"
    assert re.search(r"\.meta\{[^}]*grid-row:2", phone), "the date is not under the name"
