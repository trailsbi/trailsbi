# SPDX-License-Identifier: Apache-2.0
"""What single best practice rules find, and what they leave alone."""

from __future__ import annotations

import json
import shutil

import pytest

from trailsbi.bpa import bpa_evaluate
from trailsbi.model import Model, load_model_dir

SALES = """table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	measure 'Total Cost' = SUM(Sales[Cost])

	column Amount
		dataType: int64
		sourceColumn: Amount

	column Cost
		dataType: int64
		sourceColumn: Cost

	column 'Order Date'
		dataType: dateTime
		sourceColumn: Order Date

	column 'Ship Date'
		dataType: dateTime
		sourceColumn: Ship Date

	column 'Customer Key'
		dataType: int64
		sourceColumn: Customer Key

	partition Sales = m
		mode: import
		source = Source
"""
CUSTOMER = """table Customer

	column 'Customer Key'
		dataType: int64
		sourceColumn: Customer Key

	column Email
		dataType: string
		sourceColumn: Email

	column 'Region Key'
		dataType: int64
		sourceColumn: Region Key

	partition Customer = m
		mode: import
		source = Source
"""
REGION = """table Region

	column 'Region Key'
		dataType: int64
		sourceColumn: Region Key

	column Name
		dataType: string
		sourceColumn: Name

	partition Region = m
		mode: import
		source = Source
"""


def rel(name, a, b, *more):
    lines = [f"relationship {name}", *(f"\t{m}" for m in more), f"\tfromColumn: {a}", f"\ttoColumn: {b}"]
    return "\n".join(lines) + "\n\n"


TO_CUSTOMER = rel("r1", "Sales.'Customer Key'", "Customer.'Customer Key'")
TO_REGION = rel("r2", "Customer.'Region Key'", "Region.'Region Key'")
PBI = "model Model\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"


@pytest.fixture
def find(tmp_path):
    """Runs one rule on the .tmdl files given by name: [(name, note)], or None when it can't run."""

    def _find(rule, files, report_dax=()):
        shutil.rmtree(tmp_path / "M", ignore_errors=True)
        definition = tmp_path / "M" / "definition"
        definition.mkdir(parents=True)
        for name, text in {"model": "model Model\n", **files}.items():
            (definition / f"{name}.tmdl").write_text(text, encoding="utf-8")
        model = Model()
        load_model_dir(tmp_path / "M", model)
        found, skipped = bpa_evaluate(model.bpa_inv, report_dax)
        return None if rule in skipped else [(f["name"], f["note"]) for f in found.get(rule, [])]

    return _find


@pytest.fixture
def dax(find):
    """Whether a rule reports a measure with this DAX, or a calculated column."""

    def _dax(rule, code, kind="measure"):
        new = f"\t{kind} X = ```\n\t\t\t{code}\n\t\t\t```\n\n"
        sales = SALES.replace("\tmeasure 'Total Sales'", new + "\tmeasure 'Total Sales'", 1)
        files = {"Sales": sales, "Customer": CUSTOMER, "relationships": TO_CUSTOMER}
        return any(name == "X" for name, _note in find(rule, files))

    return _dax


# ---------------------------------------------------------------- DAX


@pytest.mark.parametrize(
    "rule, code",
    [
        ("DAX_MEASURES_UNQUALIFIED", "Sales[Total Sales]"),
        ("DAX_MEASURES_UNQUALIFIED", "sales[total sales]"),
        ("DAX_MEASURES_UNQUALIFIED", '"https://x" & Sales[Total Sales]'),
        ("DAX_COLUMNS_FULLY_QUALIFIED", "SUMX(Sales, [Amount])"),
        ("DAX_COLUMNS_FULLY_QUALIFIED", "SUMX(Sales, VAR a = 1 RETURN [amount])"),
        ("USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", "[Total Sales] / [Total Cost]"),
        ("USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", "VAR a = 1 VAR b = [Total Cost] RETURN a / b"),
        ("USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", "1 / [Total Cost]"),
        (
            "USE_THE_TREATAS_FUNCTION_INSTEAD_OF_INTERSECT",
            "CALCULATE([Total Sales], INTERSECT(ALL(Customer[Email]), VALUES(Sales[Customer Key])))",
        ),
        ("FILTER_COLUMN_VALUES", "CALCULATE([Total Sales], FILTER(Sales, Sales[Amount] > 5))"),
        ("FILTER_COLUMN_VALUES", "CALCULATE([Total Sales], ALL(Customer), FILTER(Sales, Sales[Amount] > 5))"),
        ("FILTER_COLUMN_VALUES", "CALCULATE(DIVIDE([Total Sales], 2), FILTER('Sales', 'Sales'[Amount] > 5))"),
        ("FILTER_COLUMN_VALUES", "CALCULATE([Total Sales], FILTER(Sales, [Amount] > 5))"),
        ("FILTER_MEASURE_VALUES_BY_COLUMNS", "CALCULATE([Total Sales], FILTER(Sales, [Total Cost] > 5))"),
        ("AVOID_USING_'1-(X/Y)'_SYNTAX", "1 - [Total Cost] / [Total Sales]"),
        ("AVOID_USING_'1-(X/Y)'_SYNTAX", "1 - (DIVIDE([Total Cost], [Total Sales]))"),
        ("AVOID_USING_'1-(X/Y)'_SYNTAX", "1 - SUMX(Sales, Sales[Cost]) / [Total Sales]"),
        ("AVOID_USING_'1-(X/Y)'_SYNTAX", "DIVIDE([Total Sales], [Total Cost]) - 1"),
        ("AVOID_USING_'1-(X/Y)'_SYNTAX", "SWITCH(TRUE(), [Total Sales] > 0, 1 - DIVIDE(1, [Total Sales]))"),
        ("DAX_COLUMNS_FULLY_QUALIFIED", 'SUMX(Sales, [Amount]) & "Amount"'),
        ("USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", "[Total Sales] / 0"),
        ("USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", "[Total Sales] / 2 ^ [Total Cost]"),
        (
            "FILTER_COLUMN_VALUES",
            "VAR f = FILTER(Sales, Sales[Amount] > 5) VAR g = f RETURN CALCULATE([Total Sales], KEEPFILTERS(g))",
        ),
        (
            "FILTER_MEASURE_VALUES_BY_COLUMNS",
            "CALCULATE([Total Sales], FILTER(Sales, SELECTEDMEASURE() > 5))",
        ),
        ("AVOID_USING_THE_IFERROR_FUNCTION", "IFERROR([Total Sales], 0)"),
        ("AVOID_USING_THE_IFERROR_FUNCTION", "IF(ISERROR([Total Sales]), 0, 1)"),
        ("EVALUATEANDLOG_SHOULD_NOT_BE_USED_IN_PRODUCTION_MODELS", "EVALUATEANDLOG([Total Sales])"),
        ("MEASURES_SHOULD_NOT_BE_DIRECT_REFERENCES_OF_OTHER_MEASURES", "([Total Sales])"),
        ("MEASURES_SHOULD_NOT_BE_DIRECT_REFERENCES_OF_OTHER_MEASURES", "Sales[Total Sales]"),
        ("MEASURES_SHOULD_NOT_BE_DIRECT_REFERENCES_OF_OTHER_MEASURES", "CALCULATE([total sales])"),
        ("AVOID_DUPLICATE_MEASURES", "sum ( sales[AMOUNT] ) // the same"),
        ("EXPRESSION_RELIANT_OBJECTS_MUST_HAVE_AN_EXPRESSION", "// to do"),
    ],
)
def test_dax_that_is_reported(dax, rule, code):
    assert dax(rule, code)


