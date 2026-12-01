# SPDX-License-Identifier: Apache-2.0
"""Every place in Microsoft's schemas that can refer to a field counts as a use of it: in Lineage,
Health and the snapshot."""

from __future__ import annotations

import copy

import pytest

from test_ids import write_json, write_report
from test_objects import write_bim, write_tmdl
from test_snapshot import take

# Nothing but the place its name says uses each of these. The one visual shows Shown.
MEASURES = [
    "KpiTarget",
    "KpiStatus",
    "KpiTrend",
    "DetailRows",
    "TableDetail",
    "NoSelection",
    "SeveralSelection",
    "InFunction",
    "InInnerFunction",
    "PageRefresh",
    "Unused",
]
COLUMNS = [
    "Amount",
    "Base",
    "GroupBy",
    "Variation",
    "VariationSource",
    "CalendarPrimary",
    "CalendarOther",
    "ParameterValues",
    "ColumnSecurity",
    "RowSecurity",
    "Grouping",
    "Drill",
    "UnusedColumn",
]

SALES = (
    'table Sales\n\tisHidden\n\n\tdefaultDetailRowsDefinition = SELECTCOLUMNS(Sales, "x", [TableDetail])\n\n'
    "\tmeasure Shown = AddTax(SUM(Sales[Amount]))\n\n"
    '\t\tdetailRowsDefinition = SELECTCOLUMNS(Sales, "x", [DetailRows])\n\n'
    "\t\tkpi\n\t\t\ttargetExpression = [KpiTarget]\n\t\t\tstatusExpression =\n"
    "\t\t\t\t\tVAR x = [KpiStatus]\n\t\t\t\t\tRETURN x\n\t\t\ttrendExpression = [KpiTrend]\n\n"
    + "".join(f"\tmeasure {m} = 1\n\n" for m in MEASURES)
    + "".join(
        f"\tcolumn {c}\n\t\tsourceColumn: {c}\n"
        + {
            "Amount": "\n\t\talternateOf\n\t\t\tsummarization: sum\n\t\t\tbaseColumn: Sales.Base\n"
            "\n\t\trelatedColumnDetails\n\t\t\tgroupByColumn: GroupBy\n",
            "VariationSource": "\n\t\tvariation V\n\t\t\tisDefault\n\t\t\trelationship: r1\n"
            "\t\t\tdefaultHierarchy: 'My Dates'.'By Day'\n",
        }.get(c, "")
        + "\n"
        for c in COLUMNS
    )
    + "\tcalendar Fiscal\n\n\t\tcalendarColumnGroup = year\n\t\t\tprimaryColumn: CalendarPrimary\n\n"
    "\t\tcalendarColumnGroup\n\t\t\tcolumn: CalendarOther\n\n"
    "\tpartition Sales = m\n\t\tsource = P\n"
)

TMDL = {
    "functions.tmdl": "function AddTax = (x) => Inner(x) * [InFunction]\n\n"
    "function Inner = (x) => x + [InInnerFunction]\n",
    "expressions.tmdl": 'expression P = "a" meta [IsParameterQuery=true, Type="Text"]\n'
    "\tparameterValuesColumn: Sales.ParameterValues\n",
    "roles/R.tmdl": "role R\n\tmodelPermission: read\n\n\ttablePermission Sales = [RowSecurity] = 1\n\n"
    "\t\tcolumnPermission ColumnSecurity\n\t\t\tmetadataPermission: none\n",
    "tables/Sales.tmdl": SALES,
    "tables/My Dates.tmdl": "table 'My Dates'\n\n\tcolumn Day\n\n\thierarchy 'By Day'\n\n"
    "\t\tlevel Day\n\t\t\tcolumn: Day\n",
    "tables/CG.tmdl": "table CG\n\n\tcalculationGroup\n\t\tprecedence: 1\n\n"
    '\t\tnoSelectionExpression = [NoSelection]\n\t\t\tformatStringDefinition = "0"\n\n'
    "\t\tmultipleOrEmptySelectionExpression = [SeveralSelection]\n\n"
    "\t\tcalculationItem YTD = SELECTEDMEASURE()\n\n\tcolumn Name\n\t\tsourceColumn: Name\n",
}

