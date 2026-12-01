# SPDX-License-Identifier: Apache-2.0
"""The properties and expressions of a semantic model's objects, under Microsoft's names."""

from __future__ import annotations

from test_objects import write_bim, write_tmdl
from trailsbi.model import Model, load_model_dir
from trailsbi.tmdl import parse_tmdl_text

NESTED = """table Date
	lineageTag: t1

	measure Sales = 1
		formatString: 0.00
		isHidden

		kpi
			targetExpression = [Target]
			statusExpression =
					VAR x = 1
					RETURN x

		changedProperty = IsHidden

	calculationGroup
		precedence: 1

		noSelectionExpression = BLANK()

		calculationItem A = 1
			ordinal: 2

	column C
		dataType: int64
		alternateOf
			summarization: sum
			baseColumn: Sales.Amount

	calendar Fiscal
		lineageTag: t2

		calendarColumnGroup = year
			primaryColumn: C

		calendarColumnGroup = month
			primaryColumn: M

	refreshPolicy
		policyType: basic
		sourceExpression =
				let
					Source = 1
				in
					Source
"""


def test_own_keeps_blocks_apart_from_the_object_that_holds_them():
    (table,) = parse_tmdl_text(NESTED)
    kids = {o["name"]: o for o in table["children"]}
    assert table["own"] == {
        "lineageTag": "t1",
        "calculationGroup": {"precedence": "1", "noSelectionExpression": "BLANK()"},
        "refreshPolicy": {"policyType": "basic", "sourceExpression": "let\n    Source = 1\nin\n    Source"},
    }
    assert kids["Sales"]["own"] == {
        "formatString": "0.00",
        "isHidden": True,
        "kpi": {"targetExpression": "[Target]", "statusExpression": "VAR x = 1\nRETURN x"},
        "changedProperty": "IsHidden",
    }
    assert kids["A"]["own"] == {"ordinal": "2"}
    assert kids["C"]["own"] == {
        "dataType": "int64",
        "alternateOf": {"summarization": "sum", "baseColumn": "Sales.Amount"},
    }
    assert kids["Fiscal"]["own"] == {
        "lineageTag": "t2",
        "calendarColumnGroup": [
            {"value": "year", "primaryColumn": "C"},
            {"value": "month", "primaryColumn": "M"},
        ],
    }


def test_props_still_hold_what_blocks_hold():
    (table,) = parse_tmdl_text(NESTED)
    assert table["props"]["precedence"] == "1"
    assert table["children"][0]["props"]["targetExpression"] == "[Target]"


def test_own_keeps_a_block_of_a_kind_trailsbi_does_not_know():
    (table,) = parse_tmdl_text("table T\n\n\tnewThing 'My thing'\n\t\tsize: 1\n\n\tlineageTag: t1\n")
    assert table["own"] == {"newThing": {"name": "My thing", "size": "1"}, "lineageTag": "t1"}


FULL_TMDL = {
    "database.tmdl": "database\n\tcompatibilityLevel: 1601\n",
    "model.tmdl": "model Model\n\tculture: en-US\n\tdiscourageImplicitMeasures\n\n"
    "\tannotation A = 1\n\nannotation B = 2\n",
    "expressions.tmdl": 'expression Server = "db" meta [IsParameterQuery=true]\n\tqueryGroup: Params\n',
    "functions.tmdl": "function Tax = (a) => a * 1.05\n",
    "dataSources.tmdl": "dataSource 'SQL x'\n\ttype: provider\n\tconnectionString: Data Source=x\n",
    "roles/R.tmdl": """role R
	modelPermission: read

	tablePermission Sales = Sales[Region] = "West"

		columnPermission Cost
			metadataPermission: none

	member ann@example.com
""",
    "perspectives/P.tmdl": "perspective P\n\n\tperspectiveTable Sales\n\n\t\tperspectiveMeasure Total\n",
    "cultures/fr.tmdl": """cultureInfo fr-FR

	translations

		model Model

			table Sales
				caption: Ventes

	linguisticMetadata =
			{
				"Version": "1.0.0"
			}
		contentType: json
""",
    "tables/Sales.tmdl": """/// All sales
table Sales
	lineageTag: t1

	defaultDetailRowsDefinition = SELECTCOLUMNS(Sales, "a", 1)

	/// Sum of it
	measure Total = SUM(Sales[Amount])
		formatString: #,0
		isHidden
		lineageTag: m1

		formatStringDefinition = "0"

		kpi
			targetExpression = [Goal]

		annotation PBI_FormatHint = {"isGeneralNumber":true}

	column Amount
		dataType: double
		sourceColumn: Amount
		summarizeBy: sum
		sortByColumn: 'Sort Me'

		variation V
			isDefault
			relationship: r1

	column Calc = [Amount] * 2
		dataType: double

	partition P = m
		mode: import
		source =
				let
					Source = 1
				in
					Source

	partition Q = query
		source
			query = SELECT 1
			dataSource: 'SQL x'

	partition E = entity
		source
			entityName: sales
			schemaName: dbo
			expressionSource: Lake

	partition C = calculated
		source = FILTER(Sales, TRUE())
""",
}

