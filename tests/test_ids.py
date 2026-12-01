# SPDX-License-Identifier: Apache-2.0
"""Stable IDs: an object keeps its ID when it is renamed, and no two objects share one."""

from __future__ import annotations

import copy
import json
import shutil
import unicodedata

import pytest

from test_objects import BIM, TMDL, write_bim, write_tmdl
from trailsbi.ids import encode, item_ids, model_ids, report_ids, source_id
from trailsbi.model import Model, load_model_dir
from trailsbi.powerquery import analyze_m
from trailsbi.project import resolve
from trailsbi.report import load_report_dir
from trailsbi.workspace import labels, select

MODEL_ID = "c8e152d5-45d2-4ff9-9623-0a990cd90d21"
REPORT_ID = "0d62a7fc-1111-4222-8333-444455556666"
M = f"semanticModel:{MODEL_ID}"
R = f"report:{REPORT_ID}"


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def platform(folder, logical_id, name="Sales"):
    write_json(
        folder / ".platform",
        {"metadata": {"displayName": name}, "config": {"version": "2.0", "logicalId": logical_id}},
    )


def write_report(folder, ref=None, pages=None, measures=()):
    """A PBIR report; pages is {folder: (page.json, {folder: visual.json})}."""
    write_json(folder / "definition.pbir", {"version": "4.0", "datasetReference": ref or {}})
    (folder / "definition" / "pages").mkdir(parents=True, exist_ok=True)
    for pdir, (page, visuals) in (pages or {}).items():
        write_json(folder / "definition" / "pages" / pdir / "page.json", page)
        for vdir, visual in visuals.items():
            write_json(folder / "definition" / "pages" / pdir / "visuals" / vdir / "visual.json", visual)
    if measures:
        ext = {"name": "extension", "entities": [{"name": "Sales", "measures": list(measures)}]}
        write_json(folder / "definition" / "reportExtensions.json", ext)
    return folder


def by_path(model="Sales"):
    return {"byPath": {"path": f"../{model}.SemanticModel"}}


def by_connection(conn):
    return {"byConnection": {"connectionString": conn}}


CHART = {"visualType": "barChart"}
PAGES = {
    "overview": (
        {"name": "9cc1", "displayName": "Overview"},
        {
            "chart": {"name": "281c", "visual": CHART, "parentGroupName": "g1"},
            "group": {"name": "g1", "visualGroup": {"displayName": "Header", "groupMode": "ScaleMode"}},
        },
    ),
    "detail": ({"displayName": "Detail"}, {"table": {"visual": {"visualType": "tableEx"}}}),
}


def project(root, model_id=MODEL_ID, report_id=REPORT_ID, files=TMDL, pages=PAGES, measures=()):
    """One report on one semantic model in `root`."""
    model, report = root / "Sales.SemanticModel", root / "Sales.Report"
    write_tmdl(model, files)
    write_report(report, by_path(), pages, measures)
    if model_id:
        platform(model, model_id)
    if report_id:
        platform(report, report_id)
    return root


def ids_of(root):
    """{(kind, name): ID} for everything in a folder, and the notes."""
    target = resolve(root)
    items = item_ids(target)
    found, notes = list(items.ids.values()) + list(items.published.values()), list(items.notes)
    models = target.models if hasattr(target, "models") else [target.model_dir]
    reports = [r[0] for r in target.reports] if hasattr(target, "reports") else [target.report_dir]
    for folder in models:
        model = Model()
        load_model_dir(folder, model)
        got = model_ids(items.ids[folder], model.objects)
        found, notes = found + got[0], notes + got[1]
    for folder in reports:
        got = report_ids(items.ids[folder], load_report_dir(folder))
        found, notes = found + got[0], notes + got[1]
    assert len({s.id for s in found}) == len(found), "an ID is used twice"
    return found, notes


def named(root):
    return {(s.kind, s.name): s.id for s in ids_of(root)[0]}


def with_file(name, text, files=TMDL):
    return {**files, name: text}


def swap(name, old, new, files=TMDL):
    assert old in files[name]
    return {**files, name: files[name].replace(old, new)}


# ---------------------------------------------------------------- text in an ID