BIM = {
    "model": {
        "functions": [
            {"name": "AddTax", "expression": "(x) => Inner(x) * [InFunction]"},
            {"name": "Inner", "expression": "(x) => x + [InInnerFunction]"},
        ],
        "expressions": [
            {
                "name": "P",
                "kind": "m",
                "expression": '"a" meta [IsParameterQuery=true, Type="Text"]',
                "parameterValuesColumn": {"table": "Sales", "column": "ParameterValues"},
            }
        ],
        "roles": [
            {
                "name": "R",
                "tablePermissions": [
                    {
                        "name": "Sales",
                        "filterExpression": "[RowSecurity] = 1",
                        "columnPermissions": [{"name": "ColumnSecurity", "metadataPermission": "none"}],
                    }
                ],
            }
        ],
        "tables": [
            {
                "name": "Sales",
                "isHidden": True,
                "defaultDetailRowsDefinition": {"expression": 'SELECTCOLUMNS(Sales, "x", [TableDetail])'},
                "measures": [
                    {
                        "name": "Shown",
                        "expression": "AddTax(SUM(Sales[Amount]))",
                        "detailRowsDefinition": {"expression": 'SELECTCOLUMNS(Sales, "x", [DetailRows])'},
                        "kpi": {
                            "targetExpression": "[KpiTarget]",
                            "statusExpression": ["VAR x = [KpiStatus]", "RETURN x"],
                            "trendExpression": "[KpiTrend]",
                        },
                    },
                    *({"name": m, "expression": "1"} for m in MEASURES),
                ],
                "columns": [
                    {
                        "name": c,
                        "sourceColumn": c,
                        **{
                            "Amount": {
                                "alternateOf": {
                                    "summarization": "sum",
                                    "baseColumn": {"table": "Sales", "column": "Base"},
                                },
                                "relatedColumnDetails": {"groupByColumns": [{"groupingColumn": "GroupBy"}]},
                            },
                            "VariationSource": {
                                "variations": [
                                    {
                                        "name": "V",
                                        "isDefault": True,
                                        "relationship": "r1",
                                        "defaultHierarchy": {"table": "My Dates", "hierarchy": "By Day"},
                                    }
                                ]
                            },
                        }.get(c, {}),
                    }
                    for c in COLUMNS
                ],
                "calendars": [
                    {
                        "name": "Fiscal",
                        "calendarColumnGroups": [
                            {"timeUnit": "year", "primaryColumn": "CalendarPrimary"},
                            {"columns": ["CalendarOther"]},
                        ],
                    }
                ],
                "partitions": [{"name": "Sales", "source": {"type": "m", "expression": "P"}}],
            },
            {
                "name": "My Dates",
                "columns": [{"name": "Day"}],
                "hierarchies": [{"name": "By Day", "levels": [{"name": "Day", "column": "Day"}]}],
            },
            {
                "name": "CG",
                "calculationGroup": {
                    "precedence": 1,
                    "noSelectionExpression": {
                        "expression": "[NoSelection]",
                        "formatStringDefinition": {"expression": '"0"'},
                    },
                    "multipleOrEmptySelectionExpression": {"expression": "[SeveralSelection]"},
                    "calculationItems": [{"name": "YTD", "expression": "SELECTEDMEASURE()"}],
                },
                "columns": [{"name": "Name", "sourceColumn": "Name"}],
            },
        ],
    }
}


def source(table):
    return {"Expression": {"SourceRef": {"Entity": table}}}


def field(kind, table, name):
    return {kind: {**source(table), "Property": name}}


