# SPDX-License-Identifier: Apache-2.0
"""Best Practice Analyzer rules, evaluated directly from the model files.

The rules follow Microsoft's Best Practice Analyzer rule set
(microsoft/Analysis-Services, BestPracticeRules/BPARules.json). Rules that need
VertiPaq Analyzer statistics run only when those annotations are present in
the model.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from . import dax_code
from .dax import dax_clean, dax_refs
from .embed import is_embedded_bim_table, is_embedded_tmdl
from .powerquery import m_tokens
from .tmdl import parse_tmdl_text, split_col_ref
from .utils import as_text, is_auto_table, read_json, read_text, unquote

BPA_CATEGORIES = [
    "Performance",
    "DAX Expressions",
    "Error Prevention",
    "Maintenance",
    "Naming Conventions",
    "Formatting",
]

# (id, category, severity 1=info 2=warning 3=error, name, description)
BPA_RULES = [
    (
        "AVOID_FLOATING_POINT_DATA_TYPES",
        "Performance",
        2,
        "Do not use floating point data types",
        "Double can cause unpredictable round-off errors and slower performance. Use Int64 or Decimal where appropriate.",
    ),
    (
        "ISAVAILABLEINMDX_FALSE_NONATTRIBUTE_COLUMNS",
        "Performance",
        2,
        "Set IsAvailableInMdx to false on non-attribute columns",
        "Hidden columns not used for sorting or in hierarchies don't need attribute hierarchies; turning them off saves memory and processing time.",
    ),
    (
        "AVOID_BI-DIRECTIONAL_RELATIONSHIPS_AGAINST_HIGH-CARDINALITY_COLUMNS",
        "Performance",
        2,
        "Avoid bi-directional relationships against high-cardinality columns",
        "Bi-directional relationships on columns with more than 100,000 distinct values are slow. Needs VertiPaq Analyzer statistics.",
    ),
    (
        "REDUCE_USAGE_OF_LONG-LENGTH_COLUMNS_WITH_HIGH_CARDINALITY",
        "Performance",
        2,
        "Reduce usage of long-length columns with high cardinality",
        "Long text columns with many unique values bloat the model and slow queries. Needs VertiPaq Analyzer statistics.",
    ),
    (
        "SPLIT_DATE_AND_TIME",
        "Performance",
        2,
        "Split date and time",
        "Date-time columns with times other than midnight have high cardinality; split the time into its own column. Needs VertiPaq Analyzer statistics.",
    ),
    (
        "LARGE_TABLES_SHOULD_BE_PARTITIONED",
        "Performance",
        2,
        "Large tables should be partitioned",
        "Tables over 25 million rows with a single partition should be partitioned. Needs VertiPaq Analyzer statistics.",
    ),
    (
        "REDUCE_USAGE_OF_CALCULATED_COLUMNS_THAT_USE_THE_RELATED_FUNCTION",
        "Performance",
        2,
        "Reduce usage of calculated columns that use the RELATED function",
        "Calculated columns compress worse than data columns; ones using RELATED are often easy to move upstream.",
    ),
    (
        "SNOWFLAKE_SCHEMA_ARCHITECTURE",
        "Performance",
        2,
        "Consider a star-schema instead of a snowflake architecture",
        "These tables sit on both sides of relationships, which suggests a snowflake. A star schema is usually optimal.",
    ),
    (
        "MODEL_SHOULD_HAVE_A_DATE_TABLE",
        "Performance",
        2,
        "Model should have a date table",
        "No table is marked as a date table with a date key column.",
    ),
    (
        "DATE/CALENDAR_TABLES_SHOULD_BE_MARKED_AS_A_DATE_TABLE",
        "Performance",
        2,
        "Date/calendar tables should be marked as a date table",
        "Tables named like dates or calendars should be marked as a date table with a date key column.",
    ),
    (
        "REMOVE_AUTO-DATE_TABLE",
        "Performance",
        2,
        "Remove auto-date table",
        "Auto date/time tables use memory; turn the option off in Power BI Desktop.",
    ),
    (
        "AVOID_EXCESSIVE_BI-DIRECTIONAL_OR_MANY-TO-MANY_RELATIONSHIPS",
        "Performance",
        2,
        "Avoid excessive bi-directional or many-to-many relationships",
        "More than 30% of the relationships are bi-directional or many-to-many.",
    ),
    (
        "LIMIT_ROW_LEVEL_SECURITY_(RLS)_LOGIC",
        "Performance",
        2,
        "Limit row level security (RLS) logic",
        "RLS filters using RIGHT, LEFT, UPPER, LOWER or FIND can often be simplified or moved upstream.",
    ),
    (
        "MODEL_USING_DIRECT_QUERY_AND_NO_AGGREGATIONS",
        "Performance",
        1,
        "Consider using aggregations if using Direct Query in Power BI",
        "The model uses DirectQuery tables but defines no aggregations.",
    ),
    (
        "MINIMIZE_POWER_QUERY_TRANSFORMATIONS",
        "Performance",
        2,
        "Minimize Power Query transformations",
        "Joins, grouping, pivoting, sorting and native queries in Power Query slow refresh; push them to the source where possible.",
    ),
    (
        "AVOID_USING_MANY-TO-MANY_RELATIONSHIPS_ON_TABLES_USED_FOR_DYNAMIC_ROW_LEVEL_SECURITY",
        "Performance",
        3,
        "Avoid using many-to-many relationships on tables used for dynamic row level security",
        "Many-to-many relationships on tables with RLS can seriously degrade query performance.",
    ),
    (
        "UNPIVOT_PIVOTED_(MONTH)_DATA",
        "Performance",
        2,
        "Unpivot pivoted (month) data",
        "Numeric columns for January to June suggest pivoted data; unpivot it.",
    ),
    (
        "MANY-TO-MANY_RELATIONSHIPS_SHOULD_BE_SINGLE-DIRECTION",
        "Performance",
        2,
        "Many-to-many relationships should be single-direction",
        "Bi-directional many-to-many relationships are expensive.",
    ),
    (
        "REDUCE_USAGE_OF_CALCULATED_TABLES",
        "Performance",
        2,
        "Reduce usage of calculated tables",
        "Calculated table logic is better placed in the data warehouse.",
    ),
    (
        "REMOVE_REDUNDANT_COLUMNS_IN_RELATED_TABLES",
        "Performance",
        2,
        "Remove redundant columns in related tables",
        "A related table already has a column with the same name.",
    ),
    (
        "MEASURES_USING_TIME_INTELLIGENCE_AND_MODEL_IS_USING_DIRECT_QUERY",
        "Performance",
        2,
        "Measures using time intelligence and model is using Direct Query",
        "Time intelligence functions don't perform well with DirectQuery.",
    ),
    (
        "REDUCE_NUMBER_OF_CALCULATED_COLUMNS",
        "Performance",
        2,
        "Reduce number of calculated columns",
        "The model has more than five calculated columns; they compress worse and slow processing.",
    ),
    (
        "CHECK_IF_BI-DIRECTIONAL_AND_MANY-TO-MANY_RELATIONSHIPS_ARE_VALID",
        "Performance",
        1,
        "Check if bi-directional and many-to-many relationships are valid",
        "Make sure these relationships are needed and work as intended.",
    ),
    (
        "CHECK_IF_DYNAMIC_ROW_LEVEL_SECURITY_(RLS)_IS_NECESSARY",
        "Performance",
        1,
        "Check if dynamic row level security (RLS) is necessary",
        "Dynamic RLS using USERNAME or USERPRINCIPALNAME adds memory and performance overhead.",
    ),
    (
        "DAX_COLUMNS_FULLY_QUALIFIED",
        "DAX Expressions",
        3,
        "Column references should be fully qualified",
        "Write column references as 'Table'[Column] so they can't be confused with measures.",
    ),
    (
        "DAX_MEASURES_UNQUALIFIED",
        "DAX Expressions",
        3,
        "Measure references should be unqualified",
        "Write measure references as [Measure], without the table name.",
    ),
    (
        "AVOID_DUPLICATE_MEASURES",
        "DAX Expressions",
        2,
        "No two measures should have the same definition",
        "Measures with identical DAX are redundant.",
    ),
    (
        "USE_THE_TREATAS_FUNCTION_INSTEAD_OF_INTERSECT",
        "DAX Expressions",
        2,
        "Use the TREATAS function instead of INTERSECT for virtual relationships",
        "TREATAS is more efficient than INTERSECT.",
    ),
    (
        "USE_THE_DIVIDE_FUNCTION_FOR_DIVISION",
        "DAX Expressions",
        2,
        "Use the DIVIDE function for division",
        "DIVIDE handles divide-by-zero; the / operator does not.",
    ),
    (
        "AVOID_USING_THE_IFERROR_FUNCTION",
        "DAX Expressions",
        2,
        "Avoid using the IFERROR function",
        "IFERROR can degrade performance; use DIVIDE for divide-by-zero cases.",
    ),
    (
        "UNUSED_DAX_VARIABLES",
        "DAX Expressions",
        2,
        "Remove variables that are never used",
        "A VAR that nothing uses makes the formula longer and harder to read. Often it is left over from a change.",
    ),
    (
        "MEASURES_SHOULD_NOT_BE_DIRECT_REFERENCES_OF_OTHER_MEASURES",
        "DAX Expressions",
        2,
        "Measures should not be direct references of other measures",
        "A measure that only returns another measure is a duplicate.",
    ),
    (
        "FILTER_COLUMN_VALUES",
        "DAX Expressions",
        2,
        "Filter column values with proper syntax",
        "Use 'Table'[Column] = \"Value\" or KEEPFILTERS instead of FILTER('Table', ...) as a CALCULATE argument.",
    ),
    (
        "FILTER_MEASURE_VALUES_BY_COLUMNS",
        "DAX Expressions",
        2,
        "Filter measure values by columns, not tables",
        "Use FILTER(VALUES('Table'[Column]), [Measure] > x) instead of filtering the whole table.",
    ),
    (
        "INACTIVE_RELATIONSHIPS_THAT_ARE_NEVER_ACTIVATED",
        "DAX Expressions",
        2,
        "Inactive relationships that are never activated",
        "No measure activates these relationships with USERELATIONSHIP.",
    ),
    (
        "AVOID_USING_'1-(X/Y)'_SYNTAX",
        "DAX Expressions",
        2,
        "Avoid using '1-(x/y)' syntax",
        "Rewrite 1 - x/y percentages with DIVIDE for better performance.",
    ),
    (
        "EVALUATEANDLOG_SHOULD_NOT_BE_USED_IN_PRODUCTION_MODELS",
        "DAX Expressions",
        1,
        "The EVALUATEANDLOG function should not be used in production models",
        "EVALUATEANDLOG is meant for development only.",
    ),
    (
        "DATA_COLUMNS_MUST_HAVE_A_SOURCE_COLUMN",
        "Error Prevention",
        3,
        "Data columns must have a source column",
        "A data column without a source column fails when the model is processed.",
    ),
    (
        "EXPRESSION_RELIANT_OBJECTS_MUST_HAVE_AN_EXPRESSION",
        "Error Prevention",
        3,
        "Expression-reliant objects must have an expression",
        "Measures, calculated columns and calculation items without an expression show no values.",
    ),
    (
        "AVOID_STRUCTURED_DATA_SOURCES_WITH_PROVIDER_PARTITIONS",
        "Error Prevention",
        2,
        "Avoid structured data sources with provider partitions",
        "Power BI doesn't support legacy partitions on structured data sources.",
    ),
    (
        "AVOID_THE_USERELATIONSHIP_FUNCTION_AND_RLS_AGAINST_THE_SAME_TABLE",
        "Error Prevention",
        3,
        "Avoid the USERELATIONSHIP function and RLS against the same table",
        "USERELATIONSHIP fails on tables that also have RLS.",
    ),
    (
        "RELATIONSHIP_COLUMNS_SAME_DATA_TYPE",
        "Error Prevention",
        3,
        "Relationship columns should be of the same data type",
        "Relationship columns with different data types can cause errors.",
    ),
    (
        "AVOID_INVALID_NAME_CHARACTERS",
        "Error Prevention",
        3,
        "Avoid invalid characters in names",
        "Control characters in names can make deployment fail.",
    ),
    (
        "AVOID_INVALID_DESCRIPTION_CHARACTERS",
        "Error Prevention",
        3,
        "Avoid invalid characters in descriptions",
        "Control characters in descriptions can make deployment fail.",
    ),
    (
        "SET_ISAVAILABLEINMDX_TO_TRUE_ON_NECESSARY_COLUMNS",
        "Error Prevention",
        3,
        "Set IsAvailableInMdx to true on necessary columns",
        "Columns used for sorting or in hierarchies need attribute hierarchies.",
    ),
    (
        "UNNECESSARY_COLUMNS",
        "Maintenance",
        2,
        "Remove unnecessary columns",
        "Hidden columns not referenced by DAX, relationships, hierarchies, sort-by or RLS.",
    ),
    (
        "UNNECESSARY_MEASURES",
        "Maintenance",
        2,
        "Remove unnecessary measures",
        "Hidden measures not referenced by any DAX expression.",
    ),
    (
        "FIX_REFERENTIAL_INTEGRITY_VIOLATIONS",
        "Maintenance",
        2,
        "Fix referential integrity violations",
        "Values on the many side have no match on the one side. Needs VertiPaq Analyzer statistics.",
    ),
    (
        "REMOVE_DATA_SOURCES_NOT_REFERENCED_BY_ANY_PARTITIONS",
        "Maintenance",
        1,
        "Remove data sources not referenced by any partitions",
        "No partition or query uses these data sources.",
    ),
    (
        "ENSURE_TABLES_HAVE_RELATIONSHIPS",
        "Maintenance",
        1,
        "Ensure tables have relationships",
        "These tables aren't connected to any other table.",
    ),
    (
        "OBJECTS_WITH_NO_DESCRIPTION",
        "Maintenance",
        1,
        "Visible objects with no description",
        "Descriptions show on hover in the field list and help build a data dictionary.",
    ),
    (
        "PERSPECTIVES_WITH_NO_OBJECTS",
        "Maintenance",
        1,
        "Perspectives with no objects",
        "Perspectives that hold no fields are unnecessary.",
    ),
    (
        "CALCULATION_GROUPS_WITH_NO_CALCULATION_ITEMS",
        "Maintenance",
        2,
        "Calculation groups with no calculation items",
        "A calculation group does nothing without calculation items.",
    ),
    (
        "PARTITION_NAME_SHOULD_MATCH_TABLE_NAME_FOR_SINGLE_PARTITION_TABLES",
        "Naming Conventions",
        1,
        "Partition name should match table name for single partition tables",
        "Name a single partition after its table.",
    ),
    (
        "SPECIAL_CHARS_IN_OBJECT_NAMES",
        "Naming Conventions",
        2,
        "Object names must not contain special characters",
        "Tabs and line breaks in names.",
    ),
    (
        "TRIM_OBJECT_NAMES",
        "Naming Conventions",
        1,
        "Trim object names",
        "Names with leading or trailing spaces.",
    ),
    (
        "FORMAT_FLAG_COLUMNS_AS_YES/NO_VALUE_STRINGS",
        "Formatting",
        1,
        "Format flag columns as Yes/No value strings",
        "Flags with numbers read better as Yes/No than 0/1.",
    ),
    (
        "OBJECTS_SHOULD_NOT_START_OR_END_WITH_A_SPACE",
        "Formatting",
        3,
        "Objects should not start or end with a space",
        "Names with leading or trailing spaces.",
    ),
    (
        "DATECOLUMN_FORMATSTRING",
        "Formatting",
        1,
        'Provide format string for "Date" columns',
        "Date columns should use the mm/dd/yyyy format.",
    ),
    (
        "MONTHCOLUMN_FORMATSTRING",
        "Formatting",
        1,
        'Provide format string for "Month" columns',
        "Month date columns should use the MMMM yyyy format.",
    ),
    (
        "PROVIDE_FORMAT_STRING_FOR_MEASURES",
        "Formatting",
        3,
        "Provide format string for measures",
        "Visible measures should have a format string.",
    ),
    (
        "NUMERIC_COLUMN_SUMMARIZE_BY",
        "Formatting",
        3,
        "Do not summarize numeric columns",
        "Set SummarizeBy to None on visible numeric columns and use measures instead.",
    ),
    (
        "PERCENTAGE_FORMATTING",
        "Formatting",
        2,
        "Percentages should be formatted with thousands separators and 1 or 2 decimals",
        "Use #,0.0% or #,0.00% for percentages.",
    ),
    (
        "INTEGER_FORMATTING",
        "Formatting",
        2,
        "Whole numbers should be formatted with thousands separators and no decimals",
        "Number formats without a thousands separator, such as 0 or 0.00. Use #,0 for whole numbers.",
    ),
    (
        "RELATIONSHIP_COLUMNS_SHOULD_BE_OF_INTEGER_DATA_TYPE",
        "Formatting",
        1,
        "Relationship columns should be of integer data type",
        "Integer keys make the best relationships.",
    ),
    (
        "ADD_DATA_CATEGORY_FOR_COLUMNS",
        "Formatting",
        1,
        "Add data category for columns",
        "Country, city, continent, latitude and longitude columns should have a data category.",
    ),
    (
        "HIDE_FOREIGN_KEYS",
        "Formatting",
        2,
        "Hide foreign keys",
        "Columns on the many side of a relationship should be hidden.",
    ),
    (
        "MARK_PRIMARY_KEYS",
        "Formatting",
        1,
        "Mark primary keys",
        "Columns on the one side of a relationship should be marked as keys.",
    ),
    (
        "HIDE_FACT_TABLE_COLUMNS",
        "Formatting",
        2,
        "Hide fact table columns",
        "Numeric columns aggregated by measures should be hidden.",
    ),
    (
        "FIRST_LETTER_OF_OBJECTS_MUST_BE_CAPITALIZED",
        "Formatting",
        1,
        "First letter of objects must be capitalized",
        "Names should start with a capital letter.",
    ),
    (
        "MONTH_(AS_A_STRING)_MUST_BE_SORTED",
        "Formatting",
        2,
        "Month (as a string) must be sorted",
        "Text month columns need a sort-by column, or they sort alphabetically.",
    ),
]
BPA_STATS_RULES = {
    "AVOID_BI-DIRECTIONAL_RELATIONSHIPS_AGAINST_HIGH-CARDINALITY_COLUMNS",
    "REDUCE_USAGE_OF_LONG-LENGTH_COLUMNS_WITH_HIGH_CARDINALITY",
    "SPLIT_DATE_AND_TIME",
    "LARGE_TABLES_SHOULD_BE_PARTITIONED",
    "FIX_REFERENTIAL_INTEGRITY_VIOLATIONS",
}


# What a calculation group does when no item, or more than one, is selected.
_SELECTION = ("noSelectionExpression", "multipleOrEmptySelectionExpression")
# "automatic" lets the engine choose, and `trailsbi diff` counts it as both ways too.
_BOTH_WAYS = {"bothdirections", "automatic"}


def _flag(props, key, default=False):
    v = props.get(key, default)
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() == "true"


def _format_text(value):
    """A format string as it is. TMDL puts one in quotes, with those inside it doubled, only when it
    has to; other quotes belong to the format, as in "€"#,0."""
    value = str(value or "")
    whole = re.fullmatch(r'"((?:[^"]|"")*)"', value)
    return whole.group(1).replace('""', '"') if whole else value