@pytest.mark.parametrize(
    "rule, code",
    [
        ("DAX_MEASURES_UNQUALIFIED", "VAR a = 1 RETURN [Total Sales]"),
        ("DAX_MEASURES_UNQUALIFIED", "IF(NOT [Total Sales], 1)"),
        ("DAX_MEASURES_UNQUALIFIED", '"Sales[Total Sales]"'),
        ("DAX_COLUMNS_FULLY_QUALIFIED", "MAX(Sales[Order Date].[Amount])"),
        ("DAX_COLUMNS_FULLY_QUALIFIED", 'SUMX(ADDCOLUMNS(Customer, "Amount", 1), [Amount])'),
        ("USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", "[Total Sales] / 1000"),
        ("USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", "VAR k = 1000 RETURN [Total Sales] / k"),
        ("USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", 'FORMAT([Total Sales], "0") & "(a)/b"'),
        (
            "USE_THE_TREATAS_FUNCTION_INSTEAD_OF_INTERSECT",
            "COUNTROWS(INTERSECT(VALUES(Sales[Amount]), VALUES(Sales[Cost])))",
        ),
        ("USE_THE_TREATAS_FUNCTION_INSTEAD_OF_INTERSECT", '"INTERSECT("'),
        ("FILTER_COLUMN_VALUES", "CALCULATE([Total Sales], FILTER(Sales, [Total Cost] > 5))"),
        (
            "FILTER_COLUMN_VALUES",
            "VAR t = Sales RETURN CALCULATE([Total Sales], FILTER(t, Sales[Amount] > 5))",
        ),
        ("FILTER_MEASURE_VALUES_BY_COLUMNS", "CALCULATE([Total Sales], FILTER(Sales, [Amount] > 5))"),
        ("AVOID_USING_'1-(X/Y)'_SYNTAX", "VAR Rate1 = 2 RETURN Rate1 - DIVIDE([Total Cost], [Total Sales])"),
        (
            "AVOID_USING_'1-(X/Y)'_SYNTAX",
            "IF(NOT ISBLANK([Total Sales]), 1 - DIVIDE([Total Cost], [Total Sales]))",
        ),
        ("AVOID_USING_'1-(X/Y)'_SYNTAX", "1 - DIVIDE([Total Cost], 100)"),
        (
            "AVOID_USING_'1-(X/Y)'_SYNTAX",
            "SWITCH(TRUE(), ISBLANK([Total Sales]), BLANK(), 1 - DIVIDE([Total Cost], [Total Sales]))",
        ),
        ("USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", "[Total Sales] / 10 ^ 3"),
        ("AVOID_USING_THE_IFERROR_FUNCTION", '"IFERROR("'),
        ("EVALUATEANDLOG_SHOULD_NOT_BE_USED_IN_PRODUCTION_MODELS", '"EVALUATEANDLOG("'),
        (
            "MEASURES_SHOULD_NOT_BE_DIRECT_REFERENCES_OF_OTHER_MEASURES",
            "CALCULATE([Total Sales], ALL(Sales))",
        ),
        ("AVOID_DUPLICATE_MEASURES", 'SUM(Sales[Amount]) & "a b"'),
    ],
)
def test_dax_that_is_left_alone(dax, rule, code):
    assert not dax(rule, code)


def test_spaces_in_strings_tell_measures_apart(find):
    two = '\n\tmeasure A = "New York"\n\n\tmeasure B = "NewYork"\n'
    assert find("AVOID_DUPLICATE_MEASURES", {"Sales": SALES + two}) == []


def test_earlier_is_left_alone_in_columns(dax):
    code = "CALCULATE(SUM(Sales[Amount]), FILTER(Sales, Sales[Amount] > EARLIER(Sales[Amount])))"
    assert not dax("FILTER_COLUMN_VALUES", code, "column")


def test_related_is_a_call(dax):
    rule = "REDUCE_USAGE_OF_CALCULATED_COLUMNS_THAT_USE_THE_RELATED_FUNCTION"
    assert dax(rule, 'IF("//" = "", "", related(Customer[Email]))', "column")
    assert not dax(rule, '"RELATED("', "column")
    assert not dax(rule, "COUNTROWS(NOTRELATED(Sales))", "column")


