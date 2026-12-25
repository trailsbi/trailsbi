# SPDX-License-Identifier: Apache-2.0
"""What a saved run holds: everything TrailsBI knows about a project, except data."""

from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from test_ids import (
    CHART,
    MODEL_ID,
    REPORT_ID,
    M,
    R,
    by_connection,
    by_path,
    platform,
    write_json,
    write_report,
)
from test_objects import write_tmdl
from trailsbi.cli import main, read, run

SCHEMA = Path(__file__).parents[1] / "docs" / "schemas" / "snapshot-1.0.schema.json"

MODEL = {
    "database.tmdl": "database\n\tcompatibilityLevel: 1601\n",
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
    "roles/R.tmdl": 'role R\n\tmodelPermission: read\n\n\ttablePermission Sales = Sales[Region] = "West"\n',
    "tables/Sales.tmdl": """table Sales
	lineageTag: t1

	measure Total = SUM(Sales[Amount])
		lineageTag: m1

		formatStringDefinition = IF([Rate] > 1, "0", "0.0")

		kpi
			targetExpression = [Goal]

	measure Goal = 5
		lineageTag: m2

	measure Rate = 1
		lineageTag: m3

	measure Taxed = AddTax([Total])
		lineageTag: m4

	measure Lost = [Nowhere] + Sales[Gone]
		lineageTag: m5

	column Day
		dataType: dateTime
		lineageTag: c1
		sourceColumn: Day
		sortByColumn: Amount

	column Amount
		dataType: double
		lineageTag: c2
		sourceColumn: Amount

	column Region
		dataType: string
		lineageTag: c3
		sourceColumn: Region

	column Twice = [Amount] * 2
		lineageTag: c4

	hierarchy Geo
		lineageTag: h1

		level Region
			lineageTag: l1
			column: Region

	partition Sales = m
		mode: import
		source = Orders
""",
    "tables/Date.tmdl": """table Date
	lineageTag: t2

	column Day
		dataType: dateTime
		lineageTag: c5
		sourceColumn: Day

	partition Date = m
		mode: import
		source =
				let
					Source = Excel.Workbook(File.Contents("C:\\Users\\sara\\Dates.xlsx"))
				in
					Source
""",
    "tables/Typed.tmdl": """table Typed
	lineageTag: t3

	column Name
		lineageTag: c6
		sourceColumn: Name

	partition Typed = m
		mode: import
		source = #table({"Name"}, {{"Contoso"}})
""",
}


def column(table, name):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def measure(table, name):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def level(table, hierarchy, name):
    inside = {"Hierarchy": {"Expression": {"SourceRef": {"Entity": table}}, "Hierarchy": hierarchy}}
    return {"HierarchyLevel": {"Expression": inside, "Level": name}}


def picked(table, name, value="'Contoso'", filter_name="f1"):
    where = {
        "Condition": {
            "In": {"Expressions": [column(table, name)], "Values": [[{"Literal": {"Value": value}}]]}
        }
    }
    return {
        "name": filter_name,
        "field": column(table, name),
        "type": "Categorical",
        "filter": {"Version": 2, "From": [{"Name": "s", "Entity": table, "Type": 0}], "Where": [where]},
    }


def chart(name, title=None, **roles):
    state = {r: {"projections": [{"field": f} for f in fields]} for r, fields in roles.items()}
    visual = {**CHART, "query": {"queryState": state}}
    if title:
        text = {"expr": {"Literal": {"Value": f"'{title}'"}}}
        visual["visualContainerObjects"] = {"title": [{"properties": {"text": text}}]}
    return {"name": name, "position": {"x": 1, "y": 2, "width": 3, "height": 4}, "visual": visual}


PAGES = {
    "one": (
        {"name": "p1", "displayName": "Overview", "filterConfig": {"filters": [picked("Sales", "Region")]}},
        {
            "a": chart(
                "v1",
                "Sales by region",
                Category=[column("Sales", "Region")],
                Y=[measure("Sales", "Total"), measure("Sales", "Missing")],
            ),
            "b": chart("v2", None, Rows=[level("Sales", "Geo", "Region")], Y=[measure("Date", "Total")]),
            "c": {"name": "v3", "visual": {"visualType": "textbox"}, "parentGroupName": "g1"},
            "d": {"name": "g1", "visualGroup": {"displayName": "Header", "groupMode": "ScaleMode"}},
        },
    ),
    "two": ({"name": "p2", "displayName": "Detail", "visibility": "HiddenInViewMode"}, {}),
}


