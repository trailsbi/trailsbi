# SPDX-License-Identifier: Apache-2.0
"""What the outside review of diff's page found."""

from __future__ import annotations

import copy
import json
import re
import shutil
from pathlib import Path

from test_diff import MODEL, PAGES, Compare, build, edited, model, swap, visual
from test_diff_command import TOTAL, go, home, said, shop, two  # noqa: F401
from test_diff_page import L, Reader
from trailsbi.cli import read
from trailsbi.impact import impact
from trailsbi.impact_page import page
from trailsbi.impact_text import markdown, terminal
from trailsbi.pages import kind_icon

S = "tables/Sales.tmdl"
ONE_GONE = swap((S, TOTAL, ""))


def workspace(root, n=3, first=None, pages=None, same=False):
    """n projects with a model and a report each, called Shop1, Shop2 and so on."""
    for i in range(1, n + 1):
        d = root / f"P{i}"
        build(d, files=first if first and i == 1 else MODEL, pages=pages or PAGES)
        name = "Shop" if same else f"Shop{i}"
        for f in [*d.rglob(".platform"), *d.rglob("definition.pbir")]:
            text = f.read_text().replace('"Shop"', f'"{name}"').replace("Shop.Sem", f"{name}.Sem")
            f.write_text(text.replace("11111111-aaaa", f"{i}1111111-aaaa"), encoding="utf-8")
        for kind in ("Report", "SemanticModel"):
            (d / f"Shop.{kind}").rename(d / f"{name}.{kind}")
        for f in d.glob("*.pbip"):
            f.unlink()
    return root


def compare(old, new):
    return impact(read([str(old)], None)[0], read([str(new)], None)[0], L, L)


def texts(doc):
    return [Reader(page(doc)).all, terminal(doc), markdown(doc).replace("`", "")]


def stale(report_pages=PAGES):
    pages = copy.deepcopy(report_pages)
    field = visual(pages, "two", "a")["visual"]["query"]["queryState"]["Values"]["projections"][0]["field"]
    next(iter(field.values()))["Property"] = "Gone"
    return pages


# ---------------------------------------------------------------- 1 to 3: which model or report


def test_a_workspace_says_where_its_only_change_is(tmp_path):
    doc = compare(workspace(tmp_path / "a"), workspace(tmp_path / "b", first=ONE_GONE))
    for text in texts(doc):
        assert re.search(r"Removing measure Total in Sales \(model Shop1 ?\) breaks:", text), text
        assert re.search(r"Page Overview in report Shop1 ?:", text), text
    assert "Total in Sales (model Shop1 )" in Reader(page(doc)).of("Health and readiness")


def test_models_with_one_name_are_told_apart_by_their_path(tmp_path):
    doc = compare(workspace(tmp_path / "a", same=True), workspace(tmp_path / "b", first=ONE_GONE, same=True))
    for text in texts(doc):
        assert re.search(r"Removing measure Total in Sales \(model P1/Shop.SemanticModel ?\)", text), text
        assert re.search(r"Page Overview in report P1/Shop.Report ?:", text), text


def test_one_project_says_neither(tmp_path):
    doc = Compare(tmp_path, None, model((S, TOTAL, ""))).doc
    for text in texts(doc):
        assert "(model" not in text and "in report" not in text.replace("in 1 report", "")


def test_two_folders_whose_items_are_called_differently_are_one_project(tmp_path):
    a, b = build(tmp_path / "a"), workspace(tmp_path / "b", n=1, first=ONE_GONE)
    doc = compare(a, b / "P1")
    assert len(doc["items"]) == 2
    assert "(model" not in terminal(doc) and "in report" not in terminal(doc).replace("in 1 report", "")


def test_what_could_not_be_read_names_its_report(tmp_path):
    a, b = workspace(tmp_path / "a"), workspace(tmp_path / "b")
    path = "definition/pages/one/visuals/a/visual.json"
    (b / "P2/Shop2.Report" / path).write_text("{")
    for text in texts(compare(a, b)):
        assert re.search(rf"Shop2 ?: {path} ?\(new\)", text), text


def test_a_whole_report_that_could_not_be_read_is_named(tmp_path):
    doc = Compare(tmp_path).doc
    doc["incomplete"] = [{"side": "old", "item": None, "path": "", "name": "Margins"}]
    for text in texts(doc):
        assert re.search(r"Margins ?\(old\)", text), text