def _ann_tmdl(o):
    return {
        c["name"]: (c.get("expr") or "").strip().strip('"') for c in o["children"] if c["kw"] == "annotation"
    }


def bpa_inventory_tmdl(def_dir: Path) -> dict:
    inv = {
        "model": {},
        "tables": [],
        "relationships": [],
        "roles": [],
        "perspectives": [],
        "dataSources": [],
        "expressions": [],
        "functions": [],
    }
    for f in sorted(def_dir.rglob("*.tmdl")):
        if f.parent.name.lower() == "cultures":
            continue
        try:
            text = read_text(f)
            if is_embedded_tmdl(text):
                continue
            roots = parse_tmdl_text(text)
        except Exception:
            continue
        for o in roots:
            kw, p = o["kw"], o["props"]
            if kw == "model":
                inv["model"] = {
                    "name": o["name"],
                    "mode": str(p.get("defaultMode") or "").lower(),
                    "dsVersion": str(p.get("defaultPowerBIDataSourceVersion") or ""),
                    "explicitOnly": _flag(p, "discourageImplicitMeasures"),
                    "desc": o.get("desc") or "",
                }
            elif kw == "table":
                parts = [c for c in o["children"] if c["kw"] == "partition"]
                is_calc = any((c.get("rest") or "").lower() == "calculated" for c in parts)
                t = {
                    "refreshPolicy": "refreshPolicy" in p,
                    "policySource": str(p.get("sourceExpression") or "") if "refreshPolicy" in p else "",
                    "polling": str(p.get("pollingExpression") or "") if "refreshPolicy" in p else "",
                    "calendars": sum(1 for c in o["children"] if c["kw"] == "calendar"),
                    "name": o["name"],
                    "hidden": _flag(p, "isHidden"),
                    "desc": o.get("desc") or "",
                    "dataCategory": str(p.get("dataCategory") or ""),
                    "ann": _ann_tmdl(o),
                    "isCalc": is_calc,
                    "calcGroup": bool(p.get("calculationGroup"))
                    or any(c["kw"] == "calculationItem" for c in o["children"]),
                    "selection": any(k in p for k in _SELECTION),
                    "noSelection": "noSelectionExpression" in p,
                    "calcItems": [],
                    "partitions": [],
                    "columns": [],
                    "measures": [],
                    "hierarchies": [],
                }
                for c in o["children"]:
                    cp = c["props"]
                    if c["kw"] == "partition":
                        t["partitions"].append(
                            {
                                "name": c["name"],
                                "type": (c.get("rest") or "").lower(),
                                "query": _partition_code(cp),
                                "desc": c.get("desc") or "",
                                "mode": str(cp.get("mode") or "").lower(),
                                "dataSource": unquote(str(cp.get("dataSource") or "")),
                            }
                        )
                    elif c["kw"] == "column":
                        expr = c.get("expr")  # "" when there is a = and nothing after it
                        t["columns"].append(
                            {
                                "name": c["name"],
                                "type": "calculated"
                                if expr is not None
                                else ("calculatedTableColumn" if is_calc else "data"),
                                "dataType": str(cp.get("dataType") or "").lower(),
                                "hidden": _flag(cp, "isHidden"),
                                "isKey": _flag(cp, "isKey"),
                                "mdx": _flag(cp, "isAvailableInMdx", True),
                                "sourceColumn": str(cp.get("sourceColumn") or "").strip('"'),
                                "expr": expr or "",
                                "summarizeBy": str(cp.get("summarizeBy") or "").lower(),
                                "formatString": _format_text(cp.get("formatString")),
                                "dataCategory": str(cp.get("dataCategory") or ""),
                                "sortBy": unquote(str(cp.get("sortByColumn") or "")),
                                "desc": c.get("desc") or "",
                                "ann": _ann_tmdl(c),
                                "defaultLabel": _flag(cp, "isDefaultLabel"),
                                "alternateOf": any(x["kw"] == "alternateOf" for x in c["children"])
                                or "alternateOf" in cp,
                            }
                        )
                    elif c["kw"] == "measure":
                        t["measures"].append(
                            {
                                "name": c["name"],
                                "expr": c.get("expr") or "",
                                "formatString": _format_text(cp.get("formatString")),
                                "fsExpr": str(cp.get("formatStringDefinition") or ""),
                                "hidden": _flag(cp, "isHidden"),
                                "desc": c.get("desc") or "",
                            }
                        )
                    elif c["kw"] == "hierarchy":
                        t["hierarchies"].append(
                            {
                                "name": c["name"],
                                "desc": c.get("desc") or "",
                                "hidden": _flag(cp, "isHidden"),
                                "levels": [
                                    {
                                        "name": lv["name"],
                                        "desc": lv.get("desc") or "",
                                        "column": unquote(str(lv["props"].get("column") or "")),
                                    }
                                    for lv in c["children"]
                                    if lv["kw"] == "level"
                                ],
                            }
                        )
                    elif c["kw"] == "calculationItem":
                        t["calcItems"].append(
                            {"name": c["name"], "expr": c.get("expr") or "", "desc": c.get("desc") or ""}
                        )
                inv["tables"].append(t)
            elif kw == "relationship":
                ft, fc = split_col_ref(str(p.get("fromColumn") or ""))
                tt, tc = split_col_ref(str(p.get("toColumn") or ""))
                inv["relationships"].append(
                    {
                        "name": o["name"],
                        "fromTable": ft,
                        "fromColumn": fc,
                        "toTable": tt,
                        "toColumn": tc,
                        "fromCard": str(p.get("fromCardinality") or "many").lower(),
                        "toCard": str(p.get("toCardinality") or "one").lower(),
                        "both": str(p.get("crossFilteringBehavior") or "").lower() in _BOTH_WAYS,
                        "secureBoth": str(p.get("securityFilteringBehavior") or "").lower()
                        == "bothdirections",
                        "active": _flag(p, "isActive", True),
                        "ann": _ann_tmdl(o),
                    }
                )
            elif kw == "role":
                inv["roles"].append(
                    {
                        "name": o["name"],
                        "desc": o.get("desc") or "",
                        "perms": [
                            {"table": c["name"], "expr": c.get("expr") or ""}
                            for c in o["children"]
                            if c["kw"] == "tablePermission"
                        ],
                    }
                )
            elif kw == "perspective":
                inv["perspectives"].append(
                    {
                        "name": o["name"],
                        "desc": o.get("desc") or "",
                        "tables": sum(
                            1
                            for c in o["children"]
                            if c["kw"] == "perspectiveTable"
                            and (c["children"] or _flag(c["props"], "includeAll"))
                        ),
                    }
                )
            elif kw == "dataSource":
                # TMDL writes the type after the name: dataSource Warehouse = structured
                kind = str(p.get("type") or o.get("expr") or "provider").strip().lower()
                inv["dataSources"].append({"name": o["name"], "type": kind})
            elif kw in ("expression", "function"):
                inv[kw + "s"].append(
                    {"name": o["name"], "expr": o.get("expr") or "", "desc": o.get("desc") or ""}
                )
    inv["tables"] = _whole_tables(inv["tables"])
    return inv


