# SPDX-License-Identifier: Apache-2.0
"""AI readiness checks: how ready the model's structure is for Copilot and data agents.

The checks draw on Microsoft's Copilot guidance ("Prepare your data for AI" and
"Optimize your semantic model for Copilot") and Tabular Editor's "AI readiness
and best practices for semantic models". Everything is read from the project
files: TMDL or model.bim, definition.pbism, the Copilot/ folder that "Prep data
for AI" writes in a PBIP project, and the report.

The score is structural: it says whether the model is set up the way Microsoft
recommends, not whether Copilot answers correctly. The categories follow
Microsoft's order: AI data schema, verified answers, AI instructions, then
descriptions. Copilot uses descriptions only for DAX queries and search, not to
answer questions about the model, so they are reported but not scored.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict

from .bpa import _key, _on_auto_date, _refs, has_date_table, words_of
from .dax_functions import DAX_FUNCTIONS
from .graph import NS_SEP, USE_ROLES, Graph, cid, id_namespace, mid, tid
from .health import on_reported_model
from .utils import is_auto_table, read_json, read_text, warn

AI_CATEGORIES = [
    "Foundation",
    "Naming",
    "AI data schema",
    "Verified answers",
    "AI instructions",
    "Descriptions",
]
# Reported but left out of the readiness score: Copilot doesn't use descriptions to
# answer questions about the semantic model, only for DAX queries and search.
UNSCORED_CATEGORIES = {"Descriptions"}

# Copilot indexes up to 1,000 model entities (tables and columns); warn as a model nears it.
ENTITY_WARN = 800

_FILLER_WORDS = {"the", "a", "an", "of", "for", "in", "is", "this"}
# SUM(Sales[Amount]) or SUM ( Sales[Amount] ), but not the words in "Order VALUE (USD)"
_DAX_CALL = re.compile(r"\b([A-Z][A-Z0-9.]*)(?:\(|\s+\((?=[^()]*[\[(']))")
# Quoted text and names, so that a comment is found only where DAX has one
_DAX_COMMENT = re.compile(r'"(?:[^"]|"")*"|\'(?:[^\']|\'\')*\'|\[[^\]]*\]|(//|--|/\*)')
# A name in brackets, with the table before it if there is one: not a Markdown link or a check box
_BRACKETS = re.compile(r"('(?:[^'\n]|'')+'|\w+)?\[((?:[^\[\]\n]|\]\]){1,100})\](?![(\[]|:\s*(?:https?:|<))")

AI_RULES = [
    (
        "AI_QNA_DISABLED",
        "Foundation",
        3,
        "Q&A is off, so Copilot can't index values",
        "Copilot indexes the model's text values only when Q&A is on (settings.qnaEnabled in definition.pbism). "
        "Microsoft is retiring the Q&A experiences in February 2027, but today this setting still controls "
        "Copilot's indexing.",
    ),
    (
        "AI_NO_MEASURES",
        "Foundation",
        3,
        "Model has no explicit measures",
        "Without measures, Copilot and data agents have to write their own DAX over the columns for every question, "
        "and may define a metric differently each time.",
    ),
    (
        "AI_IMPLICIT_ONLY_COLUMNS",
        "Foundation",
        2,
        "Numeric columns with no explicit measure",
        "These visible numeric columns summarize automatically but no measure uses them, so AI can only reach them through ad hoc DAX.",
    ),
    (
        "AI_REPORT_MEASURES",
        "Foundation",
        2,
        "Measures defined only in reports",
        "Report-level measures don't exist in the semantic model, so Copilot and data agents can't query them. Move them into the model.",
    ),
    (
        "AI_SNOWFLAKE",
        "Foundation",
        2,
        "Tables on both sides of relationships (snowflake)",
        "A star schema is what the language model expects; snowflaked dimensions make it search further for the right field.",
    ),
    (
        "AI_AMBIGUOUS_RELATIONSHIPS",
        "Foundation",
        2,
        "Bi-directional or many-to-many relationships",
        "These can create ambiguous filter paths that lead AI to wrong totals. AI instructions can't correct them. "
        "Keep them only where needed.",
    ),
    (
        "AI_NO_DATE_TABLE",
        "Foundation",
        2,
        "No marked date table",
        "Time questions are answered most reliably with a date table marked as such, with a date key column.",
    ),
    (
        "AI_NO_DEFAULT_LABEL",
        "Foundation",
        1,
        "Dimension tables with no default label column",
        "Set the table's Row label to the column that names each row (for example Product Name) so Copilot knows "
        "how to label the table.",
    ),
    (
        "AI_DATE_NO_HIERARCHY",
        "Foundation",
        1,
        "Date table without a hierarchy",
        "A Year > Quarter > Month > Day hierarchy helps AI drill through time consistently.",
    ),
    (
        "AI_SUMMARIZED_IDENTIFIERS",
        "Foundation",
        2,
        "Identifier columns that will be summed",
        "IDs, keys, codes, years and month numbers should have Summarize By set to None so AI doesn't add them up.",
    ),
    (
        "AI_TECHNICAL_NAMES",
        "Naming",
        2,
        "Technical names on visible objects",
        "Copilot reads names literally. snake_case, CamelCase, ALL CAPS and prefixes like dim or fact read as code, not business terms.",
    ),
    (
        "AI_ABBREVIATIONS",
        "Naming",
        1,
        "Abbreviations in visible names",
        "Spell out abbreviations such as Amt, Qty or Cust; the language model can't assume what they mean in your business.",
    ),
    (
        "AI_DUPLICATE_COLUMN_NAMES",
        "Naming",
        2,
        "Same column name in several tables",
        "Visible columns sharing a name make it hard for AI to pick the right one. "
        "Rename them so each says what it is, or hide those people don't ask about.",
    ),
    (
        "AI_INCONSISTENT_TI_NAMES",
        "Naming",
        1,
        "Time-intelligence names used both as prefix and suffix",
        "Put YTD, MTD, PY and similar in the same position everywhere (for example always a suffix) so searches for them find every variant.",
    ),
    (
        "AI_NO_SCHEMA",
        "AI data schema",
        2,
        "No AI data schema",
        "Microsoft recommends setting the AI data schema first: it limits Copilot to the tables, columns and measures "
        "a business user would ask about (Copilot/schema.json).",
    ),
    (
        "AI_INDEXING_DISABLED",
        "AI data schema",
        2,
        "Copilot indexing is turned off",
        "Copilot/settings.json sets indexingEnabled to false. Copilot uses the index to match the values people type, "
        "such as a product or customer name, to the right column.",
    ),
    (
        "AI_ENTITY_LIMIT",
        "AI data schema",
        2,
        "Close to Copilot's 1,000-entity limit",
        "Copilot indexes up to 1,000 model entities (tables and columns) and reduces schemas that are too large. "
        "Hide what users don't ask about, or set it to Hidden in the AI data schema.",
    ),
    (
        "AI_VISIBLE_KEYS",
        "AI data schema",
        2,
        "Visible key and ID columns",
        "Keys and IDs invite meaningless aggregations and wrong field choices. Hide them or set them to Hidden in the AI data schema.",
    ),
    (
        "AI_VISIBLE_SORT_HELPERS",
        "AI data schema",
        2,
        "Visible sort-order helper columns",
        "Columns that sort other columns (Month Number and so on) add noise for AI. Hide them: the sorting keeps working.",
    ),
    (
        "AI_HELPER_MEASURES",
        "AI data schema",
        1,
        "Visible helper measures",
        "Measures used only inside other measures are intermediate steps; hide them so AI picks the final measure.",
    ),
    (
        "AI_UNUSED_VISIBLE",
        "AI data schema",
        2,
        "Visible objects nothing uses",
        "Unused tables and columns crowd the schema AI searches and raise the chance of a wrong pick.",
    ),
    (
        "AI_NO_VERIFIED_ANSWERS",
        "Verified answers",
        2,
        "No verified answers",
        "Verified answers ground the most frequent, important questions in a known-correct visual (Copilot/VerifiedAnswers).",
    ),
    (
        "AI_NO_EXAMPLE_PROMPTS",
        "Verified answers",
        1,
        "No example prompts",
        "Example prompts show users what they can ask (Copilot/examplePrompts.json).",
    ),
    (
        "AI_NO_INSTRUCTIONS",
        "AI instructions",
        2,
        "No AI instructions",
        "AI instructions route ambiguous terms to the right measures and set time, polarity and clarification rules "
        "(Copilot/Instructions/instructions.md).",
    ),
    (
        "AI_INSTRUCTIONS_TOO_LONG",
        "AI instructions",
        3,
        "AI instructions longer than 10,000 characters",
        "Keep instructions concise; longer instructions exceed the supported size and dilute the context.",
    ),
    (
        "AI_INSTRUCTIONS_UNKNOWN_FIELDS",
        "AI instructions",
        2,
        "AI instructions refer to fields that don't exist",
        "Names in brackets in the instructions should match a measure, column or hierarchy in the model, in the "
        "table written before them.",
    ),
    (
        "AI_NO_MODEL_DESCRIPTION",
        "Descriptions",
        1,
        "Model has no description",
        "A model-level description sets scope and conventions for any agent reading the model.",
    ),
    (
        "AI_TABLE_NO_DESCRIPTION",
        "Descriptions",
        2,
        "Visible tables with no description",
        "Say what each table represents and its grain.",
    ),
    (
        "AI_MEASURE_NO_DESCRIPTION",
        "Descriptions",
        2,
        "Visible measures with no description",
        "Describe what the measure means and when to use it, especially where similar measures exist.",
    ),
    (
        "AI_AMBIGUOUS_NO_DESCRIPTION",
        "Descriptions",
        2,
        "Ambiguous columns with no description",
        "Columns whose names appear in more than one table need a description that tells them apart.",
    ),
    (
        "AI_CALC_ITEMS_NOT_LISTED",
        "Descriptions",
        2,
        "Calculation group column doesn't list its items",
        "Copilot's model metadata doesn't include calculation items. List them and how to use them in the "
        "calculation group column's description, within its first 200 characters.",
    ),
    (
        "AI_DESCRIPTION_TOO_LONG",
        "Descriptions",
        2,
        "Descriptions longer than 200 characters",
        "Copilot reads only the first 200 characters. Put business meaning, units and exclusions first.",
    ),
    (
        "AI_DESCRIPTION_RESTATES_NAME",
        "Descriptions",
        1,
        "Descriptions that only restate the name",
        "A description should add what the name and DAX don't already say.",
    ),
    (
        "AI_DESCRIPTION_RESTATES_DAX",
        "Descriptions",
        1,
        "Descriptions that repeat the DAX",
        "Agents can already read the formula. Say what the number means for the business, its unit and what it leaves out.",
    ),
    (
        "AI_DUPLICATE_DESCRIPTIONS",
        "Descriptions",
        1,
        "Same description on several objects",
        "Identical text on many objects is usually copied or generated and doesn't tell them apart. "
        "Describe objects where ambiguity actually exists.",
    ),
    (
        "AI_DAX_NO_COMMENTS",
        "Descriptions",
        1,
        "Long measures with no comments",
        "Inline comments explain non-obvious logic to agents reading or editing the DAX.",
    ),
]

AI_OK_ACRONYMS = {
    "YTD",
    "MTD",
    "QTD",
    "WTD",
    "YOY",
    "MOM",
    "QOQ",
    "WOW",
    "PY",
    "LY",
    "PM",
    "PQ",
    "KPI",
    "ID",
    "USD",
    "EUR",
    "GBP",
    "AED",
    "ROI",
    "CAC",
    "LTV",
    "SKU",
    "VAT",
    "GDP",
    "EMEA",
    "APAC",
    "AMER",
    "US",
    "UK",
    "UAE",
    "EU",
    "CEO",
    "CFO",
    "HR",
    "IT",
    "FY",
    "Q1",
    "Q2",
    "Q3",
    "Q4",
    "H1",
    "H2",
    "B2B",
    "B2C",
    "ARR",
    "MRR",
    "NPS",
    "EBIT",
    "EBITDA",
    "COGS",
    "GL",
    "AR",
    "AP",
    "P&L",
    "OK",
    "AI",
    "IBAN",
    "ISIN",
    "ISBN",
    "RFID",
    "OTIF",
    "SWIFT",
    "CAPEX",
    "OPEX",
}
# Names written this way by the people who own them.
_BRANDS = {
    "linkedin",
    "youtube",
    "github",
    "paypal",
    "iphone",
    "ipad",
    "ebay",
    "whatsapp",
    "tiktok",
    "sharepoint",
}
AI_ABBREV = {
    "amt",
    "qty",
    "desc",
    "num",
    "cnt",
    "pct",
    "avg",
    "tot",
    "cust",
    "prod",
    "dt",
    "yr",
    "mth",
    "mo",
    "wk",
    "cat",
    "subcat",
    "addr",
    "acct",
    "bal",
    "val",
    "grp",
    "dept",
    "loc",
    "curr",
    "ccy",
    "dim",
    "fct",
    "cd",
    "nm",
    "nbr",
    "no",
    "rev",
    "exp",
    "inv",
    "ord",
    "trx",
    "txn",
    "prc",
    "disc",
}
# Words of their own too: an abbreviation only at the end ("Order No", not "No Sales").
_LAST_ONLY = {"no", "cat", "disc"}
TI_TOKENS = {"YTD", "MTD", "QTD", "WTD", "PY", "LY", "YOY", "MOM", "QOQ", "WOW"}


def _technical(name):
    if "_" in name:
        return "snake_case"
    if re.match(r"(?i:dim|fact|fct|tbl|vw|stg|lkp)(?=[A-Z ])|(?i:ref)(?=[A-Z])", name) and not name.isupper():
        return "technical prefix"
    known = name.upper() in AI_OK_ACRONYMS or name.lower() in _BRANDS  # YoY, LinkedIn
    if " " not in name and re.search(r"[a-z][A-Z]", name) and not known:
        return "CamelCase"
    words = re.findall(r"[A-Za-z]{4,}", name)
    if words and all(w.isupper() for w in words) and not all(w in AI_OK_ACRONYMS for w in words):
        return "ALL CAPS"
    return ""


def _abbreviations(name):
    """The words of a name that are short for others."""
    words = []
    for w in re.findall(r"[A-Za-z]+", name):  # CustName is Cust and Name; MoM is one word
        words += [w] if w.upper() in AI_OK_ACRONYMS else re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+", w)
    return [
        w
        for i, w in enumerate(words)
        if w.lower() in AI_ABBREV
        and w.upper() not in AI_OK_ACRONYMS
        and (w.lower() not in _LAST_ONLY or i == len(words) - 1)
    ]


def _is_key(name):
    """Whether a name says the column is a key: Customer ID, CustomerKey, Customer_SK. Not Paid or Turkey."""
    words = words_of(name)
    return "id" in words or bool(words) and words[-1] in ("key", "sk")


def _is_identifier(name):
    """Whether adding up a column of this name means nothing: a key, code, year or month number."""
    words = words_of(name)
    return (
        _is_key(name)
        or bool({"year", "zip", "postal"} & set(words))
        or bool(re.search(r"(?i)(code|month[ _]?(no|number|num))$", name))
    )


def _ti_ends(name):
    """The first and last words of a name, in upper case: Sales (YTD), YTD Sales and Sales_YTD % all have one."""
    words = re.findall(r"[A-Za-z]+", name)
    return (words[0].upper(), words[-1].upper()) if len(words) > 1 else ("", "")


def _copilot_folder(model_dir):
    """What "Prep data for AI" saved in the semantic model's Copilot/ folder.

    Layout (PBIP): Instructions/instructions.md, schema.json (every table, column and
    measure with a visibility of Auto, Visible or Hidden), VerifiedAnswers/definitions/
    <id>/definition.json, examplePrompts.json ({"prompts": [...]}) and settings.json
    ({"indexingEnabled": bool}). Each folder also has a version.json.
    """
    info = {
        "exists": False,
        "instructions": None,
        "schema": False,
        "schemaRead": False,
        "hidden": set(),
        "verified": 0,
        "examples": 0,
        "indexing": None,
    }
    if not model_dir:
        return info
    cp = model_dir / "Copilot"
    if not cp.is_dir():
        return info
    info["exists"] = True
    ins = cp / "Instructions" / "instructions.md"
    if ins.exists():
        info["instructions"] = read_text(ins)
    sch = cp / "schema.json"
    if sch.exists():
        info["schema"] = True
        data = read_json(sch)
        info["schemaRead"] = isinstance(data, dict)
        for t in (data.get("tables") if isinstance(data, dict) else None) or []:
            if not isinstance(t, dict):
                continue
            tn = str(t.get("name") or "").lower()
            if t.get("visibility") == "Hidden":
                info["hidden"].add((tn, ""))
            for key in ("columns", "measures", "hierarchies"):
                for o in t.get(key) or []:
                    if not isinstance(o, dict):
                        continue
                    on = str(o.get("name") or "").lower()
                    if o.get("visibility") == "Hidden":
                        info["hidden"].add((tn, on))
                    for lv in o.get("levels") or []:  # a hierarchy's levels can be hidden one by one
                        if isinstance(lv, dict) and lv.get("visibility") == "Hidden":
                            info["hidden"].add((tn, f"{on}.{str(lv.get('name') or '').lower()}"))
    va = cp / "VerifiedAnswers"
    if va.is_dir():
        # one folder per answer; version.json alone means there are none
        info["verified"] = sum(1 for f in va.rglob("definition.json") if f.is_file())
    ex = cp / "examplePrompts.json"
    if ex.exists():
        data = read_json(ex)
        if isinstance(data, dict):
            data = (
                data.get("prompts")
                if "prompts" in data
                else [v for x in data.values() if isinstance(x, list) for v in x]
            )
        if isinstance(data, list):
            info["examples"] = sum(1 for p in data if p and (not isinstance(p, str) or p.strip()))
    st = cp / "settings.json"
    if st.exists():
        data = read_json(st)
        if isinstance(data, dict) and isinstance(data.get("indexingEnabled"), bool):
            info["indexing"] = data["indexingEnabled"]
    return info


def _qna_setting(model_dir):
    """True / False from definition.pbism, or None when the file doesn't say."""
    if not model_dir:
        return None
    pb = model_dir / "definition.pbism"
    if not pb.exists():
        return None
    data = read_json(pb) or {}
    st = data.get("settings") or {}
    on = st.get("qnaEnabled")
    return on if isinstance(on, bool) else None


