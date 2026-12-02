# SPDX-License-Identifier: Apache-2.0
"""The objects a semantic model holds, as the loaders list them for stable IDs."""

from __future__ import annotations

import json

from trailsbi.model import Model, load_model_dir

TMDL = {
    "model.tmdl": """model Model
	culture: en-US

queryGroup 'Staging\\Orders'

	annotation PBI_QueryGroupOrder = 0

ref table Sales
ref cultureInfo en-US
""",
    "expressions.tmdl": """expression Server = "db" meta [IsParameterQuery=true, Type="Text"]
	lineageTag: tag-expression
""",
    "functions.tmdl": """function AddTax =
		(amount) =>
			amount * 1.05
	lineageTag: tag-function
""",
    "dataSources.tmdl": """dataSource 'SQL/db;Sales'
	type: structured
""",
    "relationships.tmdl": """relationship rel-1
	fromColumn: Sales.'Order Date'
	toColumn: Date.Date
""",
    "roles/Sales reps.tmdl": """role 'Sales reps'
	modelPermission: read

	tablePermission Sales = Sales[Region] = "West"

	tablePermission Date
		metadataPermission: none
""",
    "perspectives/Finance.tmdl": """perspective Finance

	perspectiveTable Sales

		perspectiveColumn Region
""",
    "cultures/en-US.tmdl": """cultureInfo en-US

	linguisticMetadata =
			{
			"Version": "1.0.0"
			}
		contentType: json
""",
    "tables/Sales.tmdl": """table Sales
	lineageTag: tag-sales

	/// All of it
	measure 'Total Sales' = SUM(Sales[Amount])
		formatString: 0.00
		lineageTag: tag-total

	measure Margin =
			VAR x = [Total Sales]
			RETURN x
		lineageTag: tag-margin

	column 'Order Date'
		dataType: dateTime
		lineageTag: tag-order-date
		sourceColumn: OrderDate

		variation Variation
			isDefault
			relationship: rel-2
			defaultHierarchy: LocalDateTable_1.'Date Hierarchy'

	column Region
		lineageTag: tag-region
		sourceColumn: Region

	column Amount
		sourceColumn: Amount

	column RowNumber
		type: rowNumber
		lineageTag: tag-row-number

	partition Sales = m
		mode: import
		source =
				let
					Source = 1
				in
					Source
""",
    "tables/Date.tmdl": """table Date
	lineageTag: tag-date

	column Date
		lineageTag: tag-date-date
		sourceColumn: Date

	hierarchy Calendar
		lineageTag: tag-hierarchy

		level Year
			lineageTag: tag-year
			column: Date

		level Day
			lineageTag: tag-day
			column: Date

	calendar Fiscal
		lineageTag: tag-calendar

		calendarColumnGroup = year
			primaryColumn: Date
""",
    "tables/Time.tmdl": """table Time
	lineageTag: tag-time

	calculationGroup
		precedence: 1

		calculationItem YTD = CALCULATE(SELECTEDMEASURE(), DATESYTD('Date'[Date]))

	column Item
		lineageTag: tag-item
		sourceColumn: Name
""",
}

BIM = {
    "name": "Sales",
    "model": {
        "tables": [
            {
                "name": "Date",
                "lineageTag": "tag-date",
                "columns": [{"name": "Date", "lineageTag": "tag-date-date"}],
                "hierarchies": [
                    {
                        "name": "Calendar",
                        "lineageTag": "tag-hierarchy",
                        "levels": [
                            {"name": "Year", "lineageTag": "tag-year", "column": "Date"},
                            {"name": "Day", "lineageTag": "tag-day", "column": "Date"},
                        ],
                    }
                ],
                "calendars": [{"name": "Fiscal", "lineageTag": "tag-calendar"}],
            },
            {
                "name": "Sales",
                "lineageTag": "tag-sales",
                "measures": [
                    {"name": "Total Sales", "expression": "SUM(Sales[Amount])", "lineageTag": "tag-total"},
                    {"name": "Margin", "expression": "[Total Sales]", "lineageTag": "tag-margin"},
                ],
                "columns": [
                    {"name": "Order Date", "lineageTag": "tag-order-date"},
                    {"name": "Region", "lineageTag": "tag-region"},
                    {"name": "Amount"},
                    {"name": "RowNumber", "type": "rowNumber", "lineageTag": "tag-row-number"},
                ],
                "partitions": [{"name": "Sales", "source": {"type": "m", "expression": "1"}}],
            },
            {
                "name": "Time",
                "lineageTag": "tag-time",
                "calculationGroup": {
                    "precedence": 1,
                    "calculationItems": [{"name": "YTD", "expression": "SELECTEDMEASURE()"}],
                },
                "columns": [{"name": "Item", "lineageTag": "tag-item", "sourceColumn": "Name"}],
            },
        ],
        "expressions": [{"name": "Server", "expression": '"db"', "lineageTag": "tag-expression"}],
        "functions": [{"name": "AddTax", "expression": "(a) => a", "lineageTag": "tag-function"}],
        "relationships": [
            {
                "name": "rel-1",
                "fromTable": "Sales",
                "fromColumn": "Order Date",
                "toTable": "Date",
                "toColumn": "Date",
            }
        ],
        "roles": [
            {
                "name": "Sales reps",
                "tablePermissions": [
                    {"name": "Sales", "filterExpression": 'Sales[Region] = "West"'},
                    {"name": "Date", "metadataPermission": "none"},
                ],
            }
        ],
        "perspectives": [{"name": "Finance", "tables": [{"name": "Sales"}]}],
        "cultures": [{"name": "en-US"}],
        "queryGroups": [{"folder": "Staging\\Orders"}],
        "dataSources": [{"name": "SQL/db;Sales", "type": "structured"}],
    },
}