def test_dax_rules_read_calculation_items(find):
    group = """table Time

	calculationGroup

		calculationItem A = IFERROR(SELECTEDMEASURE(), totalwtd(SELECTEDMEASURE(), Sales[Order Date]))

	column Name
		dataType: string
		sourceColumn: Name
"""
    files = {"Sales": SALES.replace("mode: import", "mode: directQuery"), "Time": group}
    assert find("AVOID_USING_THE_IFERROR_FUNCTION", files) == [("A", "IFERROR")]
    rule = "MEASURES_USING_TIME_INTELLIGENCE_AND_MODEL_IS_USING_DIRECT_QUERY"
    assert [n for n, _ in find(rule, files)] == ["A"]


# ---------------------------------------------------------------- variables


@pytest.mark.parametrize(
    "code, unused",
    [
        ("VAR a = 1 VAR b = 2 RETURN a", "b"),
        ("VAR a = 1 VAR b = 2 RETURN 3", "a, b"),
        ("VAR a = 1 /* a */ // a\n\t\t\tRETURN 2 -- a", "a"),
        ('VAR a = 1 RETURN "a" & [Total Sales]', "a"),
        ("VAR Amount = 1 RETURN SUM(Sales[Amount])", "Amount"),
        ("VAR Count = 1 RETURN COUNT(Sales[Amount])", "Count"),
        ("VAR a = 1 VAR b = a RETURN 3", "b"),
        ("SUMX(Sales, VAR x = Sales[Amount] RETURN 1)", "x"),
        ("VAR x = 1 RETURN SUMX(Sales, VAR x = Sales[Amount] RETURN x)", "x"),  # the outer one
        ("VAR a = SUMX(Sales, VAR x = 2 RETURN x) RETURN x", "a"),
        ("VAR a = VAR b = 1 RETURN b VAR c = 3 RETURN a", "c"),
    ],
)
def test_a_variable_that_is_never_used_is_reported(find, code, unused):
    sales = SALES + f"\n\tmeasure X = ```\n\t\t\t{code}\n\t\t\t```\n"
    assert find("UNUSED_DAX_VARIABLES", {"Sales": sales}) == [("X", unused)]


@pytest.mark.parametrize(
    "code",
    [
        "[Total Sales]",
        "VAR a = 1 RETURN A",
        "VAR a = 1 VAR b = a + 1 RETURN b",
        "VAR a = 1 RETURN SUMX(Sales, Sales[Amount] * a)",
        "VAR a = 1 RETURN SUMX(Sales, VAR b = a RETURN b)",
        "VAR x = 1 VAR y = SUMX(Sales, VAR x = Sales[Amount] RETURN x) RETURN x + y",
        "VAR x = 1 RETURN SUMX(Sales, VAR x = x + 1 RETURN x)",  # the inner one is made from the outer one
        "VAR a = VAR b = 1 RETURN b RETURN a",
        "VAR a = 1 RETURN VAR b = 2 RETURN a + b",
        "IF([Total Sales] > 1, VAR a = 1 RETURN a, VAR a = 2 RETURN a)",
        "VAR t = Sales RETURN COUNTROWS(FILTER(t, Sales[Amount] IN {1, 2}))",
    ],
)
def test_a_variable_that_is_used_is_left_alone(dax, code):
    assert not dax("UNUSED_DAX_VARIABLES", code)


def test_unused_variables_in_calculated_columns_and_tables(find):
    made = "table Made\n\n\tpartition Made = calculated\n\t\tsource = VAR n = 5 RETURN CALENDARAUTO()\n"
    column = "\n\tcolumn C = VAR k = 5 RETURN Sales[Amount]\n"
    found = find("UNUSED_DAX_VARIABLES", {"Sales": SALES + column, "Made": made})
    assert sorted(found) == [("C", "k"), ("Made", "n")]


# ---------------------------------------------------------------- relationships


def test_an_inactive_relationship_is_activated_anywhere(find):
    rule = "INACTIVE_RELATIONSHIPS_THAT_ARE_NEVER_ACTIVATED"
    date = "table 'Year''s Date'\n\n\tcolumn Date\n\t\tdataType: dateTime\n\t\tsourceColumn: Date\n"
    files = {
        "Date": date,
        "Sales": SALES,
        "relationships": rel("r", "Sales.'Ship Date'", "'Year''s Date'.Date", "isActive: false"),
    }
    assert len(find(rule, files)) == 1
    use = "CALCULATE([Total Sales], USERELATIONSHIP('Year''s Date' [Date], Sales[Ship Date]))"
    for extra in (f"\n\tmeasure X = {use}\n", f"\n\tcolumn X = {use}\n"):
        assert find(rule, {**files, "Sales": SALES + extra}) == []
    shown = f"\n\tmeasure X = 1\n\t\tformatStringDefinition = {use}\n"
    assert find(rule, {**files, "Sales": SALES + shown}) == []
    assert find(rule, {**files, "functions": f"function F = () => {use}\n"}) == []
    assert find(rule, files, [use]) == []  # a measure in a report


def test_inactive_relationships_dont_make_a_snowflake_or_a_loop(find):
    on = {"Sales": SALES, "Customer": CUSTOMER, "Region": REGION}
    off = rel("r2", "Customer.'Region Key'", "Region.'Region Key'", "isActive: false")
    assert find("SNOWFLAKE_SCHEMA_ARCHITECTURE", {**on, "relationships": TO_CUSTOMER + TO_REGION})
    assert find("SNOWFLAKE_SCHEMA_ARCHITECTURE", {**on, "relationships": TO_CUSTOMER + off}) == []


def test_redundant_columns_name_the_other_table(find):
    customer = CUSTOMER.replace("column Email", "column amount")
    files = {"Sales": SALES, "Customer": customer, "relationships": TO_CUSTOMER}
    assert find("REMOVE_REDUNDANT_COLUMNS_IN_RELATED_TABLES", files) == [("Amount", "also in Customer")]


