# SPDX-License-Identifier: Apache-2.0
"""Writes code and definitions in a form that can be compared across a diff's two sides.

Every reference is replaced by what it points at, so following a rename is no change, and a name
that now means something else is one. Comments, spacing and letter case don't count in code.
"""

from __future__ import annotations

import re

from .dax import DAX_KW, dax_clean, function_parts
from .powerquery import m_steps, m_tokens
from .side import Side
from .tmdl import split_col_ref
from .utils import unquote

_DAX = re.compile(
    r"""(?P<str>"(?:[^"]|"")*")"""
    r"""|(?P<skip>\s+|//[^\n]*|--[^\n]*|/\*.*?\*/)"""
    r"""|(?P<qcol>(?:'(?:[^']|'')+'[ \t]*|[^\W\d]\w*)\[(?:[^\]]|\]\])+\])"""
    r"""|(?P<col>\[(?:[^\]]|\]\])+\])"""
    r"""|(?P<tab>'(?:[^']|'')+')"""
    r"""|(?P<word>[^\W\d][\w.]*)"""
    r"""|(?P<num>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)"""
    r"""|(?P<sym>.)""",
    re.S,
)
_VAR = re.compile(r"\bVAR\s+([^\W\d]\w*)", re.I)


class Named:
    """A name in DAX and what it resolves to."""

    __slots__ = ("exact", "id", "kind", "name", "table")

    def __init__(self, kind, table, name, found, exact=True):
        self.kind, self.table, self.name = kind, table, name
        self.id, self.exact = found, exact  # exact: False when it's a column of some other table


def _unbracket(text: str) -> str:
    return text[1:-1].replace("]]", "]")


def dax_tokens(text: str, home: str, refs, local: dict):
    """The expression's tokens: text, or a Named for each name it has."""
    parameters, _code = function_parts(dax_clean(text)) or (set(), "")
    variables = {v.lower() for v in _VAR.findall(text)} | parameters
    raw = [m for m in _DAX.finditer(text) if m.lastgroup != "skip"]
    for i, m in enumerate(raw):
        kind, s = m.lastgroup, m.group()
        before = raw[i - 1].group() if i else ""
        after = raw[i + 1].group() if i + 1 < len(raw) else ""
        if kind == "qcol":
            at = s.index("[", s.rindex("'") if s.startswith("'") else 0)
            table, name = unquote(s[:at].strip()), _unbracket(s[at:])
            if not s.startswith("'") and table.upper() in DAX_KW:
                yield table.upper()
                yield _bare(name, home, refs, local)
            else:
                yield _qualified(table, name, refs, local)
        elif kind == "col":
            yield s.lower() if before == "." else _bare(_unbracket(s), home, refs, local)
        elif kind == "tab":
            name = unquote(s)
            t = refs.table_or_calendar(name) if refs else None
            yield Named("table", name, name, t.sid if t else None)
        elif kind == "word":
            low = s.lower()
            if after == "(":
                f = refs.functions.get(low) if refs else None
                yield Named("function", "", s, f.sid) if f else Named("call", "", s, None)
            elif low in variables or s.upper() in DAX_KW:
                yield low
            else:
                t = refs.table_or_calendar(low) if refs else None
                yield Named("word", s, s, t.sid if t else None)
        else:
            yield s


def _qualified(table, name, refs, local) -> Named:
    low = name.lower()
    if refs:
        c = refs.column(table, name)
        if c:
            return Named("column", table, name, c.sid)
        if low in local:
            return Named("column", table, name, local[low])
        m = refs.measure_by_name.get(low)
        if m:
            return Named("column", table, name, m.sid)
    return Named("column", table, name, local.get(low))


def _bare(name, home, refs, local) -> Named:
    low = name.lower()
    if low in local:
        return Named("measure", "", name, local[low])
    if not refs:
        return Named("measure", "", name, None)
    hit = refs.measure_by_name.get(low) or refs.column(home, name)
    if hit:
        return Named("measure", "", name, hit.sid)
    several = [o for t, o in refs.columns_by_name.get(low, ()) if t not in refs.auto]
    return Named("measure", "", name, several[0].sid if len(several) == 1 else None, exact=False)