EXPECTED = {
    # (kind, name): (tag, kind and name of what holds it)
    ("table", "Sales"): ("tag-sales", None),
    ("table", "Date"): ("tag-date", None),
    ("table", "Time"): ("tag-time", None),
    ("column", "Order Date"): ("tag-order-date", ("table", "Sales")),
    ("column", "Region"): ("tag-region", ("table", "Sales")),
    ("column", "Amount"): ("", ("table", "Sales")),
    ("column", "Date"): ("tag-date-date", ("table", "Date")),
    ("column", "Item"): ("tag-item", ("table", "Time")),
    ("measure", "Total Sales"): ("tag-total", ("table", "Sales")),
    ("measure", "Margin"): ("tag-margin", ("table", "Sales")),
    ("hierarchy", "Calendar"): ("tag-hierarchy", ("table", "Date")),
    ("level", "Year"): ("tag-year", ("hierarchy", "Calendar")),
    ("level", "Day"): ("tag-day", ("hierarchy", "Calendar")),
    ("calendar", "Fiscal"): ("tag-calendar", ("table", "Date")),
    ("calculationItem", "YTD"): ("", ("table", "Time")),
    ("partition", "Sales"): ("", ("table", "Sales")),
    ("expression", "Server"): ("tag-expression", None),
    ("function", "AddTax"): ("tag-function", None),
    ("relationship", "rel-1"): ("", None),
    ("role", "Sales reps"): ("", None),
    ("tablePermission", "Sales"): ("", ("role", "Sales reps")),
    ("tablePermission", "Date"): ("", ("role", "Sales reps")),
    ("perspective", "Finance"): ("", None),
    ("cultureInfo", "en-US"): ("", None),
    ("queryGroup", "Staging\\Orders"): ("", None),
    ("dataSource", "SQL/db;Sales"): ("", None),
}


def write_tmdl(folder, files=TMDL):
    for name, text in files.items():
        path = folder / "definition" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as f:  # write_text has newline= from 3.10
            f.write(text)
    return folder


def write_bim(folder, data=BIM):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "model.bim").write_text(json.dumps(data), encoding="utf-8")
    return folder


def load(folder):
    model = Model()
    load_model_dir(folder, model)
    return list(model.objects)


def as_dict(objects):
    return {(o.kind, o.name): (o.tag, (o.parent.kind, o.parent.name) if o.parent else None) for o in objects}


def test_tmdl_lists_every_object_with_its_tag_and_its_holder(tmp_path):
    objects = load(write_tmdl(tmp_path / "S.SemanticModel"))
    assert as_dict(objects) == EXPECTED
    assert len(objects) == len(EXPECTED)


def test_model_bim_lists_the_same_objects(tmp_path):
    objects = load(write_bim(tmp_path / "S.SemanticModel"))
    assert as_dict(objects) == EXPECTED
    assert len(objects) == len(EXPECTED)


def test_a_relationship_knows_its_ends_in_both_formats(tmp_path):
    for folder in (write_tmdl(tmp_path / "A.SemanticModel"), write_bim(tmp_path / "B.SemanticModel")):
        rel = next(o for o in load(folder) if o.kind == "relationship")
        assert rel.ends == ("Sales", "Order Date", "Date", "Date")