def test_automatic_filtering_can_be_both_ways(find):
    both = rel("r1", "Sales.'Customer Key'", "Customer.'Customer Key'", "crossFilteringBehavior: automatic")
    rule = "CHECK_IF_BI-DIRECTIONAL_AND_MANY-TO-MANY_RELATIONSHIPS_ARE_VALID"
    assert find(rule, {"Sales": SALES, "Customer": CUSTOMER, "relationships": both})


def test_a_relationship_counts_once_as_heavy(find):
    m2m = rel(
        "r1",
        "Sales.'Customer Key'",
        "Customer.'Customer Key'",
        "toCardinality: many",
        "crossFilteringBehavior: bothDirections",
    )
    files = {"Sales": SALES, "Customer": CUSTOMER, "Region": REGION, "relationships": m2m + TO_REGION}
    [(_name, note)] = find("AVOID_EXCESSIVE_BI-DIRECTIONAL_OR_MANY-TO-MANY_RELATIONSHIPS", files)
    assert note == "1 of 2 relationships"


def test_one_to_one_has_no_single_direction(find):
    busy = CUSTOMER.replace(
        "\t\tsourceColumn: Customer Key\n",
        "\t\tsourceColumn: Customer Key\n\n\t\tannotation Vertipaq_Cardinality = 200000\n",
    )
    rule = "AVOID_BI-DIRECTIONAL_RELATIONSHIPS_AGAINST_HIGH-CARDINALITY_COLUMNS"
    both = "crossFilteringBehavior: bothDirections"
    ends = ("Sales.'Customer Key'", "Customer.'Customer Key'")
    files = {"Sales": SALES, "Customer": busy}
    assert find(rule, {**files, "relationships": rel("r", *ends, both)})
    assert find(rule, {**files, "relationships": rel("r", *ends, both, "fromCardinality: one")}) == []
    assert find(rule, {**files, "relationships": rel("r", *ends, both, "isActive: false")}) == []


# ---------------------------------------------------------------- security


def role(table, code):
    return f"role R\n\tmodelPermission: read\n\n\ttablePermission {table} = {code}\n"


@pytest.mark.parametrize(
    "code, dynamic",
    [
        ("Customer[Email] = USERPRINCIPALNAME ()", True),
        ("Customer[Email] = CUSTOMDATA()", True),
        ("Customer[Email] = [Who]", True),
        ('Customer[Email] = "x" // USERNAME()', False),
    ],
)
def test_who_is_signed_in(find, code, dynamic):
    files = {
        "Sales": SALES + "\n\tmeasure Who = USEROBJECTID()\n",
        "Customer": CUSTOMER,
        "roles": role("Customer", code),
    }
    assert bool(find("CHECK_IF_DYNAMIC_ROW_LEVEL_SECURITY_(RLS)_IS_NECESSARY", files)) == dynamic


def test_many_to_many_on_dynamic_security(find):
    rule = "AVOID_USING_MANY-TO-MANY_RELATIONSHIPS_ON_TABLES_USED_FOR_DYNAMIC_ROW_LEVEL_SECURITY"
    m2m = rel("r1", "Sales.'Customer Key'", "Customer.'Customer Key'", "toCardinality: many")
    files = {"Sales": SALES, "Customer": CUSTOMER, "Region": REGION, "relationships": m2m + TO_REGION}
    who = "[Name] = USERPRINCIPALNAME()"
    assert find(rule, {**files, "roles": role("Customer", "[Email] = USERPRINCIPALNAME()")})
    assert find(rule, {**files, "roles": role("Region", who)})  # one table further on
    assert find(rule, {**files, "roles": role("Customer", "FALSE()")}) == []
    off = m2m.replace("\tfromColumn", "\tisActive: false\n\tfromColumn")
    assert find(rule, {**files, "relationships": off, "roles": role("Region", who)}) == []


def test_text_functions_in_role_filters(find):
    rule = "LIMIT_ROW_LEVEL_SECURITY_(RLS)_LOGIC"
    files = {"Customer": CUSTOMER}
    assert find(rule, {**files, "roles": role("Customer", 'MID(Customer[Email], 1, 2) = "a"')}) == [
        ("Customer", "role R: MID")
    ]
    for code in (
        "[Email] = LOWER(USERPRINCIPALNAME())",
        '[Email] = "Upper (North)"',
        "TRUE() // LEFT([Email])",
    ):
        assert find(rule, {**files, "roles": role("Customer", code)}) == [], code


def test_userelationship_with_security_on_the_one_side(find):
    rule = "AVOID_THE_USERELATIONSHIP_FUNCTION_AND_RLS_AGAINST_THE_SAME_TABLE"
    off = rel("r1", "Sales.'Customer Key'", "Customer.'Customer Key'", "isActive: false")
    pair = "Customer[Customer Key], Sales[Customer Key]"
    files = {
        "Sales": SALES + f"\n\tmeasure X = CALCULATE([Total Sales], USERELATIONSHIP({pair}))\n",
        "Customer": CUSTOMER,
        "Region": REGION,
        "relationships": off + TO_REGION,
    }
    column = files["Sales"].replace("measure X", "column X")
    secured = {**files, "roles": role("Customer", '[Email] = "a"')}
    assert find(rule, {**secured, "Sales": column}) == []
    assert find(rule, {**files, "roles": role("Customer", '[Email] = "a"')}) == [("Customer", "")]
    assert find(rule, {**files, "roles": role("Region", '[Name] = "a"')}) == [
        ("Customer", "filtered through Region")
    ]
    assert find(rule, {**files, "roles": role("Sales", "[Amount] > 1")}) == []