GROUP = {
    "GroupRef": {
        **source("Sales"),
        "Property": "Grouping",
        "GroupedColumns": [field("Column", "Sales", "Amount")],
    }
}
PAGE = {
    "name": "p1",
    "displayName": "One",
    "pageBinding": {
        "name": "b",
        "type": "Drillthrough",
        "parameters": [{"name": "p", "boundFilter": "f", "fieldExpr": field("Column", "Sales", "Drill")}],
    },
    "objects": {
        "pageRefresh": [{"properties": {"measure": {"expr": field("Measure", "Sales", "PageRefresh")}}}]
    },
}
FIELDS = [
    field("Measure", "Sales", "Shown"),
    field("Column", "CG", "Name"),
    field("Column", "Sales", "VariationSource"),
    GROUP,
]


def project(root, model="tmdl", page=PAGE, fields=FIELDS, files=TMDL):
    folder = root / "S.SemanticModel"
    write_tmdl(folder, files) if model == "tmdl" else write_bim(folder, BIM)
    state = {"Values": {"projections": [{"field": f} for f in fields]}}
    visual = {"name": "v1", "visual": {"visualType": "tableEx", "query": {"queryState": state}}}
    write_report(root / "S.Report", {"byPath": {"path": "../S.SemanticModel"}}, {"p": (page, {"v": visual})})
    return root


def node(data, name):
    return next(n for n in data["nodes"] if n["label"] == name and n["type"] in ("measure", "column"))


def found(data, rule):
    return {i["label"] for r in data["health"] if r["id"] == rule for i in r["items"]}


@pytest.fixture(params=["tmdl", "bim"])
def data(request, build, tmp_path):
    if request.param not in BUILT:  # once for all the tests that only look at it
        BUILT[request.param] = build(project(tmp_path / "S", request.param))[1]
    return BUILT[request.param]


BUILT = {}


USED_MEASURES = [m for m in MEASURES if m != "Unused"]
USED_COLUMNS = [c for c in COLUMNS if c not in ("UnusedColumn", "Variation")]


@pytest.mark.parametrize("name", [*USED_MEASURES, *USED_COLUMNS, "Day"])
def test_each_place_counts_as_a_use(data, name):
    assert node(data, name)["used"], name


def test_what_nothing_uses_is_still_unused(data):
    assert not node(data, "Unused")["used"] and not node(data, "UnusedColumn")["used"]
    assert "Unused" in found(data, "MEASURES_NOT_USED_IN_REPORTS")
    assert "UnusedColumn" in found(data, "COLUMNS_NOT_USED_IN_REPORTS")


def test_health_lists_only_what_nothing_uses_as_unnecessary(data):
    # PageRefresh, Grouping and Drill are used in a report, which these rules of Microsoft's don't
    # look at: they say what nothing in the model needs.
    in_reports = {"PageRefresh"}
    assert found(data, "UNNECESSARY_MEASURES") == {"Unused", "Shown"} | in_reports
    assert found(data, "UNNECESSARY_COLUMNS") & set(USED_COLUMNS) == {"Drill", "Grouping", "VariationSource"}
    assert "UnusedColumn" in found(data, "UNNECESSARY_COLUMNS")


def test_nothing_is_missing(data):
    assert found(data, "MISSING_FIELDS") == set()


def line(data, a, b):
    a, b = node(data, a)["id"], b if ":" in b else node(data, b)["id"]
    return next((roles for x, y, roles in data["edges"] if (x, y) == (a, b)), None)


@pytest.mark.parametrize(
    "a, b, role",
    [
        ("KpiTarget", "Shown", "KPI"),
        ("KpiStatus", "Shown", "KPI"),
        ("KpiTrend", "Shown", "KPI"),
        ("DetailRows", "Shown", "detail rows"),
        ("InFunction", "Shown", "DAX"),
        ("InInnerFunction", "Shown", "DAX"),
        ("Base", "Amount", "alternate of"),
        ("GroupBy", "Amount", "group by"),
        ("Day", "VariationSource", "variation"),
    ],
)
def test_lineage_has_a_line(data, a, b, role):
    assert line(data, a, b) == role


def by_label(data, kind, label):
    return next(n for n in data["nodes"] if n["type"] == kind and n["label"] == label)


