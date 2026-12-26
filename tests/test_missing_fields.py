# SPDX-License-Identifier: Apache-2.0
"""What Health calls missing, and what it calls unused, in a whole project."""

from __future__ import annotations

import json
import shutil

import pytest


@pytest.fixture
def shop(tmp_path, fixtures):
    shutil.copytree(fixtures / "Shop", tmp_path / "Shop")
    return tmp_path / "Shop"


def tables(shop):
    return shop / "Shop.SemanticModel" / "definition" / "tables"


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def found(data, rid):
    """The findings, without the one the project has on purpose."""
    items = [i for r in data["health"] if r["id"] == rid for i in r["items"]]
    return {(i["table"], i["label"]) for i in items} - {("Sales", "Missing Measure")}


def add_visual(shop, field):
    folder = shop / "Shop.Report" / "definition" / "pages" / "overview" / "visuals" / "extra"
    folder.mkdir()
    state = {"Values": {"projections": [{"field": field}]}}
    visual = {"visualType": "tableEx", "query": {"queryState": state}}
    text = json.dumps({"name": "extra", "position": {"x": 1, "y": 1}, "visual": visual})
    (folder / "visual.json").write_text(text, encoding="utf-8")


def source(table):
    return {"SourceRef": {"Entity": table}}


def test_nothing_is_missing(build, shop):
    assert found(build(shop)[1], "MISSING_FIELDS") == set()


def test_a_measure_that_moved_is_missing_but_not_unused(build, shop):
    add_visual(shop, {"Measure": {"Expression": source("Product"), "Property": "Unused Measure"}})
    _, data = build(shop)
    assert found(data, "MISSING_FIELDS") == {("Product", "Unused Measure")}
    assert ("Sales", "Unused Measure") not in found(data, "MEASURES_NOT_USED_IN_REPORTS")


def test_a_report_on_a_published_model_says_nothing_about_the_one_beside_it(build, shop):
    assert found(build(shop)[1], "MEASURES_NOT_USED_IN_REPORTS")
    conn = "Data Source=powerbi://api.powerbi.com/v1.0/myorg/Sales;Initial Catalog=Other"
    text = json.dumps({"version": "4.0", "datasetReference": {"byConnection": {"connectionString": conn}}})
    (shop / "Shop.Report" / "definition.pbir").write_text(text, encoding="utf-8")
    assert found(build(shop)[1], "MEASURES_NOT_USED_IN_REPORTS") == set()


def test_the_column_that_detects_data_changes_is_used(build, shop):
    more = "\tcolumn Changed\n\t\tisHidden\n\t\tdataType: dateTime\n\t\tsourceColumn: changed\n\n"
    path = tables(shop) / "Sales.tmdl"
    edit(path, "\tmeasure 'Total Sales'", more + "\tmeasure 'Total Sales'")
    rules = ("COLUMNS_NOT_USED_IN_REPORTS", "UNNECESSARY_COLUMNS")
    data = build(shop)[1]
    assert all(("Sales", "Changed") in found(data, r) for r in rules)
    policy = "\trefreshPolicy\n\t\tpolicyType: basic\n\t\tpollingExpression = List.Max(Sales[changed])\n\n"
    edit(path, "\tcolumn Changed", policy + "\tcolumn Changed")
    data = build(shop)[1]
    assert not any(("Sales", "Changed") in found(data, r) for r in rules)


def test_calculation_items_and_groups(build, shop):
    (tables(shop) / "G.tmdl").write_text(
        "table G\n\n\tcalculationGroup\n\n\t\tcalculationItem A = 1 // SELECTEDMEASURE()\n\n"
        "\t\tcalculationItem B = Same()\n\n\tcolumn N\n\t\tdataType: string\n\t\tsourceColumn: Name\n",
        encoding="utf-8",
    )
    functions = tables(shop).parent / "functions.tmdl"
    functions.write_text("function Same = () => SELECTEDMEASURE()\n", encoding="utf-8")
    data = build(shop)[1]
    assert ("G", "A") in found(data, "CALC_ITEMS_IGNORE_THE_MEASURE")
    assert ("G", "B") not in found(data, "CALC_ITEMS_IGNORE_THE_MEASURE")
    assert "G" in {label for _, label in found(data, "CALC_GROUPS_NOT_USED_IN_REPORTS")}
    edit(
        tables(shop) / "G.tmdl",
        "calculationGroup\n",
        "calculationGroup\n\n\t\tnoSelectionExpression = [Kept]\n",
    )
    edit(tables(shop) / "Sales.tmdl", "\tmeasure 'Sales LY'", "\tmeasure Kept = 1\n\n\tmeasure 'Sales LY'")
    data = build(shop)[1]
    assert found(data, "CALC_GROUPS_NOT_USED_IN_REPORTS") == set()
    assert ("Sales", "Kept") not in found(data, "MEASURES_NOT_USED_IN_REPORTS")
    assert ("G", "N") not in found(data, "COLUMNS_NOT_USED_IN_REPORTS")


