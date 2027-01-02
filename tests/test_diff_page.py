# SPDX-License-Identifier: Apache-2.0
"""The page that trailsbi diff writes, and the design partner link."""

from __future__ import annotations

import copy
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from test_diff import MODEL, PAGES, Compare, build, edited, model, swap, visual
from test_diff_command import TOTAL, go, home, said, shop, two  # noqa: F401
from test_review_diff import BAD, ws
from trailsbi.impact import impact
from trailsbi.impact_page import LIMIT, page
from trailsbi.impact_text import terminal

PARTNERS = "https://trailsbi.com/design-partners/"
ABOUT_LINKS = {"https://trailsbi.com", "https://github.com/trailsbi"}
S = "tables/Sales.tmdl"
L = {"kind": "folder", "label": "x"}


@pytest.fixture
def compare(tmp_path):
    n = iter(range(99))
    return lambda old=None, new=None: Compare(tmp_path / str(next(n)), old, new).doc


class Reader(HTMLParser):
    """The page's text by section, its tags and its attributes."""

    VOID = {"meta", "link", "br", "path", "circle", "input"}

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.tags, self.attrs, self.open, self.text, self.section = [], [], [], {}, ""
        self.feed(text)
        self.close()
        assert self.open == [], self.open

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs += [(tag, k, v) for k, v in attrs]
        if tag not in self.VOID:
            self.open.append(tag)
        # A part is named by its heading, or by the first header cell of its table (the 2.0 boards).
        if tag == "h2" or (tag == "th" and ("class", "tb-table__title") in attrs):
            self.section = "?"

    def handle_startendtag(self, tag, attrs):
        self.tags.append(tag)

    def handle_endtag(self, tag):
        assert self.open and self.open[-1] == tag, (tag, self.open)
        self.open.pop()

    def handle_data(self, data):
        if self.section == "?":
            self.section = data.strip()
        elif "style" not in self.open:
            self.text[self.section] = self.text.get(self.section, "") + data + " "

    @property
    def all(self):
        return " ".join(" ".join(f"{k} {v}" for k, v in self.text.items()).split())

    def of(self, section):
        return " ".join(self.text[section].split())


BROKEN = model((S, TOTAL, ""), (S, "measure Unused = 7", "measure Spare = 7"))


# ---------------------------------------------------------------- what is on it


def test_the_page_says_what_the_terminal_says(compare):
    got = Reader(page(compare(None, BROKEN)))
    for text in (
        "4 visuals and 2 measures break",
        "2 changes: 1 removed, 1 renamed",
        "4 visuals touched, on 2 pages in 1 report",
        "old",
        "new",
    ):
        assert text in got.all
    broken = got.of("Broken by this change")
    assert "Removing measure Total in Sales breaks:" in broken
    assert "Measure Double in Sales refers to it" in broken
    assert "Page Overview : By month , Doubled , Sales by kind" in broken
    changed = got.of("What changed")
    assert "Removed measure Total in Sales Breaks 2 measures and 4 visuals" in changed
    assert "Renamed measure Unused to Spare in Sales" in changed
    assert "Reports read: Shop" in got.of("What this report checked")
    assert "Whether numbers are right" in got.of("What this report checked")


def test_every_line_of_the_terminal_is_on_the_page(compare):
    pages = edited(lambda p: visual(p, "one", "a")["position"].update(x=9))
    doc = compare(None, {"files": swap((S, "[Total] * 2", "[Total] * 3")), "pages": pages})
    words = re.sub(r"\W+", "", Reader(page(doc)).all)
    for ln in terminal(doc).splitlines()[3:]:
        for part in ln.split(": "):
            assert re.sub(r"\W+", "", part) in words, ln


def test_code_before_and_after(compare):
    text = page(compare(None, model((S, "[Total] * 2", "[Total] * 3"))))
    assert (
        '<span class="del">- [Total] * 2</span>' in text and '<span class="ins">+ [Total] * 3</span>' in text
    )
    assert Reader(text).tags.count("details") == 1  # the visuals; the code is shown with nothing to open


def test_what_changed_without_code_has_nothing_to_open(compare):
    doc = compare(None, model((S, "formatString: 0", "formatString: 0.00")))
    assert Reader(page(doc)).tags.count("pre") == 0
    assert "format 0 to 0.00" in Reader(page(doc)).of("What changed")


def test_already_broken_and_fixed(tmp_path):
    pages = copy.deepcopy(PAGES)
    field = visual(pages, "two", "a")["visual"]["query"]["queryState"]["Values"]["projections"][0]["field"]
    next(iter(field.values()))["Property"] = "Gone"
    gone = {"pages": pages}
    fixed = Reader(page(Compare(tmp_path / "x", gone, None).doc))
    assert "Gone" in fixed.of("Fixed by this change")
    still = Reader(page(Compare(tmp_path / "y", gone, gone).doc))
    assert "Gone" in still.of("Already broken before") and "isn't there" in still.all