def test_lineage_has_lines_to_tables_groups_pages_and_parameters(data):
    group, page = by_label(data, "calcgroup", "CG")["id"], by_label(data, "page", "One")["id"]
    param = by_label(data, "query", "P")["id"]
    lines = {(a, b): roles for a, b, roles in data["edges"]}
    assert lines[node(data, "NoSelection")["id"], group] == "no selection"
    assert lines[node(data, "SeveralSelection")["id"], group] == "multiple selection"
    assert lines[node(data, "Drill")["id"], page] == "Drillthrough"
    assert lines[node(data, "PageRefresh")["id"], page] == "Page formatting"
    # The parameter feeds the table these columns and measures are in: a line would be a circle.
    assert (node(data, "ParameterValues")["id"], param) not in lines


def test_a_use_that_would_be_a_circle_is_in_the_details(data):
    table = by_label(data, "table", "Sales")
    lists = {x["title"]: x["ids"] for x in table["detail"]["links"]}
    want = {"CalendarPrimary", "CalendarOther", "ColumnSecurity", "RowSecurity", "TableDetail"}
    assert {node(data, n)["id"] for n in want} <= set(lists["Also needs"])
    back = {x["title"]: x["ids"] for x in node(data, "CalendarPrimary")["detail"]["links"]}
    assert back["Also needed by"] == [table["id"]]


def test_the_lines_have_no_circles(data):
    out = {}
    for a, b, _roles in data["edges"]:
        out.setdefault(a, []).append(b)
    done, path = set(), set()

    def visit(n):
        assert n not in path, f"a circle through {n}"
        if n in done:
            return
        path.add(n)
        for m in out.get(n, ()):
            visit(m)
        path.discard(n)
        done.add(n)

    for n in list(out):
        visit(n)


def test_a_kpi_whose_target_uses_the_measure_itself(build, tmp_path):
    files = {
        **TMDL,
        "tables/Sales.tmdl": SALES.replace("measure KpiTarget = 1", "measure KpiTarget = [Shown]"),
    }
    data = build(project(tmp_path / "S", files=files))[1]
    assert node(data, "KpiTarget")["used"]
    assert line(data, "Shown", "KpiTarget") == "DAX"
    assert line(data, "KpiTarget", "Shown") is None


def test_what_an_unused_measure_s_kpi_needs_stays_unused(build, tmp_path):
    data = build(project(tmp_path / "S", page={"name": "p1"}, fields=[field("Column", "CG", "Name")]))[1]
    assert not node(data, "Shown")["used"] and not node(data, "KpiTarget")["used"]


def test_a_kpi_target_is_not_a_helper_measure_for_copilot(build, tmp_path):
    files = {**TMDL, "tables/Sales.tmdl": SALES.replace("\tisHidden\n", "", 1)}
    data = build(project(tmp_path / "S", files=files))[1]
    listed = {
        i["label"]
        for r in data["ai"]
        for i in r["items"]
        if "helper" in (r["name"] + r["desc"] + i["note"]).lower()
    }
    assert "KpiTarget" not in listed and "DetailRows" not in listed


def test_a_kpi_that_uses_its_own_measure_is_no_use_of_it(build, tmp_path):
    files = {**TMDL, "tables/Sales.tmdl": SALES.replace("VAR x = [KpiStatus]", "VAR x = [Shown]")}
    data = build(project(tmp_path / "S", files=files))[1]
    assert {"Shown", "KpiStatus"} <= found(data, "UNNECESSARY_MEASURES")


def test_the_columns_of_automatic_date_tables_are_not_listed(build, tmp_path):
    files = {
        **TMDL,
        "tables/Sales.tmdl": SALES.replace("'My Dates'.'By Day'", "LocalDateTable_1.'By Day'"),
        "tables/L.tmdl": TMDL["tables/My Dates.tmdl"].replace("table 'My Dates'", "table LocalDateTable_1"),
    }
    data = build(project(tmp_path / "S", files=files))[1]
    assert not node(data, "VariationSource")["detail"].get("links")
    assert all(not n.get("used") for n in data["nodes"] if n.get("auto"))