def dax(side: Side, oid: str, text: str, other: Side | None = None, there: str | None = None) -> list:
    """`there` is the same object on the other side: a name that only means something there is
    written as that, so a reference that broke, or was fixed, is no change to the code."""
    refs, local = side.names_for(oid)
    out = []
    for t in dax_tokens(text, side.home(oid), refs, local):
        if not isinstance(t, Named):
            out.append(t if t.startswith('"') else t.lower())
            continue
        found = _elsewhere(t, other, there) if other else None
        # A column's name that a measure now has is an error, not another meaning.
        error = t.id and found and _kind(side, t.id) == "measure" and _kind(other, found) == "column"
        if t.id and not error:
            out.append("#" + side.tok(t.id))
        elif found:
            out.append("#" + other.tok(found))
        elif t.kind == "column":
            table = refs.tables.get(t.table.lower()) if refs else None
            out.append(f"#{side.tok(table.sid)}[{t.name}]" if table else f"{t.table}[{t.name}]".lower())
        else:
            out.append(("[" + t.name + "]" if t.kind == "measure" else t.name).lower())
    return out


def _kind(side: Side, oid: str) -> str:
    return side.get(oid).get("kind", "")


def _elsewhere(t: Named, other: Side, there: str) -> str | None:
    refs, local = other.names_for(there)
    if not refs:
        return None
    if t.kind == "column":
        return _qualified(t.table, t.name, refs, local).id
    if t.kind == "measure":
        return _bare(t.name, other.home(there), refs, local).id
    found = refs.functions.get(t.name.lower()) if t.kind == "call" else refs.table_or_calendar(t.name)
    return found.sid if found else None


def m_names(side: Side, model: str | None) -> dict:
    """{name: ID} of the queries, parameters and tables Power Query code may name."""
    refs = side.refs.get(model)
    if not refs:
        return {}
    out = {o.name: o.sid for o in refs.tables.values()}
    out.update({o.name: o.sid for o in refs.expressions.values()})
    return out


def m_references(code: str, names) -> list:
    """The names in `names` that the code refers to, and not as a step, a field or a function."""
    toks = m_tokens(code)
    own = {s["name"] for s in m_steps(code, toks)}
    out = []
    for j, (kind, val, _s, _e) in enumerate(toks):
        before = toks[j - 1][1] if j else ""
        after = toks[j + 1][1] if j + 1 < len(toks) else ""
        field = before == "[" and after == "]" or after == "=" and before in ("[", ",")
        if kind in ("id", "qid") and val in names and val not in own and not field:
            out.append((j, val))
    return out


def m(side: Side, oid: str, code: str, other: Side | None = None, there: str | None = None) -> list:
    names = {n: side.tok(i) for n, i in m_names(side, side.model_of(oid)).items()}
    if other:
        names = {**{n: other.tok(i) for n, i in m_names(other, other.model_of(there)).items()}, **names}
    out = [(kind, val) for kind, val, _s, _e in m_tokens(code)]
    for j, val in m_references(code, names):
        out[j] = ("#", names[val])
    return [("id" if k == "qid" else k, v) for k, v in out]


def expression(side: Side, oid: str, e: dict, other: Side | None = None, there: str | None = None) -> list:
    if e["language"] == "DAX":
        return dax(side, oid, e["text"], other, there)
    return m(side, oid, e["text"], other, there) if e["language"] == "M" else e["text"].split()


# ---------------------------------------------------------------- properties


_HOLDS = {"columnPermissions": "columns"}  # else the property is called what it holds
_NAMED_KINDS = {"table": "tables", "column": "columns", "measure": "measures", "hierarchy": "hierarchies"}
_NAMED_KINDS.update({"level": "levels", "expression": "expressions", "queryGroup": "queryGroups"})