def project(root, pages=PAGES, files=MODEL, ref=None, measures=()):
    model, rep = root / "Shop.SemanticModel", root / "Shop.Report"
    write_tmdl(model, files)
    write_report(rep, ref or by_path("Shop"), pages, measures)
    platform(model, MODEL_ID, "Shop")
    platform(rep, REPORT_ID, "Shop")
    write_json(
        rep / "definition" / "report.json",
        {
            "filterConfig": {"filters": [picked("Sales", "Day")]},
            "settings": {"useStylableVisualContainerHeader": True},
        },
    )
    write_json(
        rep / "definition" / "pages" / "pages.json", {"pageOrder": ["p2", "p1"], "activePageName": "p1"}
    )
    return root


def take(root, **kw):
    """The snapshot that a run of the project saves, and its text."""
    with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, TRAILSBI_HISTORY=str(Path(d, "runs"))):
        run(root, **{"output": Path(d, "page.html"), "save": True, **kw})
        (file,) = Path(d, "runs").glob("*/*.json.gz")
        text = gzip.decompress(file.read_bytes()).decode("utf-8")
    doc = json.loads(text)
    check(doc)
    return doc, text


def whole(root):
    """What diff compares when it's given a folder: the snapshot with its codes."""
    got = read([str(root)], None)[0]
    check(got)
    return got


@pytest.fixture
def doc(tmp_path, capsys):
    got = take(project(tmp_path / "Shop"))[0]
    capsys.readouterr()
    return got


def objects(doc):
    return {o["id"]: o for o in doc["objects"]}


def edges(doc, kind=None):
    return {(e["from"], e["to"], e["kind"]): e for e in doc["edges"] if kind in (None, e["kind"])}


# ---------------------------------------------------------------- the schema


def check_schema(doc, file):
    """Checks a document against a schema, as far as ours use JSON Schema."""
    schema = json.loads(file.read_text(encoding="utf-8"))
    types = {
        "object": dict,
        "array": list,
        "string": str,
        "boolean": bool,
        "integer": int,
        "null": type(None),
    }

    def visit(value, rule, path):
        if "$ref" in rule:
            rule = schema["$defs"][rule["$ref"].rsplit("/", 1)[1]]
        kinds = rule.get("type")
        if kinds:
            kinds = kinds if isinstance(kinds, list) else [kinds]
            ok = any(isinstance(value, types[k]) and not (k == "integer" and value is True) for k in kinds)
            assert ok, f"{path}: {value!r} is not {kinds}"
        assert "const" not in rule or value == rule["const"], f"{path}: {value!r}"
        known = rule.get("examples", [value])  # an open list, for later versions to add to
        assert value in known, f"{path}: {value!r} is not in {known}"
        if "pattern" in rule and isinstance(value, str):
            assert re.search(rule["pattern"], value), f"{path}: {value!r}"
        if isinstance(value, dict):
            for key in rule.get("required", []):
                assert key in value, f"{path}: no {key}"
            props = rule.get("properties", {})
            for key, v in value.items():
                if key in props:
                    visit(v, props[key], f"{path}.{key}")
                else:
                    extra = rule.get("additionalProperties", not props)
                    assert extra is not False, f"{path}: {key} is not in the schema"
                    if isinstance(extra, dict):
                        visit(v, extra, f"{path}.{key}")
        if isinstance(value, list) and "items" in rule:
            for i, v in enumerate(value):
                visit(v, rule["items"], f"{path}[{i}]")

    visit(doc, schema, "$")


def check(doc):
    check_schema(doc, SCHEMA)
    ids = [o["id"] for o in doc["objects"]] + [i["id"] for i in doc["items"]]
    assert len(set(ids)) == len(ids), "an ID is used twice"
    for e in doc["edges"]:
        assert e["from"] in ids and e["to"] in ids, f"{e} leads nowhere"
    for b in doc["broken"]:
        assert b["from"] in ids, f"{b} is from nowhere"
    for f in doc["findings"]:
        assert f["object"] is None or f["object"] in ids, f"{f} is about nothing"
    for o in doc["objects"]:
        assert o["parent"] in ("", *ids), f"{o['id']} is in nothing"


# ---------------------------------------------------------------- what is in it


def test_the_document_says_what_it_is(doc):
    from trailsbi.brand import VERSION

    assert list(doc) == [
        "format",
        "schemaVersion",
        "generator",
        "project",
        "selection",
        "items",
        "objects",
        "edges",
        "broken",
        "unread",
        "rules",
        "findings",
        "readiness",
        "notes",
    ]
    assert doc["format"] == "trailsbi-snapshot"
    assert doc["schemaVersion"] == "1.0"
    assert doc["generator"] == {"name": "TrailsBI", "version": VERSION}
    assert doc["project"] == {"name": "Shop", "workspace": False, "workspaces": []}