@pytest.mark.parametrize(
    "text, want",
    [
        ("Total Sales", "Total Sales"),
        ("Umsatz für Müller", "Umsatz für Müller"),
        ("50%/day", "50%25%2Fday"),
        ("a|b", "a%7Cb"),
        ("~draft", "%7Edraft"),
        ("a~b", "a~b"),
        ("two\nlines\t\x7f", "two%0Alines%09%7F"),
    ],
)
def test_only_what_would_break_an_id_is_encoded(text, want):
    assert encode(text) == want


# ---------------------------------------------------------------- what reports say


def test_a_report_says_which_names_it_stores_and_where_each_object_is(tmp_path):
    rep = load_report_dir(write_report(tmp_path / "Sales.Report", by_path(), PAGES))
    pages = {p["place"]: p for p in rep["pages"]}
    assert pages["overview"]["named"] and not pages["detail"]["named"]
    assert [(v["named"], v["place"]) for v in pages["overview"]["visuals"]] == [(True, "chart")]
    assert [(v["named"], v["place"]) for v in pages["detail"]["visuals"]] == [(False, "table")]
    for group in pages["overview"]["groups"]:
        del group["json"]
    assert pages["overview"]["groups"] == [
        {"id": "g1", "name": "Header", "parent": None, "named": True, "place": "group"}
    ]
    assert pages["detail"]["groups"] == []


def legacy_report(folder):
    visual = {"singleVisual": {"visualType": "barChart"}}
    group = {"name": "g1", "singleVisualGroup": {"displayName": "Header", "groupMode": 0}}
    write_json(folder / "definition.pbir", {"version": "1.0", "datasetReference": by_path()})
    write_json(
        folder / "report.json",
        {
            "sections": [
                {
                    "name": "ReportSection1",
                    "displayName": "Overview",
                    "visualContainers": [
                        {"config": json.dumps(group)},
                        {"config": json.dumps({"name": "281c", "parentGroupName": "g1", **visual})},
                        {"config": json.dumps(visual)},
                    ],
                },
                {"displayName": "Detail", "visualContainers": [{"config": json.dumps(visual)}]},
            ]
        },
    )
    return folder


def test_a_legacy_report_gives_positions_for_what_it_does_not_name(tmp_path):
    rep = load_report_dir(legacy_report(tmp_path / "Sales.Report"))
    first, second = rep["pages"]
    assert (first["named"], first["place"]) == (True, "0")
    assert (second["named"], second["place"]) == (False, "1")
    assert [(v["named"], v["place"]) for v in first["visuals"]] == [(True, "1"), (False, "2")]
    del first["groups"][0]["json"]
    assert first["groups"] == [{"id": "g1", "name": "Header", "parent": None, "named": True, "place": "0"}]


# ---------------------------------------------------------------- items


def items(root):
    return item_ids(resolve(root))


def item_list(root):
    return sorted(s.id for s in items(root).ids.values())


def test_an_item_is_its_logical_id(tmp_path):
    found = items(project(tmp_path))
    assert item_list(tmp_path) == [R, M]
    model = next(s for s in found.ids.values() if s.kind == "semanticModel")
    assert (model.name, model.id_from, model.tag, model.item, model.parent) == (
        "Sales",
        "logicalId",
        MODEL_ID,
        "",
        "",
    )
    assert found.notes == []


@pytest.mark.parametrize("logical_id", ["", "00000000-0000-0000-0000-000000000000"])
def test_without_a_logical_id_an_item_is_its_path(tmp_path, logical_id):
    project(tmp_path, model_id="", report_id="")
    platform(tmp_path / "Sales.SemanticModel", logical_id)
    found = items(tmp_path)
    assert item_list(tmp_path) == ["report:~Sales.Report", "semanticModel:~Sales.SemanticModel"]
    assert {(s.id_from, s.tag) for s in found.ids.values()} == {("path", "")}


@pytest.mark.parametrize("text", ["not json", "[]", '{"config": "x", "metadata": []}', '{"config": null}'])
def test_a_platform_file_that_makes_no_sense_counts_as_none(tmp_path, text, capsys):
    from trailsbi.project import logical_id

    project(tmp_path, model_id="", report_id="")
    (tmp_path / "Sales.SemanticModel" / ".platform").write_text(text, encoding="utf-8")
    assert logical_id(tmp_path / "Sales.SemanticModel") == ""
    assert capsys.readouterr().err == ""


def two_models(root, id_a, id_b):
    for folder, ident in (("A", id_a), ("B", id_b)):
        project(root / folder, model_id=ident, report_id="")
    return root