FULL_BIM = {
    "compatibilityLevel": 1601,
    "model": {
        "culture": "en-US",
        "discourageImplicitMeasures": True,
        "annotations": [{"name": "A", "value": "1"}, {"name": "B", "value": "2"}],
        "expressions": [
            {
                "name": "Server",
                "kind": "m",
                "expression": '"db" meta [IsParameterQuery=true]',
                "queryGroup": "Params",
            }
        ],
        "functions": [{"name": "Tax", "expression": "(a) => a * 1.05"}],
        "dataSources": [
            {
                "name": "SQL x",
                "type": "provider",
                "connectionString": "Data Source=x",
                "password": "hunter2",
                "credential": {"Password": "x"},
            }
        ],
        "roles": [
            {
                "name": "R",
                "modelPermission": "read",
                "members": [{"memberName": "ann@example.com"}],
                "tablePermissions": [
                    {
                        "name": "Sales",
                        "filterExpression": 'Sales[Region] = "West"',
                        "columnPermissions": [{"name": "Cost", "metadataPermission": "none"}],
                    }
                ],
            }
        ],
        "perspectives": [{"name": "P", "tables": [{"name": "Sales", "measures": [{"name": "Total"}]}]}],
        "cultures": [
            {
                "name": "fr-FR",
                "translations": {
                    "model": {"name": "Model", "tables": [{"name": "Sales", "translatedCaption": "Ventes"}]}
                },
                "linguisticMetadata": {"content": {"Version": "1.0.0"}, "contentType": "json"},
            }
        ],
        "tables": [
            {
                "name": "Sales",
                "description": "All sales",
                "lineageTag": "t1",
                "defaultDetailRowsDefinition": {"expression": 'SELECTCOLUMNS(Sales, "a", 1)'},
                "measures": [
                    {
                        "name": "Total",
                        "description": "Sum of it",
                        "expression": "SUM(Sales[Amount])",
                        "formatString": "#,0",
                        "isHidden": True,
                        "lineageTag": "m1",
                        "formatStringDefinition": {"expression": '"0"'},
                        "kpi": {"targetExpression": "[Goal]"},
                        "annotations": [{"name": "PBI_FormatHint", "value": '{"isGeneralNumber":true}'}],
                    }
                ],
                "columns": [
                    {
                        "name": "Amount",
                        "dataType": "double",
                        "sourceColumn": "Amount",
                        "summarizeBy": "sum",
                        "sortByColumn": "Sort Me",
                        "variations": [{"name": "V", "isDefault": True, "relationship": "r1"}],
                    },
                    {
                        "name": "Calc",
                        "type": "calculated",
                        "dataType": "double",
                        "expression": "[Amount] * 2",
                    },
                ],
                "partitions": [
                    {
                        "name": "P",
                        "mode": "import",
                        "source": {"type": "m", "expression": ["let", "    Source = 1", "in", "    Source"]},
                    },
                    {"name": "Q", "source": {"type": "query", "query": "SELECT 1", "dataSource": "SQL x"}},
                    {
                        "name": "E",
                        "source": {
                            "type": "entity",
                            "entityName": "sales",
                            "schemaName": "dbo",
                            "expressionSource": "Lake",
                        },
                    },
                    {"name": "C", "source": {"type": "calculated", "expression": "FILTER(Sales, TRUE())"}},
                ],
            }
        ],
    },
}


def expr(prop, language, text):
    return {"property": prop, "language": language, "text": text}