def _partition_code(props):
    """A partition's code. A query partition has a source block, with the query inside it."""
    source = props.get("source")
    return str((source if isinstance(source, str) else "") or props.get("query") or "")


def _whole_tables(tables):
    """TMDL lets several files each declare a part of the same table: one table per name."""
    out = {}
    for t in tables:
        whole = out.setdefault(t["name"].lower(), t)
        if whole is t:
            continue
        for key, value in t.items():
            if isinstance(value, (list, bool, int)):
                whole[key] = whole[key] + value if isinstance(value, list) else whole[key] or value
            elif isinstance(value, dict):
                whole[key] = {**whole[key], **value}
            else:
                whole[key] = whole[key] or value
        if whole["isCalc"]:
            for c in whole["columns"]:
                if c["type"] == "data":
                    c["type"] = "calculatedTableColumn"
    return list(out.values())


def bpa_inventory_bim(path: Path) -> dict:
    data = read_json(path) or {}
    mdl = data.get("model") or {}
    inv = {
        "model": {
            "name": mdl.get("name") or "Model",
            "mode": str(mdl.get("defaultMode") or "").lower(),
            "dsVersion": str(mdl.get("defaultPowerBIDataSourceVersion") or ""),
            "explicitOnly": _flag(mdl, "discourageImplicitMeasures"),
            "desc": as_text(mdl.get("description")) or "",
        },
        "tables": [],
        "relationships": [],
        "roles": [],
        "perspectives": [],
        "dataSources": [],
        "expressions": [],
        "functions": [],
    }

    def ann(o):
        return {a.get("name", ""): str(a.get("value", "")) for a in (o.get("annotations") or [])}

    for t in mdl.get("tables") or []:
        if is_embedded_bim_table(t):
            continue
        parts = t.get("partitions") or []
        is_calc = any((p.get("source") or {}).get("type") == "calculated" for p in parts)
        cg = t.get("calculationGroup")
        tt = {
            "name": t.get("name", ""),
            "hidden": bool(t.get("isHidden")),
            "desc": as_text(t.get("description")) or "",
            "dataCategory": t.get("dataCategory") or "",
            "ann": ann(t),
            "isCalc": is_calc,
            "refreshPolicy": bool(t.get("refreshPolicy")),
            "policySource": as_text((t.get("refreshPolicy") or {}).get("sourceExpression")) or "",
            "polling": as_text((t.get("refreshPolicy") or {}).get("pollingExpression")) or "",
            "calendars": len(t.get("calendars") or []),
            "calcGroup": bool(cg),
            "selection": any(k in (cg or {}) for k in _SELECTION),
            "noSelection": "noSelectionExpression" in (cg or {}),
            "calcItems": [
                {
                    "name": ci.get("name", ""),
                    "expr": as_text(ci.get("expression")) or "",
                    "desc": as_text(ci.get("description")) or "",
                }
                for ci in (cg or {}).get("calculationItems") or []
            ],
            "partitions": [
                {
                    "name": p.get("name", ""),
                    "desc": as_text(p.get("description")) or "",
                    # a source with a query is a query partition, whether it says so or not
                    "type": (
                        (p.get("source") or {}).get("type")
                        or ("query" if (p.get("source") or {}).get("query") else "")
                    ).lower(),
                    "query": as_text(
                        (p.get("source") or {}).get("expression") or (p.get("source") or {}).get("query")
                    )
                    or "",
                    "mode": str(p.get("mode") or "").lower(),
                    "dataSource": (p.get("source") or {}).get("dataSource") or "",
                }
                for p in parts
            ],
            "columns": [],
            "measures": [],
            "hierarchies": [],
        }
        for c in t.get("columns") or []:
            expr = as_text(c.get("expression")) or ""
            ctype = c.get("type") or (
                "calculated" if expr else ("calculatedTableColumn" if is_calc else "data")
            )
            if ctype == "rowNumber":
                continue
            tt["columns"].append(
                {
                    "name": c.get("name", ""),
                    "type": ctype,
                    "dataType": str(c.get("dataType") or "").lower(),
                    "hidden": bool(c.get("isHidden")),
                    "isKey": bool(c.get("isKey")),
                    "mdx": c.get("isAvailableInMdx", True) is not False,
                    "sourceColumn": c.get("sourceColumn") or "",
                    "expr": expr,
                    "summarizeBy": str(c.get("summarizeBy") or "").lower(),
                    "formatString": c.get("formatString") or "",
                    "dataCategory": c.get("dataCategory") or "",
                    "sortBy": c.get("sortByColumn") or "",
                    "desc": as_text(c.get("description")) or "",
                    "ann": ann(c),
                    "alternateOf": bool(c.get("alternateOf")),
                    "defaultLabel": bool(c.get("isDefaultLabel")),
                }
            )
        for m in t.get("measures") or []:
            tt["measures"].append(
                {
                    "name": m.get("name", ""),
                    "expr": as_text(m.get("expression")) or "",
                    "formatString": m.get("formatString") or "",
                    "fsExpr": as_text((m.get("formatStringDefinition") or {}).get("expression")) or "",
                    "hidden": bool(m.get("isHidden")),
                    "desc": as_text(m.get("description")) or "",
                }
            )
        for h in t.get("hierarchies") or []:
            tt["hierarchies"].append(
                {
                    "name": h.get("name", ""),
                    "desc": as_text(h.get("description")) or "",
                    "hidden": bool(h.get("isHidden")),
                    "levels": [
                        {
                            "name": lv.get("name", ""),
                            "column": lv.get("column", ""),
                            "desc": as_text(lv.get("description")) or "",
                        }
                        for lv in h.get("levels") or []
                    ],
                }
            )
        inv["tables"].append(tt)
    for r in mdl.get("relationships") or []:
        inv["relationships"].append(
            {
                "name": r.get("name", ""),
                "fromTable": r.get("fromTable", ""),
                "fromColumn": r.get("fromColumn", ""),
                "toTable": r.get("toTable", ""),
                "toColumn": r.get("toColumn", ""),
                "fromCard": str(r.get("fromCardinality") or "many").lower(),
                "toCard": str(r.get("toCardinality") or "one").lower(),
                "both": str(r.get("crossFilteringBehavior") or "").lower() in _BOTH_WAYS,
                "secureBoth": str(r.get("securityFilteringBehavior") or "").lower() == "bothdirections",
                "active": r.get("isActive", True) is not False,
                "ann": ann(r),
            }
        )
    for ro in mdl.get("roles") or []:
        inv["roles"].append(
            {
                "name": ro.get("name", ""),
                "desc": as_text(ro.get("description")) or "",
                "perms": [
                    {"table": tp.get("name", ""), "expr": as_text(tp.get("filterExpression")) or ""}
                    for tp in ro.get("tablePermissions") or []
                ],
            }
        )
    for pe in mdl.get("perspectives") or []:
        inv["perspectives"].append(
            {
                "name": pe.get("name", ""),
                "desc": as_text(pe.get("description")) or "",
                "tables": sum(
                    1
                    for t in pe.get("tables") or []
                    if any(t.get(k) for k in ("includeAll", "columns", "measures", "hierarchies"))
                ),
            }
        )
    for ds in mdl.get("dataSources") or []:
        inv["dataSources"].append(
            {"name": ds.get("name", ""), "type": str(ds.get("type") or "provider").lower()}
        )
    for key in ("expressions", "functions"):
        for ex in mdl.get(key) or []:
            inv[key].append(
                {
                    "name": ex.get("name", ""),
                    "expr": as_text(ex.get("expression")) or "",
                    "desc": as_text(ex.get("description")) or "",
                }
            )
    return inv


