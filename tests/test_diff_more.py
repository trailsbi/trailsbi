# SPDX-License-Identifier: Apache-2.0
"""trailsbi diff: the finer points, one test for each thing that would otherwise break unnoticed."""

from __future__ import annotations

import copy
import json

import pytest

from test_diff import (
    MODEL,
    PAGES,
    SID,
    Compare,
    build,
    chart,
    column,
    edited,
    follow,
    level,
    measure,
    model,
    swap,
    text_of,
    visual,
)
from test_ids import by_connection, write_json
from test_snapshot import picked, take, whole
from trailsbi.impact import impact
from trailsbi.impact_text import markdown, terminal

A, B = {"kind": "folder", "label": "a"}, {"kind": "folder", "label": "b"}
UNUSED = ("tables/Sales.tmdl", "measure Unused = 7", "measure Unused = 8")


@pytest.fixture
def compare(tmp_path):
    return lambda old=None, new=None: Compare(tmp_path, old, new)


def test_items_with_one_name_are_paired_by_where_they_are(tmp_path):
    sides = []
    for side, kw in (("old", {}), ("new", model(UNUSED))):
        for folder in ("North", "South"):
            build(tmp_path / side / folder, tags=False, **(kw if folder == "South" else {}))
        sides.append(whole(tmp_path / side))
    doc = impact(*sides, A, B)
    assert [(c["change"], c["new"]["name"]) for c in doc["changes"]] == [("rewritten", "Unused")]
    assert "South" in doc["changes"][0]["new"]["id"]


NAMED = {
    "variations": "\n\t\tvariation V\n\t\t\tdefaultColumn: Sales.{0}\n",
    "alternateOf": "\n\t\talternateOf\n\t\t\tsummarization: sum\n\t\t\tbaseColumn: Sales.{0}\n",
    "relatedColumnDetails": "\n\t\trelatedColumnDetails\n\t\t\tgroupByColumn: {0}\n",
}


@pytest.mark.parametrize("prop", NAMED)
def test_a_rename_followed_in_a_property(compare, prop):
    def side(name):
        files = follow("column", "RegionKey", name, "Sales")["files"] if name != "RegionKey" else dict(MODEL)
        at = "\t\tsourceColumn: Kind\n"
        assert at in files["tables/Sales.tmdl"]
        files["tables/Sales.tmdl"] = files["tables/Sales.tmdl"].replace(at, at + NAMED[prop].format(name))
        return {"files": files}

    got = compare(side("RegionKey"), side("AreaKey"))
    assert got.changes().keys() == {("AreaKey", "column")}


@pytest.mark.parametrize(
    "file, text",
    [
        ("perspectives/P.tmdl", "perspective P\n\n\tperspectiveTable Sales\n\n\t\tperspectiveColumn {0}\n"),
        ("cultures/fr.tmdl", "cultureInfo fr-FR\n\n\ttranslations\n\n\t\tmodel Model\n\n\t\t\ttable Sales\n\n\t\t\t\tcolumn {0}\n\t\t\t\t\tcaption: X\n"),
        ("roles/S.tmdl", "role S\n\n\ttablePermission Sales\n\n\t\tcolumnPermission {0}\n\t\t\tmetadataPermission: none\n"),
    ],
)  # fmt: skip
def test_a_rename_followed_in_an_object_that_lists_names(compare, file, text):
    old = {**MODEL, file: text.format("RegionKey")}
    new = {**follow("column", "RegionKey", "AreaKey", "Sales")["files"], file: text.format("AreaKey")}
    assert compare({"files": old}, {"files": new}).changes().keys() == {("AreaKey", "column")}


@pytest.mark.parametrize("file", ["perspectives/P.tmdl", "roles/S.tmdl"])
def test_a_property_that_names_something_else_is_a_change(compare, file):
    text = {
        "perspectives/P.tmdl": "perspective P\n\n\tperspectiveTable Sales\n\n\t\tperspectiveColumn {0}\n",
        "roles/S.tmdl": "role S\n\n\ttablePermission Sales\n\n\t\tcolumnPermission {0}\n\t\t\tmetadataPermission: none\n",
    }[file]
    got = compare(*({"files": {**MODEL, file: text.format(n)}} for n in ("RegionKey", "Kind")))
    assert len(got.doc["changes"]) == 1


def test_what_a_filter_left_out_is_not_removed(tmp_path):
    rules = tmp_path / "f.json"
    write_json(
        rules,
        {"filter": {"exclude": {"pages": {"*": ["Items"]}, "visuals": {"*": {"Overview": ["Doubled"]}}}}},
    )
    old = take(build(tmp_path / "old"))[0]
    new = take(build(tmp_path / "new"), filter_file=rules)[0]
    assert impact(old, new, A, B)["changes"] == []
    assert impact(new, old, A, B)["changes"] == []


