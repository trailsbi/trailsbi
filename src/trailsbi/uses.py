# SPDX-License-Identifier: Apache-2.0
"""What each object of a semantic model uses: what its DAX names, and what its properties name.

This covers every place in Microsoft's object model that can refer to a field, so it sees more than
the DAX of measures and calculated columns: KPIs, detail rows, calculation groups' selection
expressions, security, calendars, aggregations and so on. Lineage, Health and the snapshot use it.
"""

from __future__ import annotations

from dataclasses import dataclass

from .references import References
from .tmdl import split_col_ref
from .utils import unquote


@dataclass
class Use:
    holder: object  # the ModelObject that uses it
    dep: object  # the ModelObject it uses, or None
    prop: str  # the Microsoft property it's in
    dax: bool
    ambiguous: bool = False
    missing: dict | None = None  # what is named, when there is no such thing


def uses(objects, refs: References | None = None) -> list:
    """Everything the objects use, in order. A model without tables (a live connection) uses nothing."""
    refs = refs or References(objects)
    out = []
    for o in objects:
        home = o.name if o.kind in ("table", "tablePermission") else _table_of(o)
        for e in o.expressions:
            if e["language"] == "DAX":
                found, gone = refs.dax(e["text"], home)
                out += [Use(o, dep, e["property"], True, ambiguous) for dep, ambiguous in found.items()]
                out += [Use(o, None, e["property"], True, missing=what) for what in gone]
        for prop, named in _named(o, home):
            dep, what = refs.named(*named)
            out.append(Use(o, dep, prop, False, missing=what))
            if prop == "variations" and dep and dep.kind == "hierarchy":
                out[-1:] = [Use(o, c, prop, False) for c in refs.level_columns(dep)]
    return out


def _table_of(o) -> str:
    while o.parent:
        o = o.parent
    return o.name if o.kind == "table" else ""


def _named(o, home: str) -> list:
    """[(property, (kind, table, name))] of what the object's properties name."""
    p, out = o.props, []
    if o.kind == "column":
        for v in _dicts(p.get("variations")):
            out += [("variations", x) for x in _hierarchy(v.get("defaultHierarchy"))]
            out += [("variations", x) for x in _column(v.get("defaultColumn"), home)]
        alternate = p.get("alternateOf")
        if isinstance(alternate, dict):
            out += [("alternateOf", x) for x in _column(alternate.get("baseColumn"), home)]
            base = alternate.get("baseTable")
            if isinstance(base, str) and base:
                out.append(("alternateOf", ("table", unquote(base), unquote(base))))
        details = p.get("relatedColumnDetails")
        if isinstance(details, dict):
            for key in ("groupByColumn", "groupByColumns"):
                out += [("relatedColumnDetails", ("column", home, n)) for n in _names(details.get(key))]
    elif o.kind == "calendar":
        for key in ("calendarColumnGroup", "calendarColumnGroups"):
            for group in _dicts(p.get(key)):
                for k, v in group.items():
                    if "column" in k.lower():
                        out += [("calendarColumnGroups", ("column", home, n)) for n in _names(v)]
    elif o.kind == "expression":
        out += [("parameterValuesColumn", x) for x in _column(p.get("parameterValuesColumn"), "")]
    elif o.kind == "tablePermission" and isinstance(p.get("columnPermissions"), dict):
        out += [("columnPermissions", ("column", home, str(n))) for n in p["columnPermissions"]]
    return sorted(out, key=str)


def _dicts(value) -> list:
    """The objects in a property that holds one, a list of them, or them by name."""
    if isinstance(value, list):
        return [x for x in value if isinstance(x, dict)]
    if isinstance(value, dict):
        inside = list(value.values())
        return inside if inside and all(isinstance(x, dict) for x in inside) else [value]
    return []


def _names(value) -> list:
    """Column names: one, a list, or Microsoft's {"groupingColumn": name} objects."""
    if isinstance(value, str) and value:
        return [unquote(value)]
    if isinstance(value, list):
        return [n for x in value for n in _names(x)]
    if isinstance(value, dict):
        return [n for x in value.values() if isinstance(x, (str, list)) for n in _names(x)]
    return []


def _column(value, home: str) -> list:
    """A reference to a column: Table.Column in TMDL, an object in model.bim."""
    if isinstance(value, dict):
        table, name = value.get("table") or home, value.get("column")
    elif isinstance(value, str) and value:
        table, name = split_col_ref(value)
        if not name:
            table, name = home, unquote(value)
    else:
        return []
    return [("column", str(table), str(name))] if name else []


def _hierarchy(value) -> list:
    if isinstance(value, dict):
        table, name = value.get("table"), value.get("hierarchy")
    elif isinstance(value, str):
        table, name = split_col_ref(value)
    else:
        return []
    return [("hierarchy", str(table), str(name))] if table and name else []
