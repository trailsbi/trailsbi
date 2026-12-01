# SPDX-License-Identifier: Apache-2.0
"""trailsbi diff: what changed between two snapshots, what breaks, and what it touches."""

from __future__ import annotations

import copy
import json
import re

import pytest

from test_ids import by_connection, platform, write_json, write_report
from test_objects import write_tmdl
from test_snapshot import column, level, measure, picked, take, whole
from trailsbi.impact import impact

MODEL = {
    "model.tmdl": "model Model\n\tculture: en-US\n",
    "relationships.tmdl": "relationship r1\n\tfromColumn: Sales.Day\n\ttoColumn: Date.Day\n",
    "expressions.tmdl": """expression Server = "srv" meta [IsParameterQuery=true, Type="Text"]
	lineageTag: e1

expression Orders =
		let
			Source = Sql.Database(Server, "db")
		in
			Source
	lineageTag: e2
""",
    "functions.tmdl": "function AddTax = (x) => x * [Rate]\n\tlineageTag: f1\n",
    "roles/R.tmdl": 'role R\n\tmodelPermission: read\n\n\ttablePermission Region = Region[Name] = "West"\n',
    "tables/Sales.tmdl": """table Sales
	lineageTag: t1

	measure Total = SUM(Sales[Amount])
		lineageTag: m1
		formatString: 0

	measure Double = [Total] * 2
		lineageTag: m2

	measure Rate = 1
		lineageTag: m3

	measure Taxed = AddTax([Total])
		lineageTag: m4

	measure Unused = 7
		lineageTag: m5

	measure Goal = 5
		lineageTag: m6

	measure Kpi = 1
		lineageTag: m7

		kpi
			targetExpression = [Goal]

	column Day
		dataType: dateTime
		lineageTag: c1
		sourceColumn: Day

	column Amount
		dataType: double
		lineageTag: c2
		sourceColumn: Amount

	column Kind
		dataType: string
		lineageTag: c3
		sourceColumn: Kind
		sortByColumn: KindOrder

	column KindOrder
		dataType: int64
		lineageTag: c4
		sourceColumn: KindOrder

	column RegionKey
		dataType: int64
		lineageTag: c5
		sourceColumn: RegionKey

	partition Sales = m
		mode: import
		source = Orders
""",
    "tables/Date.tmdl": """table Date
	lineageTag: t2

	column Day
		dataType: dateTime
		lineageTag: c6
		sourceColumn: Day

	column Month
		dataType: string
		lineageTag: c7
		sourceColumn: Month

	hierarchy Calendar
		lineageTag: h1

		level Month
			lineageTag: l1
			column: Month

		level Day
			lineageTag: l2
			column: Day

	partition Date = m
		mode: import
		source = Orders
""",
    "tables/Region.tmdl": """table Region
	lineageTag: t3

	column Name
		dataType: string
		lineageTag: c8
		sourceColumn: Name

	partition Region = m
		mode: import
		source = Orders
""",
    "tables/CG.tmdl": """table CG
	lineageTag: t4

	calculationGroup
		precedence: 1

		calculationItem YTD = CALCULATE(SELECTEDMEASURE(), DATESYTD('Date'[Day]))

		calculationItem Same = SELECTEDMEASURE()

	column Item
		lineageTag: c9
		sourceColumn: Name
""",
}


def ref(f):
    kind = next(iter(f))
    if kind == "HierarchyLevel":
        return f"h.{f[kind]['Level']}"
    return f"{f[kind]['Expression']['SourceRef']['Entity']}.{f[kind]['Property']}"


def chart(name, title=None, kind="barChart", filters=(), **roles):
    state = {
        r: {"projections": [{"field": f, "queryRef": ref(f)} for f in fields]} for r, fields in roles.items()
    }
    visual = {"visualType": kind, "query": {"queryState": state}, "objects": {}, "visualContainerObjects": {}}
    if title:
        text = {"expr": {"Literal": {"Value": f"'{title}'"}}}
        visual["visualContainerObjects"]["title"] = [{"properties": {"text": text}}]
    out = {"name": name, "position": {"x": 1, "y": 2, "width": 3, "height": 4}, "visual": visual}
    if filters:
        out["filterConfig"] = {"filters": list(filters)}
    return out


def lit(value):
    return {"expr": {"Literal": {"Value": value}}}


def button(name, target, kind="PageNavigation", prop="navigationSection", show="true"):
    props = {"show": lit(show), "type": lit(f"'{kind}'"), prop: lit(f"'{target}'")}
    visual = {"visualType": "actionButton", "visualContainerObjects": {"visualLink": [{"properties": props}]}}
    return {"name": name, "visual": visual}


PAGES = {
    "one": (
        {"name": "p1", "displayName": "Overview"},
        {
            "a": chart(
                "v1", "Sales by kind", Category=[column("Sales", "Kind")], Y=[measure("Sales", "Total")]
            ),
            "b": chart("v2", "Doubled", Y=[measure("Sales", "Double")]),
            "c": chart(
                "v3", "By month", Rows=[level("Date", "Calendar", "Month")], Y=[measure("Sales", "Total")]
            ),
            "d": button("v4", "p2"),
        },
    ),
    "two": (
        {"name": "p2", "displayName": "Detail"},
        {
            "a": chart("v5", "Taxed", "card", Values=[measure("Sales", "Taxed")]),
            "b": chart("v6", "Regions", "slicer", Values=[column("Region", "Name")]),
            "c": chart("v7", "Target", "kpi", Values=[measure("Sales", "Kpi")]),
        },
    ),
    "three": (
        {"name": "p3", "displayName": "Items"},
        {"a": chart("v8", "Item", "slicer", Values=[column("CG", "Item")])},
    ),
}
SID, RID = "11111111-aaaa-4bbb-8ccc-000000000001", "11111111-aaaa-4bbb-8ccc-000000000002"
M, R = f"semanticModel:{SID}", f"report:{RID}"