class Renames:
    """What the objects of a model were renamed to. A name counts only in the table it's in."""

    def __init__(self):
        self.of = {}  # {(what it is, its table's old name): {old name: new name}}; old ones in lower case

    def add(self, kind: str, table: str, old: str, new: str) -> None:
        what = _NAMED_KINDS.get(kind)
        if what:
            self.of.setdefault((what, "" if what == "tables" else table.lower()), {})[old.lower()] = new

    def name(self, what: str, table: str, name: str) -> str:
        return self.of.get((what, "" if what == "tables" else table.lower()), {}).get(name.lower(), name)

    def field(self, table: str, name: str) -> str:
        found = (self.name(what, table, name) for what in ("columns", "measures", "hierarchies"))
        return next((x for x in found if x != name), name)

    def follow(self, value, key: str, table: str):
        """A property that names objects, as it would be after the renames. `table` is the one it's in."""
        if isinstance(value, list):
            return [self.follow(x, key, table) for x in value]
        if isinstance(value, str):
            t, c = split_col_ref(value)
            if t and c:
                return f"{self.name('tables', '', t)}.{self.field(t, c)}"
            name = unquote(value)
            if key in ("table", "baseTable"):
                return self.name("tables", "", name)
            if key == "expressionSource":
                return self.name("expressions", "", name)
            if key == "queryGroup":
                return self.name("queryGroups", "", name)
            return (
                value
                if key in ("entityName", "schemaName", "caption", "description")
                else self.field(table, name)
            )
        if not isinstance(value, dict):
            return value
        if isinstance(value.get("table"), str):
            table = value["table"]
        what = _HOLDS.get(key, key)
        if what == "tables":
            return {self.name("tables", "", k): self.follow(v, "", k) for k, v in value.items()}
        if what in ("columns", "measures", "hierarchies", "levels"):
            return {self.name(what, table, k): self.follow(v, "", table) for k, v in value.items()}
        return {k: self.follow(v, k, table) for k, v in value.items()}


def prop(side: Side, value):
    """A property's value, with IDs replaced by what they are called on both sides."""
    if isinstance(value, str):
        return side.tok(value)
    if isinstance(value, list):
        return [prop(side, x) for x in value]
    if isinstance(value, dict):
        return {k: prop(side, v) for k, v in value.items()}
    return value


# ---------------------------------------------------------------- report definitions

_KINDS = {"Column": "column", "Measure": "measure", "GroupRef": "column"}
_IGNORED = {"$schema", "nativeQueryRef"}
_COPIES = re.compile(r"cached.*|valueMap", re.I)  # of values the filter itself holds