def test_a_logical_id_used_twice_counts_as_none_and_is_noted(tmp_path):
    found = items(two_models(tmp_path, MODEL_ID, MODEL_ID))
    models = sorted(s.id for s in found.ids.values() if s.kind == "semanticModel")
    assert models == ["semanticModel:~A%2FSales.SemanticModel", "semanticModel:~B%2FSales.SemanticModel"]
    assert found.notes == [
        "A/Sales.SemanticModel and B/Sales.SemanticModel have the same logicalId, so they are told apart "
        "by their paths."
    ]


def two_workspaces(tmp_path, second="Sales"):
    """Two workspace folders read together, with the same items in both unless renamed."""
    test, prod = tmp_path / "Test", tmp_path / "Production"
    for root, name in ((test, "Sales"), (prod, second)):
        write_tmdl(root / f"{name}.SemanticModel")
        write_report(root / f"{name}.Report", by_path(name), PAGES)
    return [test, prod]


def test_a_path_leaves_out_the_workspace_folder_when_it_can(tmp_path):
    assert item_list(two_workspaces(tmp_path, "Finance")) == [
        "report:~Finance.Report",
        "report:~Sales.Report",
        "semanticModel:~Finance.SemanticModel",
        "semanticModel:~Sales.SemanticModel",
    ]


def test_a_path_names_the_workspace_folder_when_it_must(tmp_path):
    assert item_list(two_workspaces(tmp_path)) == [
        "report:~Production%2FSales.Report",
        "report:~Test%2FSales.Report",
        "semanticModel:~Production%2FSales.SemanticModel",
        "semanticModel:~Test%2FSales.SemanticModel",
    ]


def test_a_selection_does_not_change_ids(tmp_path):
    ws = resolve(two_models(tmp_path, MODEL_ID, MODEL_ID))
    before = item_ids(ws)
    mlabels, rlabels = labels(ws.models, ws.rel), labels([r for r, _m, _p in ws.reports], ws.rel)
    select(ws, mlabels, rlabels, models=["A/Sales.SemanticModel"])
    assert len(ws.models) == 1
    assert before.ids[ws.models[0]].id == "semanticModel:~A%2FSales.SemanticModel"


def test_a_report_knows_the_id_of_its_model(tmp_path):
    root = project(tmp_path)
    assert items(root).model_of == {(root / "Sales.Report").resolve(): M}


def published(tmp_path, *conns):
    """The model IDs of reports with these connection strings, and the published models."""
    for i, conn in enumerate(conns):
        write_report(tmp_path / f"R{i}.Report", by_connection(conn) if conn else {}, PAGES)
    project(tmp_path / "Other")
    found = items(tmp_path)
    of = {folder.name: ident for folder, ident in found.model_of.items()}
    return [of[f"R{i}.Report"] for i in range(len(conns))], found.published


def conn(name, workspace="Sales", ident=""):
    text = f"Data Source=powerbi://api.powerbi.com/v1.0/myorg/{workspace};Initial Catalog={name}"
    return text + (f";semanticmodelid={ident}" if ident else "")


def test_a_published_model_is_its_id(tmp_path):
    got, models = published(tmp_path, conn("Finance", ident="0f6e"), conn("Renamed", ident="0f6e"))
    assert got == ["published:0f6e", "published:0f6e"]
    assert [(s.id, s.kind, s.name, s.id_from) for s in models.values()] == [
        ("published:0f6e", "semanticModel", "Finance", "connection")
    ]


def test_a_published_model_without_an_id_is_its_name(tmp_path):
    got, models = published(tmp_path, conn("Finance"))
    assert got == ["published:~Finance"]
    assert models["published:~Finance"].id_from == "name"


def test_two_published_models_with_one_name_are_told_apart_by_workspace(tmp_path):
    got, models = published(tmp_path, conn("Finance", "Test"), conn("Finance", "Prod"), conn("HR", "Prod"))
    assert got == ["published:~Test|Finance", "published:~Prod|Finance", "published:~HR"]
    assert len(models) == 3


def test_a_report_whose_model_cannot_be_told_has_no_model_id(tmp_path):
    got, models = published(tmp_path, None)
    assert (got, models) == ([""], {})


# ---------------------------------------------------------------- objects in a model


