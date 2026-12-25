# SPDX-License-Identifier: Apache-2.0
"""What a DAX expression or a report field points at in a semantic model, and what it names that
the model does not have.

Stricter than the lineage graph, which finds a measure wherever it is: a visual stores the table a
measure is in, and shows an error when the measure is moved. Careful where DAX may be naming a
column it makes itself: then nothing is reported as missing.
"""

from __future__ import annotations

import re
from collections import defaultdict

from .dax import calls, dax_clean, dax_refs, function_parts, without_names
from .utils import is_auto_table

_IN_BRACKETS = re.compile(r"\[([^\]]+)\]$")
_DATE_PART = re.compile(r"\]\s*\.\s*\[((?:[^\]]|\]\])+)\]")  # Sales[Day].[Year]
_QUOTED_TABLE = re.compile(r"'((?:[^']|'')+)'")
_MADE_BY_DAX = re.compile(r"value\d*|date")
# Columns that a function makes, and that no expression names.
_MADE_BY_LINEST = re.compile(
    r"(?:standarderror)?slope\d+|(?:standarderror)?intercept|coefficientofdetermination|standarderror"
    r"|fstatistic|degreesoffreedom|regressionsumofsquares|residualsumofsquares"
)
_MADE_BY_COLUMNSTATISTICS = {"table name", "column name", "min", "max", "cardinality", "max length"}
# Where a function takes a table: a word there is a table's name, a variable's or a parameter's.
_FIRST = """countrows filter all allnoblankrow allexcept allselected removefilters values distinct isempty
    relatedtable calculatetable addcolumns selectcolumns summarize groupby averagex averageax countx countax
    maxx maxax minx minax sumx productx rankx medianx geomeanx concatenatex percentilex.inc percentilex.exc
    stdevx.p stdevx.s varx.p varx.s linestx containsrow contains"""
_BOTH = "naturalinnerjoin naturalleftouterjoin intersect except union generate generateall crossjoin"
_TAKES_TABLE = {
    **dict.fromkeys(_FIRST.split(), (0,)),
    **dict.fromkeys(_BOTH.split(), (0, 1)),
    "topn": (1,),
    "sample": (1,),
}
_PART = re.compile(r"'(?:[^']|'')*'|\[(?:[^\]]|\]\])*\]|[^\W\d][\w.]*|\S")
_VARIABLE = re.compile(r"\bVAR\s+([^\W\d]\w*)", re.I)


def _table_words(clean: str) -> set:
    """The words in DAX that can only name a table."""
    parameters, clean = function_parts(clean) or (set(), clean)
    own = {v.lower() for v in _VARIABLE.findall(clean)} | parameters
    out, calls, before = set(), [], ""
    parts = _PART.findall(clean)
    for i, p in enumerate(parts):
        if p in ("(", "{"):
            calls.append([before.lower() if p == "(" else "", 0])
        elif p in (")", "}"):
            del calls[-1:]
        elif p == "," and calls:
            calls[-1][1] += 1
        elif (
            calls
            and (p[0].isalpha() or p[0] == "_")
            and before in ("(", ",")
            and parts[i + 1 : i + 2] in ([")"], [","])
            and calls[-1][1] in _TAKES_TABLE.get(calls[-1][0], ())
            and p.lower() not in own
        ):
            out.add(p)
        before = p
    return out


def missing(kind: str, table: str, name: str) -> dict:
    return {"kind": kind, "table": table, "name": name}