class Definition:
    """Rewrites report JSON. `by_name` keeps the names fields have in the file, for when a side's
    model isn't known and there is nothing else to compare by."""

    def __init__(self, side: Side, report: str, by_name: bool, other: Definition | None = None):
        self.side, self.by_name = side, by_name
        self.other = other  # the same report on the other side, for names that only mean something there
        self.refs = side.refs.get(side.items[report].get("semanticModel") or "")
        self.local = side.local.get(report, {})

    def field(self, kind, table, name) -> str:
        for d in (self, self.other):
            found = d.resolved(kind, table, name) if d else None
            if found:
                return found
        if kind == "level":
            name = ".".join(str(x) for x in name)
        return f"{kind} {self.table(table)}[{name}]".lower()

    def resolved(self, kind, table, name) -> str | None:
        low = str(name).lower()
        if kind == "measure" and low in self.local:
            return "#" + self.side.tok(self.local[low])
        if self.refs and not self.by_name:
            found, _gone = self.refs.field(kind, str(table or ""), name)
            if found:
                return "#" + self.side.tok(found.sid)
        return None

    def by_text(self, text: str) -> str:
        """Text that names a field the way queries do, such as Sales.Amount or Sum(Sales.Amount)."""
        m = re.fullmatch(r"(?s)(\w+\()?(.*?)(\))?", text)
        before, inside, after = m.group(1) or "", m.group(2), m.group(3) or ""
        if bool(before) != bool(after):
            before, inside, after = "", text, ""
        for dot in [i for i, c in enumerate(inside) if c == "."]:
            for d in (self, self.other):
                for kind in ("column", "measure"):
                    found = d.resolved(kind, inside[:dot], inside[dot + 1 :]) if d else None
                    if found:
                        return f"{before}{found}{after}"
        return text

    def table(self, name) -> str:
        for d in (self, self.other):
            t = d.refs.tables.get(str(name).lower()) if d and d.refs and not d.by_name else None
            if t:
                return "#" + d.side.tok(t.sid)
        return str(name).lower()

    def write(self, value):
        strings = {}
        self._references(value, {}, strings)
        return self._write(value, {}, strings)

    def _entity(self, e, aliases):
        sr = e.get("SourceRef") if isinstance(e, dict) else None
        if isinstance(sr, dict):
            return sr.get("Entity") or aliases.get(sr.get("Source"))
        return None

    def _aliases(self, value, aliases):
        if isinstance(value.get("From"), list):
            found = {f.get("Name"): f.get("Entity") for f in value["From"] if isinstance(f, dict)}
            return {**aliases, **{k: v for k, v in found.items() if k and v}}
        return aliases

    def _one(self, value, aliases):
        """What a field's JSON says, or None when it isn't a field."""
        for key, kind in _KINDS.items():
            x = value.get(key)
            if isinstance(x, dict) and "Property" in x:
                table = self._entity(x.get("Expression"), aliases)
                if table:
                    return self.field(kind, table, x["Property"])
                date = self._date(x.get("Expression"), aliases)
                if date:
                    return f"{date}.{x['Property']}"
        x = value.get("HierarchyLevel")
        if isinstance(x, dict):
            h = (x.get("Expression") or {}).get("Hierarchy") or {}
            table = self._entity(h.get("Expression"), aliases)
            if table:
                return self.field("level", table, (h.get("Hierarchy"), x.get("Level")))
            date = self._date(h.get("Expression"), aliases)
            if date:
                return f"{date}.{h.get('Hierarchy')}.{x.get('Level')}"
        return None

    def _date(self, e, aliases):
        """A date column, where its automatic date table is meant."""
        v = e.get("PropertyVariationSource") if isinstance(e, dict) else None
        table = self._entity(v.get("Expression"), aliases) if isinstance(v, dict) else None
        return f"{self.field('column', table, v.get('Property'))}.{v.get('Name')}" if table else None

    def _references(self, value, aliases, out):
        """{the text a field goes by elsewhere in the definition: the field}"""
        if isinstance(value, dict):
            aliases = self._aliases(value, aliases)
            field = value.get("field") if isinstance(value.get("field"), dict) else value
            found = self._one(field, aliases)
            for key in ("queryRef", "Name"):
                if found and isinstance(value.get(key), str):
                    out[value[key]] = found
            for v in value.values():
                self._references(v, aliases, out)
        elif isinstance(value, list):
            for v in value:
                self._references(v, aliases, out)

    def _write(self, value, aliases, strings):
        if isinstance(value, list):
            return [self._write(v, aliases, strings) for v in value]
        if not isinstance(value, dict):
            return strings.get(value, value) if isinstance(value, str) else value
        aliases = self._aliases(value, aliases)
        out = {}
        found = self._one(value, aliases)
        for k, v in value.items():
            if k in _IGNORED or _COPIES.fullmatch(k):
                continue
            if found and (k in _KINDS or k == "HierarchyLevel"):
                out["field"] = found
                if k == "GroupRef":
                    out["GroupedColumns"] = self._write(v.get("GroupedColumns"), aliases, strings)
            elif k == "From" and isinstance(v, list):
                out[k] = sorted(
                    self.table(f.get("Entity")) for f in v if isinstance(f, dict) and f.get("Entity")
                )
                other = [f for f in v if not (isinstance(f, dict) and f.get("Entity"))]
                out["FromOther"] = self._write(other, aliases, strings)
            elif k == "SourceRef" and isinstance(v, dict):
                out[k] = self.table(v.get("Entity") or aliases.get(v.get("Source")) or v.get("Source"))
            elif k in ("queryRef", "metadata") and isinstance(v, str):
                out[k] = strings.get(v) or self.by_text(v)
            elif k == "queryRefs" and isinstance(v, list):
                out[k] = [strings.get(x) or self.by_text(x) if isinstance(x, str) else x for x in v]
            else:
                out[k] = self._write(v, aliases, strings)
        return out


