# SPDX-License-Identifier: Apache-2.0
"""What the review of the snapshot found: a test for each finding."""

from __future__ import annotations

import json
import os
import sys

import pytest

from test_diff import build as diff_build
from test_diff import edited
from test_ids import by_path, platform, write_json, write_report
from test_objects import write_bim, write_tmdl
from test_snapshot import picked, take
from trailsbi.cli import main, read
from trailsbi.impact import impact

PAGE = {"p": ({"name": "p1", "displayName": "One"}, {})}
L = {"kind": "folder", "label": "x"}


def project(root, files=None, pages=PAGE, bim=None):
    if bim:
        write_bim(root / "S.SemanticModel", bim)
    else:
        write_tmdl(root / "S.SemanticModel", files or {"t.tmdl": "table T\n"})
    write_report(root / "S.Report", by_path("S"), pages)
    return root


def doc(root):
    return read([str(root)], None)[0]


def everything(root):
    return json.dumps(doc(root), ensure_ascii=False)


def legacy(root, rj):
    import shutil

    project(root)
    shutil.rmtree(root / "S.Report" / "definition")
    write_json(root / "S.Report" / "report.json", rj)
    return root


def rows(code="1"):
    return {"t.tmdl": f'table T\n\n\tpartition T = m\n\t\tsource = #table({{"N"}}, {{{{{code}}}}})\n'}


def filtered(value):
    return {"p": ({"name": "p1", "filterConfig": {"filters": [picked("T", "C", value)]}}, {})}


# ---------------------------------------------------------------- C1: what failed to load


def workspace(root, spoil=None):
    for k in ("A", "B"):
        diff_build(root / k, tags=False)
        (root / k / "Shop.SemanticModel").rename(root / k / f"{k}.SemanticModel")
        (root / k / "Shop.Report").rename(root / k / f"{k}.Report")
        write_json(
            root / k / f"{k}.Report" / "definition.pbir", {"version": "4.0", "datasetReference": by_path(k)}
        )
    if spoil == "model":
        import shutil

        shutil.rmtree(root / "B" / "B.SemanticModel" / "definition")
        write_bim(root / "B" / "B.SemanticModel", {"model": {"tables": 5}})
    elif spoil == "report":
        write_json(root / "B" / "B.Report" / "definition" / "pages" / "one" / "page.json", ["a"])
    return root


@pytest.mark.parametrize("spoil, kind", [("model", "semanticModel"), ("report", "report")])
def test_what_fails_to_load_is_unread_and_not_left_out(tmp_path, spoil, kind):
    d = take(workspace(tmp_path / "WS", spoil))[0]
    (item,) = [i for i in d["items"] if i.get("unread")]
    assert item["kind"] == kind and {"item": item["id"], "path": ""} in d["unread"]
    assert d["selection"]["leftOut"] == []
    assert not any("object is not" in n or "Error" in n for n in d["notes"])


@pytest.mark.parametrize("spoil", ["model", "report"])
@pytest.mark.parametrize("swap", [False, True])
def test_a_diff_of_what_failed_to_load_is_incomplete(tmp_path, spoil, swap):
    a, b = doc(workspace(tmp_path / "old")), doc(workspace(tmp_path / "new", spoil))
    got = impact(*((b, a) if swap else (a, b)), L, L)
    assert got["headline"].startswith("Incomplete") and got["changes"] == [] and got["broken"] == []
    assert got["findings"] == {"new": [], "fixed": []}


def test_a_selection_is_still_left_out(tmp_path):
    d = take(workspace(tmp_path / "WS"), models=["A"])[0]
    assert len(d["selection"]["leftOut"]) == 3 and d["unread"] == []


# ---------------------------------------------------------------- I1 and I2: which files


def files_of(root, kind):
    return next(i for i in doc(root)["items"] if i["kind"] == kind)["files"]


@pytest.mark.parametrize("name", ["StaticResources/a.svg", "StaticResources/a.json", "CustomVisuals/x/a.js"])
def test_line_endings_change_nothing(tmp_path, name):
    got = []
    for nl in (b"\n", b"\r\n"):
        root = project(tmp_path / str(len(got)))
        f = root / "S.Report" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"a" + nl + b"b")
        got.append(everything(root))
    assert got[0] == got[1]