def _report_measures(report_dir):
    """Measures defined in a report (report-level measures), by name."""
    names = []
    if not report_dir:
        return names
    for f in [report_dir / "definition" / "reportExtensions.json"]:
        if f.exists():
            data = read_json(f) or {}
            for ent in data.get("entities") or []:
                for ms in ent.get("measures") or []:
                    names.append((ms.get("name", ""), ent.get("name", "")))
    legacy = report_dir / "report.json"
    if legacy.exists():
        data = read_json(legacy) or {}
        ext = data.get("modelExtensions")
        if isinstance(ext, str):
            try:
                ext = json.loads(ext)
            except ValueError:
                ext = None
        for me in ext or []:
            for ent in (me.get("entities") or []) if isinstance(me, dict) else []:
                for ms in ent.get("measures") or []:
                    names.append((ms.get("name", ""), ent.get("name", "")))
    return names


def ai_evaluate(inv, model_dir, report_dirs, graph_info):
    """graph_info: {'unused': set((table, name)), 'helper_measures': set((table, name))} from the lineage graph."""
    out, skipped = defaultdict(list), set()
    T = [t for t in inv["tables"] if not is_auto_table(t["name"])]
    rels = [
        r for r in inv["relationships"] if not (is_auto_table(r["fromTable"]) or is_auto_table(r["toTable"]))
    ]

    def add(rule, kind, name, table="", note=""):
        if _on_auto_date(kind, name, table):
            return
        out[rule].append({"kind": kind, "name": name, "table": table, "note": note})

    cp = _copilot_folder(model_dir)
    mname = inv["model"].get("name") or "Model"

    def ai_hidden(table, name=""):
        """Set to Hidden in the AI data schema (Copilot/schema.json), so Copilot doesn't see it."""
        tl = table.lower()
        return (tl, "") in cp["hidden"] or bool(name and (tl, name.lower()) in cp["hidden"])

    visible_cols = [
        (t, c)
        for t in T
        for c in t["columns"]
        if not (c["hidden"] or t["hidden"] or ai_hidden(t["name"], c["name"]))
    ]
    visible_meas = [
        (t, m)
        for t in T
        for m in t["measures"]
        if not (m["hidden"] or t["hidden"] or ai_hidden(t["name"], m["name"]))
    ]

    def auto(t):
        return is_auto_table(t["name"])

    # ---------------- Foundation ----------------
    qna = _qna_setting(model_dir)
    if qna is None:
        skipped.add("AI_QNA_DISABLED")
    elif not qna:
        add("AI_QNA_DISABLED", "model", inv["model"].get("name") or "Model", note="qnaEnabled is false")
    measures = [(t, m) for t in T for m in t["measures"]]
    if not measures:
        add("AI_NO_MEASURES", "model", inv["model"].get("name") or "Model")
    referenced = set()
    measure_names = {m["name"].lower() for _t, m in measures}
    for _t, m in measures:
        qual, bare = _refs("\n".join((m["expr"] or "", m["fsExpr"] or "")))  # and its dynamic format string
        referenced |= {_key(tb, nm) for tb, nm in qual}
        for nm in bare:
            if nm.lower() in measure_names:
                continue  # [Quantity] is the measure, not the columns of that name
            for tt in T:
                if any(c["name"].lower() == nm.lower() for c in tt["columns"]):
                    referenced.add(_key(tt["name"], nm))
    for t, c in visible_cols:
        if (
            c["dataType"] in ("int64", "decimal", "double")
            and c["summarizeBy"] != "none"
            and _key(t["name"], c["name"]) not in referenced
            and (words_of(c["name"]) or [""])[-1] not in ("id", "key", "code", "year", "number")
        ):
            add(
                "AI_IMPLICIT_ONLY_COLUMNS",
                "column",
                c["name"],
                t["name"],
                "summarizes by " + (c["summarizeBy"] or "default"),
            )
    for rname, rdir in report_dirs:
        for ms, ent in _report_measures(rdir):
            add("AI_REPORT_MEASURES", "measure", ms, ent, "defined in report " + rname)
    active = [r for r in rels if r["active"]]
    for t in T:
        if any(r["fromTable"] == t["name"] for r in active) and any(
            r["toTable"] == t["name"] for r in active
        ):
            add("AI_SNOWFLAKE", "table", t["name"])
    for r in active:
        if r["fromCard"] == r["toCard"] == "one":
            continue  # one to one always filters both ways, and matches each row once
        m2m = r["fromCard"] == "many" and r["toCard"] == "many"
        if m2m or r["both"]:
            add(
                "AI_AMBIGUOUS_RELATIONSHIPS",
                "relationship",
                f"{r['fromTable']}[{r['fromColumn']}] → {r['toTable']}[{r['toColumn']}]",
                note=", ".join(
                    x for x in ("many-to-many" if m2m else "", "both directions" if r["both"] else "") if x
                ),
            )
    date_tables = [t for t in T if t["dataCategory"].lower() == "time"]
    if not has_date_table(T):
        add("AI_NO_DATE_TABLE", "model", inv["model"].get("name") or "Model")
    dims = {r["toTable"] for r in rels if r["toCard"] == "one"}
    for t in T:
        if (
            t["name"] in dims
            and not t["hidden"]
            and t not in date_tables
            and not auto(t)
            and not ai_hidden(t["name"])
            and not any(c.get("defaultLabel") for c in t["columns"])
        ):
            add("AI_NO_DEFAULT_LABEL", "table", t["name"])
    dates = ({"date"}, {"dates"}, {"calendar"})
    for t in date_tables or [t for t in T if set(words_of(t["name"])) - {"dim", "table"} in dates]:
        drills = any(
            len(h["levels"]) > 1 and not (h["hidden"] or ai_hidden(t["name"], h["name"]))
            for h in t["hierarchies"]
        )
        if not (drills or auto(t) or ai_hidden(t["name"])):
            add("AI_DATE_NO_HIERARCHY", "table", t["name"])
    for t, c in visible_cols:
        if (
            c["dataType"] in ("int64", "decimal", "double")
            and c["summarizeBy"] != "none"
            and _is_identifier(c["name"])
        ):
            add(
                "AI_SUMMARIZED_IDENTIFIERS",
                "column",
                c["name"],
                t["name"],
                "summarizes by " + (c["summarizeBy"] or "default"),
            )

    # ---------------- Naming ----------------
    visible_objs = (
        [("table", t["name"], "") for t in T if not (t["hidden"] or auto(t) or ai_hidden(t["name"]))]
        + [("column", c["name"], t["name"]) for t, c in visible_cols]
        + [("measure", m["name"], t["name"]) for t, m in visible_meas]
    )
    visible_hiers = [
        ("hierarchy", h["name"], t["name"])
        for t in T
        for h in t["hierarchies"]
        if not (h["hidden"] or t["hidden"] or ai_hidden(t["name"], h["name"]))
    ]
    for kind, name, tname in visible_objs + visible_hiers:
        why = _technical(name)
        if why:
            add("AI_TECHNICAL_NAMES", kind, name, tname, why)
        bad = _abbreviations(name)
        if bad:
            add("AI_ABBREVIATIONS", kind, name, tname, ", ".join(dict.fromkeys(bad)))
    by_name = defaultdict(list)
    for t, c in visible_cols:
        by_name[c["name"].lower()].append((t, c))
    dup_cols = set()
    for lst in by_name.values():
        if len(lst) > 1:
            for t, c in lst:
                dup_cols.add((t["name"], c["name"]))
                add(
                    "AI_DUPLICATE_COLUMN_NAMES",
                    "column",
                    c["name"],
                    t["name"],
                    "also in " + ", ".join(x[0]["name"] for x in lst if x[0] is not t),
                )
    pos = defaultdict(set)
    for _t, m in visible_meas:
        for word, place in zip(_ti_ends(m["name"]), ("first", "last")):
            if word in TI_TOKENS:
                pos[word].add(place)
    for t, m in visible_meas:
        mixed = [
            f"{word} comes {place} here, {'last' if place == 'first' else 'first'} in other names"
            for word, place in zip(_ti_ends(m["name"]), ("first", "last"))
            if len(pos.get(word, ())) > 1
        ]
        if mixed:
            add("AI_INCONSISTENT_TI_NAMES", "measure", m["name"], t["name"], "; ".join(mixed))

    # ---------------- Descriptions ----------------
    if not (inv["model"].get("desc") or "").strip():
        add("AI_NO_MODEL_DESCRIPTION", "model", inv["model"].get("name") or "Model")
    for t in T:
        if not (t["hidden"] or auto(t) or ai_hidden(t["name"]) or t["desc"].strip()):
            add("AI_TABLE_NO_DESCRIPTION", "table", t["name"])
        items = [ci["name"] for ci in t.get("calcItems") or []]
        if t["calcGroup"] and items and not (t["hidden"] or ai_hidden(t["name"])):
            # Copilot doesn't get calculation items, so the group column's description must name them.
            col = next(
                (c for c in t["columns"] if (c.get("sourceColumn") or "").lower() == "name"),
                t["columns"][0] if t["columns"] else None,
            )
            if col is not None and not (col["hidden"] or ai_hidden(t["name"], col["name"])):
                head = " ".join(col["desc"][:200].split()).lower()  # a name can run over two lines
                found, rest = set(), head
                for x in sorted(items, key=len, reverse=True):  # PY isn't named by "PY MTD"
                    name = re.escape(" ".join(x.lower().split()))
                    rest, n = re.subn(rf"(?<!\w){name}(?!\w)", "\n", rest)
                    if n:
                        found.add(x)
                missing = [x for x in items if x not in found]
                if missing:
                    lead = "doesn't name " if head else "no description; items "
                    add(
                        "AI_CALC_ITEMS_NOT_LISTED",
                        "column",
                        col["name"],
                        t["name"],
                        lead + ", ".join(missing),
                    )
    for t, m in visible_meas:
        if not m["desc"].strip():
            add("AI_MEASURE_NO_DESCRIPTION", "measure", m["name"], t["name"])
    for t, c in visible_cols:
        if (t["name"], c["name"]) in dup_cols and not c["desc"].strip():
            add("AI_AMBIGUOUS_NO_DESCRIPTION", "column", c["name"], t["name"])
    described = (
        [("table", t["name"], "", t["desc"], "") for t in T]
        + [("column", c["name"], t["name"], c["desc"], c.get("expr") or "") for t in T for c in t["columns"]]
        + [("measure", m["name"], t["name"], m["desc"], m["expr"] or "") for t in T for m in t["measures"]]
    )

    def norm_words(x):
        return {w for w in re.findall(r"[^\W_]+", x.lower()) if w not in _FILLER_WORDS}

    def squash(x):
        return " ".join(x.lower().split())

    same_text = defaultdict(list)
    for kind, name, tname, desc, expr in described:
        d = (desc or "").strip()
        if not d:
            continue
        same_text[squash(d)].append((kind, name, tname))
        if len(d) > 200:
            add("AI_DESCRIPTION_TOO_LONG", kind, name, tname, f"{len(d)} characters")
        own = norm_words(name) | set(words_of(name))
        dw = norm_words(d)
        nw = own | norm_words(tname) | {"column", "measure", "table", "value", "field", "total"}
        adds = set(re.findall(r"[^\w\s.,;:!?'\"“”‘’()\[\]/&–—-]", d)) - set(name)  # a unit, such as € or %
        if dw & own and dw <= nw and not adds:
            add("AI_DESCRIPTION_RESTATES_NAME", kind, name, tname, "“" + d[:60] + "”")
        calls = [f for f in dict.fromkeys(_DAX_CALL.findall(d)) if f in DAX_FUNCTIONS]
        e = "".join(expr.lower().split())
        if calls or (len(e) >= 15 and e in "".join(d.lower().split())):
            add(
                "AI_DESCRIPTION_RESTATES_DAX",
                kind,
                name,
                tname,
                ", ".join(calls) or "contains the expression",
            )
    for text, objs in same_text.items():
        if len(objs) >= 3:
            shown = text if len(text) <= 60 else text[:59].rstrip() + "…"
            for kind, name, tname in objs:
                note = f"same text on {len(objs)} objects: “{shown}”"
                add("AI_DUPLICATE_DESCRIPTIONS", kind, name, tname, note)
    for t, m in measures:
        e = m["expr"] or ""
        code = _DAX_COMMENT.sub(lambda x: x.group(1) or " ", e)  # without quoted text and names
        long = len(e) > 250 or len(re.findall(r"(?i)\bVAR\b", code)) >= 3
        if long and not any(x.group(1) for x in _DAX_COMMENT.finditer(e)):
            add("AI_DAX_NO_COMMENTS", "measure", m["name"], t["name"], f"{len(e)} characters")

    # ---------------- AI data schema, verified answers, AI instructions ----------------
    if not cp["schema"]:
        add("AI_NO_SCHEMA", "model", mname, note="Copilot/schema.json not found")
    elif not cp["schemaRead"]:
        add("AI_NO_SCHEMA", "model", mname, note="schema.json can't be read: what it holds isn't valid")
    elif not cp["hidden"]:
        add("AI_NO_SCHEMA", "model", mname, note="schema.json hides nothing, so Copilot sees every object")
    if cp["indexing"] is None:
        skipped.add("AI_INDEXING_DISABLED")
    elif not cp["indexing"]:
        add("AI_INDEXING_DISABLED", "model", mname, note="indexingEnabled is false")
    entities = sum(1 for kind, _n, _t in visible_objs if kind in ("table", "column"))
    if entities > ENTITY_WARN:
        add("AI_ENTITY_LIMIT", "model", mname, note=f"{entities:,} visible tables and columns")
    if not cp["verified"]:
        add("AI_NO_VERIFIED_ANSWERS", "model", mname)
    if not cp["examples"]:
        add("AI_NO_EXAMPLE_PROMPTS", "model", mname)
    ins = (cp["instructions"] or "").strip()
    if not ins:
        add(
            "AI_NO_INSTRUCTIONS",
            "model",
            mname,
            note="Copilot folder not found" if not cp["exists"] else "instructions.md is missing or empty",
        )
    else:
        if len(ins) > 10000:
            add("AI_INSTRUCTIONS_TOO_LONG", "model", mname, note=f"{len(ins):,} characters")
        in_table = {
            t["name"].lower(): {x["name"].lower() for x in (*t["columns"], *t["hierarchies"])}
            | {lv["name"].lower() for h in t["hierarchies"] for lv in h["levels"]}
            for t in T
        }
        anywhere = {m["name"].lower() for t in T for m in t["measures"]} | {
            ci["name"].lower() for t in T for ci in t.get("calcItems") or []
        }
        known = anywhere.union(in_table, *in_table.values())
        unknown = {}
        for m in _BRACKETS.finditer(ins):
            table, ref = (m.group(1) or "").strip("'").replace("''", "'"), m.group(2).replace("]]", "]")
            low = ref.strip().lower()
            if low in ("", "x") or low.lstrip("^").isdigit() or low.startswith("http"):
                continue  # a check box, a footnote or an address
            fields = in_table.get(table.lower())
            if low not in known:
                unknown["[" + ref + "]"] = "not a measure, column, hierarchy or table"
            elif fields is not None and low not in fields and low not in anywhere:
                unknown[f"[{ref}] in {table}"] = f"the table {table} has no field of that name"
            elif fields is None and m.group(1) and m.group(1)[0] == "'":
                unknown[f"[{ref}] in {table}"] = f"no table is named {table}"
        for label, note in unknown.items():
            add("AI_INSTRUCTIONS_UNKNOWN_FIELDS", "model", label, note=note)

    # ---------------- What the AI data schema leaves visible ----------------
    rel_cols = {(r["fromTable"], r["fromColumn"]) for r in rels} | {
        (r["toTable"], r["toColumn"]) for r in rels
    }
    one_side = {(r["toTable"], r["toColumn"]) for r in rels if r["toCard"] == "one"}
    sort_targets = {(t["name"], c["sortBy"]) for t in T for c in t["columns"] if c["sortBy"]}
    for t, c in visible_cols:
        key = (t["name"], c["name"])
        is_date = c["dataType"] == "datetime"
        if (key in rel_cols and not (is_date and key in one_side)) or _is_key(
            c["name"]
        ):  # people ask by Date
            add(
                "AI_VISIBLE_KEYS",
                "column",
                c["name"],
                t["name"],
                "relationship column" if key in rel_cols else "",
            )
        if key in sort_targets and not is_date:
            add("AI_VISIBLE_SORT_HELPERS", "column", c["name"], t["name"])
    for t, m in visible_meas:
        if (t["name"], m["name"]) in graph_info.get("helper_measures", set()) or re.match(
            r"^[_.]", m["name"]
        ):
            add("AI_HELPER_MEASURES", "measure", m["name"], t["name"])
    if graph_info.get("unused") is None:
        skipped.add("AI_UNUSED_VISIBLE")
    for kind, name, tname in visible_objs:
        if kind in ("table", "column") and ((tname or name, name) if kind == "column" else (name, "")) in (
            graph_info.get("unused") or ()
        ):
            add("AI_UNUSED_VISIBLE", kind, name, tname)
    return out, skipped