def build(root, files=MODEL, pages=PAGES, ref_=None, settings=None, bookmarks=(), tags=True):
    write_tmdl(root / "Shop.SemanticModel", files)
    write_report(root / "Shop.Report", ref_ or {"byPath": {"path": "../Shop.SemanticModel"}}, pages)
    if tags:
        platform(root / "Shop.SemanticModel", SID, "Shop")
        platform(root / "Shop.Report", RID, "Shop")
    d = root / "Shop.Report" / "definition"
    write_json(d / "report.json", settings or {})
    write_json(d / "pages" / "pages.json", {"pageOrder": [p[0]["name"] for p in pages.values()]})
    for b in bookmarks:
        write_json(d / "bookmarks" / f"{b['name']}.bookmark.json", b)
    return root


def swap(*edits, files=MODEL):
    """The model's files after (file, old text, new text) edits."""
    out = dict(files)
    for name, old, new in edits:
        assert old in out[name], old
        out[name] = out[name].replace(old, new)
    return out


def visual(pages, page, place):
    return pages[page][1][place]


def edited(change):
    pages = copy.deepcopy(PAGES)
    change(pages)
    return pages


def text_of(pages, old, new):
    return json.loads(json.dumps(pages).replace(old, new))


class Compare:
    """Compares two builds and looks things up in the result."""

    def __init__(self, tmp_path, old=None, new=None):
        sides = []
        for name, kw in (("old", old or {}), ("new", new or {})):
            kw = dict(kw)  # noqa: PLW2901
            after = kw.pop("_after", None)
            root = build(tmp_path / name, **kw)
            if after:
                after(root)
            sides.append(whole(root))
        self.old, self.new = sides
        self.doc = impact(*sides, {"kind": "folder", "label": "old"}, {"kind": "folder", "label": "new"})

    def changes(self):
        return {
            ((c["new"] or c["old"])["name"], c["kind"]): (c["change"], c["effect"])
            for c in self.doc["changes"]
        }

    def entry(self, name, kind=None):
        found = [
            c
            for c in self.doc["changes"]
            if (c["new"] or c["old"])["name"] == name and kind in (None, c["kind"])
        ]
        assert len(found) == 1, (name, self.changes())
        return found[0]

    def details(self, name, kind=None):
        return {d["property"] for d in self.entry(name, kind)["details"]}

    def broken(self, key="broken"):
        return {(b["name"], b["in"]) for b in self.doc[key]}

    def cause(self, name):
        (b,) = [b for b in self.doc["broken"] if b["name"] == name]
        by_id = {c["id"]: c for c in self.doc["changes"]}
        c = by_id[b["cause"]]
        return c["change"], (c["old"] or c["new"])["name"]

    def touched(self, name, kind=None):
        names = {o["id"]: o["name"] for d in (self.old, self.new) for o in d["objects"]}
        return {names[t] for t in self.entry(name, kind)["touches"]}


@pytest.fixture
def compare(tmp_path):
    return lambda old=None, new=None: Compare(tmp_path, old, new)


def model(*edits):
    return {"files": swap(*edits)}


# ---------------------------------------------------------------- nothing changed


def test_the_same_project_has_no_changes(compare):
    got = compare()
    assert got.doc["changes"] == [] and got.doc["broken"] == []
    assert got.doc["headline"] == "No changes"


@pytest.mark.parametrize(
    "new",
    [
        "measure Double = [total]*2 // twice",
        "measure Double =\n\t\t\t/* twice */\n\t\t\t[Total]\n\t\t\t\t* 2",
        "measure Double = Sales[Total] * 2",
        "measure Double = 'Sales'[Total] * 2",
        "measure Double = ( [Total] * 2 )",
    ],
)
def test_reformatted_dax_is_no_change(compare, new):
    got = compare(new=model(("tables/Sales.tmdl", "measure Double = [Total] * 2", new)))
    if "(" in new:
        assert got.changes() == {("Double", "measure"): ("rewritten", "numbers")}
    else:
        assert got.doc["changes"] == []


def test_reformatted_power_query_is_no_change(compare):
    got = compare(
        new=model(("expressions.tmdl", 'Sql.Database(Server, "db")', 'Sql.Database( Server,"db" ) // x'))
    )
    assert got.doc["changes"] == []


def test_line_endings_and_annotations_are_no_change(compare):
    def crlf(root):
        for f in root.rglob("*.*"):
            if f.is_file():
                f.write_bytes(f.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))

    files = swap(
        ("tables/Sales.tmdl", "\t\tformatString: 0\n", "\t\tformatString: 0\n\n\t\tannotation PBI_X = 1\n")
    )
    got = compare(new={"files": files, "_after": crlf})
    assert got.doc["changes"] == []


# ---------------------------------------------------------------- renames

RENAMES = [
    ("measure", "Total", "Net", "tables/Sales.tmdl", "Sales"),
    ("measure", "Kpi", "Indicator", "tables/Sales.tmdl", "Sales"),
    ("column", "Kind", "Type", "tables/Sales.tmdl", "Sales"),
    ("column", "Amount", "Value", "tables/Sales.tmdl", "Sales"),
    ("column", "KindOrder", "Sorting", "tables/Sales.tmdl", "Sales"),
    ("column", "Name", "Label", "tables/Region.tmdl", "Region"),
    ("table", "Region", "Area", "tables/Region.tmdl", "Region"),
    ("table", "Sales", "Orders 2", "tables/Sales.tmdl", "Sales"),
    ("level", "Month", "Mth", "tables/Date.tmdl", "Date"),
    ("function", "AddTax", "WithTax", "functions.tmdl", ""),
    ("expression", "Orders", "AllOrders", "expressions.tmdl", ""),
    ("expression", "Server", "Host", "expressions.tmdl", ""),
]


def follow(kind, old, new, table):
    """The whole project after a rename Power BI carried through everywhere."""
    files, pages = dict(MODEL), json.dumps(PAGES)
    q = f"'{new}'" if " " in new else new
    for name, before in MODEL.items():
        text = before
        if kind == "table":
            text = re.sub(rf"(?<![\w]){old}(?=[\[.])", q, text)
            text = re.sub(rf"(table|tablePermission) {old}\b", rf"\1 {q}", text)
        elif kind in ("function", "expression"):
            text = re.sub(rf"(?<![\w]){old}(?![\w])", new, text)
        else:
            text = text.replace(f"[{old}]", f"[{new}]")
            if name == f"tables/{table}.tmdl":
                text = re.sub(rf"(?m)^(\t+{kind}) {old}(?= |$)", rf"\1 {new}", text)
                if kind == "column":
                    text = re.sub(rf"(sortByColumn|\bcolumn): {old}\b", rf"\1: {new}", text)
            if kind == "column":
                text = re.sub(rf"(Column: {table}\.){old}\b", rf"\1{new}", text)
        files[name] = text
    if kind == "table":
        pages = pages.replace(f'"Entity": "{old}"', f'"Entity": "{new}"').replace(f'"{old}.', f'"{new}.')
    elif kind == "level":
        pages = pages.replace(f'"Level": "{old}"', f'"Level": "{new}"').replace(f'"h.{old}"', f'"h.{new}"')
    else:
        pages = pages.replace(
            f'"Entity": "{table}"}}}}, "Property": "{old}"', f'"Entity": "{table}"}}}}, "Property": "{new}"'
        )
        pages = pages.replace(f'"{table}.{old}"', f'"{table}.{new}"')
    return {"files": files, "pages": json.loads(pages)}