def test_each_kind_of_model_object(tmp_path):
    got = named(project(tmp_path))
    want = {
        ("table", "Sales"): f"{M}/table:tag-sales",
        ("column", "Order Date"): f"{M}/column:tag-order-date",
        ("measure", "Total Sales"): f"{M}/measure:tag-total",
        ("hierarchy", "Calendar"): f"{M}/hierarchy:tag-hierarchy",
        ("level", "Year"): f"{M}/level:tag-year",
        ("expression", "Server"): f"{M}/expression:tag-expression",
        ("function", "AddTax"): f"{M}/function:tag-function",
        ("calendar", "Fiscal"): f"{M}/calendar:tag-calendar",
        ("column", "Amount"): f"{M}/table:tag-sales/column:~Amount",
        ("calculationItem", "YTD"): f"{M}/table:tag-time/calculationItem:~YTD",
        ("partition", "Sales"): f"{M}/table:tag-sales/partition:~Sales",
        ("role", "Sales reps"): f"{M}/role:~Sales reps",
        ("tablePermission", "Sales"): f"{M}/role:~Sales reps/tablePermission:tag-sales",
        ("relationship", "rel-1"): f"{M}/relationship:rel-1",
        ("perspective", "Finance"): f"{M}/perspective:~Finance",
        ("cultureInfo", "en-US"): f"{M}/cultureInfo:~en-US",
        ("queryGroup", "Staging\\Orders"): f"{M}/queryGroup:~Staging\\Orders",
        ("dataSource", "SQL/db;Sales"): f"{M}/dataSource:~SQL%2Fdb;Sales",
    }
    assert {k: v for k, v in got.items() if k in want} == want


def test_model_objects_say_what_holds_them_and_where_the_id_is_from(tmp_path):
    found = {(s.kind, s.name): s for s in ids_of(project(tmp_path))[0]}

    def facts(*key):
        s = found[key]
        return s.item, s.parent, s.id_from, s.tag

    assert facts("table", "Sales") == (M, M, "lineageTag", "tag-sales")
    assert facts("measure", "Margin") == (M, f"{M}/table:tag-sales", "lineageTag", "tag-margin")
    assert facts("level", "Day") == (M, f"{M}/hierarchy:tag-hierarchy", "lineageTag", "tag-day")
    assert facts("column", "Amount") == (M, f"{M}/table:tag-sales", "name", "")
    assert facts("role", "Sales reps") == (M, M, "name", "")
    assert facts("tablePermission", "Date") == (M, f"{M}/role:~Sales reps", "lineageTag", "")
    assert facts("relationship", "rel-1") == (M, M, "relationshipName", "")


@pytest.mark.parametrize(
    "file, old, new, before, after",
    [
        ("tables/Sales.tmdl", "table Sales", "table Orders", ("table", "Sales"), ("table", "Orders")),
        (
            "tables/Sales.tmdl",
            "Total Sales",
            "Net Sales",
            ("measure", "Total Sales"),
            ("measure", "Net Sales"),
        ),
        ("tables/Sales.tmdl", "'Order Date'", "Ordered", ("column", "Order Date"), ("column", "Ordered")),
        ("tables/Date.tmdl", "level Year", "level Y", ("level", "Year"), ("level", "Y")),
        ("tables/Date.tmdl", "calendar Fiscal", "calendar F", ("calendar", "Fiscal"), ("calendar", "F")),
        ("expressions.tmdl", "Server", "Host", ("expression", "Server"), ("expression", "Host")),
        ("functions.tmdl", "AddTax", "Tax", ("function", "AddTax"), ("function", "Tax")),
    ],
)
def test_a_renamed_object_keeps_its_id(tmp_path, file, old, new, before, after):
    was = named(project(tmp_path / "old"))
    now = named(project(tmp_path / "new", files=swap(file, old, new)))
    assert was[before] == now[after]
    assert before not in now


def test_renaming_a_table_changes_no_id_of_what_it_holds(tmp_path):
    was = {s.id for s in ids_of(project(tmp_path / "old"))[0]}
    now = {
        s.id
        for s in ids_of(
            project(tmp_path / "new", files=swap("tables/Sales.tmdl", "table Sales", "table Orders"))
        )[0]
    }
    # Only the role's permission still says "Sales", a table that is gone: Power BI would rename it too.
    assert was - now == {f"{M}/role:~Sales reps/tablePermission:tag-sales"}
    files = swap("roles/Sales reps.tmdl", "tablePermission Sales", "tablePermission Orders")
    both = project(tmp_path / "both", files=swap("tables/Sales.tmdl", "table Sales", "table Orders", files))
    assert {s.id for s in ids_of(both)[0]} == was