def test_a_renamed_table(build, shop):
    add_visual(shop, {"Measure": {"Expression": source("Old Sales"), "Property": "Total Sales"}})
    assert found(build(shop)[1], "MISSING_FIELDS") == {("Old Sales", "Total Sales")}


def test_a_column_that_is_now_a_measure(build, shop):
    add_visual(shop, {"Column": {"Expression": source("Sales"), "Property": "Total Sales"}})
    assert found(build(shop)[1], "MISSING_FIELDS") == {("Sales", "Total Sales")}


def test_a_deleted_hierarchy_with_a_level_named_like_a_column(build, shop):
    hierarchy = {"Hierarchy": {"Expression": source("Product"), "Hierarchy": "Gone"}}
    add_visual(shop, {"HierarchyLevel": {"Expression": hierarchy, "Level": "Category"}})
    assert found(build(shop)[1], "MISSING_FIELDS") == {("Product", "Gone.Category")}


def test_names_in_the_models_own_dax(build, shop):
    new = "\tmeasure Lost = [Nowhere] + SUM(Sales[Gone]) + COUNTROWS('No Table')\n\n\tmeasure 'Total Sales'"
    edit(tables(shop) / "Sales.tmdl", "\tmeasure 'Total Sales'", new)
    got = found(build(shop)[1], "MISSING_FIELDS")
    assert got == {("", "Nowhere"), ("Sales", "Gone"), ("", "No Table")}


def date_level(column):
    variation = {"Expression": source("Sales"), "Name": "Variation", "Property": column}
    hierarchy = {"Expression": {"PropertyVariationSource": variation}, "Hierarchy": "Date Hierarchy"}
    return {"HierarchyLevel": {"Expression": {"Hierarchy": hierarchy}, "Level": "Year"}}


def test_a_date_hierarchy_after_auto_date_time_is_off(build, shop):
    add_visual(shop, date_level("OrderDate"))
    edit(
        tables(shop) / "Sales.tmdl",
        "\tmeasure 'Total Sales'",
        "\tmeasure Y = MAX(Sales[OrderDate].[Year])\n\n\tmeasure 'Total Sales'",
    )
    data = build(shop)[1]
    assert found(data, "MISSING_FIELDS") == {("Sales", "OrderDate.Date Hierarchy")}
    assert ("Sales", "OrderDate") not in found(data, "COLUMNS_NOT_USED_IN_REPORTS")


def test_a_date_hierarchy_that_is_there(build, shop):
    add_visual(shop, date_level("OrderDate"))
    edit(
        tables(shop) / "Sales.tmdl",
        "\t\tsourceColumn: OrderDate\n",
        "\t\tsourceColumn: OrderDate\n\n\t\tvariation Variation\n\t\t\tisDefault\n"
        "\t\t\tdefaultHierarchy: 'Date'.'Date Hierarchy'\n",
    )
    assert ("Sales", "OrderDate.Date Hierarchy") not in found(build(shop)[1], "MISSING_FIELDS")


def test_whole_tables_in_report_measures(build, shop):
    measures = [
        {"name": "Rows", "dataType": "Double", "expression": "COUNTROWS(Product) + COUNTROWS('No Table')"}
    ]
    text = json.dumps({"name": "extension", "entities": [{"name": "Sales", "measures": measures}]})
    (shop / "Shop.Report" / "definition" / "reportExtensions.json").write_text(text, encoding="utf-8")
    assert found(build(shop)[1], "MISSING_FIELDS") == {("", "No Table")}


def test_aggregations_of_what_is_used_are_used(build, shop):
    column = "\n\tcolumn {0}\n\t\tdataType: decimal\n\t\tsourceColumn: {0}\n{1}"
    alternate = "\n\t\talternateOf\n\t\t\tsummarization: sum\n\t\t\tbaseColumn: Sales.Amount\n"
    text = "table Agg\n\tisHidden\n" + column.format("Total", alternate) + column.format("Spare", "")
    (tables(shop) / "Agg.tmdl").write_text(text, encoding="utf-8")
    model = shop / "Shop.SemanticModel" / "definition" / "model.tmdl"
    edit(model, "ref table Date\n", "ref table Date\nref table Agg\n")
    _, data = build(shop)
    unused = found(data, "COLUMNS_NOT_USED_IN_REPORTS")
    assert ("Agg", "Spare") in unused and ("Agg", "Total") not in unused
    assert ("", "Agg") not in found(data, "TABLES_NOT_USED_IN_REPORTS")


