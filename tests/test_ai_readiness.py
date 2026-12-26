# SPDX-License-Identifier: Apache-2.0
"""AI Readiness: the Copilot folder, the AI data schema and the description checks."""

import json
import re
import shutil

from trailsbi.ai_readiness import (
    AI_CATEGORIES,
    AI_RULES,
    UNSCORED_CATEGORIES,
    _abbreviations,
    _is_identifier,
    _is_key,
    _technical,
)


def rule(data, rid):
    return next(r for r in data["ai"] if r["id"] == rid)


def labels(data, rid):
    return sorted(i["label"] for i in rule(data, rid)["items"])


def notes(data, rid):
    return {i["label"]: i["note"] for i in rule(data, rid)["items"]}


def shop(tmp_path, fixtures, copilot=True):
    proj = tmp_path / "Shop"
    shutil.copytree(fixtures / "Shop", proj)
    if copilot:
        shutil.copytree(fixtures / "CopilotFolder" / "Copilot", proj / "Shop.SemanticModel" / "Copilot")
    return proj


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} is not in {path.name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def tables(proj, name="Shop"):
    return proj / f"{name}.SemanticModel" / "definition" / "tables"


def test_categories_follow_microsofts_order():
    assert AI_CATEGORIES == [
        "Foundation",
        "Naming",
        "AI data schema",
        "Verified answers",
        "AI instructions",
        "Descriptions",
    ]
    assert {r[1] for r in AI_RULES} == set(AI_CATEGORIES)


def test_descriptions_are_listed_but_not_scored(build, fixtures):
    _, data = build(fixtures / "Shop")
    assert {"Descriptions"} == UNSCORED_CATEGORIES
    for r in data["ai"]:
        assert r["scored"] == (r["category"] != "Descriptions"), r["id"]
    # still checked and reported
    assert rule(data, "AI_MEASURE_NO_DESCRIPTION")["checked"]
    assert "Sales LY" in labels(data, "AI_MEASURE_NO_DESCRIPTION")


def test_full_copilot_folder_passes(build, fixtures, tmp_path):
    _, data = build(shop(tmp_path, fixtures))
    for rid in (
        "AI_NO_SCHEMA",
        "AI_NO_VERIFIED_ANSWERS",
        "AI_NO_EXAMPLE_PROMPTS",
        "AI_NO_INSTRUCTIONS",
        "AI_INSTRUCTIONS_UNKNOWN_FIELDS",
        "AI_INDEXING_DISABLED",
    ):
        r = rule(data, rid)
        assert r["checked"] and r["items"] == [], rid


def test_objects_hidden_in_the_ai_schema_are_not_seen(build, fixtures, tmp_path):
    _, data = build(shop(tmp_path, fixtures))
    assert "prod_name" not in labels(data, "AI_TECHNICAL_NAMES")


def test_empty_copilot_folder(build, fixtures, tmp_path):
    proj = shop(tmp_path, fixtures)
    cp = proj / "Shop.SemanticModel" / "Copilot"
    shutil.rmtree(cp / "VerifiedAnswers" / "definitions")  # version.json alone is not an answer
    (cp / "examplePrompts.json").write_text(json.dumps({"$schema": "x", "prompts": []}), encoding="utf-8")
    (cp / "settings.json").write_text(
        json.dumps({"$schema": "x", "indexingEnabled": False}), encoding="utf-8"
    )
    schema = json.loads((cp / "schema.json").read_text(encoding="utf-8"))
    for t in schema["tables"]:
        for c in t.get("columns", []):
            c["visibility"] = "Auto"
    (cp / "schema.json").write_text(json.dumps(schema), encoding="utf-8")
    _, data = build(proj)
    assert labels(data, "AI_NO_VERIFIED_ANSWERS") == ["Shop"]
    assert labels(data, "AI_NO_EXAMPLE_PROMPTS") == ["Shop"]
    assert "hides nothing" in notes(data, "AI_NO_SCHEMA")["Shop"]
    assert labels(data, "AI_INDEXING_DISABLED") == ["Shop"]
    assert "prod_name" in labels(data, "AI_TECHNICAL_NAMES")


def test_implicit_columns_and_relationships(build, fixtures, tmp_path):
    shop = tmp_path / "Shop"
    shutil.copytree(fixtures / "Shop", shop)
    definition = shop / "Shop.SemanticModel" / "definition"
    names = ("Amount Paid", "Order ID", "Weight")
    columns = "".join(f"\tcolumn '{n}'\n\t\tdataType: int64\n\t\tsourceColumn: x\n\n" for n in names)
    text = f"table One\n\n\tmeasure Weight2 = [Weight]\n\n{columns}"
    (definition / "tables" / "One.tmdl").write_text(text, encoding="utf-8")
    (definition / "tables" / "Two.tmdl").write_text("table Two\n\n\tmeasure Weight = 1\n", encoding="utf-8")

    def listed(rule):
        return {i["label"] for r in build(shop)[1]["ai"] if r["id"] == rule for i in r["items"]}

    found = listed("AI_IMPLICIT_ONLY_COLUMNS")
    assert {"Amount Paid", "Weight"} <= found and "Order ID" not in found


def test_no_settings_file_skips_the_indexing_check(build, fixtures, tmp_path):
    _, data = build(shop(tmp_path, fixtures, copilot=False))
    assert not rule(data, "AI_INDEXING_DISABLED")["checked"]
    assert notes(data, "AI_NO_SCHEMA")["Shop"] == "Copilot/schema.json not found"


def test_a_null_indexing_setting_is_not_off(build, fixtures, tmp_path):
    proj = shop(tmp_path, fixtures)
    settings = json.dumps({"version": "4.2", "settings": {"qnaEnabled": None}})
    (proj / "Shop.SemanticModel" / "definition.pbism").write_text(settings, encoding="utf-8")
    assert "AI_QNA_DISABLED" not in {r["id"] for r in build(proj)[1]["ai"] if r["items"]}


def test_entity_count_near_copilots_limit(build, fixtures, tmp_path):
    _, data = build(fixtures / "Shop")
    assert rule(data, "AI_ENTITY_LIMIT")["items"] == []

    proj = shop(tmp_path, fixtures, copilot=False)
    cols = "".join(
        f"\tcolumn 'Attribute {i}'\n\t\tdataType: string\n\t\tsourceColumn: A{i}\n\n" for i in range(800)
    )
    (tables(proj) / "Wide.tmdl").write_text(
        "table Wide\n\n" + cols + "\tpartition Wide = m\n\t\tmode: import\n\t\tsource = #table({}, {})\n",
        encoding="utf-8",
    )
    edit(
        proj / "Shop.SemanticModel" / "definition" / "model.tmdl",
        "ref table Date\n",
        "ref table Date\nref table Wide\n",
    )
    _, data = build(proj)
    [item] = rule(data, "AI_ENTITY_LIMIT")["items"]
    assert item["kind"] == "model" and item["note"].startswith("8")
    assert "visible tables and columns" in item["note"]


def test_calc_group_column_must_list_its_items(build, fixtures, tmp_path):
    _, data = build(fixtures / "CalcGroups")
    got = notes(data, "AI_CALC_ITEMS_NOT_LISTED")
    assert set(got) == {"Currency Name", "Time Calculation"}
    assert "Current" in got["Time Calculation"] and "Fixed Target" in got["Time Calculation"]

    proj = tmp_path / "CG"
    shutil.copytree(fixtures / "CalcGroups", proj)
    ti = tables(proj, "CalcGroups") / "Time Intelligence.tmdl"
    edit(
        ti,
        "\tcolumn 'Time Calculation'",
        "\t/// Pick Current, Last\n\t/// Year or YTD.\n\tcolumn 'Time Calculation'",
    )
    cur = tables(proj, "CalcGroups") / "Currency.tmdl"
    edit(
        cur,
        "\tcolumn 'Currency Name'",
        "\t/// As reported, or In EUR at a fixed rate.\n\tcolumn 'Currency Name'",
    )
    _, data = build(proj)
    got = notes(data, "AI_CALC_ITEMS_NOT_LISTED")
    assert set(got) == {"Time Calculation"}
    assert "Fixed Target" in got["Time Calculation"] and "Current" not in got["Time Calculation"]
    assert "Last Year" not in got["Time Calculation"]


def test_description_quality(build, fixtures, tmp_path):
    proj = shop(tmp_path, fixtures, copilot=False)
    sales = tables(proj) / "Sales.tmdl"
    edit(
        sales,
        "\tmeasure 'Sales LY'",
        "\t/// CALCULATE([Total Sales], SAMEPERIODLASTYEAR('Date'[Date]))\n\tmeasure 'Sales LY'",
    )
    edit(sales, "\tmeasure 'Sales Growth %'", "\t/// Loaded from the warehouse.\n\tmeasure 'Sales Growth %'")
    edit(sales, "\tcolumn Amount", "\t/// Loaded from the warehouse.\n\tcolumn Amount")
    product = tables(proj) / "Product.tmdl"
    edit(product, "\tcolumn Category", "\t/// Loaded from the warehouse.\n\tcolumn Category")
    _, data = build(proj)
    assert labels(data, "AI_DESCRIPTION_RESTATES_DAX") == ["Sales LY"]
    assert labels(data, "AI_DUPLICATE_DESCRIPTIONS") == ["Amount", "Category", "Sales Growth %"]
    assert notes(data, "AI_DUPLICATE_DESCRIPTIONS")["Amount"] == (
        "same text on 3 objects: “loaded from the warehouse.”"
    )


def test_curly_quotes_say_nothing_new(build, fixtures, tmp_path):
    proj = shop(tmp_path, fixtures, copilot=False)
    sales = tables(proj) / "Sales.tmdl"
    edit(sales, "\tmeasure 'Sales LY'", "\t/// The “Sales LY” – measure.\n\tmeasure 'Sales LY'")
    edit(sales, "\tmeasure 'Sales Growth %'", "\t/// Sales growth (€).\n\tmeasure 'Sales Growth %'")
    _, data = build(proj)
    got = labels(data, "AI_DESCRIPTION_RESTATES_NAME")
    assert "Sales LY" in got and "Sales Growth %" not in got


def test_plain_descriptions_are_not_dax(build, fixtures):
    _, data = build(fixtures / "Shop")
    # "Sum of the order line amounts." names a sum but holds no DAX
    assert rule(data, "AI_DESCRIPTION_RESTATES_DAX")["items"] == []
    assert rule(data, "AI_DUPLICATE_DESCRIPTIONS")["items"] == []


def test_page_uses_the_same_categories_and_says_what_the_score_is():
    from pathlib import Path

    js = (Path(__file__).resolve().parents[1] / "src" / "trailsbi" / "web" / "js" / "17-health.js").read_text(
        encoding="utf-8"
    )
    m = re.search(r"var AICATS = (\[.*?\]);", js)
    assert m and json.loads(m.group(1)) == AI_CATEGORIES
    assert "structural readiness" in js and "doesn't test Copilot's answers" in js


def test_names_that_only_look_technical_short_or_like_keys():
    plain = ("Factory", "Refund Amount", "Reference", "Dimension", "YoY", "LinkedIn", "IBAN", "Ref Number")
    assert [n for n in plain if _technical(n)] == []
    assert [
        _technical(n) for n in ("DimDate", "Dim Date", "refTable", "prod_name", "OrderAmount", "CUSTOMER")
    ] == [
        "technical prefix",
        "technical prefix",
        "technical prefix",
        "snake_case",
        "CamelCase",
        "ALL CAPS",
    ]
    assert [
        n for n in ("No Sales", "Cat Food", "Disc Brakes", "MoM Growth", "Sales") if _abbreviations(n)
    ] == []
    assert _abbreviations("CustName") == ["Cust"]
    assert _abbreviations("Order No") == ["No"]
    assert _abbreviations("Disc %") == ["Disc"]
    assert [n for n in ("Amount Paid", "Valid", "Turkey", "Monkey", "Key Account") if _is_key(n)] == []
    assert [n for n in ("Amount Paid", "Turkey", "Zipper Cost") if _is_identifier(n)] == []
    assert all(
        map(_is_identifier, ("Customer ID", "Postcode", "Fiscal Year", "MonthNo", "Month_Number", "Zip"))
    )
    assert all(
        map(_is_key, ("Customer ID", "CustomerId", "CustomerSK", "Customer_SK", "ProductKey", "ID Number"))
    )


def test_ai_rules_read_names_and_places(build, fixtures, tmp_path):
    proj = shop(tmp_path, fixtures)
    ins = proj / "Shop.SemanticModel" / "Copilot" / "Instructions" / "instructions.md"
    ins.write_text(
        "- [x] done\n- [ ] open\nSee [the guide](https://example.com).[1][^2]\n[ref]: https://example.com\n"
        "Use Sales[Amount], [Total Sales] and 'Sales'[Total Sales].\n"
        "Not Sales[Category], 'Orders'[Amount] or [Nothing].\n[Gone]: never use it.\n",
        encoding="utf-8",
    )
    sales = tables(proj) / "Sales.tmdl"
    edit(
        sales,
        "\tmeasure 'Sales LY'",
        "\tmeasure 'Sales (YTD)' = 1\n\n\tmeasure 'YTD Cost' = 1\n\n\tmeasure 'Sales LY'",
    )
    note = 'VAR a = 1\n\t\t\tVAR b = 2\n\t\t\tVAR c = "https://x"\n\t\t\tRETURN a + b'
    edit(sales, "\tmeasure 'Sales LY'", f"\tmeasure Linked =\n\t\t\t{note}\n\n\tmeasure 'Sales LY'")
    _, data = build(proj)
    unknown = notes(data, "AI_INSTRUCTIONS_UNKNOWN_FIELDS")
    assert unknown == {
        "[Category] in Sales": "the table Sales has no field of that name",
        "[Amount] in Orders": "no table is named Orders",
        "[Nothing]": "not a measure, column, hierarchy or table",
        "[Gone]": "not a measure, column, hierarchy or table",
    }
    assert notes(data, "AI_INCONSISTENT_TI_NAMES") == {
        "Sales (YTD)": "YTD comes last here, first in other names",
        "YTD Cost": "YTD comes first here, last in other names",
    }
    assert "Linked" in labels(data, "AI_DAX_NO_COMMENTS")
    assert "Date" not in [
        i["label"] for i in rule(data, "AI_VISIBLE_KEYS")["items"] if i["table"] == "Date"
    ]  # people ask by date


def test_descriptions_that_add_a_unit_or_a_meaning(build, fixtures, tmp_path):
    proj = shop(tmp_path, fixtures, copilot=False)
    sales = tables(proj) / "Sales.tmdl"
    for desc, name in (
        ("Order VALUE (USD), before tax.", "Order Value"),
        ("Net price (€)", "Net Price"),
        ("Net total", "Net"),
        ("Total sales value", "Margin"),
        ("1+COUNTROWS(Sales)", "Rows"),
    ):
        dax = "1 + COUNTROWS ( Sales )" if name == "Rows" else "1"
        edit(
            sales, "\tmeasure 'Sales LY'", f"\t/// {desc}\n\tmeasure '{name}' = {dax}\n\n\tmeasure 'Sales LY'"
        )
    _, data = build(proj)
    assert labels(data, "AI_DESCRIPTION_RESTATES_DAX") == ["Rows"]
    assert set(labels(data, "AI_DESCRIPTION_RESTATES_NAME")) & {"Net", "Net Price", "Margin"} == {"Net"}


def test_nothing_is_called_unused_without_a_report(build, fixtures, tmp_path):
    proj = shop(tmp_path, fixtures)
    assert rule(build(proj)[1], "AI_UNUSED_VISIBLE")["checked"]
    shutil.rmtree(proj / "Shop.Report")
    (proj / "Shop.pbip").unlink()
    _, data = build(proj / "Shop.SemanticModel")
    assert not rule(data, "AI_UNUSED_VISIBLE")["checked"]
    assert rule(data, "AI_UNUSED_VISIBLE")["items"] == []


def test_var_in_quoted_text_is_no_variable(build, fixtures, tmp_path):
    proj = shop(tmp_path, fixtures, copilot=False)
    sales = tables(proj) / "Sales.tmdl"
    new = '\tmeasure Note = "var var var"\n\n\tmeasure Steps = VAR a = 1 VAR b = 2 VAR c = 3 RETURN a + b + c\n\n'
    edit(sales, "\tmeasure 'Sales LY'", new + "\tmeasure 'Sales LY'")
    _, data = build(proj)
    got = labels(data, "AI_DAX_NO_COMMENTS")
    assert "Steps" in got and "Note" not in got
