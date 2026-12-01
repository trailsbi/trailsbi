# SPDX-License-Identifier: Apache-2.0
"""What the review of the missed references found: a test for each finding."""

from __future__ import annotations

import time

import pytest

from test_ids import write_json
from test_review_snapshot import L, broken, doc, project
from test_uses import field, found, line, node
from test_uses import project as with_visual
from trailsbi.impact import impact

SALES = (
    "table Sales\n\n\tmeasure Total = SUM(Sales[Amount])\n\n{}\n\tcolumn Amount\n\t\tsourceColumn: Amount\n\n"
    "\tcolumn Region\n\t\tsourceColumn: Region\n\n\tpartition Sales = m\n\t\tsource = 1\n"
)
PAGE = {"name": "p1", "displayName": "One"}


def table(name, *columns, extra=""):
    return f"table {name}\n\n" + "".join(f"\tcolumn {c}\n\t\tsourceColumn: {c}\n\n" for c in columns) + extra


def page(build, root, files, *shown):
    """The page's data of a model and a visual that shows these measures."""
    fields = [field("Measure", "Sales", m) for m in shown or ("Total",)]
    return build(with_visual(root, page=PAGE, fields=fields, files=files))[1]


def sales(*measures):
    return SALES.format("".join(f"\tmeasure {m}\n\n" for m in measures))


def unused(data):
    rules = ("MEASURES_NOT_USED_IN_REPORTS", "COLUMNS_NOT_USED_IN_REPORTS", "TABLES_NOT_USED_IN_REPORTS")
    return set().union(*(found(data, r) for r in rules))


# ---------------------------------------------------------------- 1: apostrophes and brackets in names


@pytest.mark.parametrize(
    "code",
    ["[Bob's Total] / [Tom's Total]", "[Bob's Total] + SUM('T'[C])", "[Bob's Total] + COUNTROWS('T')"],
)
def test_an_apostrophe_in_a_name_starts_no_table(tmp_path, code):
    extra = "\n\tmeasure 'Bob''s Total' = 1\n\n\tmeasure 'Tom''s Total' = 1\n"
    assert broken(tmp_path, code, extra) == set()


def test_a_table_that_is_not_there_is_still_found(tmp_path):
    assert broken(tmp_path, "[A's] + COUNTROWS('Gone')", "\n\tmeasure 'A''s' = 1\n") == {("table", "Gone")}


def test_brackets_in_a_name_are_no_call(tmp_path):
    files = {
        "f.tmdl": "function Margin = (x) => 1\n",
        "t.tmdl": "table T\n\n\tmeasure M = [Margin (USD)] + [Gone]\n\n\tmeasure 'Margin (USD)' = 1\n",
    }
    d = doc(project(tmp_path / "S", files))
    assert [b["missing"]["name"] for b in d["broken"]] == ["Gone"]
    assert not any(e["kind"] == "dax" and "function" in e["from"] for e in d["edges"])


# ---------------------------------------------------------------- 2: calendars

CALENDAR = "\tcalendar 'Fiscal Calendar'\n\n\t\tcalendarColumnGroup = year\n\t\t\tprimaryColumn: Year\n\n"


@pytest.mark.parametrize("name, used", [("'Fiscal Calendar'", "'Fiscal Calendar'"), ("Fiscal", "Fiscal")])
def test_a_calendar_used_by_name(build, tmp_path, name, used):
    files = {
        "t.tmdl": sales(f"YTD = TOTALYTD([Total], {used})"),
        "d.tmdl": table("Dates", "Day", "Year", "Other", extra=CALENDAR.replace("'Fiscal Calendar'", name)),
    }
    data = page(build, tmp_path / "S", files, "YTD")
    assert unused(data) & {"Dates", "Year"} == set() and "Other" in unused(data)
    d = doc(tmp_path / "S")
    assert d["broken"] == []
    (e,) = [e for e in d["edges"] if "/calendar:" in e["from"]]
    assert e["kind"] == "dax" and e["to"].endswith("measure:~YTD")


def test_a_calendar_that_is_not_there_is_broken(tmp_path):
    assert broken(tmp_path, "TOTALYTD(1, 'Fiscal Calendar')") == {("table", "Fiscal Calendar")}