def test_already_broken_names_the_report(tmp_path):
    doc = compare(workspace(tmp_path / "a", pages=stale()), workspace(tmp_path / "b", pages=stale()))
    for text in texts(doc):
        for n in (1, 2, 3):
            assert re.search(rf"on page Detail in report Shop{n} ?: measure Sales\[Gone\]", text), text


def test_fixed_names_the_report(tmp_path):
    doc = compare(workspace(tmp_path / "a", pages=stale()), workspace(tmp_path / "b"))
    assert "in report Shop2" in Reader(page(doc)).of("Fixed by this change")


# ---------------------------------------------------------------- 4: what is cut


def big(root, files=MODEL, n=30):
    build(root, files=files)
    at = root / "Shop.Report/definition/pages/one/visuals"
    for i in range(n):
        shutil.copytree(at / "a", at / f"x{i}")
        f = at / f"x{i}" / "visual.json"
        j = json.loads(f.read_text(encoding="utf-8"))
        j["name"] = f"x{i}"
        f.write_text(json.dumps(j).replace("'Sales by kind'", f"'Chart {i}'"), encoding="utf-8")
    return root


def test_the_page_names_every_broken_visual(tmp_path):
    doc = compare(big(tmp_path / "a"), big(tmp_path / "b", ONE_GONE))
    broken = Reader(page(doc)).of("Broken by this change")
    assert all(re.search(rf"\bChart {i}\b", broken) for i in range(30)) and "more" not in broken
    assert "more" in terminal(doc) and "more" in markdown(doc)


def test_the_page_names_everything_that_was_not_checked(tmp_path):
    doc = Compare(tmp_path).doc
    doc["checked"] = {"reports": [f"R{i}" for i in range(40)], "notChecked": [f"N{i}." for i in range(40)]}
    doc["notes"] = [f"T{i}." for i in range(40)]
    text = Reader(page(doc)).of("What this report checked")
    assert all(f"{x}39" in text for x in "RNT") and "more" not in text
    assert "R39" not in terminal(doc) and "N39" not in terminal(doc)


def test_the_page_shows_every_picked_value(tmp_path):
    doc = Compare(tmp_path, None, model((S, "[Total] * 2", "[Total] * 3"))).doc
    doc["changes"][0]["details"] = [
        {"property": "filters", "values": [{"field": "F", "old": ["a"], "new": [f"v{i}" for i in range(9)]}]}
    ]
    assert "v8" in Reader(page(doc)).all and "v8" not in terminal(doc)


# ---------------------------------------------------------------- 5, 7, 8, 9


def test_names_in_other_directions_keep_their_place(tmp_path):
    assert "b.n{unicode-bidi:isolate" in page(Compare(tmp_path).doc)


def test_pages_with_one_name_are_two_lines(tmp_path):
    def rename(root):
        for f in root.rglob("page.json"):
            f.write_text(json.dumps({**json.loads(f.read_text()), "displayName": "Overview"}))

    doc = Compare(tmp_path, {"_after": rename}, {**model((S, TOTAL, "")), "_after": rename}).doc
    assert len([ln for ln in terminal(doc).splitlines() if "Page Overview: " in ln]) == 2
    assert page(doc).count('<li>Page <b class="n">' + kind_icon("page") + "Overview</b>: ") == 2


def test_a_default_name_that_is_taken_gets_a_number(home, two):  # noqa: F811
    for _ in range(3):
        go("diff", *two)
    names = sorted(p.name for p in Path().iterdir())
    assert len(names) == 3 and all(n.endswith(".html") for n in names)
    assert any(" (2).html" in n for n in names)


def test_two_formats_get_the_same_number(home, two):  # noqa: F811
    for _ in range(2):
        go("diff", *two, "--md", "--json")
    stems = [p.stem for p in Path().iterdir()]
    assert len(stems) == 4 and sorted(map(stems.count, set(stems))) == [2, 2]


# ---------------------------------------------------------------- 12: which visuals


def test_the_page_says_which_visuals_may_change(tmp_path):
    doc = Compare(tmp_path, None, model((S, "[Total] * 2", "[Total] * 3"))).doc
    (c,) = doc["changes"]
    assert c["effect"] == "numbers" and set(c["touches"]) == set(doc["visuals"])
    text = page(doc)
    # On one line under the change, as the Diff board has it (26 Dec 2026).
    assert '<details class="visuals" open><summary>Visuals:</summary> <span class="vlist">page ' in text
    assert "Visuals: page Overview : Doubled" in Reader(text).of("What changed")