def test_a_role_filter_needs_no_table_names(find):
    """A role's filter belongs to one table, so [Email] can only be that table's column."""
    rule, files = "DAX_COLUMNS_FULLY_QUALIFIED", {"Sales": SALES, "Customer": CUSTOMER}
    assert find(rule, {**files, "roles": role("Customer", "[Email] = USERPRINCIPALNAME()")}) == []
    bare = SALES + "\n\tmeasure X = SUMX(Sales, [Amount])\n"
    secured = {**files, "Sales": bare, "roles": role("Customer", '[Email] = "a"')}
    assert find(rule, secured) == [("X", "[Amount]")]  # the measure, not the role


def test_roles_without_members_are_no_finding(find):
    """Power BI Desktop doesn't save who is in a role, so the files can't tell."""
    from trailsbi.fail_on import rules

    assert not [r for r in rules() if "MEMBER" in r]


# ---------------------------------------------------------------- dates


def test_a_date_table_can_have_a_key_without_a_data_type(find):
    marked, model = (
        "DATE/CALENDAR_TABLES_SHOULD_BE_MARKED_AS_A_DATE_TABLE",
        "MODEL_SHOULD_HAVE_A_DATE_TABLE",
    )
    table = "table DimDate\n{}\n\tcolumn Date\n{}\t\tsourceColumn: [Date]\n"
    done = {"Date": table.format("\tdataCategory: Time\n", "\t\tisKey\n")}
    assert find(marked, done) == [] and find(model, done) == []
    plain = {"Date": table.format("", "")}
    assert find(marked, plain) and find(model, plain)
    calendar = {"Date": table.format("", "") + "\n\tcalendar Fiscal\n\t\tlineageTag: a\n"}
    assert find(marked, calendar) == [] and find(model, calendar) == []


@pytest.mark.parametrize(
    "name, is_date",
    [("Date", 1), ("Dim_Date", 1), ("DIMDATE", 1), ("Calendar", 1), ("Candidate", 0), ("'Update Log'", 0)],
)
def test_the_names_of_date_tables(find, name, is_date):
    files = {"T": f"table {name}\n\n\tcolumn A\n\t\tdataType: string\n\t\tsourceColumn: A\n"}
    assert len(find("DATE/CALENDAR_TABLES_SHOULD_BE_MARKED_AS_A_DATE_TABLE", files)) == is_date


@pytest.mark.parametrize("value, found", [("Yes", 1), ("No", 0), ("12", 1), ("0", 0)])
def test_statistics_can_be_yes_or_no(find, value, found):
    text = SALES.replace(
        "\t\tsourceColumn: Order Date\n",
        "\t\tsourceColumn: Order Date\n\n"
        f"\t\tannotation DateTimeWithHourMinSec = {value}\n\n\t\tannotation LongLengthRowCount = n/a\n",
    )
    assert len(find("SPLIT_DATE_AND_TIME", {"Sales": text})) == found


# ---------------------------------------------------------------- tables and columns


@pytest.mark.parametrize(
    "code, found",
    [
        ("SUMMARIZE(Sales, Sales[Amount])", 1),
        ("CALENDAR(MIN(Sales[Order Date]), TODAY())", 0),
        ('{("Amount", NAMEOF(Sales[Amount]), 0)}', 0),
        ('DATATABLE("a", STRING, {{"x"}})', 0),
    ],
)
def test_calculated_tables_that_copy_data(find, code, found):
    table = f"table T\n\n\tpartition T = calculated\n\t\tmode: import\n\t\tsource = {code}\n"
    assert len(find("REDUCE_USAGE_OF_CALCULATED_TABLES", {"T": table, "Sales": SALES})) == found


def test_months_are_words(find):
    def table(*names):
        cols = "".join(f"\n\tcolumn {n}\n\t\tdataType: int64\n\t\tsourceColumn: {n}\n" for n in names)
        return {"T": "table T\n" + cols}

    rule = "UNPIVOT_PIVOTED_(MONTH)_DATA"
    assert find(rule, table("Jan", "FebSales", "Sales_Mar", "April", "May2024", "JUN"))
    assert find(rule, table("Janitor", "Febrile", "Margin", "Apron", "Mayor", "Junk")) == []


def test_costly_power_query_steps(find):
    rule = "MINIMIZE_POWER_QUERY_TRANSFORMATIONS"

    def with_source(code, extra=""):
        table = SALES.replace("source = Source", f"source = {code}")
        return {"Sales": table, "expressions": extra}

    assert find(rule, with_source("Table.Sort(Source, {})")) == [("Sales", "Table.Sort")]
    native = 'Sql.Database("s", "d", [CommandTimeout=1, Query=" with a as (select 1) select * from a"])'
    assert find(rule, with_source(native)) == [("Sales", "a native query")]
    assert find(rule, with_source('Sql.Database("s", "d", [Query = Text])')) == [("Sales", "a native query")]
    assert find(rule, with_source('Web.Contents("u", [Query = Params])')) == []
    policy = """table T

	refreshPolicy
		policyType: basic
		sourceExpression = Table.Sort(Source, "A")

	partition T-2026 = policyRange
		mode: import
		source
			granularity: year
"""
    assert find(rule, {"T": policy}) == [("T", "Table.Sort")]
    staged = "expression Staging = Table.Group(Source, {}, {})\n"
    assert find(rule, with_source("Staging", staged)) == [("Sales", "Table.Group (in Staging)")]
    assert find(rule, with_source('Source /* Table.Sort( */ & "Table.Join("')) == []


def test_hidden_columns_that_need_their_hierarchy(find):
    off, on = (
        "ISAVAILABLEINMDX_FALSE_NONATTRIBUTE_COLUMNS",
        "SET_ISAVAILABLEINMDX_TO_TRUE_ON_NECESSARY_COLUMNS",
    )
    date = """table Date

	column Date
		dataType: dateTime
		isHidden
		{}
		sourceColumn: Date

	column Plain
		dataType: string
		isHidden
		sourceColumn: Plain

	calendar Fiscal
		lineageTag: a

		calendarColumnGroup = day
			primaryColumn: Date

	partition Date = m
		mode: {}
		source = Source
"""
    assert [n for n, _ in find(off, {"D": date.format("", "import")})] == ["Plain"]
    assert find(off, {"D": date.format("", "directQuery")}) == []
    assert [n for n, _ in find(on, {"D": date.format("isAvailableInMdx: false", "import")})] == ["Date"]