FULL = {
    ("table", "Sales"): (
        {"description": "All sales"},
        [expr("defaultDetailRowsDefinition", "DAX", 'SELECTCOLUMNS(Sales, "a", 1)')],
    ),
    ("measure", "Total"): (
        {
            "annotations": {"PBI_FormatHint": '{"isGeneralNumber":true}'},
            "description": "Sum of it",
            "formatString": "#,0",
            "isHidden": True,
        },
        [
            expr("expression", "DAX", "SUM(Sales[Amount])"),
            expr("formatStringDefinition", "DAX", '"0"'),
            expr("kpi.targetExpression", "DAX", "[Goal]"),
        ],
    ),
    ("column", "Amount"): (
        {
            "dataType": "double",
            "sortByColumn": "Sort Me",
            "sourceColumn": "Amount",
            "summarizeBy": "sum",
            "variations": {"V": {"isDefault": True, "relationship": "r1"}},
        },
        [],
    ),
    ("column", "Calc"): (
        {"dataType": "double", "type": "calculated"},
        [expr("expression", "DAX", "[Amount] * 2")],
    ),
    ("partition", "P"): (
        {"mode": "import", "sourceType": "m"},
        [expr("source.expression", "M", "let\n    Source = 1\nin\n    Source")],
    ),
    ("partition", "Q"): (
        {"source": {"dataSource": "SQL x"}, "sourceType": "query"},
        [expr("source.query", "SQL", "SELECT 1")],
    ),
    ("partition", "E"): (
        {
            "source": {"entityName": "sales", "expressionSource": "Lake", "schemaName": "dbo"},
            "sourceType": "entity",
        },
        [],
    ),
    ("partition", "C"): (
        {"sourceType": "calculated"},
        [expr("source.expression", "DAX", "FILTER(Sales, TRUE())")],
    ),
    ("expression", "Server"): (
        {"queryGroup": "Params"},
        [expr("expression", "M", '"db" meta [IsParameterQuery=true]')],
    ),
    ("function", "Tax"): ({}, [expr("expression", "DAX", "(a) => a * 1.05")]),
    ("dataSource", "SQL x"): ({"connectionString": "Data Source=x", "type": "provider"}, []),
    ("role", "R"): ({"modelPermission": "read"}, []),
    ("tablePermission", "Sales"): (
        {"columnPermissions": {"Cost": {"metadataPermission": "none"}}},
        [expr("filterExpression", "DAX", 'Sales[Region] = "West"')],
    ),
    ("perspective", "P"): ({"tables": {"Sales": {"measures": {"Total": {}}}}}, []),
}


def loaded(folder):
    model = Model()
    load_model_dir(folder, model)
    return model


def both(tmp_path):
    return [
        loaded(write_tmdl(tmp_path / "A.SemanticModel", FULL_TMDL)),
        loaded(write_bim(tmp_path / "B.SemanticModel", FULL_BIM)),
    ]


def test_every_property_and_expression_is_the_same_from_both_formats(tmp_path):
    for model in both(tmp_path):
        got = {(o.kind, o.name): (o.props, o.expressions) for o in model.objects}
        culture = got.pop(("cultureInfo", "fr-FR"))
        assert got["role", "R"][0].pop("members")  # each format has its own shape for these
        for k in ("password", "credential"):
            got["dataSource", "SQL x"][0].pop(k, None)
        assert got == FULL
        assert culture[0]["translations"] and culture[0]["linguisticMetadata"]


SWITCH = """table T

	partition T = calculated
		source = ```
				VAR x = 1
				RETURN {x}
				```
			retainDataTillForceCalculate
"""


def test_a_source_with_a_switch_below_it_is_still_an_expression(tmp_path):
    model = loaded(write_tmdl(tmp_path / "S.SemanticModel", {"t.tmdl": SWITCH}))
    part = next(o for o in model.objects if o.kind == "partition")
    assert part.props == {"sourceType": "calculated", "source": {"retainDataTillForceCalculate": True}}
    assert [e["text"].splitlines() for e in part.expressions] == [["VAR x = 1", "RETURN {x}"]]


def test_the_model_has_properties_of_its_own(tmp_path):
    for model in both(tmp_path):
        assert model.objects.props == {
            "annotations": {"A": "1", "B": "2"},
            "compatibilityLevel": 1601,
            "culture": "en-US",
            "discourageImplicitMeasures": True,
        }


def test_people_and_passwords_are_kept(tmp_path):
    for model in both(tmp_path):
        text = repr([(o.props, o.expressions) for o in model.objects])
        assert "ann@" in text and ("hunter2" in text or "hunter2" not in repr(FULL_TMDL))
    assert "hunter2" in text  # model.bim, which has one


def test_a_translation_is_kept(tmp_path):
    for model in both(tmp_path):
        culture = next(o for o in model.objects if o.kind == "cultureInfo")
        assert "Ventes" in repr(culture.props)


def test_switches_in_tmdl_are_read_as_switches_and_text_stays_text(tmp_path):
    text = (
        "table T\n\n\tmeasure M = 1\n\t\tisHidden: false\n\t\tdisplayFolder: 12\n\t\tformatString: 0\n"
        "\n\tcolumn C\n\t\tencodingHint: hash\n\t\tisKey: true\n"
    )
    model = loaded(write_tmdl(tmp_path / "S.SemanticModel", {"t.tmdl": text}))
    got = {o.name: o.props for o in model.objects}
    assert got["M"] == {"isHidden": False, "displayFolder": "12", "formatString": "0"}
    assert got["C"] == {"encodingHint": "hash", "isKey": True}