@pytest.mark.parametrize("kind, old, new, file, table", RENAMES)
def test_a_rename_that_is_followed_is_one_change_and_breaks_nothing(compare, kind, old, new, file, table):
    got = compare(new=follow(kind, old, new, table))
    entries = got.doc["changes"]
    assert [(c["change"], c["kind"], c["old"]["name"], c["new"]["name"]) for c in entries] == [
        ("renamed", kind, old, new)
    ], got.changes()
    assert entries[0]["match"] == "id" and got.doc["broken"] == []
    assert entries[0]["effect"] in ("display", "none", "security")


@pytest.mark.parametrize(
    "put",
    [
        # formatting of a column by the name it goes by in queries, of a field that is no longer shown
        lambda v, f, name: v["visual"]["objects"].update(
            columnWidth=[{"properties": {"value": lit("5D")}, "selector": {"metadata": name}}]
        ),
        lambda v, f, name: v["visual"]["objects"].update(
            columnWidth=[{"properties": {"value": lit("5D")}, "selector": {"metadata": f"Sum({name})"}}]
        ),
        # a top N filter, which holds a query of its own
        lambda v, f, name: v.update(
            filterConfig={"filters": [{"name": "t", "filter": {"From": [
                {"Name": "q", "Type": 2, "Expression": {"Subquery": {"Query": {
                    "From": [{"Name": "s", "Entity": "Sales", "Type": 0}],
                    "Select": [{**{k: {"Expression": {"SourceRef": {"Source": "s"}}, "Property": x["Property"]} for k, x in f.items()}, "Name": "field"}],
                }}}}]}}]}
        ),
    ],
)  # fmt: skip
@pytest.mark.parametrize("kind, old", [("measure", "Rate"), ("column", "Amount")])
def test_a_rename_followed_in_an_out_of_the_way_place(compare, put, kind, old):
    def side(name):
        field = (measure if kind == "measure" else column)("Sales", name)
        return edited(lambda p: put(visual(p, "one", "b"), field, f"Sales.{name}"))

    new = {**follow(kind, old, "Fresh", "Sales"), "pages": side("Fresh")}
    got = compare({"pages": side(old)}, new)
    assert got.changes().keys() == {("Fresh", kind)}


def test_a_rename_the_reports_do_not_follow_breaks_them(compare):
    got = compare(
        new=model(
            ("tables/Sales.tmdl", "measure Total", "measure Net"),
            ("tables/Sales.tmdl", "[Total]", "[Net]"),
        )
    )
    assert got.changes() == {("Net", "measure"): ("renamed", "breaks")}
    assert got.broken() == {("Sales by kind", "field"), ("By month", "field")}
    assert got.cause("Sales by kind") == ("renamed", "Total")
    assert got.doc["headline"] == "2 visuals break"


def test_renaming_a_table_the_reports_do_not_follow(compare):
    files = follow("table", "Region", "Area", "Region")["files"]
    got = compare(new={"files": files})
    assert got.broken() == {("Regions", "field")}
    assert got.cause("Regions") == ("renamed", "Region")


def test_only_the_case_of_a_name(compare):
    got = compare(new=model(("tables/Sales.tmdl", "measure Unused", "measure UNUSED")))
    assert got.changes() == {("UNUSED", "measure"): ("renamed", "none")}


@pytest.mark.parametrize(
    "old, new, want",
    [
        (
            ("tables/CG.tmdl", "calculationItem YTD", "calculationItem Cumulative"),
            "Cumulative",
            "calculationItem",
        ),
        (("roles/R.tmdl", "role R", "role Sellers"), "Sellers", "role"),
    ],
)
def test_a_rename_without_an_id_is_probable(compare, old, new, want):
    got = compare(new=model(old))
    e = got.entry(new, want)
    assert (e["change"], e["match"]) == ("renamed", "probable")
    assert len(got.doc["changes"]) == 1


def test_two_candidates_are_no_probable_rename(compare):
    old = swap(("tables/CG.tmdl", "SELECTEDMEASURE()\n\n\tcolumn", "1\n\n\tcolumn"))
    new = {
        **old,
        "tables/CG.tmdl": old["tables/CG.tmdl"].replace(
            "calculationItem Same = 1", "calculationItem A = 1\n\n\t\tcalculationItem B = 1"
        ),
    }
    got = compare({"files": old}, {"files": new})
    assert {v[0] for v in got.changes().values()} == {"added", "removed"}


def untagged(files):
    return {n: re.sub(r"\t+lineageTag: \w+\n", "", t) for n, t in files.items()}


def test_measures_and_columns_without_tags(compare):
    old = untagged(MODEL)
    new = untagged(
        swap(
            ("tables/Sales.tmdl", "measure Double", "measure Twice"),
            ("tables/Sales.tmdl", "column RegionKey", "column RKey"),
        )
    )
    got = compare({"files": old}, {"files": new})
    assert {(c["change"], c["match"], c["old"]["name"], c["new"]["name"]) for c in got.doc["changes"]} == {
        ("renamed", "probable", "Double", "Twice"),
        ("renamed", "probable", "RegionKey", "RKey"),
    }
    assert got.broken() == {("Doubled", "field")}


# ---------------------------------------------------------------- other changes to the model