def test_large_tables(find):
    big = SALES.replace("table Sales\n", "table Sales\n{}\n\tannotation Vertipaq_RowCount = 30000000\n")
    rule = "LARGE_TABLES_SHOULD_BE_PARTITIONED"
    assert find(rule, {"Sales": big.format("")})
    policy = "\n\trefreshPolicy\n\t\tpolicyType: basic\n"
    assert find(rule, {"Sales": big.format(policy)}) == []
    assert find(rule, {"Sales": big.format("").replace("mode: import", "mode: directLake")}) == []


def test_aggregations_are_not_unnecessary(find):
    agg = """table Agg
	isHidden

	column Amount
		dataType: int64
		sourceColumn: Amount

		alternateOf
			baseColumn: Sales.Amount
			summarization: sum

	column Other
		dataType: int64
		sourceColumn: Other
"""
    assert [n for n, _ in find("UNNECESSARY_COLUMNS", {"Sales": SALES, "Agg": agg})] == ["Other"]


def test_hybrid_tables_have_no_aggregations(find):
    rule = "MODEL_USING_DIRECT_QUERY_AND_NO_AGGREGATIONS"
    direct = SALES.replace("mode: import", "mode: directQuery")
    assert find(rule, {"model": PBI, "Sales": direct})
    hybrid = SALES + "\n\tpartition Now = m\n\t\tmode: directQuery\n\t\tsource = Source\n"
    assert find(rule, {"model": PBI, "Sales": hybrid}) == []


# ---------------------------------------------------------------- files


def test_columns_without_an_expression_or_a_source(find):
    needs, source = (
        "EXPRESSION_RELIANT_OBJECTS_MUST_HAVE_AN_EXPRESSION",
        "DATA_COLUMNS_MUST_HAVE_A_SOURCE_COLUMN",
    )
    files = {
        "T": "table T\n\n\tcolumn A =\n\t\tdataType: string\n\n"
        '\tcolumn B\n\t\tdataType: string\n\t\tsourceColumn: ""\n'
    }
    assert find(needs, files) == [("A", "")]
    assert find(source, files) == [("B", "")]


def test_a_table_in_several_files(find):
    files = {
        "a": "table T\n\n\tcolumn A\n\t\tdataType: string\n",
        "b": "table T\n\n\tpartition T = calculated\n\t\tsource = Sales\n",
        "Sales": SALES,
    }
    assert find("DATA_COLUMNS_MUST_HAVE_A_SOURCE_COLUMN", files) == []
    assert len(find("REDUCE_USAGE_OF_CALCULATED_TABLES", files)) == 1


def test_structured_data_sources_in_tmdl(find):
    files = {
        "dataSources": "dataSource 'My Source' = structured\n\n",
        "T": "table T\n\n\tpartition P = query\n\t\tmode: import\n\t\tsource\n"
        "\t\t\tquery = SELECT 1\n\t\t\tdataSource: 'My Source'\n",
    }
    assert find("AVOID_STRUCTURED_DATA_SOURCES_WITH_PROVIDER_PARTITIONS", files) == [("P", "")]
    assert find("REMOVE_DATA_SOURCES_NOT_REFERENCED_BY_ANY_PARTITIONS", files) == []


def test_control_characters_anywhere(find):
    files = {
        "expressions": "/// Broken\x0b\nexpression Q = 1\n",
        "T": "table T\n\n\thierarchy H\n\n\t\tlevel 'L\x81'\n\t\t\tcolumn: A\n",
    }
    assert find("AVOID_INVALID_DESCRIPTION_CHARACTERS", files) == [("Q", "")]
    assert find("AVOID_INVALID_NAME_CHARACTERS", files) == [("L\x81", "")]


def test_model_bim_is_read_the_same_way(tmp_path):
    columns = [
        {"name": "Date", "isKey": True, "type": "calculatedTableColumn", "sourceColumn": "[Date]"},
        {"name": "Base", "dataType": "int64", "sourceColumn": "Base"},
    ]
    table = {
        "name": "Date",
        "dataCategory": "Time",
        "columns": columns,
        "partitions": [
            {"name": "p", "mode": "import", "source": {"type": "calculated", "expression": "CALENDARAUTO()"}}
        ],
    }
    doc = {"model": {"tables": [table], "functions": [{"name": "F", "expression": "() => 1"}]}}
    (tmp_path / "model.bim").write_text(json.dumps(doc), encoding="utf-8")
    model = Model()
    load_model_dir(tmp_path, model)
    found, _skipped = bpa_evaluate(model.bpa_inv)
    assert "MODEL_SHOULD_HAVE_A_DATE_TABLE" not in found
    assert "REDUCE_USAGE_OF_CALCULATED_TABLES" not in found


def test_every_place_with_dax_is_searched_for_evaluateandlog(find):
    rule = "EVALUATEANDLOG_SHOULD_NOT_BE_USED_IN_PRODUCTION_MODELS"
    more = """
	measure Rows = 1
		detailRowsDefinition = EVALUATEANDLOG(Sales)

	measure Shown = 1
		formatStringDefinition = EVALUATEANDLOG("0")
"""
    files = {"Sales": SALES + more, "functions": "function F = () => EVALUATEANDLOG(1)\n"}
    assert sorted(find(rule, files)) == [("F", ""), ("Rows", ""), ("Shown", "")]