def test_a_removed_visual_has_its_name(tmp_path):
    pages = copy.deepcopy(PAGES)
    del pages["one"][1]["a"]
    doc = Compare(tmp_path, None, {"pages": pages}).doc
    assert {x for c in doc["changes"] for x in c["touches"]} == set(doc["visuals"])
    assert all(v["name"] and v["page"] for v in doc["visuals"].values())


def test_what_breaks_is_listed_once(tmp_path):
    doc = Compare(tmp_path, None, model((S, TOTAL, ""))).doc
    assert doc["changes"][0]["touches"] and "<summary>Visuals" not in page(doc)


def test_many_visuals_are_cut(tmp_path):
    files = swap((S, "SUM(Sales[Amount])", "1 + SUM(Sales[Amount])"))
    doc = compare(big(tmp_path / "a", n=250), big(tmp_path / "b", files, n=250))
    text = page(doc)
    assert text.count("<summary>Visuals") >= 1 and "more visuals" in Reader(text).all


# ---------------------------------------------------------------- 13, 14


def test_fixed_findings_are_not_lost_behind_new_ones(tmp_path):
    doc = Compare(tmp_path).doc
    f = {"label": "x", "table": "", "severity": "info", "rule": "r", "item": None, "object": None}
    doc["findings"] = {
        "new": [{**f, "name": "N"} for _ in range(1100)],
        "fixed": [{**f, "name": "Was mended"} for _ in range(3)],
    }
    assert Reader(page(doc)).of("Health and readiness").count("Fixed Was mended") == 3
    assert "100 more" in Reader(page(doc)).all
    assert markdown(doc).count("Fixed: Was mended") == 3


def test_numbers_are_there_once(tmp_path):
    assert 'class="tile"' not in page(Compare(tmp_path).doc)


# ---------------------------------------------------------------- 10: what the tests didn't notice


def test_the_whole_page(tmp_path):
    """Two causes, long lists, findings on both sides, both labels and the colors."""
    doc = Compare(tmp_path, None, model((S, TOTAL, ""), (S, "measure Unused = 7", "measure Spare = 7"))).doc
    doc["old"], doc["new"] = {"kind": "folder", "label": "The old"}, {"kind": "folder", "label": "The new"}
    second = {**doc["changes"][-1], "id": "second", "change": "removed"}
    second["old"] = {**doc["changes"][0]["old"], "name": "Second cause"}
    second["new"] = None
    doc["changes"].append(second)
    doc["broken"] += [{**doc["broken"][0], "cause": "second", "in": "dax", "kind": "measure", "name": f"B{i}"} for i in range(25)]  # fmt: skip
    f = {"label": "x", "table": "", "severity": "info", "rule": "r", "item": None, "object": None}
    doc["findings"] = {"new": [{**f, "name": "A"}], "fixed": [{**f, "name": "B"}]}
    doc["incomplete"] = [{"side": "old", "item": None, "path": "a.tmdl", "name": ""}]
    text = page(doc)
    got = Reader(text)
    assert '<dl class="sides"><dt>Before</dt><dd>The old</dd><dt>After</dt><dd>The new</dd></dl>' in text
    broken = got.of("Broken by this change")
    assert "Removing measure Total" in broken and "Removing measure Second cause" in broken
    assert "B24" in broken and "more" not in broken
    health = got.of("Health and readiness")
    assert "New A: x" in health and "Fixed B: x" in health
    assert got.of("Could not be read") == "1 a.tmdl (old)"  # the count, then the file
    assert '<td class="effect bad">Breaks' in text


def test_colors_of_effects(tmp_path):
    for i, (edit, cls) in enumerate(
        (
            ((S, "[Total] * 2", "[Total] * 3"), '<td class="effect warn">1 visual may'),
            (("roles/R.tmdl", "West", "East"), '<td class="effect warn">Changes row-level'),
            ((S, "formatString: 0", "formatString: 0.00"), '<td class="effect ">'),
        )
    ):
        assert cls in page(Compare(tmp_path / str(i), None, model(edit)).doc)


def test_code_is_open_so_that_it_prints(tmp_path):
    # The code is shown as it is, with nothing to open, as the Diff board has it (26 Dec 2026).
    doc = Compare(tmp_path, None, model((S, "[Total] * 2", "[Total] * 3"))).doc
    text = page(doc)
    assert '<pre class="code"><span class="del">' in text and "<summary>Code" not in text


