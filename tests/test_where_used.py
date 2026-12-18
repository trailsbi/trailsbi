# SPDX-License-Identifier: Apache-2.0
"""trailsbi.where_used: where a measure, column or table is used."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

import trailsbi
from trailsbi.project import ProjectError

SHOP = Path(__file__).parent / "fixtures" / "Shop"
CARD = Path("Shop.Report/definition/pages/overview/visuals/card1/visual.json")


def test_a_measure_directly_and_through_other_measures():
    found = trailsbi.where_used(SHOP, "Total Sales")
    (f,) = found.found
    assert f["what"] == "Measure Sales[Total Sales]" and f["code"] == "SUM(Sales[Amount])"
    direct = {u["what"]: u["roles"] for u in f["direct"]}
    assert direct["Measure Sales[Sales Growth %]"] == ["DAX"]
    assert direct["Card (visual id card1)"] == ["Values"]
    assert direct["Table (visual id table1)"] == ["Values"]
    (through,) = f["through"]
    assert through["through"] == {"Measure Sales[Sales Growth %]": ["Y"]} and through["page"] == "Overview"
    assert str(found).startswith(
        'Measure Sales[Total Sales] (semantic model "Shop"): used by 3 visuals on 2 pages'
    )


@pytest.mark.parametrize("name", ["Product[Category]", "'Product'[Category]", "category"])
def test_a_column_in_a_filter_and_a_visual(name):
    (f,) = trailsbi.where_used(SHOP, name).found
    assert {(u["what"], tuple(u["roles"])) for u in f["direct"]} == {
        ("report-level filters", ("Filter",)),
        ("Clustered column chart (visual id chart1)", ("Category",)),
    }


def test_a_table_through_its_columns_and_measures():
    (f,) = trailsbi.where_used(SHOP, "Sales").found
    assert f["what"] == "Table Sales" and f["language"] == "Power Query (M)"
    assert {u["what"] for u in f["through"]} >= {"Card (visual id card1)", "Table (visual id table1)"}


def test_conditional_formatting(tmp_path):
    project = tmp_path / "Shop"
    shutil.copytree(SHOP, project)
    card = json.loads((project / CARD).read_text(encoding="utf-8"))
    colour = {"Measure": {"Expression": {"SourceRef": {"Entity": "Sales"}}, "Property": "Sales LY"}}
    card["visual"]["objects"] = {
        "labels": [{"properties": {"color": {"solid": {"color": {"expr": colour}}}}}]
    }
    (project / CARD).write_text(json.dumps(card), encoding="utf-8")
    (f,) = trailsbi.where_used(project, "Sales LY").found
    assert ("Card (visual id card1)", ["Formatting"]) in [(u["what"], u["roles"]) for u in f["direct"]]


def test_nothing_by_that_name_and_no_project():
    found = trailsbi.where_used(SHOP, "Sales[Nope]")
    assert found.found == [] and "Nothing named Sales[Nope]" in found.text
    with pytest.raises(ProjectError):
        trailsbi.where_used("no such folder", "x")


def test_what_it_comes_from():
    (f,) = trailsbi.where_used(SHOP, "Big Order").found
    assert {u["what"]: u["roles"] for u in f["uses"]} == {
        "Column Sales[Amount]": ["DAX"],
        "Table Sales": ["its table"],
    }
    assert f["sources"] == ["SQL Server: sql.contoso.com / Shop"]
    (m,) = trailsbi.where_used(SHOP, "Sales Growth %").found
    assert {u["what"] for u in m["uses"]} == {"Measure Sales[Total Sales]", "Measure Sales[Sales LY]"}


def test_a_parameter_reaches_visuals_through_tables():
    found = trailsbi.where_used(SHOP, "ServerName")
    assert "used by 3 visuals on 2 pages" in found.text


def test_a_data_column_names_its_source_column_and_query():
    (f,) = trailsbi.where_used(SHOP, "Sales[Amount]").found
    assert f["loaded"]["column"] == "Amount" and f["loaded"]["table"] == "Table Sales"
    assert f["loaded"]["codes"][0]["language"] == "Power Query (M)"
    assert (
        'It is source column "Amount" of Table Sales, loaded with:\nPower Query (M):\n```powerquery\nlet\n'
        in str(trailsbi.where_used(SHOP, "Sales[Amount]"))
    )


def test_the_definition_in_full_with_its_steps_and_properties():
    (m,) = trailsbi.where_used(SHOP, "Total Sales").found
    assert ["Format", "#,0"] in m["properties"] and ["Display folder", "Base"] in m["properties"]
    assert ["Description", "Sum of the order line amounts."] in m["properties"]
    assert "DAX:\n```dax\nSUM(Sales[Amount])\n```" in trailsbi.where_used(SHOP, "Total Sales").text
    found = trailsbi.where_used(SHOP, "Sales")
    (t,) = found.found
    assert [x["name"] for x in t["steps"]] == ["Source", "dbo_Sales", "Typed"]
    assert (
        'Power Query steps:\n  1. Source (Source: SQL Server): Sql.Database(ServerName, "Shop")' in found.text
    )
    assert '    Source = Sql.Database(ServerName, "Shop"),' in found.text  # line breaks kept


def test_long_code_is_not_cut_short(tmp_path):
    project = tmp_path / "Shop"
    shutil.copytree(SHOP, project)
    tmdl = project / "Shop.SemanticModel" / "definition" / "tables" / "Sales.tmdl"
    long = " + ".join(f"SUM(Sales[Amount]) * {i}" for i in range(60))  # about 1,500 characters
    text = tmdl.read_text(encoding="utf-8").replace("SUM(Sales[Amount])", long, 1)
    tmdl.write_text(text, encoding="utf-8")
    assert "SUM(Sales[Amount]) * 59" in trailsbi.where_used(project, "Total Sales").text


def test_how_it_is_calculated_all_the_way_down():
    found = trailsbi.where_used(SHOP, "Sales Growth %")
    (f,) = found.found
    assert [b["what"] for b in f["builds_on"]] == ["Measure Sales[Sales LY]", "Measure Sales[Total Sales]"]
    assert f["data_columns"] == ["Column Date[Date]", "Column Sales[Amount]"]
    assert "Measure Sales[Total Sales] (DAX):\n```dax\nSUM(Sales[Amount])\n```" in found.text