def test_a_rewritten_measure(compare):
    got = compare(new=model(("tables/Sales.tmdl", "SUM(Sales[Amount])", "SUMX(Sales, [Amount])")))
    e = got.entry("Total")
    assert (e["change"], e["effect"], e["match"]) == ("rewritten", "numbers", "id")
    (d,) = e["details"]
    assert d == {"property": "expression", "old": "SUM(Sales[Amount])", "new": "SUMX(Sales, [Amount])"}
    assert got.touched("Total") == {"Sales by kind", "Doubled", "By month", "Taxed", "Regions", "Target"} - {
        "Regions",
        "Target",
    }
    assert got.doc["headline"] == "Nothing TrailsBI checks breaks. 4 visuals may show different numbers."


def test_a_rewritten_measure_nothing_uses(compare):
    got = compare(new=model(("tables/Sales.tmdl", "measure Unused = 7", "measure Unused = 8")))
    assert got.changes() == {("Unused", "measure"): ("rewritten", "none")}
    assert got.doc["headline"] == "Nothing TrailsBI checks breaks, and no visual is touched."


def test_a_moved_measure_breaks_the_visuals_that_name_its_table(compare):
    line = "\tmeasure Double = [Total] * 2\n\t\tlineageTag: m2\n\n"
    got = compare(
        new=model(
            ("tables/Sales.tmdl", line, ""), ("tables/Region.tmdl", "\tcolumn Name", line + "\tcolumn Name")
        )
    )
    e = got.entry("Double")
    assert (e["change"], e["effect"]) == ("moved", "breaks")
    assert (e["old"]["parentName"], e["new"]["parentName"]) == ("Sales", "Region")
    assert got.broken() == {("Doubled", "field")} and got.cause("Doubled") == ("moved", "Double")


def test_a_recreated_measure(compare):
    got = compare(new=model(("tables/Sales.tmdl", "lineageTag: m2", "lineageTag: other")))
    assert got.changes()["Double", "measure"][0] == "recreated"
    assert got.doc["broken"] == []


@pytest.mark.parametrize(
    "edit, name, details, effect",
    [
        (("tables/Sales.tmdl", "formatString: 0", "formatString: 0.00"), "Total", {"formatString"}, "display"),
        (("tables/Sales.tmdl", "dataType: double", "dataType: decimal"), "Amount", {"dataType"}, "numbers"),
        (("tables/Sales.tmdl", "sortByColumn: KindOrder", "sortByColumn: RegionKey"), "Kind", {"sortByColumn"}, "display"),
        (("tables/Sales.tmdl", "sourceColumn: Amount", "sourceColumn: Amt"), "Amount", {"sourceColumn"}, "numbers"),
        (("tables/Sales.tmdl", "\tmeasure Total", "\t/// New words\n\tmeasure Total"), "Total", {"description"}, "none"),
        (("tables/Sales.tmdl", "measure Total = SUM(Sales[Amount])\n", "measure Total = SUM(Sales[Amount])\n\t\tisHidden\n"), "Total", {"isHidden"}, "none"),
        (("tables/Sales.tmdl", "targetExpression = [Goal]", "targetExpression = [Rate]"), "Kpi", {"kpi.targetExpression"}, "numbers"),
        (("tables/CG.tmdl", "precedence: 1", "precedence: 2"), "CG", {"calculationGroup"}, "numbers"),
    ],
)  # fmt: skip
def test_a_changed_property(compare, edit, name, details, effect):
    got = compare(new=model(edit))
    assert got.details(name) == details
    assert got.entry(name)["effect"] == effect
    assert len(got.doc["changes"]) == 1


def test_one_entry_lists_everything_that_changed(compare):
    got = compare(
        new=model(
            ("tables/Sales.tmdl", "measure Unused = 7", "measure Spare = 8"),
        )
    )
    e = got.entry("Spare")
    assert e["change"] == "renamed" and {d["property"] for d in e["details"]} == {"name", "expression"}


def test_rewritten_power_query(compare):
    got = compare(new=model(("expressions.tmdl", '"db")', '"db2")')))
    e = got.entry("Orders")
    assert (e["change"], e["effect"]) == ("rewritten", "numbers")
    assert "db2" in e["details"][0]["new"]
    assert "Sales by kind" in got.touched("Orders")
    # the data source's address is another source now
    assert {c["change"] for c in got.doc["changes"] if c["kind"] == "source"} == {"added", "removed"}


def test_a_removed_table_is_one_change(compare):
    files = dict(MODEL)
    del files["tables/Region.tmdl"], files["roles/R.tmdl"]
    got = compare({"files": {k: v for k, v in MODEL.items() if k != "roles/R.tmdl"}}, {"files": files})
    e = got.entry("Region")
    assert (e["change"], e["effect"]) == ("removed", "breaks")
    assert len(got.doc["changes"]) == 1
    assert e["holds"] == {"column": 1, "partition": 1}
    assert got.cause("Regions") == ("removed", "Region")


def test_an_added_table_is_one_change(compare):
    got = compare({"files": {k: v for k, v in MODEL.items() if k not in ("tables/CG.tmdl",)}, "pages": {k: v for k, v in PAGES.items() if k != "three"}}, {"pages": {k: v for k, v in PAGES.items() if k != "three"}})  # fmt: skip
    assert got.changes() == {("CG", "table"): ("added", "none")}
    assert got.entry("CG")["holds"] == {"calculationItem": 2, "column": 1}


@pytest.mark.parametrize(
    "edit, name, kind",
    [
        (("roles/R.tmdl", '"West"', '"East"'), "Region", "tablePermission"),
        (("roles/R.tmdl", "modelPermission: read", "modelPermission: readRefresh"), "R", "role"),
    ],
)
def test_a_security_change(compare, edit, name, kind):
    got = compare(new=model(edit))
    e = got.entry(name, kind)
    assert e["effect"] == "security"
    assert len(got.touched(name, kind)) == 7  # every visual with data
    assert got.doc["headline"] == "Nothing TrailsBI checks breaks. Row-level security changed."


def test_what_a_role_s_filter_depends_on_is_security(compare):
    got = compare(new=model(("tables/Region.tmdl", "sourceColumn: Name", "sourceColumn: Nm")))
    assert got.entry("Name", "column")["effect"] == "security"


def test_a_removed_role(compare):
    got = compare(new={"files": {k: v for k, v in MODEL.items() if k != "roles/R.tmdl"}})
    assert got.changes() == {("R", "role"): ("removed", "security")}


