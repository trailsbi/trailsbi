# SPDX-License-Identifier: Apache-2.0
"""AI Readiness: the Copilot folder, the AI data schema and the description checks."""

import json
import re
import shutil

from trailsbi.ai_readiness import AI_CATEGORIES, AI_RULES, UNSCORED_CATEGORIES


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


def test_no_settings_file_skips_the_indexing_check(build, fixtures, tmp_path):
    _, data = build(shop(tmp_path, fixtures, copilot=False))
    assert not rule(data, "AI_INDEXING_DISABLED")["checked"]
    assert notes(data, "AI_NO_SCHEMA")["Shop"] == "Copilot/schema.json not found"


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
        "\t/// Pick Current, Last Year or YTD.\n\tcolumn 'Time Calculation'",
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
    assert notes(data, "AI_DUPLICATE_DESCRIPTIONS")["Amount"] == "same text on 3 objects"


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