def published(name):
    return by_connection(f"Data Source=powerbi://api.powerbi.com/v1.0/myorg/WS;Initial Catalog={name}")


def test_a_report_on_another_model_is_one_change(compare):
    got = compare(new={"ref_": published("Other")})
    assert got.changes() == {("Shop", "report"): ("changed", "numbers")}


def test_a_report_whose_published_model_was_renamed_is_one_change(tmp_path):
    import shutil

    sides = []
    for name in ("Old", "New"):
        root = build(tmp_path / name, ref_=published(name))
        shutil.rmtree(root / "Shop.SemanticModel")
        sides.append(take(root)[0])
    doc = impact(*sides, A, B)
    assert doc["changes"] == [] and doc["broken"] == []
    assert any("Shop" in x and "wasn't read" in x for x in doc["checked"]["notChecked"])


def test_a_field_of_a_published_model_that_changed(tmp_path):
    import shutil

    sides = []
    for pages in (PAGES, text_of(PAGES, '"Property": "Double"', '"Property": "Triple"')):
        root = build(tmp_path / str(len(sides)), ref_=published("Finance"), pages=pages)
        shutil.rmtree(root / "Shop.SemanticModel")
        sides.append(take(root)[0])
    (c,) = impact(*sides, A, B)["changes"]
    assert (c["new"]["name"], c["effect"]) == ("Doubled", "numbers")


def test_what_cannot_be_judged_is_in_no_list(tmp_path):
    old, new = take(build(tmp_path / "old"))[0], take(build(tmp_path / "new"))[0]
    m = f"semanticModel:{SID}"
    new["unread"] = [{"item": m, "path": "definition/tables/Region.tmdl"}]
    new["broken"] = [
        {
            "from": f"{m}/measure:m1",
            "in": "dax",
            "missing": {"kind": "column", "table": "Region", "name": "Name"},
        }
    ]
    doc = impact(old, new, A, B)
    assert doc["broken"] == [] and doc["alreadyBroken"] == []


def test_a_model_that_could_not_be_checked_before(tmp_path):
    old, new = take(build(tmp_path / "old"))[0], take(build(tmp_path / "new", pages=text_of(PAGES, '"Property": "Taxed"', '"Property": "Gone"')))[0]  # fmt: skip
    old["unread"] = [{"item": f"semanticModel:{SID}", "path": "definition/tables/Region.tmdl"}]
    doc = impact(old, new, A, B)
    (b,) = doc["alreadyBroken"]
    assert b["name"] == "Taxed" and "couldn't be checked" in b["why"] and doc["broken"] == []


def test_what_was_broken_through_something_else_is_not_broken_again(compare):
    old = swap(
        ("tables/Sales.tmdl", "measure Double = [Total] * 2", "measure Double = [Total] + [Gone] + [Goal]")
    )
    new = {
        **old,
        "tables/Sales.tmdl": old["tables/Sales.tmdl"].replace(
            "\tmeasure Goal = 5\n\t\tlineageTag: m6\n\n", ""
        ),
    }
    got = compare({"files": old}, {"files": new})
    assert ("Double", "dax") in got.broken() and ("Doubled", "via") not in got.broken()
    assert ("Doubled", "via") in got.broken("alreadyBroken")


def test_a_page_filter_s_field_touches_the_page(compare):
    pages = edited(lambda p: p["one"][0].update(filterConfig={"filters": [picked("Sales", "RegionKey")]}))
    new = {**model(("tables/Sales.tmdl", "sourceColumn: RegionKey", "sourceColumn: RK")), "pages": pages}
    got = compare({"pages": pages}, new)
    assert got.touched("RegionKey") == {"Sales by kind", "Doubled", "By month"}


def test_a_page_filter_s_field_that_is_only_renamed_touches_nothing(compare):
    def pages(name):
        return edited(lambda p: p["one"][0].update(filterConfig={"filters": [picked("Sales", name)]}))

    new = {**follow("column", "RegionKey", "AreaKey", "Sales"), "pages": pages("AreaKey")}
    got = compare({"pages": pages("RegionKey")}, new)
    assert got.changes().keys() == {("AreaKey", "column")} and got.touched("AreaKey") == set()


def test_a_report_filter_s_field_touches_the_report(compare):
    settings = {"filterConfig": {"filters": [picked("Sales", "RegionKey")]}}
    new = {
        **model(("tables/Sales.tmdl", "sourceColumn: RegionKey", "sourceColumn: RK")),
        "settings": settings,
    }
    assert len(compare({"settings": settings}, new).touched("RegionKey")) == 7