def test_a_measure_moved_to_another_table_keeps_its_id(tmp_path):
    measure = "\tmeasure Moved = 1\n\t\tlineageTag: tag-moved\n"
    was = named(project(tmp_path / "old", files=with_file("a.tmdl", "table Sales\n\n" + measure)))
    now = named(project(tmp_path / "new", files=with_file("a.tmdl", "table Date\n\n" + measure)))
    assert was["measure", "Moved"] == now["measure", "Moved"] == f"{M}/measure:tag-moved"


def test_a_model_without_tags_uses_names_inside_names(tmp_path):
    text = """table Sales

	measure Total = 1

	hierarchy Geo

		level Country
			column: Country
"""
    got = named(project(tmp_path, files={"tables/Sales.tmdl": text}))
    t = f"{M}/table:~Sales"
    assert got["table", "Sales"] == t
    assert got["measure", "Total"] == f"{t}/measure:~Total"
    assert got["level", "Country"] == f"{t}/hierarchy:~Geo/level:~Country"


def test_a_tag_used_twice_counts_as_none_and_is_noted(tmp_path):
    files = with_file(
        "tables/Copy.tmdl",
        "table Copy\n\tlineageTag: tag-copy\n\n\tmeasure 'Total Sales 2' = 1\n\t\tlineageTag: tag-total\n",
    )
    found, notes = ids_of(project(tmp_path, files=files))
    got = {(s.kind, s.name): s for s in found}
    first, second = got["measure", "Total Sales"], got["measure", "Total Sales 2"]
    assert first.id == f"{M}/table:tag-sales/measure:~Total Sales"
    assert second.id == f"{M}/table:tag-copy/measure:~Total Sales 2"
    assert (first.tag, first.id_from, second.tag) == ("", "name", "")
    assert notes == [
        "Sales: measure Total Sales and measure Total Sales 2 have the same lineageTag, so they are "
        "followed by name."
    ]


def test_the_same_tag_on_different_kinds_is_no_clash(tmp_path):
    files = {"t.tmdl": "table T\n\tlineageTag: x\n\n\tcolumn C\n\t\tlineageTag: x\n"}
    found, notes = ids_of(project(tmp_path, files=files))
    assert {f"{M}/table:x", f"{M}/column:x"} <= {s.id for s in found}
    assert notes == []


def test_a_relationship_without_a_name_is_its_two_ends(tmp_path):
    data = copy.deepcopy(BIM)
    del data["model"]["relationships"][0]["name"]
    model = Model()
    load_model_dir(write_bim(tmp_path / "Sales.SemanticModel", data), model)
    item = items(project(tmp_path / "x")).ids
    stable = next(s for s in item.values() if s.kind == "semanticModel")
    rel = next(s for s in model_ids(stable, model.objects)[0] if s.kind == "relationship")
    assert rel.id == f"{M}/relationship:~Sales|Order Date|Date|Date"
    assert rel.id_from == "ends"


def test_relationships_that_share_a_name_are_their_ends(tmp_path):
    one = "relationship r\n\tfromColumn: Sales.Region\n\ttoColumn: Date.Date\n"
    files = with_file("relationships.tmdl", one + "\n" + one.replace("Region", "Amount"))
    found, _ = ids_of(project(tmp_path, files=files))
    assert sorted(s.id for s in found if s.kind == "relationship") == [
        f"{M}/relationship:~Sales|Amount|Date|Date",
        f"{M}/relationship:~Sales|Region|Date|Date",
    ]


def test_a_permission_on_a_table_without_a_tag_uses_its_name(tmp_path):
    files = {
        "tables/Sales.tmdl": "table Sales\n",
        "roles/R.tmdl": "role R\n\n\ttablePermission sales = TRUE()\n\n\ttablePermission Gone = TRUE()\n",
    }
    found = [s for s in ids_of(project(tmp_path, files=files))[0] if s.kind == "tablePermission"]
    assert [(s.id, s.id_from) for s in found] == [
        (f"{M}/role:~R/tablePermission:~Sales", "name"),
        (f"{M}/role:~R/tablePermission:~Gone", "name"),
    ]