def picked(value, aliases=None) -> dict:
    """{field: the values picked for it} in the filters and slicers a report's JSON holds."""
    out = {}
    aliases = aliases or {}

    def each(x, inside):
        """The fields and the constants in a condition."""
        if isinstance(x, list):
            for y in x:
                each(y, inside)
        elif isinstance(x, dict):
            c = x.get("Column") or x.get("Measure")
            if isinstance(c, dict) and "Property" in c:
                ref = (c.get("Expression") or {}).get("SourceRef") or {}
                table = ref.get("Entity") or aliases.get(ref.get("Source")) or ""
                inside[0].append(f"{table}[{c['Property']}]")
            elif isinstance(x.get("HierarchyLevel"), dict):
                h = (x["HierarchyLevel"].get("Expression") or {}).get("Hierarchy") or {}
                v = (h.get("Expression") or {}).get("PropertyVariationSource") or h
                ref = (v.get("Expression") or {}).get("SourceRef") or {}
                table = ref.get("Entity") or aliases.get(ref.get("Source")) or ""
                name = v.get("Property") or h.get("Hierarchy")
                inside[0].append(f"{table}[{name}] {x['HierarchyLevel'].get('Level')}")
            elif isinstance(x.get("Literal"), dict):
                inside[1].append(shown(x["Literal"].get("Value")))
            else:
                for y in x.values():
                    each(y, inside)

    if isinstance(value, dict):
        if isinstance(value.get("From"), list):
            aliases = {f.get("Name"): f.get("Entity") for f in value["From"] if isinstance(f, dict)}
        for k, v in value.items():
            if k == "Where":
                fields, values = inside = [], []
                each(v, inside)
                if fields and values:
                    out.setdefault(", ".join(dict.fromkeys(fields)), []).extend(values)
            else:
                for field, values in picked(v, aliases).items():
                    out.setdefault(field, []).extend(values)
    elif isinstance(value, list):
        for x in value:
            for field, values in picked(x, aliases).items():
                out.setdefault(field, []).extend(values)
    return out


def shown(value) -> str:
    """A constant as a person writes it: 'North' is North, 5L is 5."""
    text = str(value)
    if len(text) > 1 and text[0] == text[-1] == "'":
        return text[1:-1].replace("''", "'")
    number = re.fullmatch(r"(-?\d+(?:\.\d+)?)[LDM]", text)
    return number.group(1) if number else text


def picked_changes(old, new) -> list:
    """The fields whose picked values differ, with the values on both sides."""
    a, b = picked(old), picked(new)
    out = []
    for field in sorted({*a, *b}):
        x, y = sorted(set(a.get(field, ()))), sorted(set(b.get(field, ())))
        if x != y:
            out.append({"field": field, "old": x, "new": y})
    return out


def literal(props: dict, name: str):
    """A formatting property that is a constant, without its quotes."""
    try:
        value = props[name]["expr"]["Literal"]["Value"]
    except (KeyError, TypeError):
        return None
    if isinstance(value, str) and len(value) > 1 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    return value


def date_hierarchies(value) -> list:
    """[(table, column, hierarchy)] of the automatic date hierarchies that a report's JSON shows."""
    out, aliases = [], {}

    def walk(x, inside):
        if isinstance(x, list):
            for y in x:
                walk(y, inside)
        elif isinstance(x, dict):
            for f in x["From"] if isinstance(x.get("From"), list) else ():
                if isinstance(f, dict):
                    aliases[f.get("Name")] = f.get("Entity")
            v = x.get("PropertyVariationSource")
            if isinstance(v, dict):
                ref = (v.get("Expression") or {}).get("SourceRef") or {}
                table = ref.get("Entity") or aliases.get(ref.get("Source"))
                if table:
                    out.append((str(table), str(v.get("Property")), inside))
            for y in x.values():
                walk(
                    y,
                    str(x.get("Hierarchy") or inside) if not isinstance(x.get("Hierarchy"), dict) else inside,
                )

    walk(value, "Date Hierarchy")
    return out


# Which property of a link holds its target, by the link's type, and what that is.
_TARGETS = {
    "PageNavigation": ("navigationSection", "page"),
    "Drillthrough": ("drillthroughSection", "page"),
    "Bookmark": ("bookmark", "bookmark"),
}


def links(definition: dict) -> list:
    """[(what it opens: page or bookmark, its name)] of a visual's links that are on."""
    v = definition.get("visual")
    if not isinstance(v, dict):
        config = definition.get("config")
        v = config.get("singleVisual") if isinstance(config, dict) else None
    if not isinstance(v, dict):
        return []
    objects = v.get("visualContainerObjects") or v.get("vcObjects") or {}
    out = []
    for x in _properties(objects, "visualLink"):
        target = _TARGETS.get(literal(x, "type"))
        if target and literal(x, "show") == "true" and literal(x, target[0]):
            out.append((target[1], literal(x, target[0])))
    for x in _properties(objects, "visualTooltip"):
        if literal(x, "section") and literal(x, "type") != "Default" and literal(x, "show") != "false":
            out.append(("page", literal(x, "section")))
    return out


def _properties(objects, name) -> list:
    found = objects.get(name) if isinstance(objects, dict) else None
    out = [x.get("properties") for x in found or [] if isinstance(x, dict)] if isinstance(found, list) else []
    return [x for x in out if isinstance(x, dict)]