def test_a_relationship_does_not_touch_a_visual_its_filters_cannot_reach(compare):
    pages = edited(
        lambda p: p["one"][1].update(
            x=chart("v9", "Only dates", Rows=[level("Date", "Calendar", "Month")]),
            y=chart("v10", "Through a slicer", Y=[measure("Sales", "Rate")]),
        )
    )
    edit = ("relationships.tmdl", "toColumn: Date.Day", "toColumn: Date.Day\n\tisActive: false")
    got = compare({"pages": pages}, {**model(edit), "pages": pages})
    assert got.touched("r1") == {"By month"}


def test_a_relationship_touches_what_a_slicer_filters_through_it(compare):
    pages = edited(
        lambda p: p["one"][1].update(
            x=chart("v9", "Months", "slicer", Values=[level("Date", "Calendar", "Month")])
        )
    )
    edit = ("relationships.tmdl", "toColumn: Date.Day", "toColumn: Date.Day\n\tisActive: false")
    got = compare({"pages": pages}, {**model(edit), "pages": pages})
    assert got.touched("r1") == {"By month", "Sales by kind", "Doubled"}


@pytest.mark.parametrize("missing_in", ["old", "new"])
def test_a_rule_one_version_lacks_makes_no_finding_new_or_fixed(tmp_path, missing_in):
    docs = {n: take(build(tmp_path / n))[0] for n in ("old", "new")}
    d, rule = docs[missing_in], "MEASURES_NOT_USED_IN_REPORTS"
    d["rules"] = [r for r in d["rules"] if r["id"] != rule]
    d["findings"] = [f for f in d["findings"] if f["rule"] != rule]
    d["generator"]["version"] = "1.0.0"
    assert impact(docs["old"], docs["new"], A, B)["findings"] == {"new": [], "fixed": []}


@pytest.mark.parametrize("unchecked_in", ["old", "new"])
def test_a_rule_that_could_not_run_makes_no_finding_new_or_fixed(tmp_path, unchecked_in):
    docs = {n: take(build(tmp_path / n))[0] for n in ("old", "new")}
    d, rule = docs[unchecked_in], "MEASURES_NOT_USED_IN_REPORTS"
    d["rules"] = [{**r, "checked": r["checked"] and r["id"] != rule} for r in d["rules"]]
    d["findings"] = [f for f in d["findings"] if f["rule"] != rule]
    assert impact(docs["old"], docs["new"], A, B)["findings"] == {"new": [], "fixed": []}


def test_findings_are_not_compared_when_a_file_could_not_be_read(compare):
    def spoil(root):
        (root / "Shop.Report/definition/pages/two/visuals/a/visual.json").write_text("{", encoding="utf-8")

    got = compare(new={"_after": spoil})
    assert got.doc["findings"] == {"new": [], "fixed": []}
    assert any("findings weren't compared" in n for n in got.doc["notes"])


def test_a_bare_column_name_that_a_measure_takes_over(compare):
    old = swap(
        ("tables/Sales.tmdl", "measure Unused = 7", "measure amount = 7"),
        (
            "tables/Sales.tmdl",
            "\tcolumn Kind\n",
            "\tcolumn Twice = [Amount] * 2\n\t\tlineageTag: c99\n\n\tcolumn Kind\n",
        ),
    )
    # while both are there, DAX takes the measure: nothing to break
    assert compare({"files": old}, {"files": old}).doc["broken"] == []


def test_a_bare_column_s_name_that_becomes_a_measure_s(compare):
    old = swap(
        (
            "tables/Sales.tmdl",
            "\tcolumn Kind\n",
            "\tcolumn Twice = [RegionKey] * 2\n\t\tlineageTag: c99\n\n\tcolumn Kind\n",
        )
    )
    text = old["tables/Sales.tmdl"].replace("measure Unused = 7", "measure RegionKey = 7")
    at = text.index("\tcolumn RegionKey\n")
    text = text[:at] + text[text.index("\tpartition", at) :]
    got = compare({"files": old}, {"files": {**old, "tables/Sales.tmdl": text}})
    assert ("Twice", "dax") in got.broken()


def test_a_date_part_is_no_reference(compare):
    old = swap(("tables/Sales.tmdl", "measure Unused = 7", "measure Unused = MAX(Sales[Day].[Year])"))
    add = "\tmeasure Year = 1\n\t\tlineageTag: m77\n\n\tmeasure Unused"
    new = {**old, "tables/Sales.tmdl": old["tables/Sales.tmdl"].replace("\tmeasure Unused", add)}
    assert compare({"files": old}, {"files": new}).changes() == {("Year", "measure"): ("added", "none")}


