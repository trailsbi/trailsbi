# SPDX-License-Identifier: Apache-2.0
"""The objects a semantic model holds, under Microsoft's names: the tag Power BI keeps on each, its
properties and its expressions. Both loaders fill the same list, so a model gives the same objects
whether it is stored as TMDL or as model.bim.

Left out is only what an object's name and place already say.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .embed import is_embedded_bim_table
from .tmdl import dedent, parse_tmdl_text, split_col_ref
from .utils import as_text, plain_text, read_text, unquote

# Objects directly under the model, and those a table holds.
_MODEL_KINDS = (
    "table",
    "expression",
    "function",
    "relationship",
    "role",
    "perspective",
    "cultureInfo",
    "queryGroup",
    "dataSource",
)
_TABLE_KINDS = ("column", "measure", "hierarchy", "calculationItem", "partition", "calendar")

# Expressions by the property that holds them. Microsoft's object model also wraps some in an
# object of their own: {"formatStringDefinition": {"expression": "..."}}.
_LANGUAGE = {
    "formatStringDefinition": "DAX",
    "detailRowsDefinition": "DAX",
    "defaultDetailRowsDefinition": "DAX",
    "targetExpression": "DAX",
    "statusExpression": "DAX",
    "trendExpression": "DAX",
    "noSelectionExpression": "DAX",
    "multipleOrEmptySelectionExpression": "DAX",
    "filterExpression": "DAX",
    "sourceExpression": "M",
    "pollingExpression": "M",
    "dataCoverageDefinition": "DAX",
    "query": "SQL",
}
_OWN_LANGUAGE = {"expression": "M"}  # everything else with an expression of its own is DAX

_NUMBERS = {
    "compatibilityLevel",
    "ordinal",
    "precedence",
    "displayOrdinal",
    "dataCategoryOrdinal",
    "tableDetailPosition",
    "rollingWindowPeriods",
    "incrementalPeriods",
    "incrementalPeriodsOffset",
    "maxParallelismPerRefresh",
    "maxParallelismPerQuery",
    "maxConnections",
    "dataSourceDefaultMaxConnections",
    "timeout",
}
# Names of other objects: text, whatever a file may hold in their place.
_NAMES = {"sortByColumn", "column", "expressionSource", "sourceColumn", "entityName", "schemaName"}
_BLOCKS = {"calculationGroup", "kpi", "refreshPolicy", "translations"}  # empty when nothing is in them
_PLURAL = {
    "extendedProperty": "extendedProperties",
    "perspectiveTable": "tables",
    "perspectiveColumn": "columns",
    "perspectiveMeasure": "measures",
    "perspectiveHierarchy": "hierarchies",
}
# Left out everywhere, and what a kind holds that is an object of its own (or said by its place).
_LEFT_OUT = {
    "name",
    "lineageTag",
    "levels",
}
_HELD = {
    "table": {"columns", "measures", "hierarchies", "partitions", "calendars"},
    "calculationGroup": {"calculationItems"},
    "role": {"tablePermissions"},
    "relationship": {"fromTable", "fromColumn", "toTable", "toColumn"},
    "queryGroup": {"folder"},
    "expression": {"kind"},
}


@dataclass(eq=False)
class ModelObject:
    kind: str
    name: str
    tag: str = ""  # lineageTag
    parent: ModelObject | None = None
    ends: tuple = ()  # a relationship's (from table, from column, to table, to column)
    props: dict = field(default_factory=dict)
    expressions: list = field(default_factory=list)  # {property, language, text}
    sid: str = ""  # its stable ID, set by ids.model_ids
    tags: list = field(default_factory=list)  # every lineageTag its files give it


class ObjectList:
    """A model's objects in file order; what holds an object comes before it."""

    def __init__(self):
        self._objects = {}
        self.props = {}  # the model's and database's own
        self.unknown = []  # (kind, name, lines) of objects of kinds that aren't known

    def __iter__(self):
        return iter(self._objects.values())

    def __len__(self):
        return len(self._objects)

    def add(self, kind, name, parent=None, tag="", ends=(), found=None) -> ModelObject:
        """The new object, or the one already here: TMDL may declare a table in several files.
        `found` is its (properties, expressions)."""
        key = (kind, name.lower(), id(parent), ends)
        obj = self._objects.setdefault(key, ModelObject(kind, name, "", parent, ends))
        for x in tag if isinstance(tag, list) else [tag]:
            if x and x not in obj.tags:
                obj.tags.append(x)
        obj.tag = obj.tags[0] if obj.tags else ""
        props, expressions = found or ({}, [])
        obj.props.update(props)
        obj.expressions += expressions
        return obj