def test_items_are_the_model_and_the_report(doc):
    model, report = sorted(doc["items"], key=lambda i: i["kind"], reverse=True)
    assert (model["id"], model["kind"], model["name"], model["path"], model["format"]) == (
        M,
        "semanticModel",
        "Shop",
        "Shop.SemanticModel",
        "TMDL",
    )
    assert model["props"] == {"compatibilityLevel": 1601, "culture": "en-US"}
    assert (report["id"], report["kind"], report["semanticModel"], report["format"]) == (
        R,
        "report",
        M,
        "PBIR",
    )
    files = report["files"]
    assert files["definition/pages/pages.json"] == {"pageOrder": ["p2", "p1"], "activePageName": "p1"}
    assert files["definition/report.json"]["settings"] == {"useStylableVisualContainerHeader": True}
    assert files["definition.pbir"]["datasetReference"] == by_path("Shop")
    assert not any("visual.json" in f or "page.json" in f for f in files)


def test_objects_have_their_code_and_properties(doc):
    got = objects(doc)
    total = got[f"{M}/measure:m1"]
    assert total == {
        "id": f"{M}/measure:m1",
        "kind": "measure",
        "name": "Total",
        "item": M,
        "parent": f"{M}/table:t1",
        "idFrom": "lineageTag",
        "tag": "m1",
        "props": {},
        "expressions": [
            {"property": "expression", "language": "DAX", "text": "SUM(Sales[Amount])"},
            {"property": "formatStringDefinition", "language": "DAX", "text": 'IF([Rate] > 1, "0", "0.0")'},
            {"property": "kpi.targetExpression", "language": "DAX", "text": "[Goal]"},
        ],
    }
    partition = got[f"{M}/table:t2/partition:~Date"]
    assert 'File.Contents("C:\\Users\\sara\\Dates.xlsx")' in partition["expressions"][0]["text"]
    assert got[f"{M}/expression:e1"]["parameter"] is True
    assert "parameter" not in got[f"{M}/expression:e2"]
    assert got[f"{M}/table:t1"]["tableKind"] == "data"


def test_properties_that_name_an_object_give_its_id(doc):
    got = objects(doc)
    assert got[f"{M}/column:c1"]["props"]["sortByColumn"] == f"{M}/column:c2"
    assert got[f"{M}/level:l1"]["props"]["column"] == f"{M}/column:c3"
    assert got[f"{M}/relationship:r1"]["props"] == {
        "crossFilteringBehavior": "oneDirection",
        "fromCardinality": "many",
        "fromColumn": f"{M}/column:c1",
        "isActive": True,
        "toCardinality": "one",
        "toColumn": f"{M}/column:c5",
    }


@pytest.mark.parametrize(
    "text, want",
    [
        ("table T\n\n\tpartition T = calculated\n\t\tsource = FILTER(Sales, TRUE())\n", "calculated"),
        (
            'table T\n\n\tpartition T = calculated\n\t\tsource = {("a", NAMEOF(Sales[Total]), 0)}\n',
            "fieldParameter",
        ),
        ("table T\n\n\tcalculationGroup\n\n\t\tcalculationItem A = 1\n", "calculationGroup"),
        ("table T\n\n\tpartition T = m\n\t\tsource = 1\n", "data"),
    ],
)
def test_the_kind_of_a_table(tmp_path, text, want):
    got = objects(take(project(tmp_path / "Shop", files={**MODEL, "tables/T.tmdl": text}))[0])
    assert got[f"{M}/table:~T"]["tableKind"] == want


def test_an_automatic_date_table_is_marked(tmp_path):
    files = {**MODEL, "tables/L.tmdl": "table LocalDateTable_1\n\tlineageTag: t9\n"}
    got = objects(take(project(tmp_path / "Shop", files=files))[0])
    assert got[f"{M}/table:t9"]["generated"] is True and "generated" not in got[f"{M}/table:t1"]


def test_pages_and_visuals_have_their_definitions(doc):
    got = objects(doc)
    page = got[f"{R}/page:p1"]
    assert (page["name"], page["props"]) == ("Overview", {"order": 1})
    assert page["definition"]["displayName"] == "Overview"
    assert got[f"{R}/page:p2"]["props"] == {"order": 0}
    assert got[f"{R}/page:p2"]["definition"]["visibility"] == "HiddenInViewMode"
    visual = got[f"{R}/page:p1/visual:v1"]
    assert visual["name"] == "Sales by region" and visual["props"] == {"visualType": "barChart"}
    assert visual["definition"]["position"] == {"x": 1, "y": 2, "width": 3, "height": 4}
    assert visual["definition"]["visual"]["visualContainerObjects"]["title"]
    assert got[f"{R}/page:p1/visual:v3"]["definition"]["parentGroupName"] == "g1"
    assert got[f"{R}/page:p1/visualGroup:g1"]["name"] == "Header"
    assert got[f"{R}/filters"]["kind"] == "reportFilters"