def test_a_renamed_calendar_is_no_change_to_what_uses_it(tmp_path):
    def model(root, name):
        cal = f"\tcalendar '{name}'\n\t\tlineageTag: c\n\n\t\tcalendarColumnGroup = year\n\t\t\tprimaryColumn: Year\n"
        files = {
            "t.tmdl": sales(f"YTD = TOTALYTD([Total], '{name}')"),
            "d.tmdl": table("Dates", "Year", extra=cal),
        }
        return doc(project(root, files))

    got = impact(model(tmp_path / "a", "Fiscal"), model(tmp_path / "b", "Company"), L, L)
    assert [(c["change"], c["kind"]) for c in got["changes"]] == [("renamed", "calendar")] and not got[
        "broken"
    ]


# ---------------------------------------------------------------- 3: column security


@pytest.mark.parametrize("new", ["read", "default"])
def test_a_change_in_column_security_is_seen(tmp_path, new):
    role = "role R\n\tmodelPermission: read\n\n\ttablePermission Sales\n\n\t\tcolumnPermission Region = {}\n"
    a, b = (doc(project(tmp_path / v, {"t.tmdl": sales(), "r.tmdl": role.format(v)})) for v in ("none", new))
    (change,) = impact(a, b, L, L)["changes"]
    assert change["effect"] == "security" and change["details"][0]["property"] == "columnPermissions"


# ---------------------------------------------------------------- 4 and 5: functions


@pytest.mark.parametrize(
    "files",
    [
        {"t.tmdl": sales("X = 1", "K = [Total]\n\t\tkpi\n\t\t\ttargetExpression = F()")},
        {"t.tmdl": sales("X = 1", "K = [Total]\n\n\t\tdetailRowsDefinition = F()")},
        {
            "t.tmdl": sales("X = 1", "K = [Total]"),
            "r.tmdl": "role R\n\tmodelPermission: read\n\n\ttablePermission Sales = F() = 1\n",
        },  # fmt: skip
        {
            "t.tmdl": sales("X = 1", "K = [Total]"),
            "g.tmdl": "table CG\n\n\tcalculationGroup\n\n\t\tnoSelectionExpression = F()\n\n\t\tcalculationItem I = SELECTEDMEASURE()\n\n\tcolumn Name\n",
        },  # fmt: skip
    ],
)
def test_what_a_function_uses_counts_wherever_it_is_called(build, tmp_path, files):
    files = {**files, "f.tmdl": "function F = () => Inner()\n\nfunction Inner = () => [X]\n"}
    shown = [field("Measure", "Sales", "K"), field("Measure", "Sales", "Total")]
    if "g.tmdl" in files:
        shown.append(field("Column", "CG", "Name"))
    data = build(with_visual(tmp_path / "S", page=PAGE, fields=shown, files=files))[1]
    assert node(data, "X")["used"]


def test_functions_that_call_each_other_in_layers_are_read_once(build, tmp_path):
    fn = [f"function F0_{j} = (x) => x + [Base]\n" for j in range(10)]
    for lay in range(1, 8):
        for j in range(10):
            calls = " + ".join(f"F{lay - 1}_{(j + k) % 10}(x)" for k in range(6))
            fn.append(f"function F{lay}_{j} = (x) => {calls}\n")
    files = {
        "t.tmdl": sales("Base = 1", *(f"M{i} = F7_{i % 10}([Total])" for i in range(100))),
        "f.tmdl": "\n".join(fn),
    }
    t = time.perf_counter()
    data = page(build, tmp_path / "S", files, "M1")
    assert time.perf_counter() - t < 10  # it was minutes
    assert line(data, "Base", "M1") == "DAX"


def test_functions_that_call_each_other_in_a_circle(build, tmp_path):
    files = {
        "t.tmdl": sales("A = F()", "X = 1", "Y = 2"),
        "f.tmdl": "function F = () => G() + [X]\n\nfunction G = () => F() + [Y]\n",
    }
    data = page(build, tmp_path / "S", files, "A")
    assert line(data, "X", "A") == line(data, "Y", "A") == "DAX"


# ---------------------------------------------------------------- 6: row-level security

ROLE = "role R\n\tmodelPermission: read\n\n\ttablePermission Users{}\n"
REL = "relationship r\n\tfromColumn: Sales.Region\n\ttoColumn: Users.Region\n"