def _take_expressions(value: dict, path: str, out: list) -> dict:
    """`value` without its expressions, which go to `out`."""
    kept = {}
    for key, v in value.items():
        here = f"{path}.{key}" if path else key
        language = _LANGUAGE.get(key)
        if language and isinstance(v, (str, list)):
            out.append({"property": here, "language": language, "text": _lines(v)})
        elif (
            language and isinstance(v, dict) and isinstance(v.get("expression", v.get("value")), (str, list))
        ):
            text = v.get("expression", v.get("value"))
            out.append({"property": here, "language": language, "text": _lines(text)})
            rest = {k: x for k, x in v.items() if k not in ("expression", "value")}
            rest = _take_expressions(rest, here, out)
            if rest:
                kept[key] = rest
        elif isinstance(v, dict) and key not in ("annotations", "extendedProperties"):
            rest = _take_expressions(v, here, out)
            if rest or not v:
                kept[key] = rest
        else:
            kept[key] = v
    return kept


def _lines(value) -> str:
    return dedent((as_text(value) or "").replace("\r\n", "\n").split("\n"))


def _found(kind: str, props: dict, own_expression=None, name="expression") -> tuple:
    """(properties, expressions) of an object, in a fixed order."""
    expressions = []
    if own_expression is not None:
        language = _OWN_LANGUAGE.get(kind, "DAX")
        expressions.append({"property": name, "language": language, "text": _lines(own_expression)})
    props = _take_expressions(props, "", expressions)
    return props, sorted(expressions, key=lambda e: (e["property"] != name, e["property"]))


# ---------------------------------------------------------------- TMDL


def _tmdl_value(key: str, v, inside: str = ""):
    many = key == "column" and inside == "calendarColumnGroup" and isinstance(v, list)
    if key in _NAMES and not isinstance(v, str) and not many:  # given twice, or with something inside it
        v = v[-1] if isinstance(v, list) else v
        v = v if isinstance(v, str) else ""
    if isinstance(v, dict):
        return {k: _tmdl_value(k, x, key) for k, x in v.items() if k not in _LEFT_OUT}
    if isinstance(v, list):
        return [_tmdl_value(key, x) for x in v]
    if v is True:
        return {} if key in _BLOCKS else True
    if v in ("true", "false"):
        return v == "true"
    if key in _NUMBERS and re.fullmatch(r"-?\d+", v):
        return int(v)
    quoted = re.fullmatch(r"'(?:[^']|'')*'", v)  # one name, unlike 'My table'.'My column'
    return unquote(v) if quoted and key not in _LANGUAGE and key != "formatString" else v


def _tmdl_props(o: dict, held=()) -> dict:
    """An object's properties, with the named objects inside it that aren't in `held`."""
    props = {k: _tmdl_value(k, v) for k, v in o.get("own", {}).items() if k not in _LEFT_OUT}
    if o.get("desc"):
        props["description"] = o["desc"]
    for ch in o["children"]:
        if ch["kw"] in held or ch["kw"] in _LEFT_OUT:
            continue
        key = _PLURAL.get(ch["kw"], ch["kw"] + "s")
        if ch["kw"] in ("annotation", "extendedProperty"):
            value = _json_text(ch["expr"] or "") if ch["kw"] == "extendedProperty" else ch["expr"] or ""
        else:
            value = _tmdl_props(ch)
            if ch["kw"] == "member" and ch["expr"]:
                value["memberType"] = ch["expr"]
            elif ch["kw"] == "columnPermission" and ch["expr"]:
                value["metadataPermission"] = ch["expr"]
        props.setdefault(key, {})[ch["name"]] = value
    return props


def _json_text(text: str):
    try:
        return json.loads(text)
    except ValueError:
        return text


def add_tmdl(tree: list, objects: ObjectList) -> None:
    """Adds the objects in a parsed TMDL file."""
    for o in tree:
        kind = o["kw"]
        if kind in ("model", "database"):
            add_tmdl(o["children"], objects)
            _merge(objects.props, _tmdl_props(o, _MODEL_KINDS))
        elif kind == "annotation":
            _merge(objects.props, {"annotations": {o["name"]: o["expr"] or ""}})
        elif kind in _MODEL_KINDS:
            ends, held = (), ()
            if kind == "relationship":
                ends = split_col_ref(plain_text(o["props"].get("fromColumn"))) + split_col_ref(
                    plain_text(o["props"].get("toColumn"))
                )
            elif kind == "table":
                held = _TABLE_KINDS
            elif kind == "role":
                held = ("tablePermission",)
            props = _tmdl_props(o, held)
            for k in _HELD.get(kind, ()):
                props.pop(k, None)
            if kind == "cultureInfo":
                props = _tmdl_culture(o, props)
            own = o["expr"] if kind in ("expression", "function") else None
            obj = objects.add(kind, o["name"], None, _tmdl_tag(o), ends, _found(kind, props, own))
            for ch in o["children"]:
                if kind == "table" and ch["kw"] in _TABLE_KINDS:
                    if ch["props"].get("type") != "rowNumber":
                        held_obj = objects.add(
                            ch["kw"], ch["name"], obj, _tmdl_tag(ch), (), _tmdl_found(ch["kw"], ch)
                        )
                        for lv in ch["children"]:
                            if lv["kw"] == "level":
                                found = _found("level", _tmdl_props(lv))
                                objects.add("level", lv["name"], held_obj, _tmdl_tag(lv), (), found)
                elif kind == "role" and ch["kw"] == "tablePermission":
                    found = _found(ch["kw"], _tmdl_props(ch), ch["expr"], "filterExpression")
                    objects.add(ch["kw"], ch["name"], obj, "", (), found)