def test_names_that_look_like_ids_stay_apart(tmp_path):
    names = ["a/b", "a%2Fb", "a|b", "~a", "%7Ea", "a", "A", "a:b", "ä"]
    text = "table T\n" + "".join(f"\n\tcolumn '{n}'\n" for n in names)
    found = [s for s in ids_of(project(tmp_path, files={"t.tmdl": text}))[0] if s.kind == "column"]
    assert len(found) == len(names) - 1  # "a" and "A" are one name in Power BI
    assert all(s.id.startswith(f"{M}/table:~T/column:~") and s.id.count("/") == 2 for s in found)


def test_an_id_that_would_repeat_gets_a_number(tmp_path):
    ms = [{"name": "Margin", "expression": "1", "dataType": "Double"}] * 2
    found, _ = ids_of(project(tmp_path, measures=ms))
    assert [s.id for s in found if s.kind == "measure" and s.item == R] == [
        f"{R}/measure:~Margin",
        f"{R}/measure:~Margin|2",
    ]


def test_tmdl_and_model_bim_give_the_same_ids(tmp_path):
    stable = next(s for s in items(project(tmp_path)).ids.values() if s.kind == "semanticModel")
    got = []
    for folder in (write_tmdl(tmp_path / "a"), write_bim(tmp_path / "b")):
        model = Model()
        load_model_dir(folder, model)
        got.append({s.id: s for s in model_ids(stable, model.objects)[0]})
    assert got[0] == got[1]


# ---------------------------------------------------------------- objects in a report


def test_each_kind_of_report_object(tmp_path):
    measures = [{"name": "Margin %", "expression": "1", "dataType": "Double"}]
    found = [s for s in ids_of(project(tmp_path, measures=measures))[0] if s.item == R]
    assert {s.id: (s.kind, s.name, s.parent, s.id_from) for s in found} == {
        f"{R}/filters": ("reportFilters", "", R, "fixed"),
        f"{R}/measure:~Margin %25": ("measure", "Margin %", R, "name"),
        f"{R}/page:9cc1": ("page", "Overview", R, "pbirName"),
        f"{R}/page:9cc1/visual:281c": ("visual", "", f"{R}/page:9cc1", "pbirName"),
        f"{R}/page:9cc1/visualGroup:g1": ("visualGroup", "Header", f"{R}/page:9cc1", "pbirName"),
        f"{R}/page:~detail": ("page", "Detail", R, "path"),
        f"{R}/page:~detail/visual:~table": ("visual", "", f"{R}/page:~detail", "path"),
    }


def test_a_visual_is_named_by_its_title(tmp_path):
    title = {"title": [{"properties": {"text": {"expr": {"Literal": {"Value": "'Sales by year'"}}}}}]}
    pages = {
        "p": ({"name": "p1"}, {"v": {"name": "v1", "visual": {**CHART, "visualContainerObjects": title}}})
    }
    assert named(project(tmp_path, pages=pages))["visual", "Sales by year"] == f"{R}/page:p1/visual:v1"


def test_a_renamed_page_keeps_its_id(tmp_path):
    was = named(project(tmp_path / "old"))["page", "Overview"]
    pages = {"overview": ({"name": "9cc1", "displayName": "Summary"}, PAGES["overview"][1])}
    assert named(project(tmp_path / "new", pages=pages))["page", "Summary"] == was


def test_one_visual_name_on_two_pages_is_no_clash(tmp_path):
    visual = {"v": {"name": "v1", "visual": CHART}}
    pages = {"a": ({"name": "pa"}, visual), "b": ({"name": "pb"}, visual)}
    found, notes = ids_of(project(tmp_path, pages=pages))
    assert {f"{R}/page:pa/visual:v1", f"{R}/page:pb/visual:v1"} <= {s.id for s in found}
    assert notes == []


def test_a_copied_page_or_visual_with_the_same_name_is_its_folder(tmp_path):
    visuals = {d: {"name": "v1", "visual": CHART} for d in ("v", "v copy")}
    pages = {d: ({"name": "p1", "displayName": d}, visuals) for d in ("p", "p copy")}
    found, notes = ids_of(project(tmp_path, pages=pages))
    assert sorted(s.id for s in found if s.kind in ("page", "visual")) == [
        f"{R}/page:~p",
        f"{R}/page:~p copy",
        f"{R}/page:~p copy/visual:~v",
        f"{R}/page:~p copy/visual:~v copy",
        f"{R}/page:~p/visual:~v",
        f"{R}/page:~p/visual:~v copy",
    ]
    assert notes == [
        "Sales: page p and page p copy have the same name in their files, so they are told apart by place.",
        "Sales: 2 visuals on the page p have the same name in their files, so they are told apart by place.",
        "Sales: 2 visuals on the page p copy have the same name in their files, so they are told apart by "
        "place.",
    ]