def test_a_table_that_only_row_level_security_needs_is_used(build, tmp_path):
    files = {
        "t.tmdl": sales(),
        "u.tmdl": table("Users", "UPN", "Region", "Other"),
        "r.tmdl": ROLE.format(" = Users[UPN] = USERPRINCIPALNAME()"),
        "rel.tmdl": REL,
    }
    data = page(build, tmp_path / "S", files)
    assert unused(data) & {"Users", "UPN"} == set() and "Other" in unused(data)


def test_a_role_without_a_filter_uses_nothing(build, tmp_path):
    files = {"t.tmdl": sales(), "u.tmdl": table("Users", "UPN"), "r.tmdl": ROLE.format("")}
    assert {"Users", "UPN"} <= unused(page(build, tmp_path / "S", files))


# ---------------------------------------------------------------- 7, 8 and 10: a function's parameters


def of_function(tmp_path, code, *more):
    files = {
        "t.tmdl": sales("Rate = 1", *more),
        "d.tmdl": table("Date", "Day"),
        "f.tmdl": f"function F = {code}\n",
    }
    return {
        (b["missing"]["kind"], b["missing"]["name"]) for b in doc(project(tmp_path / "S", files))["broken"]
    }


@pytest.mark.parametrize(
    "code",
    [
        "(t : TABLE EXPR) => SUMX(t, [@Sales])",
        "(t) => RANKX(t, [LocalCol])",
        "(t : TABLE EXPR, d : DATETIME VAL = TODAY()) => COUNTROWS(t)",
        "(d : DATETIME VAL = DATE(2020, 1, 1), t : TABLE EXPR) => COUNTROWS(t)",
        "(c : CALENDARREF) => TOTALYTD([Rate], c)",
        "() => [Rate]",
    ],
)
def test_nothing_is_missing_in_a_function(tmp_path, code):
    assert of_function(tmp_path, code) == set()


def test_a_table_that_is_not_there_is_broken_in_a_function_too(tmp_path):
    assert of_function(tmp_path, "(t) => COUNTROWS(Gone) + COUNTROWS(t)") == {("table", "Gone")}


@pytest.mark.parametrize(
    "head",
    [
        "(amount : NUMERIC, date : DATETIME VAL)",
        "(amount, date)",
        "(date : DATETIME VAL = TODAY(), amount = 1)",
        "\n\t\t\t(\n\t\t\t\tamount : NUMERIC,\n\t\t\t\tdate : DATETIME VAL\n\t\t\t)",
    ],
)
def test_a_parameter_named_like_a_table_is_not_the_table(build, tmp_path, head):
    files = {
        "t.tmdl": sales("Rate = 1", "T = F([Total], TODAY())"),
        "d.tmdl": table("Date", "Day"),
        "f.tmdl": f"function F = {head} => amount * [Rate] + YEAR(date)\n",
    }
    data = page(build, tmp_path / "S", files, "T")
    assert line(data, "Rate", "T") == "DAX" and {"Date", "Day"} <= unused(data)
    assert not any("/table:~Date" in e["from"] and e["kind"] == "dax" for e in doc(tmp_path / "S")["edges"])


def test_the_words_of_a_parameter_s_type_are_no_tables(build, tmp_path):
    files = {
        "t.tmdl": sales("M = F([Total])"),
        "v.tmdl": table("Val", "A") + "\n" + table("Expr", "B"),
        "f.tmdl": "function F = (x : SCALAR VAL, y : ANYREF EXPR) => x\n",
    }
    assert {"Val", "Expr"} <= unused(page(build, tmp_path / "S", files, "M"))


def test_a_parameter_s_default_value_counts(build, tmp_path):
    files = {
        "t.tmdl": sales("Rate = 1", "M = F([Total])"),
        "f.tmdl": "function F = (x, r = [Rate]) => x * r\n",
    }
    assert line(page(build, tmp_path / "S", files, "M"), "Rate", "M") == "DAX"


# ---------------------------------------------------------------- 9 and 11: columns that DAX makes


@pytest.mark.parametrize(
    "code",
    [
        '\n\t\t\t// 12" screens\n\t\t\tSUMX(ADDCOLUMNS(T, "@x", 1), [@x])',
        '\n\t\t\t/* 12" */\n\t\t\tSUMX(ADDCOLUMNS(T, "@x", 1), [@x])',
        'SUMX(ADDCOLUMNS(T, "@x", [12" pipe]), [@x])',
        'SUMX(ADDCOLUMNS(T, "a ""b""", 1), [a "b"])',
    ],
)
def test_a_column_that_the_expression_makes_is_not_missing(tmp_path, code):
    assert broken(tmp_path, code, "\n\tmeasure '12\" pipe' = 1\n") == set()