TI_FUNCS = {
    "closingbalancemonth",
    "closingbalancequarter",
    "closingbalanceweek",
    "closingbalanceyear",
    "dateadd",
    "datesbetween",
    "datesinperiod",
    "datesmtd",
    "datesqtd",
    "dateswtd",
    "datesytd",
    "endofmonth",
    "endofquarter",
    "endofweek",
    "endofyear",
    "firstdate",
    "firstnonblank",
    "firstnonblankvalue",
    "lastdate",
    "lastnonblank",
    "lastnonblankvalue",
    "nextday",
    "nextmonth",
    "nextquarter",
    "nextweek",
    "nextyear",
    "openingbalancemonth",
    "openingbalancequarter",
    "openingbalanceweek",
    "openingbalanceyear",
    "parallelperiod",
    "previousday",
    "previousmonth",
    "previousquarter",
    "previousweek",
    "previousyear",
    "sameperiodlastyear",
    "startofmonth",
    "startofquarter",
    "startofweek",
    "startofyear",
    "totalmtd",
    "totalqtd",
    "totalwtd",
    "totalytd",
}
# What tells a role who is signed in.
_WHO = {"username", "userprincipalname", "customdata", "userobjectid"}
_AGGREGATE = [
    "count",
    "countblank",
    "sum",
    "average",
    "values",
    "distinct",
    "distinctcount",
    "min",
    "max",
    "counta",
    "averagea",
    "maxa",
    "mina",
]
# Functions that give one value, not rows.
_ONE_VALUE = {"calendar", "min", "max", "minx", "maxx", "mina", "maxa", "calculate", "countrows", "sumx"}
_ONE_VALUE |= {"sum", "count", "average", "lookupvalue", "firstdate", "lastdate", "related", "coalesce"}
# Functions that name the columns they make in a string.
_MAKE_COLUMNS = {"addcolumns", "selectcolumns", "summarize", "summarizecolumns", "groupby", "row"}
_MAKE_COLUMNS |= {"datatable", "substitutewithindex"}
_TEXT_FUNCS = [
    "right",
    "left",
    "mid",
    "upper",
    "lower",
    "find",
    "search",
    "containsstring",
    "containsstringexact",
]
_MONTHS = [
    ("jan", "january"),
    ("feb", "february"),
    ("mar", "march"),
    ("apr", "april"),
    ("may",),
    ("jun", "june"),
]
_PQ_STEPS = {
    "Table.Combine",
    "Table.Join",
    "Table.NestedJoin",
    "Table.AddColumn",
    "Table.Group",
    "Table.Sort",
    "Table.Pivot",
    "Table.Unpivot",
    "Table.UnpivotOtherColumns",
    "Table.Distinct",
    "Value.NativeQuery",
    "OleDb.Query",
    "Odbc.Query",
}
_DATE_WORD = re.compile(r"(?:dim|tbl)?(?:date|calendar)s?(?:table|dim|key)?")


def _refs(expr):
    """Qualified (table, name) and unqualified names referenced by a DAX expression."""
    return dax_code.refs(dax_code.tokens(expr))


def _key(table, name):
    """DAX doesn't tell upper from lower case in names."""
    return table.lower(), name.lower()