def test_a_variable_with_a_table_s_name(compare):
    old = swap(("tables/Sales.tmdl", "measure Unused = 7", "measure Unused = VAR Region = 1 RETURN Region"))
    new = follow("table", "Region", "Area", "Region")
    text = new["files"]["tables/Sales.tmdl"].replace(
        "measure Unused = 7", "measure Unused = VAR Region = 1 RETURN Region"
    )
    new["files"]["tables/Sales.tmdl"] = text
    got = compare({"files": old}, new)
    assert got.changes().keys() == {("Area", "table")} and got.doc["broken"] == []


M_USES = [
    "let\n\t\t\t\t\tServer = 1\n\t\t\t\tin\n\t\t\t\t\tServer",
    "let\n\t\t\t\t\tx = [Server = 1]\n\t\t\t\tin\n\t\t\t\t\tx[Server]",
]


@pytest.mark.parametrize("code", M_USES)
def test_a_step_or_field_with_a_query_s_name_is_no_reference(compare, code):
    old = {
        **MODEL,
        "expressions.tmdl": MODEL["expressions.tmdl"].replace("Sql.Database(Server,", 'Sql.Database("s",')
        + f"\nexpression Own =\n\t\t\t\t{code}\n\tlineageTag: e9\n",
    }
    gone = 'expression Server = "srv" meta [IsParameterQuery=true, Type="Text"]\n\tlineageTag: e1\n\n'
    assert gone in old["expressions.tmdl"]
    new = {**old, "expressions.tmdl": old["expressions.tmdl"].replace(gone, "")}
    got = compare({"files": old}, {"files": new})
    assert got.doc["broken"] == [] and got.changes() == {("Server", "expression"): ("removed", "none")}


def renamed_page(tmp_path, name):
    pages = [edited(lambda p, n=n: p["one"][0].update(displayName=n)) for n in ("Overview", name)]
    return Compare(tmp_path, {"pages": pages[0]}, {"pages": pages[1]}).doc


@pytest.mark.parametrize(
    "name, span",
    [("a`b", "``a`b``"), ("`a`", "`` `a` ``"), ("a``b", "```a``b```"), ("a|b", "`a\\|b`"), ("a\nb", "`a b`")],
)
def test_a_name_in_markdown(tmp_path, name, span):
    assert f"`Overview` to {span} |" in markdown(renamed_page(tmp_path, name))


@pytest.mark.parametrize("name, shown", [("a\nb", "a b"), ("a\r\n  b", "a b"), ("a\x1b[31mb", "a[31mb")])
def test_a_name_in_the_terminal(tmp_path, name, shown):
    text = terminal(renamed_page(tmp_path, name))
    assert f"  Renamed   page Overview to {shown}\n" in text and "\x1b" not in text


def test_the_markdown_stays_short_whatever_the_names(tmp_path):
    def files(value):
        body = "".join(
            f"\tmeasure 'M{i:03}{'x' * 900}' = {value}\n\t\tlineageTag: x{i}\n\n" for i in range(80)
        )
        return {**MODEL, "tables/Many.tmdl": "table Many\n\tlineageTag: tt\n\n" + body}

    md = markdown(Compare(tmp_path, {"files": files(1)}, {"files": files(2)}).doc)
    assert len(md) < 60_000 and "What this report checked" in md and "more" in md


def test_the_order_of_calculation_items(compare):
    a = "\t\tcalculationItem YTD = CALCULATE(SELECTEDMEASURE(), DATESYTD('Date'[Day]))\n\n"
    b = "\t\tcalculationItem Same = SELECTEDMEASURE()\n\n"
    got = compare(new=model(("tables/CG.tmdl", a + b, b + a)))
    assert got.changes() == {("CG", "table"): ("changed", "display")} and got.details("CG") == {"order"}