def test_a_calculation_item_touches_every_visual_on_its_slicers_page(compare):
    pages = edited(
        lambda p: p["three"][1].update(b=chart("v9", "On the page", Y=[measure("Sales", "Total")]))
    )
    new = {**model(("tables/CG.tmdl", "DATESYTD", "DATESMTD")), "pages": pages}
    got = compare({"pages": pages}, new)
    assert got.entry("YTD")["effect"] == "numbers"
    assert got.touched("YTD") == {"Item", "On the page"}


def test_a_function_touches_what_calls_it(compare):
    got = compare(new=model(("functions.tmdl", "x * [Rate]", "x + [Rate]")))
    assert got.entry("AddTax")["effect"] == "numbers" and got.touched("AddTax") == {"Taxed"}


def test_a_relationship_touches_visuals_filters_reach_through_it(compare):
    got = compare(
        new=model(("relationships.tmdl", "toColumn: Date.Day", "toColumn: Date.Day\n\tisActive: false"))
    )
    (e,) = got.doc["changes"]
    assert (e["kind"], e["effect"], {d["property"] for d in e["details"]}) == (
        "relationship",
        "numbers",
        {"isActive"},
    )
    assert got.touched(e["new"]["name"]) == {"By month"}


def test_a_slicers_field_touches_the_whole_page(compare):
    old = {k: v for k, v in MODEL.items() if k != "roles/R.tmdl"}
    new = {
        **old,
        "tables/Region.tmdl": old["tables/Region.tmdl"].replace("sourceColumn: Name", "sourceColumn: Nm"),
    }
    got = compare({"files": old}, {"files": new})
    assert got.touched("Name", "column") == {"Regions", "Taxed", "Target"}


def test_the_order_of_levels_is_one_change_on_the_hierarchy(compare):
    a = "\t\tlevel Month\n\t\t\tlineageTag: l1\n\t\t\tcolumn: Month\n\n"
    b = "\t\tlevel Day\n\t\t\tlineageTag: l2\n\t\t\tcolumn: Day\n\n"
    got = compare(new=model(("tables/Date.tmdl", a + b, b + a)))
    assert got.changes() == {("Calendar", "hierarchy"): ("changed", "display")}
    assert got.details("Calendar") == {"order"}


# ---------------------------------------------------------------- changes to reports


def test_a_renamed_page(compare):
    got = compare(new={"pages": text_of(PAGES, '"displayName": "Detail"', '"displayName": "More"')})
    assert got.changes() == {("More", "page"): ("renamed", "display")}


@pytest.mark.parametrize(
    "change, details, effect",
    [
        (lambda v: v["visual"]["query"]["queryState"]["Y"]["projections"].append({"field": measure("Sales", "Rate"), "queryRef": "Sales.Rate"}), {"fields"}, "numbers"),
        (lambda v: v["position"].update(x=9), {"position"}, "display"),
        (lambda v: v["visual"].update(visualType="lineChart"), {"visualType"}, "display"),
        (lambda v: v.update(isHidden=True), {"isHidden"}, "display"),
        (lambda v: v["visual"]["objects"].update(labels=[{"properties": {"show": lit("true")}}]), {"formatting"}, "display"),
        (lambda v: v.update(filterConfig={"filters": [picked("Sales", "Kind")]}), {"filters"}, "numbers"),
        (lambda v: v["visual"]["query"].update(sortDefinition={"sort": [{"field": measure("Sales", "Total")}]}), {"sort"}, "display"),
    ],
)  # fmt: skip
def test_a_changed_visual(compare, change, details, effect):
    got = compare(new={"pages": edited(lambda p: change(visual(p, "one", "a")))})
    assert got.details("Sales by kind") == details
    assert got.entry("Sales by kind")["effect"] == effect
    assert len(got.doc["changes"]) == 1


def test_a_new_title_is_a_rename(compare):
    got = compare(new={"pages": text_of(PAGES, "'Doubled'", "'Two times'")})
    e = got.entry("Two times")
    assert (e["change"], e["effect"], e["old"]["name"]) == ("renamed", "display", "Doubled")


def test_a_changed_filter_value_is_shown(compare):
    pages = [edited(lambda p, v=v: p["one"][0].update(filterConfig={"filters": [picked("Sales", "Kind", v)]})) for v in ("'Contoso'", "'Fabrikam'")]  # fmt: skip
    got = compare({"pages": pages[0]}, {"pages": pages[1]})
    assert got.details("Overview") == {"filters"} and got.entry("Overview")["effect"] == "numbers"
    (d,) = got.entry("Overview")["details"]
    assert d["values"] == [{"field": "Sales[Kind]", "old": ["Contoso"], "new": ["Fabrikam"]}]
    assert got.touched("Overview") == {"Sales by kind", "Doubled", "By month"}


def test_interactions(compare):
    new = edited(
        lambda p: p["one"][0].update(
            visualInteractions=[{"source": "v1", "target": "v2", "type": "NoFilter"}]
        )
    )
    got = compare(new={"pages": new})
    assert got.details("Overview") == {"visualInteractions"} and got.entry("Overview")["effect"] == "numbers"


def test_report_filters(compare):
    got = compare(new={"settings": {"filterConfig": {"filters": [picked("Sales", "Kind")]}}})
    (e,) = got.doc["changes"]
    assert (e["kind"], e["effect"]) == ("reportFilters", "numbers") and len(e["touches"]) == 7


def test_page_order_is_one_change_on_the_report(compare):
    pages = {k: PAGES[k] for k in ("two", "one", "three")}
    got = compare(new={"pages": pages})
    assert got.changes() == {("Shop", "report"): ("changed", "display")}
    assert got.details("Shop", "report") == {"order"}


def test_a_page_put_first_changes_no_order(compare):
    pages = {"zero": ({"name": "p0", "displayName": "Cover"}, {}), **PAGES}
    got = compare(new={"pages": pages})
    assert got.changes() == {("Cover", "page"): ("added", "display")}


def test_settings_and_bookmarks_are_other_changes(compare):
    got = compare(new={"settings": {"settings": {"x": 1}}, "bookmarks": [{"name": "b1", "displayName": "B"}]})
    e = got.entry("Shop", "report")
    assert e["effect"] == "other"
    assert {d["property"] for d in e["details"]} == {"settings", "bookmarks"}