@pytest.mark.parametrize(
    "kind, role", [("Drillthrough", "Drillthrough"), ("Tooltip", "Tooltip"), ("Default", "Page parameter")]
)
def test_the_line_to_a_page_says_what_the_field_is_for(build, tmp_path, kind, role):
    page = copy.deepcopy(PAGE)
    page["pageBinding"]["type"] = kind
    data = build(project(tmp_path / "S", page=page))[1]
    assert line(data, "Drill", by_label(data, "page", "One")["id"]) == role


def test_a_page_s_filter_is_not_listed_twice(build, tmp_path):
    page = copy.deepcopy(PAGE)
    page["filterConfig"] = {"filters": [{"name": "f", "field": field("Column", "Sales", "Drill")}]}
    data = build(project(tmp_path / "S", page=page))[1]
    assert line(data, "Drill", by_label(data, "page", "One")["id"]) == "Page filter"


def test_functions_that_call_each_other(build, tmp_path):
    files = {**TMDL, "functions.tmdl": TMDL["functions.tmdl"].replace("x + [", "AddTax(x) + [")}
    data = build(project(tmp_path / "S", files=files))[1]
    assert node(data, "InFunction")["used"] and node(data, "InInnerFunction")["used"]


def test_a_refresh_policy_s_query_is_lineage(build, tmp_path):
    policy = '\n\trefreshPolicy\n\t\tpolicyType: basic\n\t\tsourceExpression = Sql.Database("srv", P)\n'
    data = build(project(tmp_path / "S", files={**TMDL, "tables/Sales.tmdl": SALES + policy}))[1]
    table, param = by_label(data, "table", "Sales")["id"], by_label(data, "query", "P")["id"]
    lines = {(a, b) for a, b, _roles in data["edges"]}
    assert (by_label(data, "source", "SQL Server: srv / a")["id"], table) in lines
    assert (param, table) in lines


def test_a_missing_page_field_is_missing(build, tmp_path):
    page = copy.deepcopy(PAGE)
    page["pageBinding"]["parameters"][0]["fieldExpr"] = field("Column", "Sales", "Gone")
    data = build(project(tmp_path / "S", page=page))[1]
    assert found(data, "MISSING_FIELDS") == {"Gone"}


def test_a_legacy_page_s_formatting_counts(build, tmp_path):
    import json

    root = project(tmp_path / "S")
    import shutil

    shutil.rmtree(root / "S.Report" / "definition")
    write_json(
        root / "S.Report" / "report.json",
        {
            "sections": [
                {"name": "p1", "displayName": "One", "config": json.dumps({"objects": PAGE["objects"]})}
            ]
        },
    )
    assert node(build(root)[1], "PageRefresh")["used"]


# ---------------------------------------------------------------- the snapshot


@pytest.mark.parametrize("model", ["tmdl", "bim"])
def test_the_snapshot_has_every_use(tmp_path, model):
    doc = take(project(tmp_path / "S", model))[0]
    names = {o["id"]: (o["kind"], o["name"]) for o in doc["objects"]}
    got = {
        (names[e["from"]][1], *names[e["to"]], e["kind"], e.get("property"))
        for e in doc["edges"]
        if e["kind"] in ("dax", "reference") and e["to"] in names
    }
    assert {
        ("KpiTarget", "measure", "Shown", "dax", "kpi.targetExpression"),
        ("DetailRows", "measure", "Shown", "dax", "detailRowsDefinition"),
        ("TableDetail", "table", "Sales", "dax", "defaultDetailRowsDefinition"),
        ("NoSelection", "table", "CG", "dax", "calculationGroup.noSelectionExpression"),
        ("SeveralSelection", "table", "CG", "dax", "calculationGroup.multipleOrEmptySelectionExpression"),
        ("InFunction", "function", "AddTax", "dax", None),
        ("Base", "column", "Amount", "reference", "alternateOf"),
        ("GroupBy", "column", "Amount", "reference", "relatedColumnDetails"),
        ("Day", "column", "VariationSource", "reference", "variations"),
        ("CalendarPrimary", "calendar", "Fiscal", "reference", "calendarColumnGroups"),
        ("CalendarOther", "calendar", "Fiscal", "reference", "calendarColumnGroups"),
        ("ParameterValues", "expression", "P", "reference", "parameterValuesColumn"),
        ("ColumnSecurity", "tablePermission", "Sales", "reference", "columnPermissions"),
        ("RowSecurity", "tablePermission", "Sales", "dax", "filterExpression"),
    } <= got
    pages = {
        (names[e["from"]][1], e["roles"][0]) for e in doc["edges"] if e["kind"] == "page" and "roles" in e
    }
    assert pages == {("Drill", "Drillthrough"), ("PageRefresh", "Page formatting")}
    assert doc["broken"] == []