def test_descriptions_of_kpis_calculation_groups_and_data_sources(find):
    files = {
        "dataSources": "/// D\x0b\ndataSource DS = structured\n",
        "Sales": SALES + "\n\tmeasure K = 1\n\n\t\t/// K\x0b\n\t\tkpi\n\t\t\ttargetExpression = 1\n",
        "Time": "table Time\n\n\t/// G\x0b\n\tcalculationGroup\n\n\t\tcalculationItem A = 1\n",
    }
    found = find("AVOID_INVALID_DESCRIPTION_CHARACTERS", files)
    assert sorted(found) == [("DS", ""), ("K", "KPI"), ("Time", "calculation group")]


def test_every_column_of_a_calendar_group_needs_its_hierarchy(find):
    column = "\n\tcolumn {0}\n\t\tisHidden\n\t\tsourceColumn: {0}\n"
    text = "table Date\n" + "".join(column.format(c) for c in ("Holiday", "Season", "Other"))
    text += "\n\tcalendar C\n\n\t\tcalendarColumnGroup\n\t\t\tcolumn: Holiday\n\t\t\tcolumn: Season\n"
    text += "\n\tpartition Date = m\n\t\tmode: import\n\t\tsource = Source\n"
    assert find("ISAVAILABLEINMDX_FALSE_NONATTRIBUTE_COLUMNS", {"Date": text}) == [("Other", "")]


@pytest.mark.parametrize(
    "code, copied",
    [
        ('ADDCOLUMNS(GENERATESERIES(1, 12), "Half", INT([Value] / 7))', False),
        ('VAR a = MIN(Sales[Order Date]) RETURN ADDCOLUMNS(CALENDAR(a, TODAY()), "Y", YEAR([Date]))', False),
        ("CALENDAR(MIN(Sales [Order Date]), [Last])", False),
        ('{("Amount", NAMEOF(Sales[Amount]), 0)}', False),
        ("CROSSJOIN(CALENDARAUTO(), Customer)", True),
        ('SELECTCOLUMNS(Sales, "F", NAMEOF(Sales[Amount]))', True),
        ("Rows()", True),
        ('ROW("Total", [Total Sales])', True),
    ],
)
def test_calculated_tables_copy_data_also_through_functions_and_joins(find, code, copied):
    files = {
        "Sales": SALES,
        "Customer": CUSTOMER,
        "functions": "function Rows = () => DISTINCT(Sales)\n",
        "Made": f"table Made\n\n\tpartition Made = calculated\n\t\tmode: import\n\t\tsource = {code}\n",
    }
    assert bool(find("REDUCE_USAGE_OF_CALCULATED_TABLES", files)) is copied


def test_a_column_named_like_a_measure_is_not_the_measure(find):
    who = REGION.replace("table Region\n", "table Region\n\n\tmeasure Email = USERPRINCIPALNAME()\n")
    files = {"Region": who, "Customer": CUSTOMER, "roles": role("Customer", 'Customer[Email] = "a"')}
    assert find("CHECK_IF_DYNAMIC_ROW_LEVEL_SECURITY_(RLS)_IS_NECESSARY", files) == []


def test_dax_functions_are_followed(find):
    files = {
        "Sales": SALES.replace("mode: import", "mode: directQuery") + "\n\tmeasure X = Before()\n",
        "functions": "function Before = () => CALCULATE([Total Sales], PREVIOUSYEAR(Sales[Order Date]))\n",
    }
    rule = "MEASURES_USING_TIME_INTELLIGENCE_AND_MODEL_IS_USING_DIRECT_QUERY"
    assert [n for n, _ in find(rule, files)] == ["X"]


def test_query_partitions_in_model_bim_without_a_type(tmp_path):
    source = {"query": "SELECT 1", "dataSource": "DS"}
    doc = {
        "model": {
            "dataSources": [{"name": "DS", "type": "structured"}],
            "tables": [{"name": "T", "partitions": [{"name": "P", "source": source}]}],
        }
    }
    (tmp_path / "model.bim").write_text(json.dumps(doc), encoding="utf-8")
    model = Model()
    load_model_dir(tmp_path, model)
    assert "AVOID_STRUCTURED_DATA_SOURCES_WITH_PROVIDER_PARTITIONS" in bpa_evaluate(model.bpa_inv)[0]


# ---------------------------------------------------------------- formats and names


def with_column(name, kind, more=""):
    column = f"\tcolumn '{name}'\n\t\tdataType: {kind}\n\t\tsourceColumn: X\n{more}\n"
    return {"T": f"table T\n\n{column}"}


@pytest.mark.parametrize(
    "rule, name, kind, fmt, listed",
    [
        ("DATECOLUMN_FORMATSTRING", "Order Date", "dateTime", "", True),
        ("DATECOLUMN_FORMATSTRING", "OrderDate", "dateTime", "dd/mm/yyyy", True),
        ("DATECOLUMN_FORMATSTRING", "Order Date", "dateTime", "MM/dd/yyyy", False),
        ("DATECOLUMN_FORMATSTRING", "Last Update", "dateTime", "", False),
        ("DATECOLUMN_FORMATSTRING", "LASTUPDATE", "dateTime", "", False),
        ("DATECOLUMN_FORMATSTRING", "Month Start Date", "dateTime", "MMMM yyyy", False),
        ("DATECOLUMN_FORMATSTRING", "Month Start Date", "dateTime", "", True),
        ("MONTHCOLUMN_FORMATSTRING", "Month Start Date", "dateTime", "mm/dd/yyyy", False),
        ("MONTHCOLUMN_FORMATSTRING", "Month", "dateTime", "mmmm yyyy", False),
        ("MONTHCOLUMN_FORMATSTRING", "Month", "dateTime", "", True),
        ("FORMAT_FLAG_COLUMNS_AS_YES/NO_VALUE_STRINGS", "Is Active", "int64", "", True),
        ("FORMAT_FLAG_COLUMNS_AS_YES/NO_VALUE_STRINGS", "IsActive", "int64", "", True),
        ("FORMAT_FLAG_COLUMNS_AS_YES/NO_VALUE_STRINGS", "Issue Number", "int64", "", False),
        ("FORMAT_FLAG_COLUMNS_AS_YES/NO_VALUE_STRINGS", "Active Flag", "boolean", "", False),
        ("FORMAT_FLAG_COLUMNS_AS_YES/NO_VALUE_STRINGS", "Active Flag", "int64", "", True),
        ("ADD_DATA_CATEGORY_FOR_COLUMNS", "CustomerCity", "string", "", True),
        ("ADD_DATA_CATEGORY_FOR_COLUMNS", "Capacity", "string", "", False),
        ("MONTH_(AS_A_STRING)_MUST_BE_SORTED", "MonthName", "string", "", True),
        ("MONTH_(AS_A_STRING)_MUST_BE_SORTED", "Monthly Status", "string", "", False),
        ("MONTH_(AS_A_STRING)_MUST_BE_SORTED", "Months Open", "string", "", False),
    ],
)
def test_columns_by_name(find, rule, name, kind, fmt, listed):
    files = with_column(name, kind, f"\t\tformatString: {fmt}\n" if fmt else "")
    assert [n for n, _ in find(rule, files)] == [name] * listed