def test_a_removed_page_counts_its_visuals(compare):
    got = compare(new={"pages": {k: v for k, v in PAGES.items() if k != "three"}})
    e = got.entry("Items")
    assert (e["change"], e["effect"], e["holds"]) == ("removed", "display", {"visual": 1})


def test_a_visual_moved_to_another_page(compare):
    def move(p):
        p["two"][1]["z"] = p["one"][1].pop("b")

    got = compare(new={"pages": edited(move)})
    assert {(c["change"], (c["new"] or c["old"])["name"]) for c in got.doc["changes"]} == {
        ("removed", "Doubled"),
        ("added", "Doubled"),
    }


def test_a_report_on_another_model(compare):
    conn = by_connection("Data Source=powerbi://api.powerbi.com/v1.0/myorg/WS;Initial Catalog=Other")
    got = compare(new={"ref_": conn})
    e = got.entry("Shop", "report")
    assert "semanticModel" in {d["property"] for d in e["details"]}


# ---------------------------------------------------------------- what breaks


def test_removing_a_measure_breaks_what_shows_it(compare):
    got = compare(
        new=model(
            (
                "tables/Sales.tmdl",
                "\tmeasure Total = SUM(Sales[Amount])\n\t\tlineageTag: m1\n\t\tformatString: 0\n",
                "",
            )
        )
    )
    assert got.changes() == {("Total", "measure"): ("removed", "breaks")}
    assert got.broken() == {
        ("Sales by kind", "field"),
        ("By month", "field"),
        ("Double", "dax"),
        ("Taxed", "dax"),  # the measure
        ("Doubled", "via"),
        ("Taxed", "via"),  # the visual
    }
    via = next(b for b in got.doc["broken"] if b["name"] == "Doubled")
    assert via["via"] == f"{M}/measure:m2" and via["page"] == "Overview" and via["report"] == "Shop"
    assert got.doc["headline"] == "4 visuals and 2 measures break"
    assert {b["cause"] for b in got.doc["broken"]} == {got.entry("Total")["id"]}


@pytest.mark.parametrize(
    "edits, broken",
    [
        ([("tables/Sales.tmdl", "\tmeasure Goal = 5\n\t\tlineageTag: m6\n\n", "")], {("Kpi", "dax"), ("Target", "via")}),
        ([("functions.tmdl", "function AddTax = (x) => x * [Rate]\n\tlineageTag: f1\n", "")], {("Taxed", "dax"), ("Taxed", "via")}),
        ([("tables/Sales.tmdl", "\tcolumn KindOrder\n\t\tdataType: int64\n\t\tlineageTag: c4\n\t\tsourceColumn: KindOrder\n\n", "")], {("Kind", "sort"), ("Sales by kind", "via")}),
        ([("tables/Date.tmdl", "\tcolumn Month\n\t\tdataType: string\n\t\tlineageTag: c7\n\t\tsourceColumn: Month\n\n", "")], {("Month", "hierarchy"), ("By month", "via")}),
        ([("tables/Sales.tmdl", "\tcolumn Day\n\t\tdataType: dateTime\n\t\tlineageTag: c1\n\t\tsourceColumn: Day\n\n", "")], {("r1", "relationship")}),
        ([("tables/Region.tmdl", "\tcolumn Name\n\t\tdataType: string\n\t\tlineageTag: c8\n\t\tsourceColumn: Name\n\n", "")], {("Region", "dax"), ("Regions", "field")}),
        ([("expressions.tmdl", 'expression Server = "srv" meta [IsParameterQuery=true, Type="Text"]\n\tlineageTag: e1\n\n', "")], {("Orders", "query"), ("Sales", "via"), ("Date", "via"), ("Region", "via")}),
    ],
)  # fmt: skip
def test_what_breaks(compare, edits, broken):
    got = compare(new=model(*edits))
    assert broken <= got.broken(), got.broken()
    removed = [c for c in got.doc["changes"] if c["change"] == "removed" and c["kind"] != "source"]
    assert [c["effect"] for c in removed] == ["breaks"]
    assert {b["cause"] for b in got.doc["broken"]} == {removed[0]["id"]}


def test_a_name_the_expression_may_make_itself_is_broken_when_the_old_side_had_it(compare):
    old = swap(
        ("tables/Sales.tmdl", "measure Rate = 1", 'measure Rate = SUMX({1}, [Goal]) + 0 * LEN("Goal")')
    )
    new = {
        **old,
        "tables/Sales.tmdl": old["tables/Sales.tmdl"].replace(
            "\tmeasure Goal = 5\n\t\tlineageTag: m6\n\n", ""
        ),
    }
    got = compare({"files": old}, {"files": new})
    assert ("Rate", "dax") in got.broken()


def test_a_measure_s_name_taken_by_a_column_elsewhere(compare):
    new = swap(
        ("tables/Sales.tmdl", "\tmeasure Goal = 5\n\t\tlineageTag: m6\n\n", ""),
        (
            "tables/Region.tmdl",
            "\tcolumn Name",
            "\tcolumn Goal\n\t\tlineageTag: c10\n\t\tsourceColumn: Goal\n\n\tcolumn Name",
        ),
    )
    got = compare(new={"files": new})
    assert ("Kpi", "dax") in got.broken()


def test_what_was_already_broken_is_listed_apart(compare):
    broken = text_of(PAGES, '"Property": "Taxed"', '"Property": "Gone"')
    got = compare(
        {"pages": broken},
        {"pages": broken, "files": swap(("tables/Sales.tmdl", "measure Unused = 7", "measure Unused = 8"))},
    )
    assert got.broken() == set() and got.broken("alreadyBroken") == {("Taxed", "field")}
    assert got.doc["headline"].startswith("Nothing TrailsBI checks breaks")


def test_what_is_fixed(compare):
    got = compare({"pages": text_of(PAGES, '"Property": "Taxed"', '"Property": "Gone"')})
    assert got.broken() == set() and got.broken("fixed") == {("Taxed", "field")}


def test_a_new_visual_that_is_broken(compare):
    pages = edited(lambda p: p["one"][1].update(z=chart("v9", "New", Y=[measure("Sales", "Gone")])))
    got = compare(new={"pages": pages})
    assert got.broken() == {("New", "field")} and got.cause("New") == ("added", "New")