# ---------------------------------------------------------------- I3 to I5: odd files


@pytest.mark.parametrize("where", ["Copilot/settings.json", "definition.pbism"])
def test_very_deep_json_is_unread(tmp_path, where):
    root = project(tmp_path / "S")
    f = root / "S.SemanticModel" / where
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("[" * 100_000 + "]" * 100_000, encoding="utf-8")
    assert where in [u["path"] for u in doc(root)["unread"]]


def test_deep_json_is_unread_also_where_python_can_read_it(tmp_path):
    """Python 3.14 on Linux reads JSON far deeper than other versions; what TrailsBI keeps is the same."""
    root = project(tmp_path / "S")
    f = root / "S.SemanticModel" / "Copilot" / "settings.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("[" * 2000 + "]" * 2000, encoding="utf-8")
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(20_000)
    try:
        json.loads(f.read_text(encoding="utf-8"))  # this Python reads it now
        assert "Copilot/settings.json" in [u["path"] for u in doc(root)["unread"]]
    finally:
        sys.setrecursionlimit(limit)


@pytest.mark.skipif(os.name == "nt", reason="links need rights on Windows")
def test_links_are_not_followed(tmp_path):
    root = project(tmp_path / "S")
    (tmp_path / "outside.md").write_text("Ann", encoding="utf-8")
    d = root / "S.SemanticModel" / "Copilot"
    d.mkdir()
    (d / "a.md").symlink_to(tmp_path / "outside.md")
    (d / "b.md").symlink_to(tmp_path / "nowhere")
    (root / "S.Report" / "StaticResources").symlink_to(tmp_path)
    assert "Ann" not in everything(root)
    assert not any("StaticResources" in f for f in files_of(root, "report"))


def test_a_tmdl_file_that_is_no_text_is_unread(tmp_path):
    root = project(tmp_path / "S")
    (root / "S.SemanticModel/definition/u.tmdl").write_bytes(b"t\0a\0b\0l\0e\0")
    assert [u["path"] for u in doc(root)["unread"]] == ["definition/u.tmdl"]


@pytest.mark.parametrize(
    "text",
    [
        "table T\n\n\tcolumn A\n\t\tsortByColumn: B\n\t\tsortByColumn: C\n\n\tcolumn B\n",
        "table T\n\n\tcolumn A\n\n\thierarchy H\n\n\t\tlevel L\n\t\t\tcolumn: A\n\t\t\tcolumn: A\n",
        "table T\n\n\tcolumn A\n\t\tsortByColumn\n",
        "relationship r\n\tfromColumn: T.A\n\tfromColumn: T.A\n\ttoColumn: T.A\n\ntable T\n\n\tcolumn A\n",
        "table T\n\n\tpartition T = entity\n\t\tsource\n\t\t\texpressionSource: A\n\t\t\texpressionSource: B\n",
    ],
)
def test_a_property_given_twice_stops_nothing(build, tmp_path, text):
    root = project(tmp_path / "S", {"t.tmdl": text})
    take(root)
    build(root)


@pytest.mark.parametrize("bad", [5, ["a"], {"a": 1}, None, "", True])
def test_a_value_of_the_wrong_kind_in_model_bim_stops_nothing(build, tmp_path, bad):
    col = {"name": "A", "sortByColumn": bad}
    lists = ("functions", "perspectives", "cultures", "queryGroups", "dataSources")
    bim = {
        "model": {
            "tables": [
                {
                    "name": "T",
                    "columns": [col],
                    "hierarchies": [{"name": "H", "levels": [{"name": "L", "column": bad}]}],
                }
            ],
            **dict.fromkeys(lists if not isinstance(bad, str) else (), bad),
        }
    }
    root = project(tmp_path / "S", bim=bim)
    doc(root)


# ---------------------------------------------------------------- I6 to I8: facts


def broken(tmp_path, code, extra=""):
    d = doc(project(tmp_path / "S", {"t.tmdl": f"table T\n\n\tcolumn C\n\n\tmeasure M = {code}\n{extra}"}))
    return {(b["missing"]["kind"], b["missing"]["name"]) for b in d["broken"]}