def test_mobile_layouts_and_bookmarks_are_kept(tmp_path):
    root = project(tmp_path / "Shop")
    d = root / "Shop.Report" / "definition"
    write_json(d / "pages" / "one" / "visuals" / "a" / "mobile.json", {"position": {"x": 9}})
    state = {"filters": {"byExpr": [picked("Sales", "Region")]}}
    write_json(d / "bookmarks" / "b1.bookmark.json", {"name": "b1", "explorationState": state})
    got = take(root)[0]
    assert objects(got)[f"{R}/page:p1/visual:v1"]["mobile"] == {"position": {"x": 9}}
    report = next(i for i in got["items"] if i["kind"] == "report")
    assert report["files"]["definition/bookmarks/b1.bookmark.json"]["explorationState"] == state


def test_pages_outside_the_page_order_come_last_by_name(tmp_path):
    pages = {d: ({"name": d, "displayName": n}, {}) for d, n in (("a", "Zoo"), ("b", "Ant"), ("p1", "Mid"))}
    got = objects(take(project(tmp_path / "Shop", pages=pages))[0])
    assert [got[f"{R}/page:{p}"]["props"]["order"] for p in ("p1", "b", "a")] == [0, 1, 2]


def test_sources_have_their_full_address(doc):
    got = {o["name"]: o for o in doc["objects"] if o["kind"] == "source"}
    assert got["srv / db"]["id"] == "source:~sql.database|srv|db"
    assert got["srv / db"]["connector"] == "SQL Server"
    assert got["srv / db"]["address"] == ["srv", "db"]
    assert got["Dates.xlsx"]["address"] == ["C:\\Users\\sara\\Dates.xlsx"]


def test_copilot_files_and_images_are_listed(tmp_path):
    root = project(tmp_path / "Shop")
    write_json(root / "Shop.SemanticModel" / "definition.pbism", {"version": "4.2"})
    (root / "Shop.SemanticModel" / "Copilot" / "Instructions").mkdir(parents=True)
    (root / "Shop.SemanticModel" / "Copilot" / "Instructions" / "instructions.md").write_text(
        "Use net sales."
    )
    image = root / "Shop.Report" / "StaticResources" / "logo.png"
    image.parent.mkdir()
    image.write_bytes(b"\x89PNG")
    write_json(root / "Shop.SemanticModel" / ".pbi" / "localSettings.json", {"user": "ann"})
    got, text = take(root)
    files = {i["kind"]: i["files"] for i in got["items"]}
    assert files["semanticModel"]["definition.pbism"] == {"version": "4.2"}
    assert files["semanticModel"]["Copilot/Instructions/instructions.md"] == "Use net sales."
    assert files["report"]["StaticResources/logo.png"].keys() == {"fingerprint"}
    assert "localSettings" not in text


# ---------------------------------------------------------------- what uses what


def test_edges_from_sources_to_tables(doc):
    got = edges(doc, "data")
    sql = "source:~sql.database|srv|db"
    assert (sql, f"{M}/expression:e2", "data") in got
    assert (f"{M}/expression:e2", f"{M}/table:t1", "data") in got
    param = got[f"{M}/expression:e1", f"{M}/expression:e2", "data"]
    assert (param["roles"], param["transformation"]) == (["parameter"], "INDIRECT/CONDITIONAL")
    assert got[sql, f"{M}/expression:e2", "data"]["transformation"] == "DIRECT/TRANSFORMATION"


def test_edges_inside_the_model(doc):
    got = edges(doc)
    assert (f"{M}/table:t1", f"{M}/column:c1", "contains") in got
    assert (f"{M}/column:c3", f"{M}/level:l1", "contains") in got
    assert (f"{M}/table:t1", f"{M}/measure:m1", "home") in got
    assert got[f"{M}/column:c2", f"{M}/column:c1", "sort"]["transformation"] == "INDIRECT/SORT"


def test_edges_from_every_expression(doc):
    got = {
        (e["from"].split("/")[-1], e["to"].split("/")[-1], e.get("property"))
        for e in doc["edges"]
        if e["kind"] == "dax"
    }
    assert {
        ("column:c2", "measure:m1", None),
        ("measure:m3", "measure:m1", "formatStringDefinition"),
        ("measure:m2", "measure:m1", "kpi.targetExpression"),
        ("measure:m1", "measure:m4", None),
        ("function:f1", "measure:m4", None),
        ("measure:m3", "function:f1", None),
        ("column:c2", "column:c4", None),
        ("column:c3", "tablePermission:t1", "filterExpression"),
    } <= got