def test_a_schema_that_cannot_be_read_says_so(build, shop):
    folder = shop / "Shop.SemanticModel" / "Copilot"
    folder.mkdir()
    (folder / "schema.json").write_text("{", encoding="utf-8")
    _, data = build(shop)
    [item] = next(r for r in data["ai"] if r["id"] == "AI_NO_SCHEMA")["items"]
    assert "can't be read" in item["note"]


def test_hidden_hierarchy_levels_count(build, shop):
    folder = shop / "Shop.SemanticModel" / "Copilot"
    folder.mkdir()
    levels = [{"name": "Year", "visibility": "Hidden"}]
    tables_ = [{"name": "Date", "hierarchies": [{"name": "Calendar", "levels": levels}]}]
    (folder / "schema.json").write_text(json.dumps({"tables": tables_}), encoding="utf-8")
    _, data = build(shop)
    assert next(r for r in data["ai"] if r["id"] == "AI_NO_SCHEMA")["items"] == []


def test_names_inside_a_dax_function(build, shop):
    functions = "function Inner = () => [Nowhere] + SUM(Sales[Gone])\n\nfunction Outer = () => Inner()\n"
    folder = shop / "Shop.SemanticModel" / "definition"
    (folder / "functions.tmdl").write_text(functions, encoding="utf-8")
    assert found(build(shop)[1], "MISSING_FIELDS") == set()  # nothing calls them
    first = "\tmeasure 'Total Sales'"
    edit(tables(shop) / "Sales.tmdl", first, "\tmeasure Y = Outer()\n\n" + first)
    assert found(build(shop)[1], "MISSING_FIELDS") == {("", "Nowhere"), ("Sales", "Gone")}


def test_a_measure_of_a_table_that_is_gone_in_a_report_measure(build, shop):
    measures = [{"name": "Twice", "dataType": "Double", "expression": "2 * 'Old Sales'[Total Sales]"}]
    text = json.dumps({"name": "extension", "entities": [{"name": "Sales", "measures": measures}]})
    (shop / "Shop.Report" / "definition" / "reportExtensions.json").write_text(text, encoding="utf-8")
    assert found(build(shop)[1], "MISSING_FIELDS") == {("", "Old Sales")}


def test_relationship_keys_count_as_used(build, shop):
    """Removing a key removes its relationship, so a key is never listed as unused, nor what it is made of."""
    column = "\n\tcolumn {0}\n\t\tdataType: int64\n\t\tsourceColumn: {0}\n"
    calculated = "\n\tcolumn StoreKey = Stock[RawKey] + 1\n\t\tdataType: int64\n"
    stock = "table Stock\n" + column.format("RawKey") + calculated + column.format("Spare")
    (tables(shop) / "Stock.tmdl").write_text(stock, encoding="utf-8")
    store = "table Store\n" + column.format("Id")
    (tables(shop) / "Store.tmdl").write_text(store, encoding="utf-8")
    folder = shop / "Shop.SemanticModel" / "definition"
    edit(folder / "model.tmdl", "ref table Date\n", "ref table Date\nref table Stock\nref table Store\n")
    with (folder / "relationships.tmdl").open("a", encoding="utf-8") as f:
        f.write("\nrelationship r9\n\tfromColumn: Stock.StoreKey\n\ttoColumn: Store.Id\n")
    _, data = build(shop)
    unused = found(data, "COLUMNS_NOT_USED_IN_REPORTS")
    assert {("Stock", "StoreKey"), ("Stock", "RawKey"), ("Store", "Id")}.isdisjoint(unused)
    assert ("Stock", "Spare") in unused
    # the relationship alone doesn't make its tables used
    assert {("", "Stock"), ("", "Store")} <= found(data, "TABLES_NOT_USED_IN_REPORTS")


def test_a_date_column_is_no_key_for_its_automatic_date_table(build, shop):
    """Every date column has a relationship to a hidden date table of its own when auto date/time is on."""
    auto = "LocalDateTable_11111111-1111-1111-1111-111111111111"
    first = "\tcolumn Amount\n"
    edit(
        tables(shop) / "Sales.tmdl",
        first,
        "\tcolumn Shipped\n\t\tdataType: dateTime\n\t\tsourceColumn: Shipped\n\n" + first,
    )
    text = f"table {auto}\n\tisHidden\n\n\tcolumn Date\n\t\tdataType: dateTime\n\t\tsourceColumn: [Date]\n"
    (tables(shop) / f"{auto}.tmdl").write_text(text, encoding="utf-8")
    folder = shop / "Shop.SemanticModel" / "definition"
    with (folder / "relationships.tmdl").open("a", encoding="utf-8") as f:
        f.write(f"\nrelationship r9\n\tfromColumn: Sales.Shipped\n\ttoColumn: {auto}.Date\n")
    assert ("Sales", "Shipped") in found(build(shop)[1], "COLUMNS_NOT_USED_IN_REPORTS")