def test_relationships_without_names_stay_apart(tmp_path):
    rels = [
        {"fromTable": "Sales", "fromColumn": c, "toTable": "Date", "toColumn": "Date"}
        for c in ("Order Date", "Ship Date")
    ]
    objects = load(write_bim(tmp_path / "S.SemanticModel", {"model": {"relationships": rels}}))
    assert [o.ends[1] for o in objects] == ["Order Date", "Ship Date"]


def test_what_holds_an_object_comes_before_it(tmp_path):
    for folder in (write_tmdl(tmp_path / "A.SemanticModel"), write_bim(tmp_path / "B.SemanticModel")):
        seen = set()
        for o in load(folder):
            assert o.parent is None or id(o.parent) in seen
            seen.add(id(o))


def test_a_table_declared_in_two_files_is_one_object(tmp_path):
    files = {
        "tables/Sales.measures.tmdl": "table Sales\n\n\tmeasure A = 1\n\t\tlineageTag: tag-a\n",
        "tables/Sales.tmdl": "table Sales\n\tlineageTag: tag-sales\n\n\tmeasure B = 2\n\t\tlineageTag: tag-b\n",
    }
    objects = load(write_tmdl(tmp_path / "S.SemanticModel", files))
    assert as_dict(objects) == {
        ("table", "Sales"): ("tag-sales", None),
        ("measure", "A"): ("tag-a", ("table", "Sales")),
        ("measure", "B"): ("tag-b", ("table", "Sales")),
    }


def test_a_second_declaration_without_a_tag_does_not_take_the_tag_away(tmp_path):
    files = {
        "a.tmdl": "table Sales\n\tlineageTag: t1\n",
        "b.tmdl": "table sales\n\n\tmeasure A = 1\n",
    }
    objects = load(write_tmdl(tmp_path / "S.SemanticModel", files))
    assert as_dict(objects) == {
        ("table", "Sales"): ("t1", None),
        ("measure", "A"): ("", ("table", "Sales")),
    }


def test_a_table_held_by_the_model_declaration_is_listed(tmp_path):
    files = {"model.tmdl": "model Model\n\n\ttable Sales\n\t\tlineageTag: t1\n\n\t\tcolumn A\n"}
    objects = load(write_tmdl(tmp_path / "S.SemanticModel", files))
    assert as_dict(objects) == {("table", "Sales"): ("t1", None), ("column", "A"): ("", ("table", "Sales"))}


def test_the_table_trailsbi_embeds_is_not_listed(tmp_path):
    files = {
        "tables/TrailsBI.tmdl": "table TrailsBI\n\tlineageTag: t1\n\n\tannotation TrailsBI_Embedded = 1\n",
        "tables/Sales.tmdl": "table Sales\n\tlineageTag: t2\n",
    }
    assert [o.name for o in load(write_tmdl(tmp_path / "A.SemanticModel", files))] == ["Sales"]
    bim = {
        "model": {
            "tables": [
                {"name": "TrailsBI", "annotations": [{"name": "TrailsBI_Embedded", "value": "1"}]},
                {"name": "Sales"},
            ]
        }
    }
    assert [o.name for o in load(write_bim(tmp_path / "B.SemanticModel", bim))] == ["Sales"]


def test_a_culture_is_listed_without_reading_its_linguistic_metadata(tmp_path):
    # Not TMDL after the first lines, as a huge or odd linguistic schema may be.
    files = {"cultures/fr-FR.tmdl": "\n/// French\ncultureInfo fr-FR\n\n\tmeasure Oops = 1\n"}
    objects = load(write_tmdl(tmp_path / "S.SemanticModel", files))
    assert as_dict(objects) == {("cultureInfo", "fr-FR"): ("", None)}


def test_odd_model_bim_values_are_skipped(tmp_path):
    bim = {
        "model": {
            "tables": [{"name": "T", "lineageTag": None, "columns": [{"name": "C", "lineageTag": ""}]}],
            "perspectives": [{"name": 2024, "lineageTag": 7}],
            "cultures": None,
            "queryGroups": [{}, {"name": "Q"}],
        }
    }
    assert as_dict(load(write_bim(tmp_path / "S.SemanticModel", bim))) == {
        ("table", "T"): ("", None),
        ("column", "C"): ("", ("table", "T")),
        ("perspective", "2024"): ("7", None),
        ("queryGroup", "Q"): ("", None),
    }