@pytest.mark.parametrize(
    "code",
    ["COUNTROWS(Gone)", "COUNTROWS( Gone )", "SUMX(Gone, 1)", "CALCULATE(1, ALL(Gone))", "FILTER(Gone, TRUE())", "TOPN(3, Gone, [M])", "COUNTROWS(VALUES(Gone))", "CALCULATE(1, REMOVEFILTERS(Gone))"],
)  # fmt: skip
def test_a_missing_table_without_quotes_is_broken(tmp_path, code):
    assert broken(tmp_path, code) == {("table", "Gone")}


@pytest.mark.parametrize(
    "code",
    [
        "VAR Gone = FILTER(T, 1) RETURN COUNTROWS(Gone)",
        "COUNTROWS(T)",
        "DATEDIFF(1, 2, MONTH)",
        "RANKX(T, 1, , DESC, Dense)",
        "CALCULATE(1, USERELATIONSHIP(T[C], T[C]))",
        'SELECTCOLUMNS(LINESTX(T, 1, 1), "x", [Slope1], "y", [Intercept], "z", [StandardErrorSlope1])',
        "MAXX(COLUMNSTATISTICS(), [Table Name])",
        "MAXX(COLUMNSTATISTICS(), [Cardinality])",
        "SUMX(UNION(T, T), 1)",
    ],
)
def test_no_false_alarms(tmp_path, code):
    assert broken(tmp_path, code) == set()


def test_a_function_s_parameters_are_no_tables(tmp_path):
    files = {
        "t.tmdl": "table T\n",
        "f.tmdl": "function F = (items : anyref, n) => COUNTROWS(items) + COUNTROWS(n)\n",
    }
    assert doc(project(tmp_path / "S", files))["broken"] == []


def test_only_those_functions_columns_are_let_through(tmp_path):
    assert broken(tmp_path, "MAXX(T, [Slope1])") == {("measure", "Slope1")}
    assert broken(tmp_path / "b", "MAXX(T, [Cardinality])") == {("measure", "Cardinality")}


@pytest.mark.parametrize(
    "code, kind",
    [
        ("DISTINCT(A[NameOfficial])", "calculated"),
        ("FILTER(A, 1) // nameof(x)", "calculated"),
        ('ROW("x", "NAMEOF(")', "calculated"),
        ('{("a", NAMEOF(A[NameOfficial]), 0)}', "fieldParameter"),
        ('{("a", nameof ( A[NameOfficial] ), 0)}', "fieldParameter"),
    ],
)
def test_the_kind_of_a_calculated_table(tmp_path, code, kind):
    files = {
        "t.tmdl": f"table A\n\n\tcolumn NameOfficial\n\ntable T\n\n\tpartition T = calculated\n\t\tsource = {code}\n"
    }
    d = doc(project(tmp_path / "S", files))
    assert next(o for o in d["objects"] if o["name"] == "T" and o["kind"] == "table")["tableKind"] == kind


def test_a_description_in_platform_is_kept(tmp_path):
    root = project(tmp_path / "S")
    write_json(
        root / "S.SemanticModel" / ".platform",
        {"metadata": {"displayName": "S", "description": "Sales model"}},
    )
    assert next(i for i in doc(root)["items"] if i["kind"] == "semanticModel")["description"] == "Sales model"


# ---------------------------------------------------------------- the minor ones


def test_numbers_json_does_not_have(tmp_path):
    root = project(tmp_path / "S")
    (root / "S.SemanticModel" / "definition.pbism").write_text(
        '{"a": NaN, "b": 1e400, "c": [-Infinity]}', encoding="utf-8"
    )
    text = take(root)[1]
    json.loads(text, parse_constant=pytest.fail)


def test_notes_hold_no_path_of_the_machine(tmp_path):
    root = project(tmp_path / "S")
    write_report(root / "S.Report", {"byPath": {"path": "C:/Users/Sara/x/M.SemanticModel"}}, PAGE)
    d = doc(root)
    assert d["notes"] and not any("Sara" in n for n in d["notes"])