def test_a_column_name_that_could_be_from_several_tables_is_marked(tmp_path):
    files = {**MODEL, "tables/X.tmdl": "table X\n\n\tmeasure Unsure = MAX([Day])\n"}
    got = take(project(tmp_path / "Shop", files=files))[0]
    to = f"{M}/table:~X/measure:~Unsure"
    found = {e["from"]: e.get("ambiguous") for e in got["edges"] if e["to"] == to and e["kind"] == "dax"}
    assert found == {f"{M}/column:c1": True, f"{M}/column:c5": True}


def test_edges_to_visuals_and_pages(doc):
    got = edges(doc)
    v = f"{R}/page:p1/visual:v1"
    assert got[f"{M}/column:c3", v, "visual"]["roles"] == ["Category"]
    assert got[f"{M}/measure:m1", v, "visual"] == {
        "from": f"{M}/measure:m1",
        "to": v,
        "kind": "visual",
        "roles": ["Y"],
        "transformation": "DIRECT/IDENTITY",
    }
    assert (f"{M}/level:l1", f"{R}/page:p1/visual:v2", "visual") in got
    assert (v, f"{R}/page:p1", "page") in got
    assert got[f"{M}/column:c3", f"{R}/page:p1", "page"]["roles"] == ["Filter"]
    assert got[f"{M}/column:c1", f"{R}/filters", "page"]["transformation"] == "INDIRECT/FILTER"


def test_two_visuals_with_one_name_keep_their_own_fields(tmp_path):
    visuals = {
        "a": chart("v", None, Y=[measure("Sales", "Total")]),
        "b": chart("v", None, Y=[measure("Sales", "Goal")]),
    }
    got = edges(take(project(tmp_path / "Shop", pages={"p": ({"name": "p1"}, visuals)}))[0], "visual")
    assert set(got) == {
        (f"{M}/measure:m1", f"{R}/page:p1/visual:~a", "visual"),
        (f"{M}/measure:m2", f"{R}/page:p1/visual:~b", "visual"),
    }


def test_a_report_measure(tmp_path):
    ms = [{"name": "Big", "expression": "CALCULATE([Total], Sales[Amount] > 1)", "formatString": "0"}]
    pages = {"p": ({"name": "p1"}, {"a": chart("v1", None, Y=[measure("Sales", "Big")])})}
    got = take(project(tmp_path / "Shop", pages=pages, measures=ms))[0]
    big = objects(got)[f"{R}/measure:~Big"]
    assert big["reportMeasure"] is True and big["props"]["formatString"] == "0"
    assert big["expressions"][0]["text"] == ms[0]["expression"]
    assert {
        (f"{M}/measure:m1", big["id"], "dax"),
        (f"{M}/column:c2", big["id"], "dax"),
        (big["id"], f"{R}/page:p1/visual:v1", "visual"),
    } <= set(edges(got))


# ---------------------------------------------------------------- what is broken


def test_broken_references(doc):
    got = {
        (
            b["from"].split("/", 1)[1],
            b["in"],
            b["missing"]["kind"],
            b["missing"]["table"],
            b["missing"]["name"],
        )
        for b in doc["broken"]
    }
    assert got == {
        ("page:p1/visual:v1", "field", "measure", "Sales", "Missing"),
        ("page:p1/visual:v2", "field", "measure", "Date", "Total"),  # it is in Sales: the visual is broken
        ("measure:m5", "dax", "column", "Sales", "Gone"),
        ("measure:m5", "dax", "measure", "", "Nowhere"),
    }
    field = next(b for b in doc["broken"] if b["missing"]["name"] == "Missing")
    assert field["roles"] == ["Y"]


@pytest.mark.parametrize(
    "file, old, new, want",
    [
        (
            "tables/Sales.tmdl",
            "sortByColumn: Amount",
            "sortByColumn: Nope",
            ("sort", "column", "Sales", "Nope"),
        ),
        ("tables/Sales.tmdl", "column: Region", "column: Nope", ("hierarchy", "column", "Sales", "Nope")),
        ("relationships.tmdl", "Date.Day", "Date.Nope", ("relationship", "column", "Date", "Nope")),
        ("relationships.tmdl", "Date.Day", "Nope.Day", ("relationship", "table", "Nope", "Nope")),
        ("roles/R.tmdl", "Sales[Region]", "Sales[Nope]", ("dax", "column", "Sales", "Nope")),
        (
            "roles/R.tmdl",
            "tablePermission Sales",
            "tablePermission Nope",
            ("property", "table", "Nope", "Nope"),
        ),
    ],
)
def test_broken_references_in_the_model(tmp_path, file, old, new, want):
    assert old in MODEL[file]
    files = {**MODEL, file: MODEL[file].replace(old, new)}
    got = take(project(tmp_path / "Shop", pages={}, files=files))[0]
    found = {(b["in"], *(b["missing"][k] for k in ("kind", "table", "name"))) for b in got["broken"]}
    assert want in found