@pytest.mark.parametrize(
    "fmt, rule",
    [
        ("0", "INTEGER_FORMATTING"),
        ("0.00", "INTEGER_FORMATTING"),
        ("#,0", ""),
        ("#,##0", ""),
        ("#,0.00", ""),
        ('"€"#,0', ""),
        ("dd/mm/yyyy", ""),
        ("0%", "PERCENTAGE_FORMATTING"),
        ("Percent", "PERCENTAGE_FORMATTING"),
        ("#,0.0%;-#,0.0%;#,0.0%", ""),
        ("#,##0.0%", ""),
        ("#,0.00%;-#,0.00%;#,0.00%", ""),
        ("#,##0.00%", ""),
        ("0.00%", "PERCENTAGE_FORMATTING"),
        ("#,0.000%", "PERCENTAGE_FORMATTING"),
        ('#,0.0%;-#,0.0%;"-"', ""),
        ("#,0.0%;-#,0%", "PERCENTAGE_FORMATTING"),
        ('#,0.0"%"', ""),
        ("#,0.0\\%", ""),
    ],
)
def test_measure_formats(find, fmt, rule):
    files = {"Sales": SALES + f"\n\tmeasure X = 1\n\t\tformatString: {fmt}\n"}
    for r in ("INTEGER_FORMATTING", "PERCENTAGE_FORMATTING"):
        assert find(r, files) == ([("X", fmt)] if r == rule else [])


def test_measures_that_need_no_format(find):
    more = '\n\tmeasure A = VAR x = "a" RETURN IF([Total Sales] > 1, x & "b")\n\n\tmeasure B = 1\n'
    found = find("PROVIDE_FORMAT_STRING_FOR_MEASURES", {"Sales": SALES + more})
    assert [n for n, _ in found] == ["Total Sales", "Total Cost", "B"]


def test_empty_perspectives_and_calculation_groups(find):
    files = {
        "p": "perspective A\n\n\tperspectiveTable T\n\nperspective B\n\n\tperspectiveTable T\n\t\tincludeAll\n",
        "G": "table G\n\n\tcalculationGroup\n\n\t\tnoSelectionExpression = 1\n",
        "H": "table H\n\n\tcalculationGroup\n",
    }
    assert find("PERSPECTIVES_WITH_NO_OBJECTS", files) == [("A", "")]
    assert find("CALCULATION_GROUPS_WITH_NO_CALCULATION_ITEMS", files) == [("H", "")]


def test_data_sources_that_a_query_names(find):
    rule = "REMOVE_DATA_SOURCES_NOT_REFERENCED_BY_ANY_PARTITIONS"
    source = "dataSource 'My Sales' = structured\n\ndataSource Sales = structured\n"
    table = 'table T\n\n\trefreshPolicy\n\t\tsourceExpression = #"my sales" // Sales\n'
    assert find(rule, {"d": source, "T": table}) == [("Sales", "")]


def test_a_date_is_a_good_key(find):
    fact = "table F\n\n\tcolumn D\n\t\tdataType: dateTime\n\n\tcolumn K\n\t\tdataType: string\n"
    side = "table G\n\n\tcolumn D\n\t\tdataType: dateTime\n\n\tcolumn K\n\t\tdataType: string\n"
    link = "relationship {0}\n\tfromColumn: F.{0}\n\ttoColumn: G.{0}\n\n"
    files = {"F": fact, "G": side, "relationships": link.format("D") + link.format("K")}
    found = find("RELATIONSHIP_COLUMNS_SHOULD_BE_OF_INTEGER_DATA_TYPE", files)
    assert found == [("K", "string"), ("K", "string")]


def test_hidden_tables_and_policies(find):
    hidden = SALES.replace("table Sales\n", "table Sales\n\tisHidden\n")
    assert find("OBJECTS_WITH_NO_DESCRIPTION", {"Sales": hidden}) == []
    named = SALES.replace("partition Sales", "partition Sales-1")
    rule = "PARTITION_NAME_SHOULD_MATCH_TABLE_NAME_FOR_SINGLE_PARTITION_TABLES"
    assert len(find(rule, {"Sales": named})) == 1
    assert find(rule, {"Sales": named + "\n\trefreshPolicy\n\t\tpolicyType: basic\n"}) == []


def test_summarize_by_is_ignored_when_implicit_measures_are_off(find):
    files = with_column("Amount", "int64")
    assert len(find("NUMERIC_COLUMN_SUMMARIZE_BY", files)) == 1
    files["model"] = "model Model\n\tdiscourageImplicitMeasures\n"
    assert find("NUMERIC_COLUMN_SUMMARIZE_BY", files) == []