def test_a_legacy_report(tmp_path):
    sides = []
    for title in ("'One'", "'Two'"):
        root = tmp_path / str(len(sides))
        build(root)
        import shutil

        shutil.rmtree(root / "Shop.Report" / "definition")
        single = {
            "visualType": "card",
            "projections": {"Values": [{"queryRef": "Sales.Total"}]},
            "prototypeQuery": {
                "From": [{"Name": "s", "Entity": "Sales"}],
                "Select": [
                    {
                        "Measure": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": "Total"},
                        "Name": "Sales.Total",
                    }
                ],
            },
            "vcObjects": {"title": [{"properties": {"text": {"expr": {"Literal": {"Value": title}}}}}]},
        }
        write_json(
            root / "Shop.Report" / "report.json",
            {"sections": [{"name": "p1", "displayName": "One", "visualContainers": [{"x": 1, "config": json.dumps({"name": "v1", "singleVisual": single})}]}]},
        )  # fmt: skip
        sides.append(take(root)[0])
    doc = impact(*sides, A, B)
    assert [(c["change"], c["old"]["name"], c["new"]["name"]) for c in doc["changes"]] == [
        ("renamed", "One", "Two")
    ]
    moved = copy.deepcopy(sides[0])
    v = next(o for o in moved["objects"] if o["kind"] == "visual")
    v["definition"]["x"] = 50
    (c,) = impact(sides[0], moved, A, B)["changes"]
    assert [d["property"] for d in c["details"]] == ["position"]


def test_a_changed_measure_in_a_report(tmp_path):
    from test_snapshot import project

    sides = []
    for text in ("[Total] + 1", "[Total] + 2"):
        pages = {"p": ({"name": "p1"}, {"a": chart("v1", "Big", Y=[measure("Sales", "Big")])})}
        root = project(
            tmp_path / str(len(sides)), pages=pages, measures=[{"name": "Big", "expression": text}]
        )
        sides.append(take(root)[0])
    (c,) = impact(*sides, A, B)["changes"]
    assert (c["change"], c["kind"], c["effect"], len(c["touches"])) == ("rewritten", "measure", "numbers", 1)


def test_a_removed_report_measure_breaks_its_visual(tmp_path):
    from test_snapshot import project

    sides = []
    for ms in ([{"name": "Big", "expression": "[Total]"}], []):
        pages = {"p": ({"name": "p1"}, {"a": chart("v1", "Big one", Y=[measure("Sales", "Big")])})}
        sides.append(take(project(tmp_path / str(len(sides)), pages=pages, measures=ms))[0])
    doc = impact(*sides, A, B)
    (b,) = doc["broken"]
    assert b["name"] == "Big one"
    assert [c["effect"] for c in doc["changes"]] == ["breaks"]


def test_a_visual_in_another_group(compare):
    def put(group):
        def change(p):
            for g in ("g1", "g2"):
                p["one"][1][g] = {
                    "name": g,
                    "visualGroup": {"displayName": g.upper(), "groupMode": "ScaleMode"},
                }
            visual(p, "one", "a")["parentGroupName"] = group

        return {"pages": edited(change)}

    got = compare(put("g1"), put("g2"))
    assert got.details("Sales by kind") == {"parentGroupName"} and column


def test_control_characters_in_code_are_not_printed(tmp_path):
    files = [
        swap(("tables/Sales.tmdl", "measure Unused = 7", f'measure Unused = "{x}"'))
        for x in ("a", "b\x1b[2J\u202ec")
    ]
    doc = Compare(tmp_path, {"files": files[0]}, {"files": files[1]}).doc
    for text in (terminal(doc), markdown(doc)):
        assert "b[2Jc" in text and "\x1b" not in text and "\u202e" not in text


def test_a_date_part_is_no_reference_to_a_measure_that_is_renamed(compare):
    old = swap(
        ("tables/Sales.tmdl", "measure Unused = 7", "measure Unused = MAX(Sales[Day].[Year])"),
        ("tables/Sales.tmdl", "\tmeasure Goal", "\tmeasure Year = 1\n\t\tlineageTag: m77\n\n\tmeasure Goal"),
    )
    new = {**old, "tables/Sales.tmdl": old["tables/Sales.tmdl"].replace("measure Year", "measure Yr")}
    got = compare({"files": old}, {"files": new})
    assert got.doc["broken"] == [] and got.changes().keys() == {("Yr", "measure")}


def test_a_report_moved_to_another_model_of_the_folder_is_one_change(tmp_path):
    from test_ids import write_report
    from test_objects import write_tmdl

    sides = []
    for name in ("One", "Two"):
        root = tmp_path / name
        for m in ("One", "Two"):
            write_tmdl(
                root / f"{m}.SemanticModel",
                MODEL
                if m == "One"
                else {n: x.replace("lineageTag: ", "lineageTag: two-") for n, x in MODEL.items()},
            )
        write_report(root / "Shop.Report", {"byPath": {"path": f"../{name}.SemanticModel"}}, PAGES)
        sides.append(take(root)[0])
    doc = impact(*sides, A, B)
    assert [(c["kind"], [d["property"] for d in c["details"]]) for c in doc["changes"]] == [
        ("report", ["semanticModel"])
    ]
    assert doc["changes"][0]["effect"] == "numbers"