@pytest.mark.parametrize(
    "link, broken",
    [
        (button("v4", "p2"), True),
        (button("v4", "p2", show="false"), False),
        (button("v4", "p2", prop="drillthroughSection"), False),
        (button("v4", "p2", "Drillthrough", "drillthroughSection"), True),
        (button("v4", "p1"), False),
    ],
)
def test_a_button_to_a_removed_page(compare, link, broken):
    old = edited(lambda p: p["one"][1].update(d=link))
    got = compare({"pages": old}, {"pages": {k: v for k, v in old.items() if k != "two"}})
    assert (("", "link") in got.broken()) is broken
    if broken:
        assert got.cause("") == ("removed", "Detail")
        assert got.doc["headline"] == "1 visual breaks"


def test_a_button_to_a_removed_bookmark(compare):
    pages = edited(lambda p: p["one"][1].update(d=button("v4", "b1", "Bookmark", "bookmark")))
    got = compare({"pages": pages, "bookmarks": [{"name": "b1"}]}, {"pages": pages})
    assert ("", "link") in got.broken()


def test_a_tooltip_page(compare):
    tip = {"visualTooltip": [{"properties": {"section": lit("'p2'"), "type": lit("'Canvas'")}}]}
    old = edited(lambda p: visual(p, "one", "b")["visual"]["visualContainerObjects"].update(tip))
    got = compare({"pages": old}, {"pages": {k: v for k, v in old.items() if k != "two"}})
    assert ("Doubled", "link") in got.broken()


def test_a_name_taken_over_by_another_measure(compare):
    """Goal becomes Aim, and a new measure is called Goal: the KPI silently shows something else."""
    new = swap(
        ("tables/Sales.tmdl", "measure Goal = 5", "measure Aim = 5"),
        (
            "tables/Sales.tmdl",
            "\tmeasure Unused",
            "\tmeasure Goal = 99\n\t\tlineageTag: m99\n\n\tmeasure Unused",
        ),
    )
    got = compare(new={"files": new})
    e = got.entry("Kpi")
    assert (e["change"], e["effect"]) == ("rewritten", "numbers")
    assert e["details"][0]["note"] == "The text is the same, but a name in it now means something else."
    assert "Target" in got.touched("Kpi")


@pytest.mark.parametrize("name", ["KindOrder", "Day"])
def test_what_names_a_removed_column_breaks_and_does_not_change(compare, name):
    text = re.sub(rf"(?ms)^\tcolumn {name}\n.*?(?=^\t\w)", "", MODEL["tables/Sales.tmdl"], count=1)
    got = compare(new={"files": {**MODEL, "tables/Sales.tmdl": text}})
    assert got.changes() == {(name, "column"): ("removed", "breaks")}


def test_a_column_s_place_taken_by_a_measure_of_its_name(compare):
    """SUM(Sales[Amount]) is an error once Amount is a measure."""
    old = swap(("tables/Sales.tmdl", "measure Unused = 7", "measure amount = 7"))
    text = re.sub(r"(?ms)^\tcolumn Amount\n.*?(?=^\t\w)", "", old["tables/Sales.tmdl"], count=1)
    got = compare({"files": old}, {"files": {**old, "tables/Sales.tmdl": text}})
    assert ("Total", "dax") in got.broken()
    assert got.changes() == {("Amount", "column"): ("removed", "breaks")}


def test_removing_anything_used_breaks_something(tmp_path):
    for i, (file, name) in enumerate(
        [("Sales", n) for n in ("Total", "Double", "Rate", "Taxed", "Goal", "Kpi")]
        + [("Sales", n) for n in ("Amount", "Kind", "KindOrder", "Day")]
        + [("Date", n) for n in ("Day", "Month")]
        + [("Region", "Name"), ("CG", "Item")]
    ):
        path = f"tables/{file}.tmdl"
        text = re.sub(rf"(?ms)^\t(?:measure|column) {name}(?: |$).*?(?=^\t\w|\Z)", "", MODEL[path], count=1)
        assert text != MODEL[path]
        got = Compare(tmp_path / str(i), new={"files": {**MODEL, path: text}})
        assert got.doc["broken"], name
        assert [c["effect"] for c in got.doc["changes"] if c["change"] == "removed"] == ["breaks"], name


# ---------------------------------------------------------------- symmetry


def test_swapping_the_sides_swaps_added_and_removed(tmp_path):
    new = {"files": {k: v for k, v in MODEL.items() if k != "tables/CG.tmdl"}, "pages": {k: v for k, v in PAGES.items() if k != "three"}}  # fmt: skip
    there = Compare(tmp_path / "a", None, dict(new)).doc["changes"]
    back = Compare(tmp_path / "b", dict(new), None).doc["changes"]
    flip = {"added": "removed", "removed": "added"}
    key = lambda c: (c["kind"], (c["new"] or c["old"])["name"])  # noqa: E731
    assert {(*key(c), c["change"]) for c in there} == {
        (*key(c), flip.get(c["change"], c["change"])) for c in back
    }


# ---------------------------------------------------------------- other projects and formats


def test_two_copies_without_logical_ids_are_compared(compare):
    got = compare(
        {"tags": False},
        {"tags": False, **model(("tables/Sales.tmdl", "measure Unused = 7", "measure Unused = 8"))},
    )
    assert got.changes() == {("Unused", "measure"): ("rewritten", "none")}


def test_a_copy_with_other_logical_ids_is_compared(compare):
    def other(root):
        platform(root / "Shop.SemanticModel", "22222222-aaaa-4bbb-8ccc-000000000001", "Shop")
        platform(root / "Shop.Report", "22222222-aaaa-4bbb-8ccc-000000000002", "Shop")

    got = compare(new={"_after": other})
    assert got.doc["changes"] == [] and got.doc["broken"] == []


def test_an_added_report(tmp_path):
    old, new = build(tmp_path / "old"), build(tmp_path / "new")
    write_report(
        new / "Extra.Report", {"byPath": {"path": "../Shop.SemanticModel"}}, {"p": ({"name": "x"}, {})}
    )
    doc = impact(
        take(old)[0], take(new)[0], {"kind": "folder", "label": "a"}, {"kind": "folder", "label": "b"}
    )
    assert [(c["change"], c["kind"], c["new"]["name"], c["effect"]) for c in doc["changes"]] == [("added", "report", "Extra", "display")]  # fmt: skip