def test_health_findings(compare):
    doc = compare(None, model((S, "measure Unused = 7", "measure Spare = 7\n\n\tmeasure Other = 8")))
    assert doc["findings"]["new"]
    assert Reader(page(doc)).of("Health and readiness").startswith("New ")


def test_no_changes(compare):
    got = Reader(page(compare()))
    assert (
        "No changes" in got.all and "What changed" not in got.text and "Broken by this change" not in got.text
    )


def test_incomplete(compare):
    def spoil(root):
        (root / "Shop.Report/definition/pages/one/visuals/a/visual.json").write_text("{")

    got = Reader(page(compare(None, {"_after": spoil})))
    assert "Incomplete" in got.all and "visuals/a/visual.json" in got.of("Could not be read")


def test_a_run_is_named(compare):
    doc = compare()
    doc["old"] = {
        "kind": "run",
        "label": "run 3",
        "number": 3,
        "names": ["live"],
        "when": "01 Dec 2026 10:00",
    }
    assert 'run 3 "live", 01 Dec 2026 10:00' in Reader(page(doc)).all


def test_a_workspace_says_where_each_change_is(tmp_path):
    doc = impact(ws(tmp_path / "a", 5), ws(tmp_path / "b", 6), L, L)
    assert "measure Goal in Sales (model A )" in Reader(page(doc)).of("What changed")


@pytest.mark.parametrize(
    "edit, level",
    [
        ((S, TOTAL, ""), "bad"),
        (("roles/R.tmdl", "West", "East"), "warn"),
        ((S, "[Total] * 2", "[Total] * 3"), "warn"),
        ((S, "formatString: 0", "formatString: 0.00"), "ok"),
    ],
)
def test_the_headline_s_color_says_how_bad_it_is(compare, edit, level):
    assert f'<p class="headline {level}">' in page(compare(None, model(edit)))


def test_an_incomplete_comparison_is_never_fine(compare):
    doc = compare()
    doc["incomplete"] = [{"side": "new", "item": None, "path": "x", "name": ""}]
    assert '<p class="headline warn">' in page(doc)


def test_very_long_lists_end(compare):
    n = LIMIT + 5
    body = "".join(f"\tmeasure M{i} = {{}}{i}\n\t\tlineageTag: x{i}\n\n" for i in range(n))
    files = [{**MODEL, "tables/Many.tmdl": "table Many\n\tlineageTag: tt\n\n" + body.format(*[x] * n)} for x in ("", "1 + ")]  # fmt: skip
    text = page(compare({"files": files[0]}, {"files": files[1]}))
    assert (
        "5 more" in Reader(text).of("What changed")
        and text[text.index("</style>") :].count("<tr>") == LIMIT + 2
    )  # the rows, not the CSS comments


# ---------------------------------------------------------------- what is safe about it


def test_it_stands_alone(compare):
    got = Reader(page(compare(None, BROKEN)))
    assert not {"script", "img", "iframe", "form", "object", "embed"} & set(got.tags)
    assert not any(k.startswith("on") or k == "src" for _t, k, _v in got.attrs)
    # The design partner line, and About's links (the one header, 8 Dec 2026).
    assert {v for t, k, v in got.attrs if t == "a" and k == "href"} == {PARTNERS, *ABOUT_LINKS}
    policy = next(v for t, k, v in got.attrs if k == "content" and "default-src" in v)
    assert policy.startswith("default-src 'none'") and "script-src" not in policy


NAMES = [
    BAD,
    "</title><script>alert(1)</script>",
    f"a\x1b[31m{chr(0x202E)}b",
    '" onmouseover="x',
    "&lt;b&gt;",
    "\x02a\x03",
]


@pytest.mark.parametrize("name", NAMES)
def test_no_name_turns_into_markup(compare, name):
    doc = compare(None, BROKEN)
    for c in doc["changes"]:
        for me in (c["old"], c["new"]):
            if me:
                me["name"] = me["parentName"] = name
        c["details"] = [{"property": name, "old": name, "new": "x"}, {"property": "expression", "old": name, "new": "y"}]  # fmt: skip
    for b in (*doc["broken"], *doc["alreadyBroken"]):
        b["name"] = b["page"] = b["table"] = b["report"] = name
    doc["notes"], doc["project"] = [name], name
    doc["old"]["label"] = doc["new"]["label"] = name
    doc["checked"] = {"reports": [name], "notChecked": [name]}
    doc["incomplete"] = [{"side": "new", "item": None, "path": name, "name": name}]
    doc["findings"]["new"] = [
        {
            "name": "Unused measure",
            "label": name,
            "table": name,
            "severity": "error",
            "rule": "x",
            "item": None,
        }
    ]
    got = Reader(page(doc))
    plain = Reader(page(compare(None, BROKEN)))
    assert set(got.tags) <= set(plain.tags) | {"details", "summary", "pre", "span", "ul", "li"}
    assert not any(k.startswith("on") for _t, k, _v in got.attrs)
    assert not set("\x00\x02\x03\x1b" + chr(0x202E)) & set(page(doc))