@pytest.mark.parametrize(
    "code, gone", [('SUMX(ADDCOLUMNS(Sales, "@q", [Total]), [@q])', set()), ("[Gone]", {"Gone"})]
)
def test_a_column_that_a_report_measure_makes_is_not_missing(build, tmp_path, code, gone):
    root = with_visual(
        tmp_path / "S", page=PAGE, fields=[field("Measure", "Sales", "RM")], files={"t.tmdl": sales()}
    )
    measure = {
        "name": "RM",
        "expression": code,
        "references": {"measures": [{"entity": "Sales", "name": "Total"}]},
    }
    write_json(root / "S.Report/definition/reportExtensions.json", {"entities": [{"name": "Sales", "measures": [measure]}]})  # fmt: skip
    assert found(build(root)[1], "MISSING_FIELDS") == gone


# ---------------------------------------------------------------- 13: data coverage


def test_the_dax_of_a_hybrid_table_s_coverage_counts(build, tmp_path):
    files = {
        "t.tmdl": sales("Cutoff = 1")
        + "\n\t\tdataCoverageDefinition = Sales[Region] > 1 && [Cutoff] > 0 && COUNTROWS(Dates) > 0\n",
        "d.tmdl": table("Dates", "Day"),
    }
    data = page(build, tmp_path / "S", files)
    assert node(data, "Region")["used"] and node(data, "Cutoff")["used"] and "Dates" not in unused(data)


# ---------------------------------------------------------------- 15: a measure in a table that isn't there


@pytest.mark.parametrize("code", ["'Gone'[M2]", "Gone[M2]"])
def test_a_measure_in_a_table_that_is_not_there(tmp_path, code):
    assert broken(tmp_path, code, "\n\tmeasure M2 = 1\n") == {("table", "Gone")}


@pytest.mark.parametrize("code", ["T[M2]", "'T'[M2]", "Other[M2]"])
def test_a_measure_in_any_table_that_is_there(tmp_path, code):
    assert broken(tmp_path, code, "\n\tmeasure M2 = 1\n\ntable Other\n") == set()


# ---------------------------------------------------------------- what diff says about them


def with_calendar(root, rate="Rate = 1", calendar="Fiscal"):
    cal = f"\tcalendar {calendar}\n\n\t\tcalendarColumnGroup = year\n\t\t\tprimaryColumn: Year\n"
    files = {
        "t.tmdl": sales(*([rate] if rate else []), "M = F([Total])", "Y = TOTALYTD([Total], 'Fiscal')"),
        "f.tmdl": "function F = (x) => x * [Rate]\n",
        "d.tmdl": table("Dates", "Year", extra=cal if calendar else ""),
    }
    shown = [field("Measure", "Sales", "M"), field("Measure", "Sales", "Y")]
    return doc(with_visual(root, page=PAGE, fields=shown, files=files))


@pytest.mark.parametrize(
    "change, cause, broken_ones",
    [
        ({"rate": None}, "Rate", {"F", "M"}),
        ({"rate": "Rate2 = 1"}, "Rate", {"F", "M"}),
        ({"calendar": None}, "Fiscal", {"Y"}),
    ],
)
def test_what_is_removed_is_the_cause(tmp_path, change, cause, broken_ones):
    got = impact(with_calendar(tmp_path / "a"), with_calendar(tmp_path / "b", **change), L, L)
    (c,) = got["changes"]
    assert c["old"]["name"] == cause and c["effect"] == "breaks"
    assert {b["name"] for b in got["broken"] if b["kind"] != "visual"} == broken_ones
    assert {b["cause"] for b in got["broken"]} == {c["id"]}


def test_a_removed_table_does_not_break_a_parameter_of_its_name(tmp_path):
    files = {"t.tmdl": sales(), "f.tmdl": "function F = (x, date : DATETIME VAL) => x * YEAR(date)\n"}
    a = doc(project(tmp_path / "a", {**files, "d.tmdl": table("Date", "Day")}))
    got = impact(a, doc(project(tmp_path / "b", files)), L, L)
    assert [c["old"]["name"] for c in got["changes"]] == ["Date"] and got["broken"] == []