def words_of(name):
    """The words in a name, in lower case: DimDate, dim_date and "Dim Date" are the same two."""
    return [w.lower() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+", name)]


_NOT_DATES = ("update", "updates", "candidate", "candidates", "mandate", "mandates", "validate")
_PLACES = {"country", "countries", "continent", "continents", "city", "cities"}
# Power BI's named formats that the number rules are about.
_NAMED_FORMATS = {"percent": "0.00%", "general number": "0", "fixed": "0.00", "standard": "#,0.00"}


def _shape(fs):
    """A format string without the text in it: 0.0"%" shows a percent sign but is no percentage. #,##0 is
    #,0."""
    fs = _NAMED_FORMATS.get(fs.strip().lower(), fs)
    return re.sub(r'"[^"]*"|\\.', "¤", fs).replace("#,##0", "#,0")


def polled(table):
    """The names of the columns that detect data changes (incremental refresh) reads."""
    asked = {x.strip().lower() for x in re.findall(r"\[([^\[\]]+)\]", table.get("polling") or "")}
    return [c["name"] for c in table["columns"] if {c["name"].lower(), c["sourceColumn"].lower()} & asked]


def _number(ann, key):
    """A statistic saved as an annotation. The scripts Microsoft links write a number or Yes and No."""
    value = str(ann.get(key) or "").strip().lower()
    if value in ("yes", "true"):
        return 1
    try:
        return int(float(value or 0))
    except (ValueError, OverflowError):
        return 0


def is_date_key(column):
    """Whether a column can be what marks a date table: Desktop sometimes leaves out the data type of a
    column that DAX makes, so a key without one counts."""
    return column["isKey"] and column["dataType"] in ("datetime", "")


def has_date_table(tables):
    """Whether the model has a marked date table, or a calendar for calendar-based time intelligence."""
    return any(
        t.get("calendars")
        or (t["dataCategory"].lower() == "time" and any(is_date_key(c) for c in t["columns"]))
        for t in tables
    )


def _asks_a_database(toks, i):
    """Whether the token is in an option of a function that connects to a database."""
    depth = 0
    for j in range(i - 1, 0, -1):
        depth += (toks[j][1] in (")", "]", "}")) - (toks[j][1] in ("(", "[", "{"))
        if depth < 0 and toks[j][1] == "(":
            function = toks[j - 1][1]
            return "." in function and not function.startswith(("Web.", "OData."))
    return False


def _pq_steps(code, queries, seen=()):
    """{costly step: the query it is in, "" for the code itself}, in the code and in the queries it uses."""
    toks = m_tokens(code)
    out, used = {}, []
    own = {a[1] for a, b in zip(toks, toks[1:]) if b[1] == "="}  # its steps can have a query's name
    for i, (kind, text, _a, _b) in enumerate(toks):
        after = [t[1] for t in toks[i + 1 : i + 3]]
        if kind == "id" and text in _PQ_STEPS and after[:1] == ["("]:
            out.setdefault(text, "")
        elif kind == "id" and text == "Query" and after[:1] == ["="] and toks[i + 2 : i + 3]:
            what = toks[i + 2]
            # Sql.Database(..., [Query = sql]), not the query string of Web.Contents
            named = what[0] in ("id", "qid") and _asks_a_database(toks, i)
            if named or (what[0] == "str" and what[1].strip()):
                out.setdefault("a native query", "")
        elif kind in ("id", "qid") and text in queries and text not in own and text not in seen:
            used.append(text)
    for name in dict.fromkeys(used):
        for step, where in _pq_steps(queries[name], queries, (*seen, *used)).items():
            out.setdefault(step, where or name)
    return out


_AUTO_DATE_IN_TEXT = re.compile(r"(?:LocalDateTable_|DateTableTemplate_)")
# Power BI generates these tables and you cannot edit them, so Microsoft's rules
# leave them out - except the one that tells you to turn the feature off.
BPA_AUTO_DATE_RULES = {"REMOVE_AUTO-DATE_TABLE"}


def _on_auto_date(kind, name, table):
    """True when a finding is about a generated date table rather than your model."""
    if table:
        return is_auto_table(table)
    if kind in ("table", "partition"):
        return is_auto_table(name)
    if kind == "relationship":
        return bool(_AUTO_DATE_IN_TEXT.search(name))
    return False


def bpa_evaluate(inv: dict, report_dax=()) -> tuple:
    """Runs every rule. Returns {rule_id: [finding, ...]} and the set of rules that could not run.

    `report_dax` has the expressions of the measures that reports add: they use the model too.
    """
    out = defaultdict(list)
    skipped = set()
    # Generated date tables are left out of every rule, including the counts the
    # model-wide rules add up; the auto-date rule below reads them separately.
    auto_tables = [t for t in inv["tables"] if is_auto_table(t["name"])]
    T = [t for t in inv["tables"] if not is_auto_table(t["name"])]
    rels = [
        r for r in inv["relationships"] if not (is_auto_table(r["fromTable"]) or is_auto_table(r["toTable"]))
    ]
    active = [r for r in rels if r["active"]]
    # Names are looked up in lower case: DAX takes [total sales] for [Total Sales].
    cols_by_table = {t["name"].lower(): {c["name"].lower(): c for c in t["columns"]} for t in T}
    measures = {m["name"].lower(): m for t in T for m in t["measures"]}
    functions = {f["name"].lower(): f["expr"] for f in inv.get("functions", ())}
    all_cols = [(t, c) for t in T for c in t["columns"]]
    all_meas = [(t, m) for t in T for m in t["measures"]]
    rls = defaultdict(list)  # table -> RLS expressions
    for ro in inv["roles"]:
        for pm in ro["perms"]:
            if pm["expr"]:
                rls[pm["table"]].append(pm["expr"])
    rel_cols = set()
    for r in rels:
        rel_cols.add(_key(r["fromTable"], r["fromColumn"]))
        rel_cols.add(_key(r["toTable"], r["toColumn"]))
    sort_targets = {_key(t["name"], c["sortBy"]) for t, c in all_cols if c["sortBy"]}
    hier_cols = {_key(t["name"], lv["column"]) for t in T for h in t["hierarchies"] for lv in h["levels"]}
    # What Excel and the engine need a column's hierarchy for, besides sorting: levels, variations, calendars
    needs_mdx = hier_cols | {_key(*x) for x in inv.get("mdxColumns", ())}

    def modes(t):
        """The storage modes of a table's partitions."""
        default = inv["model"].get("mode") or "import"
        return {
            p["mode"] or ("directlake" if p["type"] == "entity" else default) for p in t["partitions"]
        } - {"default"} or {default}

    def imported(t):
        return bool(modes(t) & {"import", "dual"})

    any_stats = (
        any(
            (
                "Vertipaq_Cardinality" in c["ann"]
                or "LongLengthRowCount" in c["ann"]
                or "DateTimeWithHourMinSec" in c["ann"]
            )
            for t, c in all_cols
        )
        or any("Vertipaq_RowCount" in t["ann"] for t in T)
        or any("Vertipaq_RIViolationInvalidRows" in r["ann"] for r in rels)
    )
    if not any_stats:
        skipped |= BPA_STATS_RULES

    def add(rule, kind, name, table="", note=""):
        if rule not in BPA_AUTO_DATE_RULES and _on_auto_date(kind, name, table):
            return
        out[rule].append({"kind": kind, "name": name, "table": table, "note": note})

    def rel_label(r):
        return f"{r['fromTable']}[{r['fromColumn']}] → {r['toTable']}[{r['toColumn']}]"

    for t in auto_tables:  # the one rule that is about them
        if t["isCalc"]:
            add("REMOVE_AUTO-DATE_TABLE", "table", t["name"])

    # DAX expressions to scan, with what owns them
    dax_objs = (
        [("measure", t["name"], m["name"], m["expr"]) for t, m in all_meas]
        + [("column", t["name"], c["name"], c["expr"]) for t, c in all_cols if c["type"] == "calculated"]
        + [("calculationItem", t["name"], ci["name"], ci["expr"]) for t in T for ci in t["calcItems"]]
        + [
            ("tablePermission", pm["table"], ro["name"], pm["expr"])
            for ro in inv["roles"]
            for pm in ro["perms"]
        ]
        + [
            ("table", t["name"], t["name"], p["query"])
            for t in T
            for p in t["partitions"]
            if p["type"] == "calculated"
        ]
    )
    # Functions, detail rows, dynamic format strings, KPIs
    more_dax = [("function", "", f["name"], f["expr"]) for f in inv.get("functions", ())]
    more_dax += [o for o in inv.get("otherDax", ()) if o[0] != "function"]
    code = {}  # the tokens of each expression

    def toks_of(expr):
        if expr not in code:
            code[expr] = dax_code.tokens(expr)
        return code[expr]

    def reached(expr, through_measures=True):
        """The functions an expression calls, also through the DAX functions and measures it uses."""
        todo, seen, out = [expr], {expr}, set()
        while todo:
            toks = toks_of(todo.pop())
            called = dax_code.called(toks)
            out |= called
            qual, bare = dax_code.refs(toks)
            named = [nm.lower() for tb, nm in qual if nm.lower() not in cols_by_table.get(tb.lower(), {})]
            named += [nm.lower() for nm in bare]
            more = [functions[f] for f in called & functions.keys()]
            if through_measures:
                more += [measures[nm]["expr"] for nm in named if nm in measures]
            todo += [e for e in more if e not in seen]
            seen.update(more)
        return out

    def with_functions():
        """Every DAX expression, those of functions and of report measures too."""
        return [o[3] for o in dax_objs + more_dax] + list(functions.values()) + list(report_dax)

    ref_cols, ref_meas = set(), set()
    # A measure's own KPI is no use of it: usedMeasures knows that, and has what the rest of more_dax uses
    for expr in [o[3] for o in dax_objs] + list(functions.values()) + list(report_dax):
        qual, bare = dax_code.refs(toks_of(expr))
        for tb, nm in qual:
            if nm.lower() in cols_by_table.get(tb.lower(), {}):
                ref_cols.add(_key(tb, nm))
            elif nm.lower() in measures:
                ref_meas.add(nm.lower())
        for nm in bare:
            if nm.lower() in measures:
                ref_meas.add(nm.lower())
                continue  # a column of the same name is in usedColumns when it is meant
            for tb, cs in cols_by_table.items():
                if nm.lower() in cs:
                    ref_cols.add((tb, nm.lower()))
    # Every other place that refers to a field: KPIs, detail rows, functions and so on.
    ref_cols |= {_key(*x) for x in inv.get("usedColumns", ())}
    ref_meas |= {x.lower() for x in inv.get("usedMeasures", ())}
    dq = any("directquery" in modes(t) for t in T)

    def filtered_from(table):
        """The tables that security on a table reaches through active relationships, with the
        relationships it goes through. From the one side to the many side, unless security is both ways."""
        out, todo, through = {table}, [table], []
        while todo:
            x = todo.pop()
            for r in active:
                ends = [(r["toTable"], r["fromTable"])]
                if r.get("secureBoth") or (r["fromCard"] == "one" and r["toCard"] == "one"):
                    ends.append((r["fromTable"], r["toTable"]))
                for a, b in ends:
                    if a == x:
                        through.append(r)
                        if b not in out:
                            out.add(b)
                            todo.append(b)
        return out, through

    def many_to_many(r):
        return r["fromCard"] == "many" and r["toCard"] == "many"

    def one_to_one(r):
        return r["fromCard"] == "one" and r["toCard"] == "one"

    # ---------------- Performance ----------------
    for t, c in all_cols:
        if c["dataType"] == "double":
            add("AVOID_FLOATING_POINT_DATA_TYPES", "column", c["name"], t["name"])
        key = _key(t["name"], c["name"])
        if (
            c["mdx"]
            and (c["hidden"] or t["hidden"])
            and imported(t)  # only imported columns get a hierarchy built at refresh
            and key not in sort_targets
            and key not in needs_mdx
            and not c["sortBy"]
        ):
            # DAX that filters or groups by the column can use its hierarchy: worth knowing first
            note = "used in DAX" if key in ref_cols else ""
            add("ISAVAILABLEINMDX_FALSE_NONATTRIBUTE_COLUMNS", "column", c["name"], t["name"], note)
        card = _number(c["ann"], "Vertipaq_Cardinality")
        if card > 100000 and any(
            r["both"]
            and not one_to_one(r)  # can't be anything but both ways
            and key in (_key(r["fromTable"], r["fromColumn"]), _key(r["toTable"], r["toColumn"]))
            for r in active
        ):
            add(
                "AVOID_BI-DIRECTIONAL_RELATIONSHIPS_AGAINST_HIGH-CARDINALITY_COLUMNS",
                "column",
                c["name"],
                t["name"],
                f"{card:,} distinct values",
            )
        long = _number(c["ann"], "LongLengthRowCount")
        if long > 500000 and imported(t):
            add(
                "REDUCE_USAGE_OF_LONG-LENGTH_COLUMNS_WITH_HIGH_CARDINALITY",
                "column",
                c["name"],
                t["name"],
                f"{long:,} long values",
            )
        if _number(c["ann"], "DateTimeWithHourMinSec") > 0:
            add("SPLIT_DATE_AND_TIME", "column", c["name"], t["name"])
        if c["type"] == "calculated" and "related" in reached(c["expr"], False):
            add(
                "REDUCE_USAGE_OF_CALCULATED_COLUMNS_THAT_USE_THE_RELATED_FUNCTION",
                "column",
                c["name"],
                t["name"],
            )
    queries = {e["name"]: e["expr"] for e in inv["expressions"]}

    def copies_data(t):
        """Whether a calculated table holds the model's data again. Field parameters, date tables and
        tables of typed-in values don't."""
        whole = [p["query"] for p in t["partitions"] if p["type"] == "calculated"]
        called = set().union(*(reached(e, False) for e in whole))
        dates = called & {"calendar", "calendarauto"}
        # NAMEOF only names a field, and a date table may ask for the first and last date
        skip = {"nameof"} | (_ONE_VALUE if dates else set())
        for expr in whole + [functions[f] for f in called & functions.keys()]:
            qual, bare, named = dax_refs(" ".join(dax_code.without(toks_of(expr), skip)))
            if any(x.lower() in cols_by_table for x in [tb for tb, _nm in qual] + named):
                return True
            if not dates and any(nm.lower() in measures for nm in bare):
                return True
        return False

    def on_columns(expr):
        """The text functions a role filter applies to a column, not just to who is signed in."""
        toks = toks_of(expr)
        made = dax_code.variables(toks)

        def reads_field(some, seen=()):
            for x in some:
                low = x.lower()
                if x[0] == "[":
                    return True
                if low in made and low not in seen and reads_field(made[low], (*seen, low)):
                    return True
            return False

        return {
            f.upper()
            for f in _TEXT_FUNCS
            for args in dax_code.calls_of(toks, f)
            if any(reads_field(a) for a in args)
        }

    for t in T:
        tn = t["name"]
        if (
            _number(t["ann"], "Vertipaq_RowCount") > 25000000
            and len(t["partitions"]) == 1
            and not t.get("refreshPolicy")  # the service makes the partitions
            and not t["isCalc"]
            and imported(t)
        ):
            add("LARGE_TABLES_SHOULD_BE_PARTITIONED", "table", tn)
        if any(r["fromTable"] == tn for r in active) and any(r["toTable"] == tn for r in active):
            add("SNOWFLAKE_SCHEMA_ARCHITECTURE", "table", tn)
        if any(_DATE_WORD.fullmatch(w) for w in words_of(tn)) and not has_date_table([t]):
            add("DATE/CALENDAR_TABLES_SHOULD_BE_MARKED_AS_A_DATE_TABLE", "table", tn)
        by_role = []
        for ro in inv["roles"]:
            found = sorted({f for pm in ro["perms"] if pm["table"] == tn for f in on_columns(pm["expr"])})
            if found:
                by_role.append(f"role {ro['name']}: {', '.join(found)}")
        if by_role:
            add("LIMIT_ROW_LEVEL_SECURITY_(RLS)_LOGIC", "table", tn, note=" · ".join(by_role))
        code_of = [("partition", p["name"], tn, p["query"]) for p in t["partitions"] if p["type"] == "m"]
        if not code_of and t.get("policySource"):  # after a refresh, only the policy has the query
            code_of = [("table", tn, "", t["policySource"])]
        for kind, name, table, text in code_of:
            steps = _pq_steps(text, queries)
            if steps:
                note = ", ".join(x + (f" (in {where})" if where else "") for x, where in steps.items())
                add("MINIMIZE_POWER_QUERY_TRANSFORMATIONS", kind, name, table, note)
        for p in t["partitions"]:
            if p["type"] == "query" and any(
                d["name"] == p["dataSource"] and d["type"] == "structured" for d in inv["dataSources"]
            ):
                add("AVOID_STRUCTURED_DATA_SOURCES_WITH_PROVIDER_PARTITIONS", "partition", p["name"], tn)
        # Only filters that depend on who is signed in, and what they reach
        dynamic = [e for e in rls.get(tn, ()) if reached(e) & _WHO]
        if dynamic and any(
            many_to_many(r) and (r in filtered_from(tn)[1] or tn in (r["fromTable"], r["toTable"]))
            for r in active
        ):
            add(
                "AVOID_USING_MANY-TO-MANY_RELATIONSHIPS_ON_TABLES_USED_FOR_DYNAMIC_ROW_LEVEL_SECURITY",
                "table",
                tn,
            )
        numeric = {
            w
            for c in t["columns"]
            if c["dataType"] in ("int64", "decimal", "double")
            for w in words_of(c["name"])
        }
        if all(numeric.intersection(mo) for mo in _MONTHS):
            add("UNPIVOT_PIVOTED_(MONTH)_DATA", "table", tn)
        if t["isCalc"] and copies_data(t):
            add("REDUCE_USAGE_OF_CALCULATED_TABLES", "table", tn)
    if not has_date_table(T):
        add("MODEL_SHOULD_HAVE_A_DATE_TABLE", "model", inv["model"].get("name") or "Model")
    if rels:
        heavy = sum(1 for r in rels if r["both"] or many_to_many(r))
        if heavy / max(len(rels), 1) > 0.3:
            add(
                "AVOID_EXCESSIVE_BI-DIRECTIONAL_OR_MANY-TO-MANY_RELATIONSHIPS",
                "model",
                inv["model"].get("name") or "Model",
                note=f"{heavy} of {len(rels)} relationships",
            )
    if (
        # Hybrid tables, with imported partitions too, can't have aggregations
        any(modes(t) == {"directquery"} for t in T)
        and not any(c["alternateOf"] for t, c in all_cols)
        and inv["model"].get("dsVersion", "").lower() == "powerbi_v3"
    ):
        add("MODEL_USING_DIRECT_QUERY_AND_NO_AGGREGATIONS", "model", inv["model"].get("name") or "Model")
    for r in rels:
        m2m = many_to_many(r)
        if m2m and r["both"] and r["active"]:
            add("MANY-TO-MANY_RELATIONSHIPS_SHOULD_BE_SINGLE-DIRECTION", "relationship", rel_label(r))
        if m2m or r["both"]:
            add(
                "CHECK_IF_BI-DIRECTIONAL_AND_MANY-TO-MANY_RELATIONSHIPS_ARE_VALID",
                "relationship",
                rel_label(r),
                note=("many-to-many" if m2m else "")
                + (" · " if m2m and r["both"] else "")
                + ("both directions" if r["both"] else ""),
            )
        broken = _number(r["ann"], "Vertipaq_RIViolationInvalidRows")
        if broken > 0:
            add(
                "FIX_REFERENTIAL_INTEGRITY_VIOLATIONS",
                "relationship",
                rel_label(r),
                note=f"{broken:,} row{'s' * (broken != 1)}",
            )
    related = defaultdict(set)  # table -> tables it points at
    for r in active:
        related[r["fromTable"]].add(r["toTable"])
    for t, c in all_cols:
        if _key(t["name"], c["name"]) in rel_cols:
            continue
        low = c["name"].lower()
        also = [o for o in sorted(related.get(t["name"], ())) if low in cols_by_table.get(o.lower(), {})]
        if also:
            add(
                "REMOVE_REDUNDANT_COLUMNS_IN_RELATED_TABLES",
                "column",
                c["name"],
                t["name"],
                "also in " + ", ".join(also),
            )
    for kind, tname, name, expr in dax_objs:
        if dq and kind in ("measure", "calculationItem") and reached(expr, False) & TI_FUNCS:
            add("MEASURES_USING_TIME_INTELLIGENCE_AND_MODEL_IS_USING_DIRECT_QUERY", kind, name, tname)
    calc_cols = sum(1 for t, c in all_cols if c["type"] == "calculated")
    if calc_cols > 5:
        add(
            "REDUCE_NUMBER_OF_CALCULATED_COLUMNS",
            "model",
            inv["model"].get("name") or "Model",
            note=f"{calc_cols} calculated columns",
        )
    for ro in inv["roles"]:
        for pm in ro["perms"]:
            if reached(pm["expr"]) & _WHO:
                add(
                    "CHECK_IF_DYNAMIC_ROW_LEVEL_SECURITY_(RLS)_IS_NECESSARY",
                    "tablePermission",
                    pm["table"],
                    note="role " + ro["name"],
                )

    # ---------------- DAX Expressions ----------------
    col_names = {n for cs in cols_by_table.values() for n in cs}
    seen_defs = defaultdict(list)
    for t, m in all_meas:
        same = dax_code.same_code(m["expr"])
        if same:
            seen_defs[same].append((t["name"], m["name"]))

    def made_by(expr, toks):
        """The names of columns that the expression itself makes, in lower case."""
        called, said = reached(expr, False), []
        if called & _MAKE_COLUMNS:
            for code in [expr] + [functions[f] for f in called & functions.keys()]:
                dax_clean(code, said)
        out = {s.lower() for s in said} | {s.lower().rpartition("[")[2].rstrip("]") for s in said}
        if called & {"calendar", "calendarauto"}:
            out.add("date")
        if "{" in toks or "generateseries" in called:
            out |= {"value", *(f"value{i}" for i in range(1, 20))}
        return out

    def filters_table(toks):
        """The first field in the condition of each filter that is FILTER over a whole table; None for
        SELECTEDMEASURE()."""
        made = dax_code.variables(toks)
        for a in dax_code.filter_arguments(toks):
            if a[:1] and a[0].lower() == "filter" and dax_code.closing(a, 1) == len(a) - 1:
                args = dax_code.arguments(a[2:-1])
                table = dax_code.bare(args[0]) if len(args) == 2 else []
                if len(table) != 1 or table[0].lower() in made:
                    continue
                table = dax_code.name(table[0]).lower()
                condition = args[1]
                while condition and condition[0].upper() in ("(", "NOT"):
                    condition = condition[1:]
                found = dax_code.field(condition)
                # EARLIER needs the row that FILTER gives it
                earlier = dax_code.called(args[1]) & {"earlier", "earliest"}
                selected = condition[:1] and condition[0].lower() == "selectedmeasure"
                if table in cols_by_table and (found or selected) and not earlier:
                    yield table, found

    logs = dict.fromkeys(
        o[:3] for o in dax_objs + more_dax if "evaluateandlog" in dax_code.called(toks_of(o[3]))
    )
    for kind, tname, name in logs:
        add("EVALUATEANDLOG_SHOULD_NOT_BE_USED_IN_PRODUCTION_MODELS", kind, name, tname)
    for kind, tname, name, expr in dax_objs:
        toks = toks_of(expr)
        if not toks:
            continue
        called = dax_code.called(toks)
        if kind in ("measure", "column", "table"):
            unused = dax_code.unused_variables(toks)
            if unused:
                add("UNUSED_DAX_VARIABLES", kind, name, tname, ", ".join(dict.fromkeys(unused)))
        if kind == "table":
            continue
        if kind == "tablePermission":  # a role's filter is on one table: [Region] can only be its column
            continue
        qual, bare = dax_code.refs(toks)
        if kind != "column":
            made = made_by(expr, toks)
            loose = {b for b in bare if b.lower() in col_names and b.lower() not in made | measures.keys()}
            if loose:
                note = ", ".join(sorted("[" + b + "]" for b in loose))
                add("DAX_COLUMNS_FULLY_QUALIFIED", kind, name, tname, note)
        with_table = {
            f"{tb}[{nm}]"
            for tb, nm in qual
            if nm.lower() in measures and nm.lower() not in cols_by_table.get(tb.lower(), {})
        }
        if with_table:
            add("DAX_MEASURES_UNQUALIFIED", kind, name, tname, ", ".join(sorted(with_table)))
        filters = dax_code.filter_arguments(toks)
        if kind != "column" and any(a[:1] and a[0].lower() == "intersect" for a in filters):
            add("USE_THE_TREATAS_FUNCTION_INSTEAD_OF_INTERSECT", kind, name, tname)
        if dax_code.divides(toks):
            add("USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", kind, name, tname)
        by_column = by_measure = False
        for table, found in filters_table(toks):
            if not found:
                by_measure = True
                continue
            tb, nm = found
            if nm.lower() in cols_by_table.get(tb.lower() or table, {}):
                by_column = True
            elif nm.lower() in measures:
                by_measure = True
        if by_column:
            add("FILTER_COLUMN_VALUES", kind, name, tname)
        if by_measure:
            add("FILTER_MEASURE_VALUES_BY_COLUMNS", kind, name, tname)
        if dax_code.adds_number_to_ratio(toks):
            add("AVOID_USING_'1-(X/Y)'_SYNTAX", kind, name, tname)
        errors = sorted(f.upper() for f in called & {"iferror", "iserror"})
        if errors:
            add("AVOID_USING_THE_IFERROR_FUNCTION", kind, name, tname, ", ".join(errors))
        if kind == "measure":
            same = seen_defs[dax_code.same_code(expr)]
            if len(same) > 1:
                others = [n for tb, n in same if (tb, n) != (tname, name)]
                add("AVOID_DUPLICATE_MEASURES", kind, name, tname, "same as " + ", ".join(others))
            only = dax_code.bare(toks)
            if only[0].lower() == "calculate" and dax_code.closing(only, 1) == len(only) - 1:
                args = dax_code.arguments(only[2:-1])
                only = dax_code.bare(args[0]) if len(args) == 1 else []
            found = dax_code.field(only)
            if found and len(only) == (2 if found[0] else 1):
                tb, nm = found
                if nm.lower() in measures and nm.lower() not in cols_by_table.get(tb.lower(), {}):
                    add(
                        "MEASURES_SHOULD_NOT_BE_DIRECT_REFERENCES_OF_OTHER_MEASURES",
                        kind,
                        name,
                        tname,
                        "shows " + measures[nm.lower()]["name"],
                    )

    # The pairs of columns that USERELATIONSHIP and CROSSFILTER are given
    def pairs(expressions, *functions):
        out = set()
        for expr in expressions:
            for args in dax_code.calls_of(toks_of(expr), *functions):
                ends = [dax_code.field(a) for a in args[:2]]
                if len(ends) == 2 and all(ends):
                    out.add(frozenset(_key(*e) for e in ends))
        return out

    activated = pairs(with_functions(), "userelationship")
    # Calculated columns and tables are made at refresh, when no role applies
    at_refresh = {o[3] for o in dax_objs if o[0] in ("column", "table")}
    changed = pairs((e for e in with_functions() if e not in at_refresh), "userelationship", "crossfilter")

    def ends_of(r):
        return frozenset((_key(r["fromTable"], r["fromColumn"]), _key(r["toTable"], r["toColumn"])))

    for r in rels:
        if not r["active"] and ends_of(r) not in activated:
            add("INACTIVE_RELATIONSHIPS_THAT_ARE_NEVER_ACTIVATED", "relationship", rel_label(r))

    # ---------------- Error Prevention ----------------
    for t, c in all_cols:
        if c["type"] == "data" and not c["sourceColumn"].strip() and not t["calcGroup"]:
            add("DATA_COLUMNS_MUST_HAVE_A_SOURCE_COLUMN", "column", c["name"], t["name"])
        if c["type"] == "calculated" and not toks_of(c["expr"]):
            add("EXPRESSION_RELIANT_OBJECTS_MUST_HAVE_AN_EXPRESSION", "column", c["name"], t["name"])
        key = _key(t["name"], c["name"])
        if not c["mdx"] and (key in sort_targets or key in needs_mdx or c["sortBy"]):
            add("SET_ISAVAILABLEINMDX_TO_TRUE_ON_NECESSARY_COLUMNS", "column", c["name"], t["name"])
    for t, m in all_meas:
        if not toks_of(m["expr"]):
            add("EXPRESSION_RELIANT_OBJECTS_MUST_HAVE_AN_EXPRESSION", "measure", m["name"], t["name"])
    for t in T:
        for ci in t["calcItems"]:
            if not toks_of(ci["expr"]):
                add(
                    "EXPRESSION_RELIANT_OBJECTS_MUST_HAVE_AN_EXPRESSION",
                    "calculationItem",
                    ci["name"],
                    t["name"],
                )
    # DAX can't change a relationship to a table that security filters, on the table itself or on one
    # whose filter reaches it. The side that filters is the one side.
    constrained = defaultdict(set)  # table -> the tables with a role filter that reaches it
    for tn in rls:
        for x in filtered_from(tn)[0]:
            constrained[x].add(tn)
    hit = defaultdict(set)
    for r in rels:
        if ends_of(r) in changed:
            both = many_to_many(r) or one_to_one(r)
            for x in (r["fromTable"], r["toTable"]) if both else (r["toTable"],):
                if constrained[x]:
                    hit[x] |= constrained[x] - {x}
    for x, others in hit.items():
        add(
            "AVOID_THE_USERELATIONSHIP_FUNCTION_AND_RLS_AGAINST_THE_SAME_TABLE",
            "table",
            x,
            note="" if rls.get(x) else "filtered through " + ", ".join(sorted(others)),
        )
    for r in rels:
        a = cols_by_table.get(r["fromTable"].lower(), {}).get(r["fromColumn"].lower())
        b = cols_by_table.get(r["toTable"].lower(), {}).get(r["toColumn"].lower())
        if a and b and a["dataType"] and b["dataType"] and a["dataType"] != b["dataType"]:
            add(
                "RELATIONSHIP_COLUMNS_SAME_DATA_TYPE",
                "relationship",
                rel_label(r),
                note=f"{a['dataType']} vs {b['dataType']}",
            )

    def ctrl(sv):
        return any((ord(ch) < 32 and ch not in "\t\n\r") or 127 <= ord(ch) < 160 for ch in sv or "")

    named = (
        [("table", t["name"], "", t["desc"]) for t in T]
        + [("column", c["name"], t["name"], c["desc"]) for t, c in all_cols]
        + [("measure", m["name"], t["name"], m["desc"]) for t, m in all_meas]
        + [("hierarchy", h["name"], t["name"], h["desc"]) for t in T for h in t["hierarchies"]]
        + [("partition", p["name"], t["name"], p.get("desc", "")) for t in T for p in t["partitions"]]
        + [("calculationItem", ci["name"], t["name"], ci["desc"]) for t in T for ci in t["calcItems"]]
        + [("role", ro["name"], "", ro["desc"]) for ro in inv["roles"]]
        + [("perspective", pe["name"], "", pe.get("desc", "")) for pe in inv["perspectives"]]
    )
    # Not in Microsoft's lists of what the other name rules look at
    also_named = (
        [
            ("level", lv["name"], t["name"], lv.get("desc", ""))
            for t in T
            for h in t["hierarchies"]
            for lv in h["levels"]
        ]
        + [("expression", e["name"], "", e.get("desc", "")) for e in inv["expressions"]]
        + [("function", f["name"], "", f.get("desc", "")) for f in inv.get("functions", ())]
        + [("dataSource", d["name"], "", "") for d in inv["dataSources"]]
        + [("model", inv["model"].get("name") or "Model", "", inv["model"].get("desc") or "")]
    )
    for kind, tname, name, inside, text in inv.get("otherTexts", ()):
        if ctrl(text):
            note = {"kpi": "KPI", "calculationGroup": "calculation group"}.get(inside, "")
            add("AVOID_INVALID_DESCRIPTION_CHARACTERS", kind, name, tname, note)
    for kind, name, tname, desc in also_named:
        if ctrl(name):
            add("AVOID_INVALID_NAME_CHARACTERS", kind, name, tname)
        if ctrl(desc):
            add("AVOID_INVALID_DESCRIPTION_CHARACTERS", kind, name, tname)
        if name != name.strip():
            add("TRIM_OBJECT_NAMES", kind, name, tname)
    for kind, name, tname, desc in named:
        if ctrl(name):
            add("AVOID_INVALID_NAME_CHARACTERS", kind, name, tname)
        if ctrl(desc):
            add("AVOID_INVALID_DESCRIPTION_CHARACTERS", kind, name, tname)
        if kind in (
            "table",
            "measure",
            "hierarchy",
            "perspective",
            "partition",
            "column",
            "calculationItem",
        ) and any(ch in name for ch in "\t\n\r"):
            add("SPECIAL_CHARS_IN_OBJECT_NAMES", kind, name, tname)
        if name != name.strip():
            add("TRIM_OBJECT_NAMES", kind, name, tname)
            if kind in ("table", "measure", "hierarchy", "perspective", "partition", "column"):
                add("OBJECTS_SHOULD_NOT_START_OR_END_WITH_A_SPACE", kind, name, tname)

    # ---------------- Maintenance ----------------
    rls_text = "\n".join(e for es in rls.values() for e in es)
    refreshes = {_key(t["name"], name) for t in T for name in polled(t)}
    for t, c in all_cols:
        key = _key(t["name"], c["name"])
        if (
            (c["hidden"] or t["hidden"])
            and not c["alternateOf"]  # an aggregation: queries use it without naming it
            and key not in ref_cols
            and key not in refreshes
            and key not in rel_cols
            and key not in sort_targets
            and key not in hier_cols
            and ("[" + c["name"] + "]").lower() not in rls_text.lower()
        ):
            add("UNNECESSARY_COLUMNS", "column", c["name"], t["name"])
    for t, m in all_meas:
        if (m["hidden"] or t["hidden"]) and m["name"].lower() not in ref_meas:
            add("UNNECESSARY_MEASURES", "measure", m["name"], t["name"])
    queries_m = [p["query"] for t in T for p in t["partitions"] if p["type"] != "query"]
    queries_m += [t.get(k, "") for t in T for k in ("policySource", "polling")]
    queries_m += [e["expr"] for e in inv["expressions"]]
    used_sources = {p["dataSource"].lower() for t in T for p in t["partitions"]}
    used_sources |= {
        tok[1].lower() for q in queries_m for tok in m_tokens(q) if tok[0] in ("str", "id", "qid")
    }
    for d in inv["dataSources"]:
        if d["name"].lower() not in used_sources:
            add("REMOVE_DATA_SOURCES_NOT_REFERENCED_BY_ANY_PARTITIONS", "dataSource", d["name"])
    rel_tables = {r["fromTable"] for r in rels} | {r["toTable"] for r in rels}
    for t in T:
        auto = t["name"].startswith("LocalDateTable_") or t["name"].startswith("DateTableTemplate_")
        if (
            t["name"] not in rel_tables and not auto and not t["calcGroup"]
        ):  # rule scope: tables, not calculation groups
            add("ENSURE_TABLES_HAVE_RELATIONSHIPS", "table", t["name"])
        if t["calcGroup"] and not t["calcItems"] and not t["selection"]:
            add("CALCULATION_GROUPS_WITH_NO_CALCULATION_ITEMS", "table", t["name"])
        if not t["hidden"] and not t["desc"].strip() and not auto:
            add("OBJECTS_WITH_NO_DESCRIPTION", "table", t["name"])
        if len(t["partitions"]) == 1 and t["partitions"][0]["name"] != t["name"] and not t["refreshPolicy"]:
            add(
                "PARTITION_NAME_SHOULD_MATCH_TABLE_NAME_FOR_SINGLE_PARTITION_TABLES",
                "table",
                t["name"],
                note="partition " + t["partitions"][0]["name"],
            )
    for t, c in all_cols:
        if not c["hidden"] and not t["hidden"] and not c["desc"].strip():
            add("OBJECTS_WITH_NO_DESCRIPTION", "column", c["name"], t["name"])
    for t, m in all_meas:
        if not m["hidden"] and not t["hidden"] and not m["desc"].strip():
            add("OBJECTS_WITH_NO_DESCRIPTION", "measure", m["name"], t["name"])
    for pe in inv["perspectives"]:
        if pe["tables"] == 0:
            add("PERSPECTIVES_WITH_NO_OBJECTS", "perspective", pe["name"])

    # ---------------- Formatting ----------------
    aggregated = set()
    for _t, m in all_meas:
        for args in dax_code.calls_of(toks_of(m["expr"]), *_AGGREGATE):
            found = dax_code.field(args[0]) if len(args) == 1 else None
            if found and found[0] and len(args[0]) == 2:
                aggregated.add(_key(*found))
    for t, c in all_cols:
        visible = not (c["hidden"] or t["hidden"])
        nm, dt, key = c["name"], c["dataType"], _key(t["name"], c["name"])
        words = words_of(nm)
        is_flag = nm.startswith("Is") and words[:1] == ["is"] or nm.endswith(" Flag")
        if visible and is_flag and dt in ("int64", "decimal", "double"):
            add("FORMAT_FLAG_COLUMNS_AS_YES/NO_VALUE_STRINGS", "column", nm, t["name"])
        shown = c["formatString"].lower()  # MM and mm are the same month
        is_date = any(w.endswith(("date", "dates")) and not w.endswith(_NOT_DATES) for w in words)
        is_month = "month" in nm.lower()
        by_month = is_month and shown == "mmmm yyyy"  # Month Start Date can show either
        if is_date and dt == "datetime" and shown != "mm/dd/yyyy" and not by_month:
            add("DATECOLUMN_FORMATSTRING", "column", nm, t["name"], c["formatString"] or "no format string")
        if is_month and not is_date and dt == "datetime" and shown != "mmmm yyyy":
            add("MONTHCOLUMN_FORMATSTRING", "column", nm, t["name"], c["formatString"] or "no format string")
        sums_up = c["summarizeBy"] != "none" and not inv["model"].get("explicitOnly")
        if dt in ("int64", "decimal", "double") and sums_up and visible:
            add(
                "NUMERIC_COLUMN_SUMMARIZE_BY",
                "column",
                nm,
                t["name"],
                "summarizes by " + (c["summarizeBy"] or "default"),
            )
        if key in rel_cols and dt and dt not in ("int64", "datetime"):  # a date is a good key
            add("RELATIONSHIP_COLUMNS_SHOULD_BE_OF_INTEGER_DATA_TYPE", "column", nm, t["name"], dt)
        low = nm.lower()
        if c["dataCategory"].lower() in ("", "uncategorized") and (
            (_PLACES.intersection(words) and dt == "string")
            or (low in ("latitude", "longitude") and dt in ("decimal", "double"))
        ):
            add("ADD_DATA_CATEGORY_FOR_COLUMNS", "column", nm, t["name"])
        if visible and any(
            _key(r["fromTable"], r["fromColumn"]) == key and r["fromCard"] == "many" for r in rels
        ):
            add("HIDE_FOREIGN_KEYS", "column", nm, t["name"])
        if (
            not c["isKey"]
            and t["dataCategory"].lower() != "time"
            and any(_key(r["toTable"], r["toColumn"]) == key and r["toCard"] == "one" for r in rels)
        ):
            add("MARK_PRIMARY_KEYS", "column", nm, t["name"])
        if visible and dt in ("int64", "decimal", "double") and key in aggregated:
            add("HIDE_FACT_TABLE_COLUMNS", "column", nm, t["name"])
        if c["type"] != "data" and nm[:1] and nm[:1].upper() != nm[:1]:
            add("FIRST_LETTER_OF_OBJECTS_MUST_BE_CAPITALIZED", "column", nm, t["name"])
        names_month = any("month" in w and "months" not in w and "monthly" not in w for w in words)
        if names_month and dt == "string" and not c["sortBy"]:
            add("MONTH_(AS_A_STRING)_MUST_BE_SORTED", "column", nm, t["name"])
    for t, m in all_meas:
        visible = not (m["hidden"] or t["hidden"])
        fs = m["formatString"]
        text = dax_code.gives_text(toks_of(m["expr"]))  # text has nothing to format
        if visible and not fs.strip() and not m["fsExpr"].strip() and not text:
            add("PROVIDE_FORMAT_STRING_FOR_MEASURES", "measure", m["name"], t["name"])
        shape = _shape(fs)
        if any("%" in x and x.strip("-+() ¤") not in ("#,0.0%", "#,0.00%") for x in shape.split(";")):
            add("PERCENTAGE_FORMATTING", "measure", m["name"], t["name"], fs)
        if re.fullmatch(r"[-+() ]*[#0]+(\.[#0]*)?[-+() ]*", shape.split(";")[0]) and not text:
            add("INTEGER_FORMATTING", "measure", m["name"], t["name"], fs)
        if m["name"][:1] and m["name"][:1].upper() != m["name"][:1]:
            add("FIRST_LETTER_OF_OBJECTS_MUST_BE_CAPITALIZED", "measure", m["name"], t["name"])
    for t in T:
        if t["name"][:1] and t["name"][:1].upper() != t["name"][:1]:
            add("FIRST_LETTER_OF_OBJECTS_MUST_BE_CAPITALIZED", "table", t["name"])
        for h in t["hierarchies"]:
            if h["name"][:1] and h["name"][:1].upper() != h["name"][:1]:
                add("FIRST_LETTER_OF_OBJECTS_MUST_BE_CAPITALIZED", "hierarchy", h["name"], t["name"])
    return out, skipped