def ai_readiness(G: Graph, models: list, reports: list) -> list:
    """AI readiness rules for every model, with findings linked to lineage cards."""
    out_edges = defaultdict(list)
    for (a, b), roles in G.edges.items():
        if roles - USE_ROLES:  # a KPI's target, say, is not a helper of the KPI's measure
            out_edges[a].append(b)
    results = {}
    has_report = any(n["type"] == "visual" for n in G.nodes.values())

    def reported(key):
        return has_report and on_reported_model(models, reports, key)

    for m in models:
        inv = getattr(m["model"], "bpa_inv", None)
        if not inv:
            continue
        # Without a report on the model, nothing says what people use.
        unused, helpers = set() if reported(m["key"]) else None, set()
        for n in G.nodes.values():
            if unused is None or n.get("mkey") != m["key"] or n.get("auto"):
                continue
            if n["type"] in ("table", "calcgroup") and not n.get("used"):
                unused.add((n["label"], ""))
            elif n["type"] == "column" and not n.get("used") and n.get("table"):
                unused.add((n["table"], n["label"]))
            elif n["type"] == "measure" and n.get("table") and n.get("sub") != "report":
                targets = [G.nodes[x]["type"] for x in out_edges[n["id"]] if x in G.nodes]
                if targets and "visual" not in targets and "page" not in targets and "measure" in targets:
                    helpers.add((n["table"], n["label"]))
        rdirs = [(r["name"], r.get("dir")) for r in reports if r.get("model") == m["key"]]
        try:
            found, skipped = ai_evaluate(
                inv, m.get("dir"), rdirs, {"unused": unused, "helper_measures": helpers}
            )
        except Exception as exc:
            warn(f"AI readiness checks failed on {m['name']}: {exc}")
            continue
        with id_namespace(m["key"] + NS_SEP):
            for lst in found.values():
                for f in lst:
                    cand = None
                    if f["kind"] == "table":
                        cand = tid(f["name"])
                    elif f["kind"] == "column" and f["table"]:
                        cand = cid(f["table"], f["name"])
                    elif f["kind"] in ("measure", "calculationItem") and f["table"]:
                        cand = mid(f["table"], f["name"])
                    if cand and cand in G.nodes:
                        f["id"] = cand
        results[m["key"]] = (found, skipped)
    rules = []
    for rid, category, severity, name, desc in AI_RULES:
        items, ran = [], False
        for m in models:
            found, skipped = results.get(m["key"], ({}, {rid}))
            if rid not in skipped:
                ran = True
            for f in found.get(rid, []):
                is_model = f["kind"] == "model" and not f["name"].startswith("[")
                items.append(
                    {
                        "id": ("M:" + m["key"]) if is_model else f.get("id", ""),
                        "label": m["name"] if is_model else f["name"],
                        "table": f["table"],
                        "mkey": m["key"],
                        "note": f["note"],
                        "kind": f["kind"],
                    }
                )
        if rid == "AI_REPORT_MEASURES":
            # From the lineage, so reports on live or published models are covered too.
            items = [
                {
                    "id": n["id"],
                    "label": n["label"],
                    "table": n.get("table", ""),
                    "mkey": n.get("mkey") or "",
                    "note": "defined in report " + n.get("reportname", ""),
                    "kind": "measure",
                }
                for n in G.nodes.values()
                if n["type"] == "measure" and n.get("sub") == "report"
            ]
        items.sort(key=lambda x: (x["table"].lower(), x["label"].lower()))
        rules.append(
            {
                "id": rid,
                "category": category,
                "severity": severity,
                "name": name,
                "desc": desc,
                "source": "ai",
                "scored": category not in UNSCORED_CATEGORIES,
                "checked": (ran and bool(results)) or (rid == "AI_REPORT_MEASURES" and bool(items)),
                "items": items,
            }
        )
    return rules