def test_a_legacy_report_uses_names_and_positions(tmp_path):
    legacy_report(tmp_path / "Sales.Report")
    write_tmdl(tmp_path / "Sales.SemanticModel")
    r = "report:~Sales.Report"
    found = [s for s in ids_of(tmp_path)[0] if s.item == r and s.kind != "reportFilters"]
    assert {s.id: s.id_from for s in found} == {
        f"{r}/page:ReportSection1": "pbirName",
        f"{r}/page:ReportSection1/visual:281c": "pbirName",
        f"{r}/page:ReportSection1/visual:~2": "position",
        f"{r}/page:ReportSection1/visualGroup:g1": "pbirName",
        f"{r}/page:~1": "position",
        f"{r}/page:~1/visual:~0": "position",
    }


def test_the_trailsbi_page_has_no_id(tmp_path):
    pages = dict(
        PAGES, trails=({"name": "t1"}, {"v": {"name": "v1", "visual": {"visualType": "trailsbiE7A4"}}})
    )
    assert f"{R}/page:t1" not in {s.id for s in ids_of(project(tmp_path, pages=pages))[0]}


# ---------------------------------------------------------------- data sources


def sources(m):
    return [source_id(s).id for s in analyze_m(m, "q", {}, {})["sources"]]


@pytest.mark.parametrize(
    "m, want",
    [
        (
            'let S = Sql.Database("Srv.contoso.com", "Sales") in S',
            "source:~sql.database|srv.contoso.com|sales",
        ),
        (r'Sql.Database("HOST\SQL2022", "Sales")', r"source:~sql.database|host\sql2022|sales"),
        (r'File.Contents("C:\Users\ann\Sales.xlsx")', r"source:~file.contents|c:\users\ann\sales.xlsx"),
        ('Web.Contents("https://x.com/a")', "source:~web.contents|https:%2F%2Fx.com%2Fa"),
    ],
)
def test_a_data_source_is_its_connector_and_address(m, want):
    assert sources(m) == [want]


def test_a_data_source_s_address_is_as_it_is_written():
    assert sources('Odbc.DataSource("driver=x;pwd=a")') == ["source:~odbc.datasource|driver=x;pwd=a"]


def test_two_files_with_one_name_are_two_sources():
    assert len(set(sources('{File.Contents("C:/a/x.csv"), File.Contents("D:/b/x.csv")}'))) == 2


# ---------------------------------------------------------------- the same on any machine


def test_where_the_project_is_and_its_line_endings_change_no_id(tmp_path):
    here = project(tmp_path / "here")
    there = tmp_path / "some where" / "else"
    shutil.copytree(here, there)
    for f in there.rglob("*"):
        if f.is_file():
            f.write_bytes(f.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert ids_of(here) == ids_of(there)


def test_no_id_holds_the_projects_own_path(tmp_path):
    project(tmp_path, model_id="", report_id="")
    assert not any(str(tmp_path.name) in s.id or ":\\" in s.id for s in ids_of(tmp_path)[0])


def test_an_accent_stored_either_way_gives_the_same_path(tmp_path):
    # A file name from macOS may hold the accent as a character of its own.
    composed = "Café"
    for name in (composed, unicodedata.normalize("NFD", composed)):
        root = tmp_path / str(len(name))
        write_tmdl(root / f"{name}.SemanticModel")
        write_report(root / f"{name}.Report", by_path(name), PAGES)
        assert item_list(root) == [f"report:~{composed}.Report", f"semanticModel:~{composed}.SemanticModel"]


def test_names_that_are_not_text_still_give_ids(tmp_path):
    pages = {"p": ({"name": 7, "displayName": 2024}, {"v": {"name": 8, "visual": CHART}})}
    found, _ = ids_of(project(tmp_path, pages=pages, measures=[{"name": 5, "expression": "1"}]))
    assert {f"{R}/page:7", f"{R}/page:7/visual:8", f"{R}/measure:~5"} <= {s.id for s in found}
    assert all(isinstance(s.name, str) for s in found)