@pytest.mark.parametrize(
    "file, old, new, prop, missing",
    [
        ("tables/Sales.tmdl", "Sales.Base", "Sales.Gone", "alternateOf", ("column", "Sales", "Gone")),
        ("tables/Sales.tmdl", "Sales.Base", "Gone.Base", "alternateOf", ("table", "Gone", "Gone")),
        ("tables/Sales.tmdl", "groupByColumn: GroupBy", "groupByColumn: Gone", "relatedColumnDetails", ("column", "Sales", "Gone")),
        ("tables/Sales.tmdl", "'My Dates'.'By Day'", "'My Dates'.Gone", "variations", ("hierarchy", "My Dates", "Gone")),
        ("tables/Sales.tmdl", "primaryColumn: CalendarPrimary", "primaryColumn: Gone", "calendarColumnGroups", ("column", "Sales", "Gone")),
        ("expressions.tmdl", "Sales.ParameterValues", "Sales.Gone", "parameterValuesColumn", ("column", "Sales", "Gone")),
        ("roles/R.tmdl", "columnPermission ColumnSecurity", "columnPermission Gone", "columnPermissions", ("column", "Sales", "Gone")),
    ],
)  # fmt: skip
def test_the_snapshot_says_what_is_missing(tmp_path, file, old, new, prop, missing):
    assert old in TMDL[file]
    files = {**TMDL, file: TMDL[file].replace(old, new)}
    doc = take(project(tmp_path / "S", files=files))[0]
    got = [(b["in"], b["property"], *b["missing"].values()) for b in doc["broken"]]
    assert got == [("property", prop, *missing)]


def test_a_missing_page_field_is_broken_in_the_snapshot(tmp_path):
    page = copy.deepcopy(PAGE)
    page["objects"]["pageRefresh"][0]["properties"]["measure"]["expr"] = field("Measure", "Sales", "Gone")
    doc = take(project(tmp_path / "S", page=page))[0]
    assert [(b["in"], b["missing"]["name"], b["roles"]) for b in doc["broken"]] == [
        ("field", "Gone", ["Page formatting"])
    ]


def test_odd_values_are_skipped(build, tmp_path):
    files = {
        **TMDL,
        "tables/X.tmdl": "table X\n\n\tcolumn A\n\t\talternateOf\n\t\t\tsummarization: count\n\t\t\tbaseTable: Sales\n"
        "\n\tcolumn B\n\t\talternateOf\n\n\tcolumn C\n\t\trelatedColumnDetails\n\n\tcalendar K\n"
        "\n\tcolumn D\n\n\t\tvariation V\n\t\t\tdefaultColumn: Sales.Amount\n",
    }
    build(project(tmp_path / "S", files=files))
    doc = take(tmp_path / "S")[0]
    assert doc["broken"] == []
    names = {o["id"]: o["name"] for o in doc["objects"]}
    got = {(names[e["from"]], names[e["to"]]) for e in doc["edges"] if e["kind"] == "reference"}
    assert {("Sales", "A"), ("Amount", "D")} <= got