@pytest.mark.parametrize(
    "dax",
    [
        'SUMMARIZE(Sales, Sales[Region], "New", 1, "Other", [New])',
        "VAR t = ADDCOLUMNS(Sales, \"@x\", 1) RETURN SUMX(t, [@x])",
        "SELECTCOLUMNS({1, 2}, \"v\", [Value])",
        "Sales[Day].[Year]",
        "GENERATESERIES(1, 5)",
        "MAXX(CALENDAR(1, 2), [Date])",
        '"[Not a measure]" // [Not one either]',
        "COUNTROWS(INFO.TABLES()) + MAXX(INFO.TABLES(), [ID])",
        "MAXX(AddTax(1), [Whatever])",
    ],
)  # fmt: skip
def test_names_dax_makes_itself_are_not_broken(tmp_path, dax):
    files = {**MODEL, "tables/X.tmdl": f"table X\n\n\tmeasure M = {dax}\n"}
    got = take(project(tmp_path / "Shop", pages={}, files=files))[0]
    assert [b for b in got["broken"] if b["from"].endswith("measure:~M")] == []


@pytest.mark.parametrize("part", ["Goal", "Status", "Trend"])
def test_a_kpi_s_own_parts_are_not_broken(tmp_path, part):
    files = {**MODEL, "tables/X.tmdl": f"table X\n\n\tmeasure M = Sales[_Total {part}]\n"}
    got = take(project(tmp_path / "Shop", pages={}, files=files))[0]
    to = f"{M}/table:~X/measure:~M"
    assert [b for b in got["broken"] if b["from"] == to] == []
    assert (f"{M}/measure:m1", to, "dax") in edges(got)
    files["tables/X.tmdl"] = files["tables/X.tmdl"].replace("_Total", "_Rate")  # not a KPI
    got = take(project(tmp_path / "Again", pages={}, files=files))[0]
    assert [b["missing"]["name"] for b in got["broken"] if b["from"] == to] == [f"_Rate {part}"]


def test_a_model_that_cannot_be_read_breaks_nothing(tmp_path):
    ref = by_connection("Data Source=powerbi://api.powerbi.com/v1.0/myorg/WS;Initial Catalog=Finance")
    root = project(tmp_path / "Shop", ref=ref)
    shutil.rmtree(root / "Shop.SemanticModel")
    got = take(root)[0]
    assert got["broken"] == []
    item = next(i for i in got["items"] if i["kind"] == "semanticModel")
    assert (item["id"], item["published"], item["name"]) == ("published:~Finance", True, "Finance")
    ext = objects(got)["published:~Finance/table:~Sales/measure:~Total"]
    assert (ext["external"], ext["item"], ext["parent"]) == (True, item["id"], item["id"])
    assert (ext["id"], f"{R}/page:p1/visual:v1", "visual") in edges(got)


def test_a_live_connection(tmp_path):
    root = project(tmp_path / "Shop")
    shutil.rmtree(root / "Shop.SemanticModel" / "definition")
    conn = "Data Source=asazure://x.asazure.windows.net/srv;Initial Catalog=Cube;Password=hunter2"
    write_json(root / "Shop.SemanticModel" / "modelReference.json", {"connectionString": conn})
    got = take(root)[0]
    assert got["broken"] == []
    model = next(i for i in got["items"] if i["kind"] == "semanticModel")
    assert model["live"]["database"] == "Cube"
    source = next(o for o in got["objects"] if o["kind"] == "source")
    assert (source["id"], M, "data") in edges(got)
    assert f"{M}/table:~Sales/measure:~Total" in objects(got)


def test_a_column_of_automatic_date_tables_is_not_guessed(tmp_path):
    auto = {f"tables/L{i}.tmdl": f"table LocalDateTable_{i}\n\n\tcolumn Year\n" for i in (1, 2)}
    files = {**MODEL, **auto, "tables/X.tmdl": "table X\n\n\tmeasure M = MAX(Sales[Day].[Year])\n"}
    got = take(project(tmp_path / "Shop", pages={}, files=files))[0]
    to = f"{M}/table:~X/measure:~M"
    assert [e["from"] for e in got["edges"] if e["to"] == to and e["kind"] == "dax"] == [f"{M}/column:c1"]