class References:
    """A semantic model's objects by name."""

    def __init__(self, objects):
        self.tables, self.columns, self.measures = {}, {}, {}
        self.levels, self.expressions, self.functions = {}, {}, {}
        self.hierarchies, self.calendars = {}, {}
        self.measure_by_name, self.columns_by_name = {}, defaultdict(list)
        self.auto = set()
        for o in objects:
            name, holder = o.name.lower(), o.parent.name.lower() if o.parent else ""
            if o.kind == "table":
                self.tables[name] = o
                if is_auto_table(o.name):
                    self.auto.add(name)
            elif o.kind == "column":
                self.columns[holder, name] = o
                self.columns_by_name[name].append((holder, o))
            elif o.kind == "measure":
                self.measures[holder, name] = o
                self.measure_by_name[name] = o
                if "kpi" in o.props or any(e["property"].startswith("kpi.") for e in o.expressions):
                    for part in ("goal", "status", "trend"):  # measures a KPI makes by itself
                        self.measure_by_name.setdefault(f"_{name} {part}", o)
            elif o.kind == "hierarchy":
                self.hierarchies[holder, name] = o
            elif o.kind == "level":
                self.levels[o.parent.parent.name.lower(), holder, name] = o
            elif o.kind == "expression":
                self.expressions[name] = o
            elif o.kind == "function":
                self.functions[name] = o
            elif o.kind == "calendar":
                self.calendars[name] = o

    def column(self, table: str, name: str):
        return self.columns.get((table.lower(), name.lower()))

    def table_or_calendar(self, name: str):
        """What DAX means by a name that isn't in brackets."""
        return self.tables.get(name.lower()) or self.calendars.get(name.lower())

    def named(self, kind: str, table: str, name: str) -> tuple:
        """(the table, column or hierarchy a property names or None, what is missing or None)."""
        t = table.lower()
        if t not in self.tables:
            return None, missing("table", table, table)
        if kind == "table":
            return self.tables[t], None
        found = (self.columns if kind == "column" else self.hierarchies).get((t, name.lower()))
        return (found, None) if found else (None, missing(kind, table, name))

    def level_columns(self, hierarchy) -> list:
        """The columns of a hierarchy's levels."""
        table = hierarchy.parent.name
        levels = [x for x in self.levels.values() if x.parent is hierarchy]
        found = [self.column(table, str(x.props.get("column") or "")) for x in levels]
        return [c for c in found if c]

    def field(self, kind: str, table: str, name) -> tuple:
        """(exactly what a report names or None, what is missing or None)."""
        t = table.lower()
        if kind == "level":
            hierarchy, level = (str(x or "") for x in name)
            found, name = self.levels.get((t, hierarchy.lower(), level.lower())), f"{hierarchy}.{level}"
        else:
            name = str(name or "")
            found = (self.columns if kind == "column" else self.measures).get((t, name.lower()))
        return (found, None) if found else (None, missing(kind, table, name))

    def dax(self, text: str, home: str = "", local=None) -> tuple:
        """({object: whether it's one of several it could be}, [what is missing]). `home` is the
        table the expression is in; `local` holds report measures, {lower name: what they are}."""
        local = local or {}
        qualified, bare, tables = dax_refs(text)
        said = []
        clean = dax_clean(text, said)
        words, strings = calls(clean), {s.lower() for s in said}
        in_function = bool((function_parts(clean) or ((), ""))[0])  # a table it's given has any column
        made = strings | {m.group(1) for m in map(_IN_BRACKETS.search, strings) if m}
        date_parts = {n.replace("]]", "]").lower() for n in _DATE_PART.findall(clean)}
        makes_columns = any(w in self.functions or w.startswith("info.") for w in words)
        found, gone = {}, {}

        for t, n in qualified:
            low = n.lower()
            hit = self.column(t, n) or local.get(low) or self.measure_by_name.get(low)
            if hit:
                found[hit] = False
                if low not in local and t.lower() not in self.tables:
                    gone["table", t, t] = missing("table", t, t)
            elif low not in made and f"{t}[{n}]".lower() not in strings:
                gone["column", t, n] = missing("column", t, n)
        for n in bare:
            low = n.lower()
            hit = local.get(low) or self.measure_by_name.get(low) or self.column(home, n)
            if hit:
                found[hit] = False
                continue
            several = [sid for t, sid in self.columns_by_name.get(low, ()) if t not in self.auto]
            for sid in several:
                found.setdefault(sid, len(several) > 1)
            if (not words.isdisjoint(("linest", "linestx")) and _MADE_BY_LINEST.fullmatch(low)) or (
                "columnstatistics" in words and low in _MADE_BY_COLUMNSTATISTICS
            ):
                continue
            if not (
                several
                or low in self.columns_by_name
                or low in made
                or low in date_parts
                or makes_columns
                or in_function
                or _MADE_BY_DAX.fullmatch(low)
            ):
                gone["measure", "", n] = missing("measure", "", n)
        for t in tables:
            hit = self.table_or_calendar(t)
            if hit:
                found[hit] = False
        named = [t.replace("''", "'") for t in _QUOTED_TABLE.findall(without_names(clean))]
        if not all(map(self.table_or_calendar, tables)):
            named += _table_words(clean)
        for name in named:
            if not self.table_or_calendar(name) and not any(k[1] == name for k in gone):
                gone["table", name, name] = missing("table", name, name)
        for w in words:
            if w in self.functions:
                found[self.functions[w]] = False
        return found, [gone[k] for k in sorted(gone)]