def _merge(into: dict, props: dict) -> None:
    for k, v in props.items():
        if isinstance(v, dict) and isinstance(into.get(k), dict):
            into[k].update(v)
        else:
            into[k] = v


def _tmdl_found(kind: str, o: dict) -> tuple:
    """(properties, expressions) of an object a table holds."""
    props = _tmdl_props(o, ("level",))
    if kind == "partition":
        source = props.pop("source", {})
        props["sourceType"] = (o["rest"] or "").strip() or "none"
        if not isinstance(source, dict):
            source = o["own"]["source"]
            source = {"value": source[-1] if isinstance(source, list) else source}
        return _partition(props, {"expression" if k == "value" else k: v for k, v in source.items()})
    if kind == "column" and o["expr"] is not None:
        props["type"] = "calculated"
    return _found(kind, props, o["expr"] if kind in ("column", "measure", "calculationItem") else None)


def _partition(props: dict, source: dict) -> tuple:
    source = {k: v for k, v in source.items() if k not in _LEFT_OUT}
    text = source.pop("expression", None)
    if source:
        props["source"] = source
    found, expressions = _found("partition", props)
    if isinstance(text, (str, list)):
        language = "DAX" if props["sourceType"] == "calculated" else "M"
        expressions.append({"property": "source.expression", "language": language, "text": _lines(text)})
    return found, expressions


def _tmdl_tag(o) -> list:
    tags = o.get("own", {}).get("lineageTag")
    return [unquote(x) for x in (tags if isinstance(tags, list) else [tags]) if isinstance(x, str)]


_TRANSLATED = ("caption", "description", "displayFolder")
_HOLDS_NAMES = {"model", "table", "column", "measure", "hierarchy", "level", "perspective", "role"}


def _tmdl_culture(o: dict, props: dict) -> dict:
    """A culture's properties. Its translations are objects inside an unnamed block."""
    inside = [ch for ch in o["children"] if ch["kw"] in _HOLDS_NAMES]
    held = {ch["kw"] + "s" for ch in inside}
    out = {k: v for k, v in props.items() if k not in held and k != "contentType"}
    if "translations" in out:
        out["translations"] = {ch["kw"]: _tmdl_translation(ch) for ch in inside}
    return out


def _tmdl_translation(o: dict) -> dict:
    out = {k: unquote(o["props"][k]) for k in _TRANSLATED if isinstance(o["props"].get(k), str)}
    for ch in o["children"]:
        key = "hierarchies" if ch["kw"] == "hierarchy" else ch["kw"] + "s"
        out.setdefault(key, {})[ch["name"]] = _tmdl_translation(ch)
    return out


def _bim_translation(x: dict) -> dict:
    out = {}
    for k, v in x.items():
        if k.startswith("translated"):
            out[k[10:11].lower() + k[11:]] = _bim_value(k, v)
        elif isinstance(v, list):
            named = [c for c in v if isinstance(c, dict) and isinstance(c.get("name"), str)]
            out[k] = {c["name"]: _bim_translation(c) for c in named}
    return out


_LINGUISTIC = re.compile(
    r"^(?P<indent>[ \t]+)linguisticMetadata[ \t]*=.*\n(?:(?P=indent)[ \t]+.*\n|[ \t]*\n)*", re.M
)


def add_culture(path, objects: ObjectList) -> None:
    """A culture file. Its linguistic metadata, which can be huge, is kept as it's written."""
    text = read_text(path).replace("\r\n", "\n") + "\n"
    start = re.search(r"^cultureInfo ", text, re.M)
    if not start:
        return
    text = text[start.start() :]
    metadata = _LINGUISTIC.search(text)
    tree = parse_tmdl_text(_LINGUISTIC.sub("", text))
    for o in tree[:1]:
        add_tmdl([o], objects)
        if metadata:
            lines = "\n".join(ln.strip() for ln in metadata.group().splitlines())
            objects.add(o["kw"], o["name"]).props["linguisticMetadata"] = lines