# ---------------------------------------------------------------- health and readiness


def test_findings_and_readiness(doc):
    missing = [f for f in doc["findings"] if f["rule"] == "MISSING_FIELDS"]
    # what the model's DAX names, and the measure that v2 looks for in the wrong table, count too
    assert {f["label"] for f in missing} == {"Missing", "Nowhere", "Gone", "Total"}
    assert {(f["object"], f["area"]) for f in missing} == {(None, "health")}
    unused = [
        f for f in doc["findings"] if f["rule"] == "MEASURES_NOT_USED_IN_REPORTS" and f["label"] == "Taxed"
    ]
    assert unused[0]["object"] == f"{M}/measure:m4" and unused[0]["item"] == M
    rules = {r["id"]: r for r in doc["rules"]}
    assert rules["MISSING_FIELDS"]["severity"] == "error" and rules["MISSING_FIELDS"]["area"] == "health"
    assert {r["area"] for r in doc["rules"]} == {"health", "ai"}
    ready = doc["readiness"]
    scored = [r for r in doc["rules"] if r["area"] == "ai" and r["checked"] and r["scored"]]
    failing = {f["rule"] for f in doc["findings"] if f["area"] == "ai"}
    assert ready["scored"] == len(scored)
    assert ready["passed"] == sum(r["id"] not in failing for r in scored)
    assert ready["score"] == int(100 * ready["passed"] / ready["scored"] + 0.5)


# ---------------------------------------------------------------- what is not in it


def test_the_projects_own_place_is_not_in_it(tmp_path):
    root = project(tmp_path / "Secret place" / "Shop")
    (root / "Shop.Report" / "definition" / "pages" / "one" / "visuals" / "a" / "visual.json").write_text("{")
    _, text = take(root)
    assert "Secret place" not in text and str(tmp_path.name) not in text


def test_a_file_that_cannot_be_read_is_listed(tmp_path):
    root = project(tmp_path / "Shop")
    file = "definition/pages/one/visuals/a/visual.json"
    (root / "Shop.Report" / file).write_text("{", encoding="utf-8")
    got = take(root)[0]
    assert got["unread"] == [{"item": R, "path": file}]
    assert got["notes"] == []


def test_other_warnings_are_notes(tmp_path):
    tag = "\tmeasure A = 1\n\t\tlineageTag: m1\n"
    got = take(project(tmp_path / "Shop", files={**MODEL, "tables/X.tmdl": f"table X\n\n{tag}"}))[0]
    assert got["notes"] == [
        "Shop: measure A and measure Total have the same lineageTag, so they are followed by name."
    ]


def test_the_trailsbi_table_and_page_are_not_in_it(tmp_path):
    root = project(tmp_path / "Shop")
    assert main([str(root), "--embed"]) == 0
    got, text = take(root)
    assert "TrailsBI_Embedded" not in text and "trailsbiE7A4" not in text
    report = next(i for i in got["items"] if i["kind"] == "report")
    assert report["files"]["definition/pages/pages.json"]["pageOrder"] == ["p2", "p1"]


def test_the_page_embed_adds_is_not_in_it(fixtures, tmp_path, capsys):
    shutil.copytree(fixtures / "Shop", tmp_path / "Shop")
    before = take(tmp_path / "Shop")[0]
    assert main([str(tmp_path / "Shop"), "--embed"]) == 0
    assert "Added the TrailsBI page" in capsys.readouterr().out
    assert take(tmp_path / "Shop")[0] == before