def test_report_measures_that_could_not_be_read_break_nothing(tmp_path):
    field = {"Measure": {"Expression": {"SourceRef": {"Entity": "T"}}, "Property": "Big"}}
    v = {
        "name": "v",
        "visual": {"visualType": "x", "query": {"queryState": {"Y": {"projections": [{"field": field}]}}}},
    }
    root = project(tmp_path / "S", pages={"p": ({"name": "p1"}, {"v": v})})
    (root / "S.Report/definition/reportExtensions.json").write_text("{", encoding="utf-8")
    d = doc(root)
    assert d["broken"] == [] and d["unread"]


# ---------------------------------------------------------------- the contract


def two(tmp_path, tmdl, bim):
    a = doc(project(tmp_path / "a", tmdl))
    b = doc(project(tmp_path / "b", bim=bim))
    return a, b


def test_numbers_are_numbers_in_both_formats(tmp_path):
    names = ("rollingWindowPeriods", "incrementalPeriods", "incrementalPeriodsOffset")
    tmdl = "table T\n\n\tcolumn C\n\t\ttableDetailPosition: 3\n\t\tdisplayOrdinal: 2\n\n\trefreshPolicy\n\t\tpolicyType: basic\n" + "".join(f"\t\t{n}: 4\n" for n in names)  # fmt: skip
    bim = {"model": {"maxParallelismPerRefresh": 6, "tables": [{"name": "T", "columns": [{"name": "C", "tableDetailPosition": 3, "displayOrdinal": 2}], "refreshPolicy": {"policyType": "basic", **dict.fromkeys(names, 4)}}]}}  # fmt: skip
    a, b = two(tmp_path, {"t.tmdl": tmdl, "model.tmdl": "model Model\n\tmaxParallelismPerRefresh: 6\n"}, bim)
    pick = lambda d: {o["name"]: o["props"] for o in d["objects"] if o["name"] in ("T", "C")}  # noqa: E731
    assert pick(a) == pick(b)
    assert [i["props"] for i in a["items"] if i["kind"] == "semanticModel"] == [i["props"] for i in b["items"] if i["kind"] == "semanticModel"]  # fmt: skip


def test_translations_are_the_same_in_both_formats(tmp_path):
    tmdl = """cultureInfo fr-FR

	translations

		model Model
			caption: Modèle

			table T
				caption: Table

				column C
					caption: Colonne
					displayFolder: Dossier

				measure M
					description: Décrit

				hierarchy H
					caption: Hiérarchie

					level L
						caption: Niveau
"""
    bim = {
        "name": "fr-FR",
        "translations": {
            "model": {
                "name": "Model",
                "translatedCaption": "Modèle",
                "tables": [
                    {
                        "name": "T",
                        "translatedCaption": "Table",
                        "columns": [{"name": "C", "translatedCaption": "Colonne", "translatedDisplayFolder": "Dossier"}],
                        "measures": [{"name": "M", "translatedDescription": "Décrit"}],
                        "hierarchies": [{"name": "H", "translatedCaption": "Hiérarchie", "levels": [{"name": "L", "translatedCaption": "Niveau"}]}],
                    }
                ],
            }
        },
    }  # fmt: skip
    a, b = two(tmp_path, {"cultures/fr.tmdl": tmdl}, {"model": {"tables": [], "cultures": [bim]}})
    pick = lambda d: next(o["props"] for o in d["objects"] if o["kind"] == "cultureInfo")  # noqa: E731
    assert (
        pick(a)
        == pick(b)
        == {
            "translations": {
                "model": {
                    "caption": "Modèle",
                    "tables": {
                        "T": {
                            "caption": "Table",
                            "columns": {"C": {"caption": "Colonne", "displayFolder": "Dossier"}},
                            "measures": {"M": {"description": "Décrit"}},
                            "hierarchies": {
                                "H": {"caption": "Hiérarchie", "levels": {"L": {"caption": "Niveau"}}}
                            },
                        }
                    },
                }
            }
        }
    )