def add_database(text: str, objects: ObjectList) -> None:
    """database.tmdl, which declares an object without a name."""
    level = re.search(r"^\s+compatibilityLevel:\s*(\d+)", text, re.M)
    if level:
        objects.props["compatibilityLevel"] = int(level.group(1))


# ---------------------------------------------------------------- model.bim


def _bim_value(key: str, v):
    if key in _NAMES and not isinstance(v, str):
        return ""
    if isinstance(v, dict):
        return _bim_props(v, _HELD.get(key, ()))
    if isinstance(v, list):
        if all(isinstance(x, str) for x in v):
            return v if not v else as_text(v)
        if all(isinstance(x, dict) and isinstance(x.get("name"), str) for x in v):
            out = {}
            for x in v:
                if key in ("annotations", "extendedProperties"):
                    value = x.get("value")
                    out[x["name"]] = as_text(value) if isinstance(value, list) else value
                else:
                    out[x["name"]] = _bim_props(x)
            return out
        return [_bim_value("", x) for x in v]
    return v


def _bim_props(x: dict, held=()) -> dict:
    return {k: _bim_value(k, v) for k, v in x.items() if k not in _LEFT_OUT and k not in held}


def _bim_found(kind: str, x: dict) -> tuple:
    props = _bim_props(x, _HELD.get(kind, ()))
    if kind == "partition":
        source = dict(x.get("source") or {}) if isinstance(x.get("source"), dict) else {}
        props.pop("source", None)
        props["sourceType"] = source.pop("type", None) or "none"
        return _partition(props, {k: v if k == "expression" else _bim_value(k, v) for k, v in source.items()})
    if kind == "column":
        if props.get("type") == "data":
            del props["type"]
        if props.get("type") != "calculated":
            props.pop("expression", None)
    if kind == "cultureInfo" and "linguisticMetadata" in props:
        props["linguisticMetadata"] = x["linguisticMetadata"]
    if kind == "cultureInfo" and isinstance(x.get("translations"), dict):
        props["translations"] = {
            k: _bim_translation(v) for k, v in x["translations"].items() if isinstance(v, dict)
        }
    if kind == "tablePermission":
        return _found(kind, props, None, "filterExpression")
    own = props.pop("expression", None)
    return _found(kind, props, x.get("expression") if own is not None else None)


def add_bim(model: dict, objects: ObjectList) -> None:
    """Adds the objects in the model of a model.bim file."""

    def each(holder, key):
        some = holder.get(key) if isinstance(holder, dict) else None
        return [x for x in some if isinstance(x, dict)] if isinstance(some, list) else []

    def add(kind, x, parent=None, ends=()):
        tag = plain_text(x.get("lineageTag"))
        return objects.add(kind, plain_text(x.get("name")), parent, tag, ends, _bim_found(kind, x))

    lists = {
        "tables",
        "expressions",
        "functions",
        "relationships",
        "roles",
        "perspectives",
        "cultures",
        "queryGroups",
        "dataSources",
    }
    objects.props.update(_bim_props(model, lists))
    for tj in each(model, "tables"):
        if is_embedded_bim_table(tj):
            continue
        table = add("table", tj)
        for c in each(tj, "columns"):
            if c.get("type") != "rowNumber":
                add("column", c, table)
        for m in each(tj, "measures"):
            add("measure", m, table)
        for h in each(tj, "hierarchies"):
            hierarchy = add("hierarchy", h, table)
            for lv in each(h, "levels"):
                add("level", lv, hierarchy)
        for it in each(tj.get("calculationGroup") or {}, "calculationItems"):
            add("calculationItem", it, table)
        for p in each(tj, "partitions"):
            add("partition", p, table)
        for c in each(tj, "calendars"):
            add("calendar", c, table)
    for kind, key in (("expression", "expressions"), ("function", "functions")):
        for x in each(model, key):
            add(kind, x)
    for r in each(model, "relationships"):
        ends = tuple(str(r.get(k) or "") for k in ("fromTable", "fromColumn", "toTable", "toColumn"))
        add("relationship", r, ends=ends)
    for r in each(model, "roles"):
        role = add("role", r)
        for tp in each(r, "tablePermissions"):
            add("tablePermission", tp, role)
    for kind, key in (("perspective", "perspectives"), ("cultureInfo", "cultures")):
        for x in each(model, key):
            add(kind, x)
    for g in each(model, "queryGroups"):
        name = g.get("folder") or g.get("name")  # TMSL names a query group by its folder
        if name:
            objects.add("queryGroup", str(name), found=_bim_found("queryGroup", g))
    for d in each(model, "dataSources"):
        add("dataSource", d)