def test_the_same_project_gives_the_same_bytes(tmp_path):
    here, there = project(tmp_path / "a" / "Shop"), tmp_path / "b b" / "Shop"
    shutil.copytree(here, there)
    for f in there.rglob("*"):
        if f.is_file():
            f.write_bytes(f.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    one, two = take(here)[1], take(there)[1]
    assert one == two
    assert "\r" not in one and one.endswith("}\n")


def test_every_run_gives_the_same_bytes(tmp_path):
    # Python orders sets of text differently in each process, unless told how.
    visual = chart("v1", None, Y=[measure("Sales", "Total")], Category=[column("Sales", "Region")])
    visual["filterConfig"] = {
        "filters": [picked("Sales", "Region"), picked("Sales", "Gone", filter_name="f2")]
    }
    visual["visual"]["query"]["sortDefinition"] = {"sort": [{"field": column("Sales", "Region")}]}
    ms = [{"name": "Big", "expression": "[Total] + [Goal] + [Rate] + [Nowhere]"}]
    root = project(tmp_path / "Shop", pages={"p": ({"name": "p1"}, {"a": visual})}, measures=ms)
    got = set()
    for seed in range(8):
        out = tmp_path / f"{seed}"
        env = {**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONPATH": os.pathsep.join(sys.path)}
        subprocess.run(
            [sys.executable, "-m", "trailsbi", str(root), "-o", str(tmp_path / "page.html")],
            env={**env, "TRAILSBI_HISTORY": str(out)},
            check=True,
            capture_output=True,
        )
        (file,) = out.glob("*/*.json.gz")
        got.add(file.read_bytes())
    assert len(got) == 1
    both = edges(json.loads(gzip.decompress(got.pop())))[f"{M}/column:c3", f"{R}/page:p1/visual:v1", "visual"]
    assert both["roles"] == ["Category", "Filter", "Sort"]
    assert both["transformation"] == "DIRECT/IDENTITY"


def test_each_object_is_on_a_line_of_its_own(tmp_path):
    doc, text = take(project(tmp_path / "Shop"))
    lines = text.splitlines()
    for o in doc["objects"]:
        assert sum(ln.startswith('{"id": ' + json.dumps(o["id"], ensure_ascii=False)) for ln in lines) == 1


# ---------------------------------------------------------------- workspaces, selections, filters


def workspace(root):
    for name in ("North", "South"):
        project(root / name)
        for suffix in ("SemanticModel", "Report"):
            (root / name / f"Shop.{suffix}").rename(root / name / f"{name}.{suffix}")
            (root / name / f"{name}.{suffix}" / ".platform").unlink()
        write_json(
            root / name / f"{name}.Report" / "definition.pbir",
            {"version": "4.0", "datasetReference": by_path(name)},
        )
    return root


def test_a_workspace(tmp_path):
    got = take(workspace(tmp_path / "WS"))[0]
    assert got["project"] == {"name": "WS", "workspace": True, "workspaces": ["WS"]}
    assert [i["id"] for i in got["items"]] == [
        "report:~North%2FNorth.Report",
        "report:~South%2FSouth.Report",
        "semanticModel:~North%2FNorth.SemanticModel",
        "semanticModel:~South%2FSouth.SemanticModel",
    ]
    assert got["selection"] == {
        "models": [],
        "reports": [],
        "workspaces": [],
        "withReports": False,
        "filter": None,
        "leftOut": [],
    }


def test_a_selection_is_recorded(tmp_path):
    got = take(workspace(tmp_path / "WS"), models=["North"], with_reports=True)[0]
    assert got["selection"]["models"] == ["North"] and got["selection"]["withReports"] is True
    assert got["selection"]["leftOut"] == [
        "report:~South%2FSouth.Report",
        "semanticModel:~South%2FSouth.SemanticModel",
    ]
    assert {i["id"] for i in got["items"]} == {
        "report:~North%2FNorth.Report",
        "semanticModel:~North%2FNorth.SemanticModel",
    }


def test_a_report_whose_model_is_left_out_still_names_it(tmp_path):
    got = take(workspace(tmp_path / "WS"), reports=["North"])[0]
    model = next(i for i in got["items"] if i["kind"] == "semanticModel")
    assert (model["id"], model["leftOut"]) == ("semanticModel:~North%2FNorth.SemanticModel", True)
    assert got["broken"] == []


def test_a_filter_is_recorded_with_what_it_left_out(tmp_path):
    rules = {"filter": {"exclude": {"visuals": {"*": {"Overview": ["Sales by region"]}}}}}
    write_json(tmp_path / "my filter.json", rules)
    got = take(project(tmp_path / "Shop"), filter_file=tmp_path / "my filter.json")[0]
    assert got["selection"]["filter"] == {
        "exclude": {"reports": [], "pages": {}, "visuals": rules["filter"]["exclude"]["visuals"]}
    }
    assert got["selection"]["leftOut"] == [f"{R}/page:p1/visual:v1"]
    assert f"{R}/page:p1/visual:v1" not in objects(got)


# ---------------------------------------------------------------- the command line


def test_a_run_writes_only_the_page_here(tmp_path, monkeypatch):
    root = project(tmp_path / "Shop")
    monkeypatch.chdir(tmp_path)
    assert main([str(root), "-o", "page.html"]) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Shop", "page.html"]


def test_the_repositorys_own_projects(fixtures, tmp_path, capsys):
    for name in ("Shop", "Legacy", "CalcGroups"):
        shutil.copytree(fixtures / name, tmp_path / name)
        got = take(tmp_path / name)[0]
        assert got["objects"] and got["edges"]
    legacy = take(tmp_path / "Legacy")[0]
    visual = next(o for o in legacy["objects"] if o["kind"] == "visual")
    assert isinstance(visual["definition"]["config"], dict)
    assert "dataTransforms" not in visual["definition"]