def test_a_list_ends_and_says_so(tmp_path):
    doc = Compare(tmp_path).doc
    doc["alreadyBroken"] = [
        {"object": f"o{i}", "kind": "measure", "name": f"M{i}", "table": "T", "page": None, "report": None}
        for i in range(1003)
    ]
    still = Reader(page(doc)).of("Already broken before")
    assert "M999 " in still and "M1000" not in still and "3 more" in still


def test_phone_styles_put_cells_under_each_other(tmp_path):
    text = page(Compare(tmp_path, {"pages": edited(lambda p: None)}).doc)
    phone = text[text.index("@media screen and (max-width:640px)") :].split("@media print")[0]
    assert "table,tbody,tr,td{display:block}" in phone
    # each table keeps its heading, "What changed 5", as board VH21; the column names go
    assert "thead th{display:none} thead th.tb-table__title{display:block" in phone


# ---------------------------------------------------------------- what a second round of breaks showed


def test_how_many_visuals_are_listed(tmp_path):
    files = swap((S, "SUM(Sales[Amount])", "1 + SUM(Sales[Amount])"))
    doc = compare(big(tmp_path / "a", n=250), big(tmp_path / "b", files, n=250))
    (c,) = doc["changes"]
    visuals = page(doc).split("<summary>Visuals:</summary>")[1].split("</details>")[0]
    assert f" · {len(c['touches']) - 200} more visuals</span>" in visuals
    assert visuals.count('<b class="n">') == 200 + visuals.count("page <b")


def test_a_visual_that_changed_is_not_listed_under_itself(tmp_path):
    pages = edited(lambda p: visual(p, "one", "a")["position"].update(x=9))
    doc = Compare(tmp_path, None, {"pages": pages}).doc
    assert doc["changes"][0]["touches"] and "<summary>Visuals" not in page(doc)


def test_what_was_removed_names_its_model_when_the_ids_differ(tmp_path):
    a, b = workspace(tmp_path / "a"), workspace(tmp_path / "b", first=ONE_GONE)
    for f in b.rglob(".platform"):
        f.write_text(f.read_text().replace("-aaaa-", "-bbbb-"))
    doc = compare(a, b)
    (gone,) = [c for c in doc["changes"] if c["change"] == "removed"]
    assert gone["old"]["item"]["id"] not in {i["id"] for i in doc["items"]}
    assert "Removing measure Total in Sales (model Shop1) breaks:" in terminal(doc)


def test_a_broken_measure_names_its_model(tmp_path):
    files = swap((S, "measure Unused = 7", "measure Unused = [Nowhere]"))
    doc = compare(workspace(tmp_path / "a", first=files), workspace(tmp_path / "b", first=files))
    assert "Measure Unused in Sales (model Shop1): " in terminal(doc)


def test_unread_reports_with_one_name_are_told_apart(tmp_path):
    a, b = workspace(tmp_path / "a", same=True), workspace(tmp_path / "b", same=True)
    (b / "P2/Shop.Report/definition/pages/one/visuals/a/visual.json").write_text("{")
    assert "P2/Shop.Report: definition/pages/one/visuals/a/visual.json (new)" in terminal(compare(a, b))


def test_a_broken_visual_is_listed_with_its_page_only(tmp_path):
    text = terminal(Compare(tmp_path, None, model((S, TOTAL, ""))).doc)
    assert "shows it" not in text.split("What changed")[0]


def test_one_of_two_formats_is_not_replaced(home, two):  # noqa: F811
    go("diff", *two, "--json")
    (first,) = Path().iterdir()
    first.write_text('{"format": "trailsbi-impact"}')
    go("diff", *two, "--md", "--json")
    assert first.read_text() == '{"format": "trailsbi-impact"}' and len(list(Path().iterdir())) == 3


def test_scan_s_tiles(home, shop):  # noqa: F811
    go("scan", shop, "-o", "a.html")
    tile = '<div class="tb-kpi{}"><p class="tb-kpi__value">{}</p><p class="tb-kpi__label">Secrets'
    assert tile.format("", 0) in Path("a.html").read_text("utf-8")
    f = shop / "Shop.SemanticModel/definition/expressions.tmdl"
    f.write_text('expression Password = "hunter2hunter2" meta [IsParameterQuery=true]\n')
    go("scan", shop, "-o", "a.html")
    assert tile.format(" tb-kpi--alarm", 1) in Path("a.html").read_text("utf-8")