def test_data_coverage_is_an_expression_in_both_formats(tmp_path):
    tmdl = {
        "t.tmdl": "table T\n\n\tcolumn C\n\n\tpartition T = m\n\t\tsource = 1\n\n\t\tdataCoverageDefinition = T[C] > 1\n"
    }
    bim = {"model": {"tables": [{"name": "T", "columns": [{"name": "C"}], "partitions": [{"name": "T", "source": {"type": "m", "expression": "1"}, "dataCoverageDefinition": {"expression": "T[C] > 1"}}]}]}}  # fmt: skip
    for d in two(tmp_path, tmdl, bim):
        part = next(o for o in d["objects"] if o["kind"] == "partition")
        assert {"property": "dataCoverageDefinition", "language": "DAX", "text": "T[C] > 1"} in part[
            "expressions"
        ]
        assert any(e["kind"] == "dax" and e.get("property") == "dataCoverageDefinition" for e in d["edges"])


def test_indentation_is_the_same_in_both_formats(tmp_path):
    tmdl = {
        "t.tmdl": "table T\n\n\tpartition T = m\n\t\tsource =\n\t\t\t\tlet\n\t\t\t\t\ta = 1\n\t\t\t\tin\n\t\t\t\t\ta\n"
    }
    bim = {"model": {"tables": [{"name": "T", "partitions": [{"name": "T", "source": {"type": "m", "expression": ["let", "\ta = 1", "in", "\ta"]}}]}]}}  # fmt: skip
    a, b = (
        next(o["expressions"] for o in d["objects"] if o["kind"] == "partition")
        for d in two(tmp_path, tmdl, bim)
    )
    assert a == b


@pytest.mark.parametrize("name", ["snapshot", "impact"])
def test_the_schema_accepts_what_a_later_1_x_adds(name):
    from test_diff_command import SCHEMA as IMPACT
    from test_snapshot import SCHEMA

    schema = json.loads((SCHEMA if name == "snapshot" else IMPACT).read_text(encoding="utf-8"))

    def visit(rule, path):
        if isinstance(rule, dict):
            assert rule.get("additionalProperties") is not False, path
            assert "enum" not in rule or path.endswith("anyOf"), f"{path}: a closed list"
            for k, v in rule.items():
                visit(v, f"{path}/{k}")
        elif isinstance(rule, list):
            for v in rule:
                visit(v, path)

    visit(schema, "")


def test_edited_pages_of_the_diff_tests_still_fit(tmp_path):
    a = doc(diff_build(tmp_path / "a"))
    b = doc(diff_build(tmp_path / "b", pages=edited(lambda p: p["one"][1].pop("a"))))
    assert impact(a, b, L, L)["changes"] and platform


# ---------------------------------------------------------------- found by breaking the code on purpose


def test_the_project_as_the_last_run_saw_it_is_no_change(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TRAILSBI_HISTORY", str(tmp_path / "h"))
    root = project(tmp_path / "S", rows('"Ann"'), filtered("'Ann'"))
    main([str(root), "-o", str(tmp_path / "page.html")])
    monkeypatch.chdir(root)
    capsys.readouterr()
    assert main(["diff"]) == 0 and "Nothing changed since run 1" in capsys.readouterr().out


def test_a_broken_file_that_only_the_snapshot_reads_is_unread(tmp_path):
    root = project(tmp_path / "S")
    (root / "S.Report/definition/version.json").write_text("{", encoding="utf-8")
    assert [u["path"] for u in doc(root)["unread"]] == ["definition/version.json"]


def test_lines_end_in_one_way(tmp_path):
    from trailsbi.utils import read_text

    (tmp_path / "a").write_bytes(b"a\rb\r\nc\n")
    assert read_text(tmp_path / "a") == "a\nb\nc\n"


@pytest.mark.parametrize("item", ["S.SemanticModel", "S.Report"])
def test_an_item_without_a_definition_is_unread_and_named(tmp_path, item):
    from trailsbi.impact_text import markdown, terminal

    root = project(tmp_path / "S")
    old = doc(root)
    import shutil

    shutil.rmtree(root / item / "definition")
    new = doc(root)
    assert [u["path"] for u in new["unread"]] == [""]
    got = impact(old, new, L, L)
    assert got["changes"] == [] and "S (new)" in terminal(got) and "`S` (new)" in markdown(got)


def test_a_partition_without_code_has_none(tmp_path):
    d = doc(project(tmp_path / "S", {"t.tmdl": "table T\n\n\tpartition T = m\n\t\tsource\n"}))
    assert all("expressions" not in o for o in d["objects"] if o["kind"] == "partition")