def test_no_local_path_is_on_it(home, tmp_path):  # noqa: F811
    a, b = build(tmp_path / "Secret place" / "Shop"), build(tmp_path / "Secret place" / "Copy", **BROKEN)
    go("diff", a, b, "-o", "a.html")
    text = Path("a.html").read_text(encoding="utf-8")
    assert "Secret place" not in text and tmp_path.name not in text


# ---------------------------------------------------------------- the command


def test_diff_writes_a_page(home, two, said):  # noqa: F811
    go("diff", *two)
    (f,) = Path().iterdir()
    assert re.fullmatch(r"TrailsBI Diff - Shop - \d{4}-\d\d-\d\d \d\d-\d\d\.html", f.name)
    assert f.read_text(encoding="utf-8").startswith("<!DOCTYPE html>") and f"Wrote {f.resolve()}" in said()


@pytest.mark.parametrize(
    "flags, files",
    [
        (["-o", "a.html"], {"a.html"}),
        (["-o", "a"], {"a.html"}),
        (["-o", "a.md"], {"a.md"}),
        (["--md"], {"md"}),
        (["--json", "-o", "a"], {"a.json"}),
        (["-o", "impact.txt"], {"impact.txt.html"}),
    ],
)
def test_which_files_it_writes(home, two, flags, files):  # noqa: F811
    go("diff", *two, *flags)
    assert {p.name if len(files & {"md"}) == 0 else p.suffix[1:] for p in Path().iterdir()} == files


def test_it_opens_the_page(home, two, monkeypatch):  # noqa: F811
    opened = []
    monkeypatch.setattr("webbrowser.open", opened.append)
    go("diff", *two, "--open", "-o", "a.html")
    assert opened == [Path("a.html").resolve().as_uri()]


def test_an_earlier_page_is_replaced_and_no_other(home, two):  # noqa: F811
    for _ in range(2):
        go("diff", *two, "-o", "a.html")
    go("scan", two[0], "-o", "scan.html")
    go(two[0], "-o", "page.html", "--no-save")
    Path("mine.html").write_text("<title>Impact of the new prices</title>", encoding="utf-8")
    for name in ("scan.html", "page.html", "mine.html"):
        before = Path(name).read_bytes()
        go("diff", *two, "-o", name, code=2)
        assert Path(name).read_bytes() == before


def test_nothing_is_written_when_nothing_changed_since_the_run(home, shop, said):  # noqa: F811
    go(shop, "-o", str(home.parent / "p.html"))
    go("diff", shop)
    assert "Nothing changed since run 1" in said() and list(Path().iterdir()) == []


def test_the_page_is_not_part_of_a_snapshot(home, two):  # noqa: F811
    from trailsbi.cli import read

    go("diff", *two, "-o", str(two[0] / "Shop.Report" / "a.html"))
    item = next(i for i in read([str(two[0])], None)[0]["items"] if i["kind"] == "report")
    assert "a.html" not in item["files"]


# ---------------------------------------------------------------- the design partner link


def test_the_about_dialog_has_the_link():
    from trailsbi.render import page_template

    text = page_template()
    about = text[text.index('<dialog id="about"') : text.index("</dialog>")]
    # About's links as board SC04 (2 Jan 2027); the line at a page's end keeps "design partner"
    assert (
        f'<a href="{PARTNERS}" target="_blank" rel="noopener noreferrer">Become a Design Partner</a>' in about
    )


def test_the_diff_page_ends_with_the_link(compare):
    text = page(compare())
    assert (
        f'<a href="{PARTNERS}" target="_blank" rel="noopener noreferrer">Become a design partner</a>' in text
    )
    assert text.index(PARTNERS) > text.index("What this report checked")


def test_scan_s_page_ends_with_the_link_and_has_no_other(home, shop):  # noqa: F811
    # As on Diff's page: one line at the end asking teams to become design partners (3 Dec 2026).
    go("scan", shop, "-o", "a.html")
    text = Path("a.html").read_text(encoding="utf-8")
    assert (
        '<p class="note">Does your team check projects before they are shared? '
        f'<a href="{PARTNERS}" target="_blank" rel="noopener noreferrer">Become a design partner</a></p>'
    ) in text
    links = set(re.findall(r'href="(https://[^"]*)"', text))
    assert links == {PARTNERS, *ABOUT_LINKS}, "a link other than the design partner one and About's"
    assert re.search(r"Become a design partner</a></p>\s*</div></div></main>", text), (
        "the link is not the page's last line"
    )


def test_on_a_phone_the_cells_of_a_row_are_under_each_other(home, two):  # noqa: F811
    go("diff", *two, "-o", "a.html")
    go("scan", two[0], "-o", "b.html")
    for name in ("a.html", "b.html"):
        text = Path(name).read_text(encoding="utf-8")
        assert "@media screen and (max-width:640px)" in text and 'name="viewport"' in text
        body = text.split("</style>")[-1]  # the design system's comments draw a table too
        assert len(re.findall(r"<table[ >]", body)) == body.count("<thead>") == body.count("<tbody>")