def test_tmdl_against_model_bim(tmp_path):
    from test_model_props import FULL_BIM, FULL_TMDL
    from test_objects import write_bim

    for name in ("old", "new"):
        write_report(
            tmp_path / name / "S.Report",
            {"byPath": {"path": "../S.SemanticModel"}},
            {"p": ({"name": "p"}, {})},
        )
    write_tmdl(tmp_path / "old" / "S.SemanticModel", FULL_TMDL)
    write_bim(tmp_path / "new" / "S.SemanticModel", FULL_BIM)
    sides = [take(tmp_path / n)[0] for n in ("old", "new")]
    doc = impact(*sides, {"kind": "folder", "label": "a"}, {"kind": "folder", "label": "b"})
    assert doc["changes"] == []
    assert any("TMDL" in n and "model.bim" in n for n in doc["notes"])


# ---------------------------------------------------------------- what couldn't be read


def conflict(path):
    def spoil(root):
        f = root / path
        f.write_text("<<<<<<< HEAD\n{" + f.read_text(encoding="utf-8"), encoding="utf-8")

    return spoil


def test_a_visual_that_cannot_be_read_is_not_removed(compare):
    got = compare(new={"_after": conflict("Shop.Report/definition/pages/one/visuals/a/visual.json")})
    assert got.doc["changes"] == [] and got.doc["broken"] == []
    assert got.doc["headline"].startswith("Incomplete: 1 file couldn't be read.")
    assert got.doc["incomplete"] == [
        {"side": "new", "item": R, "path": "definition/pages/one/visuals/a/visual.json", "name": "Shop"}
    ]


def test_a_page_that_cannot_be_read_is_not_removed(compare):
    got = compare({"_after": conflict("Shop.Report/definition/pages/two/page.json")})
    assert got.doc["changes"] == [] and got.doc["broken"] == []
    assert got.doc["headline"].startswith("Incomplete")


def test_a_model_file_that_cannot_be_read_removes_and_breaks_nothing(tmp_path):
    old, new = take(build(tmp_path / "old"))[0], take(build(tmp_path / "new"))[0]
    gone = f"{M}/table:t3"
    new["objects"] = [o for o in new["objects"] if not (o["id"] == gone or o["parent"] == gone)]
    new["edges"] = [e for e in new["edges"] if gone not in (e["from"], e["to"])]
    new["unread"] = [{"item": M, "path": "definition/tables/Region.tmdl"}]
    new["broken"] = [{"from": f"{R}/page:p2/visual:v6", "in": "field", "missing": {"kind": "column", "table": "Region", "name": "Name"}}]  # fmt: skip
    doc = impact(old, new, {"kind": "folder", "label": "a"}, {"kind": "folder", "label": "b"})
    assert doc["changes"] == [] and doc["broken"] == []
    assert doc["headline"].startswith("Incomplete")


# ---------------------------------------------------------------- findings


def test_findings_new_and_fixed(compare):
    got = compare(
        new=model(
            (
                "tables/Sales.tmdl",
                "\tmeasure Unused = 7\n\t\tlineageTag: m5\n\n",
                "\tmeasure Spare = 7\n\t\tlineageTag: m55\n\n",
            )
        )
    )
    new = {(f["rule"], f["label"]) for f in got.doc["findings"]["new"]}
    fixed = {(f["rule"], f["label"]): f for f in got.doc["findings"]["fixed"]}
    assert ("MEASURES_NOT_USED_IN_REPORTS", "Spare") in new
    assert fixed["MEASURES_NOT_USED_IN_REPORTS", "Unused"]["removed"] is True


def test_a_renamed_object_s_findings_are_neither(compare):
    got = compare(new=model(("tables/Sales.tmdl", "measure Unused", "measure Spare")))
    assert got.doc["findings"] == {"new": [], "fixed": []}


def test_rules_only_one_version_has_are_left_out(tmp_path):
    old, new = take(build(tmp_path / "old"))[0], take(build(tmp_path / "new"))[0]
    old["rules"] = [r for r in old["rules"] if r["id"] != "MEASURES_NOT_USED_IN_REPORTS"]
    old["findings"] = [f for f in old["findings"] if f["rule"] != "MEASURES_NOT_USED_IN_REPORTS"]
    old["generator"]["version"] = "1.0.0"
    doc = impact(old, new, {"kind": "folder", "label": "a"}, {"kind": "folder", "label": "b"})
    assert doc["findings"] == {"new": [], "fixed": []}
    assert any("1.0.0" in n for n in doc["notes"])


# ---------------------------------------------------------------- the document


def test_the_document(compare):
    got = compare(
        new=model(
            (
                "tables/Sales.tmdl",
                "\tmeasure Total = SUM(Sales[Amount])\n\t\tlineageTag: m1\n\t\tformatString: 0\n",
                "",
            )
        )
    )
    doc = got.doc
    assert doc["format"] == "trailsbi-impact" and doc["schemaVersion"] == "1.0"
    assert (doc["old"], doc["new"]) == (
        {"kind": "folder", "label": "old"},
        {"kind": "folder", "label": "new"},
    )
    s = doc["summary"]
    assert s["changes"] == {"removed": 1}
    assert s["broken"] == {"measure": 2, "visual": 4}
    assert (s["touchedVisuals"], s["touchedPages"], s["touchedReports"]) == (4, 2, 1)
    assert s["alreadyBroken"] == 0 and s["fixed"] == 0
    assert doc["checked"]["reports"] == ["Shop"]
    assert any("bookmarks" in x for x in doc["checked"]["notChecked"])


def test_it_is_the_same_every_time(tmp_path):
    new = model(("tables/Sales.tmdl", "SUM(Sales[Amount])", "1"), ("roles/R.tmdl", "West", "East"))
    a, b = (Compare(tmp_path / n, None, dict(new)).doc for n in ("a", "b"))
    assert json.dumps(a) == json.dumps(b)


def test_it_does_not_change_the_snapshots(tmp_path):
    old, new = (
        take(build(tmp_path / "old"))[0],
        take(build(tmp_path / "new", **model(("tables/Sales.tmdl", "Total", "Net"))))[0],
    )
    before = json.dumps([old, new])
    impact(old, new, {"kind": "folder", "label": "a"}, {"kind": "folder", "label": "b"})
    assert json.dumps([old, new]) == before
