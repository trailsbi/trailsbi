# SPDX-License-Identifier: Apache-2.0
"""Lists what changed between a diff's two sides. Each object has one entry, with everything about
it that changed."""

from __future__ import annotations

import re
from collections import Counter

from . import canon
from .side import REPORT_KINDS, Side

# What a change to a property can do: numbers, display, other or none.
_NUMBERS = {
    "dataType",
    "sourceColumn",
    "summarizeBy",
    "type",
    "fromColumn",
    "toColumn",
    "fromCardinality",
    "toCardinality",
    "crossFilteringBehavior",
    "isActive",
    "joinOnDateBehavior",
    "column",
    "isKey",
    "selection",
    "relyOnReferentialIntegrity",
    "securityFilteringBehavior",
    "calculationGroup",
    "mode",
    "sourceType",
    "source",
    "refreshPolicy",
    "calendarColumnGroup",
    "calendarColumnGroups",
    "alternateOf",
    "excludeFromModelRefresh",
    "fields",
    "filters",
    "visualInteractions",
    "pageBinding",
    "semanticModel",
    "connectionString",
    "kpi",
    "parameterValuesColumn",
    "discourageImplicitMeasures",
    "culture",
    "collation",
    "valueFilterBehavior",
    "selectionExpressionBehavior",
}
_OTHER = {
    "settings",
    "bookmarks",
    "resources",
    "copilot",
    "layout",
    "otherFiles",
    "otherObjects",
    "mobile",
    "linguisticMetadata",
    "compatibilityLevel",
    "detailRowsDefinition",
    "defaultDetailRowsDefinition",
}
_NONE = {"description", "queryGroup", "tag"}
# What no visual shows, on an object of a model.
_NOT_SHOWN = {
    "isHidden",
    "displayFolder",
    "isAvailableInMdx",
    "encodingHint",
    "sourceProviderType",
    "dataView",
}
# Expressions that change what a visual looks like, not its numbers.
_DISPLAY_CODE = {"formatStringDefinition"}
# Bookkeeping Power BI writes by itself, and what is said in another way.
_IGNORED = {
    *("annotations", "extendedProperties", "isNameInferred", "ordinal", "order", "sourceLineageTag"),
    *("changedProperty", "changedPropertys", "changedProperties"),
}
_NAMES_OBJECTS = {
    "variations",
    "alternateOf",
    "relatedColumnDetails",
    "calendarColumnGroup",
    "calendarColumnGroups",
    "parameterValuesColumn",
    "columnPermissions",
    "tables",
    "translations",
    "models",
    "source",
    "queryGroup",
}
# What TMDL and model.bim, or PBIR and a legacy report, state in the same way.
_SAME_IN_BOTH = {
    "dataType",
    "sourceColumn",
    "summarizeBy",
    "isHidden",
    "formatString",
    "description",
    "fromColumn",
    "toColumn",
    "isActive",
    "crossFilteringBehavior",
    "fields",
    "title",
    "visualType",
}
_OWN_NAME = {"tablePermission", "partition", "relationship", "reportFilters"}  # a name nobody gave it
_ORDERED = {"level": "hierarchy", "calculationItem": "table"}


def weight(prop: str, kind: str = "") -> str:
    """What a change to a property can do; `kind` is that of the object that has it."""
    if prop in _NONE or (prop in _NOT_SHOWN and kind not in REPORT_KINDS):
        return "none"
    if prop == "dataCategory" and kind == "table":  # marked as a date table
        return "numbers"
    if prop in _OTHER:
        return "other"
    if prop in _NUMBERS or prop in ("expression", "filterExpression", "modelPermission", "columnPermissions"):
        return "numbers"
    if prop in _DISPLAY_CODE:
        return "display"
    if "." in prop:  # an expression inside a block, such as kpi.targetExpression
        return "numbers"
    return "display"


def part(side: Side, oid: str) -> dict:
    o = side.get(oid)
    parent = o.get("parent") or ""
    out = {"id": oid, "name": o["name"], "parent": parent, "parentName": side.name(parent)}
    item = side.items.get(o.get("item") or "")
    if item:
        out["item"] = {k: item.get(k, "") for k in ("id", "kind", "name", "path")}
    return out


class Changes:
    def __init__(self, old: Side, new: Side, pairs: dict):
        self.old, self.new, self.pairs = old, new, pairs
        self.back = {b: a for a, (b, _how) in pairs.items()}
        self.notes = set()
        self.entries = {}  # {token: entry}
        self.reads = {}  # {paired new report: whether its fields are compared by name}
        self.renames = {}  # {old model: canon.Renames}
        for a, (b, _how) in pairs.items():
            if a in old.objects and old.name(a) != new.name(b):
                model = self.renames.setdefault(old.objects[a]["item"], canon.Renames())
                table = old.name(old.table_of(a) or "")
                model.add(old.objects[a]["kind"], table, old.name(a), new.name(b))
        for a, (b, how) in sorted(pairs.items(), key=lambda p: p[1][0]):
            self._pair(a, b, how)
        self._unpaired(old, new, set(pairs), "removed")
        self._unpaired(new, old, set(self.back), "added")
        for entry in self.entries.values():
            entry["details"].sort(key=lambda d: (d["property"] != "name", d["property"]))

    def ordered(self) -> list:
        return [self.entries[k] for k in sorted(self.entries)]

    def entry(self, change, kind, match, old, new, details=()):
        ident = (new or old)["id"]
        token = ident if new else "old:" + ident
        taken = {e["id"] for e in self.entries.values()}
        found = {
            "id": ident + "|old" if ident in taken else ident,
            "change": change,
            "kind": kind,
            "effect": "none",
            "match": match,
            "old": old,
            "new": new,
            "details": list(details),
            "holds": {},
            "touches": [],
        }
        self.entries[token] = found
        return found

    # ------------------------------------------------------------ what can be compared

    def compared(self, side: Side, oid: str) -> bool:
        """Whether both sides of what an object is in could be read."""
        item = side.get(oid).get("item") or oid
        if side.items.get(item, {}).get("kind") != "semanticModel":
            return True
        other = self.new if side is self.old else self.old
        there = self.pairs.get(item, (None,))[0] if side is self.old else self.back.get(item)
        return side.judged(item) and (there is None or other.judged(there))

    def by_name(self, report_old: str, report_new: str) -> bool:
        """Whether a report's fields have to be compared by name: a model isn't known, or the report
        now uses another one."""
        a = self.old.items[report_old].get("semanticModel")
        b = self.new.items[report_new].get("semanticModel")
        return not (self.old.judged(a) and self.new.judged(b) and self.old.tok(a) == self.new.tok(b))

    # ------------------------------------------------------------ paired objects

    def _pair(self, a, b, how):
        old, new = self.old, self.new
        if a in old.items:
            return self._pair_items(a, b)
        x, y = old.objects[a], new.objects[b]
        if not self.compared(old, a) or old.generated(a) or new.generated(b):
            return None
        details = []
        if x["name"] != y["name"] and x["kind"] not in _OWN_NAME:
            titled = x["kind"] != "visual" or (x["name"] and y["name"])
            property = "name" if titled else "title"
            details.append({"property": property, "old": x["name"] or None, "new": y["name"] or None})
        if x["kind"] in REPORT_KINDS:
            details += self._report_parts(a, b)
        else:
            details += self._expressions(a, b) + self._props(a, b)
        details += self._order(a, b)
        moved = old.tok(x["parent"]) != new.tok(y["parent"]) and x["kind"] not in ("tablePermission",)
        change = None
        if how == "recreated":
            change = "recreated"
            details.append({"property": "tag", "old": x["tag"], "new": y["tag"]})
        elif any(d["property"] == "name" for d in details):
            change = "renamed"
        elif moved:
            change = "moved"
        elif any(d.get("code") for d in details):
            change = "rewritten"
        elif details:
            change = "changed"
        for d in details:
            d.pop("code", None)
        if change:
            self.entry(change, y["kind"], how, part(old, a), part(new, b), details)
        return None

    def _expressions(self, a, b) -> list:
        mine = {e["property"]: e for e in self.old.objects[a].get("expressions", [])}
        theirs = {e["property"]: e for e in self.new.objects[b].get("expressions", [])}
        out = []
        for key in sorted({*mine, *theirs}):
            x, y = mine.get(key), theirs.get(key)
            d = {"property": key, "old": x and x["text"], "new": y and y["text"], "code": key in _MAIN}
            if not x or not y:
                out.append(d)
            elif canon.expression(self.old, a, x, self.new, b) != canon.expression(
                self.new, b, y, self.old, a
            ):
                if x["text"] == y["text"]:
                    d["note"] = "The text is the same, but a name in it now means something else."
                    d["code"] = True
                out.append(d)
        return out

    def _props(self, a, b) -> list:
        x, y = self.old.objects[a], self.new.objects[b]
        mine, theirs = x.get("props", {}), y.get("props", {})
        names = self.renames.get(x["item"], canon.Renames())
        table = x["name"] if x["kind"] == "tablePermission" else self.old.name(self.old.table_of(a) or "")
        same = self._same_format(x["item"], y["item"])
        out = []
        for key in sorted({*mine, *theirs}):
            if key in _IGNORED or (not same and key not in _SAME_IN_BOTH):
                continue
            p, q = mine.get(key), theirs.get(key)
            if key in _NAMES_OBJECTS:
                p, q = names.follow(p, key, table), canon.Renames().follow(q, key, table)
            if key == "sourceColumn":
                p, q = (self._taken(s, o, v) for s, o, v in ((self.old, x, p), (self.new, y, q)))
            if key == "variations" and all("LocalDateTable_" in str(v) for v in (p, q)):
                continue  # Power BI makes these tables again, under other names
            p, q = canon.prop(self.old, p), canon.prop(self.new, q)
            if p != q and not self._same_text(mine.get(key), theirs.get(key)):
                shown = {} if key == "linguisticMetadata" else self._shown(mine.get(key), theirs.get(key))
                out.append({"property": key, **shown})
        linguistic = [d for d in out if d["property"] == "linguisticMetadata"]
        if linguistic and names.of:  # Power BI rewrites it by itself after a rename
            out.remove(linguistic[0])
        return out

    @staticmethod
    def _taken(side: Side, o: dict, source):
        """The column that a calculated table takes, as both sides call it: Sales[Kind]."""
        m = re.fullmatch(r"'?((?:[^']|'')+?)'?\[(.+)\]", source) if isinstance(source, str) else None
        refs = side.refs.get(o["item"])
        if (
            not m
            or not refs
            or side.get(o["parent"]).get("tableKind") not in ("calculated", "fieldParameter")
        ):
            return source
        found = refs.column(m.group(1).replace("''", "'"), m.group(2).replace("]]", "]"))
        return side.tok(found.sid) if found else source

    def _same_text(self, p, q) -> bool:
        """Whether a property names the same column, which only one side has: it broke or was fixed."""
        if (
            not isinstance(p, str)
            or not isinstance(q, str)
            or (p in self.old.objects) == (q in self.new.objects)
        ):
            return False
        side, oid, text = (self.old, p, q) if p in self.old.objects else (self.new, q, p)
        table = side.table_of(side.objects[oid]["parent"])
        return text.lower() in (side.name(oid).lower(), f"{side.name(table)}[{side.name(oid)}]".lower())

    def _shown(self, p, q) -> dict:
        """Values as they are said to a person: an ID by the name of what it is."""
        old, new = self.old, self.new
        p = old.name(p) if isinstance(p, str) and p in old.objects else p
        q = new.name(q) if isinstance(q, str) and q in new.objects else q
        return {"old": p, "new": q}

    def _same_format(self, a, b) -> bool:
        x, y = (s.items.get(i, {}).get("format") for s, i in ((self.old, a), (self.new, b)))
        if x == y:
            return True
        self.notes.add(
            f"{self.new.name(b)} is {x} on one side and {y} on the other. "
            "Only what both formats say in the same way was compared."
        )
        return False

    def _order(self, a, b) -> list:
        """A new order of what both sides have: pages, levels and calculation items."""
        kinds = {"hierarchy": "level", "table": "calculationItem"}
        x = self.old.get(a)
        kind = "page" if x.get("kind") == "report" else kinds.get(x.get("kind"))
        if not kind:
            return []
        key = "order" if kind == "page" else "ordinal"
        mine = [c for c in self.old.children[a] if self.old.objects[c]["kind"] == kind and c in self.pairs]
        mine = [c for c in mine if self.pairs[c][0] in self.new.children[b]]
        place = lambda side, c: side.objects[c]["props"].get(key) or 0  # noqa: E731
        was = sorted(mine, key=lambda c: (place(self.old, c), c))
        now = sorted(mine, key=lambda c: (place(self.new, self.pairs[c][0]), c))
        if was == now:
            return []
        return [
            {
                "property": "order",
                "old": [self.old.name(c) for c in was],
                "new": [self.new.name(self.pairs[c][0]) for c in now],
            }
        ]

    # ------------------------------------------------------------ reports

    def _report_parts(self, a, b) -> list:
        x, y = self.old.objects[a], self.new.objects[b]
        if x["item"] not in self.pairs:
            return []
        by_name = self.by_name(x["item"], y["item"])
        same = self._same_format(x["item"], y["item"])
        parts, seen = [], []
        for side, o in ((self.old, x), (self.new, y)):
            d = self.definition(side, o["item"], by_name)
            if o["kind"] == "reportFilters":
                filters = _report_filters(side.items[o["item"]])
                parts.append({"filters": d.write(filters)})
                seen.append({"definition": {"filters": filters}})
            else:
                found = {k: d.write(v) for k, v in _PARTS[o["kind"]](o).items()}
                if o["kind"] == "visual" and not same:
                    found["fields"] = sorted(
                        (side.tok(e["from"]), e.get("roles"))
                        for e in side.into[o["id"]]
                        if e["kind"] == "visual"
                    )
                if o["kind"] in ("visual", "visualGroup"):
                    group = found.get("parentGroupName")
                    found["parentGroupName"] = self._group(side, o, group) if group else None
                parts.append(found)
                seen.append(o)
        out = []
        for key in sorted({*parts[0], *parts[1]}):
            if not same and key not in _SAME_IN_BOTH:
                continue
            p, q = parts[0].get(key), parts[1].get(key)
            if p != q:
                plain = isinstance(p, (str, bool, int, float, type(None)))
                plain = (
                    plain and isinstance(q, (str, bool, int, float, type(None))) and key != "parentGroupName"
                )
                d = {"property": key, **({"old": p, "new": q} if plain else {})}
                values = canon.picked_changes(*(_values(o, key) for o in seen))
                out.append({**d, "values": values} if values else d)
        return out

    def definition(self, side, report, by_name):
        """How a report's definitions are written on one side. A name that only means something on
        the other side is written as that: a visual whose field is gone broke, but didn't change."""
        other = self.new if side is self.old else self.old
        there = self.pairs[report][0] if side is self.old else self.back[report]
        return canon.Definition(side, report, by_name, canon.Definition(other, there, by_name))

    @staticmethod
    def _group(side, o, name):
        for c in side.children[o["parent"]]:
            g = side.objects[c]
            if g["kind"] == "visualGroup" and c.rsplit(":", 1)[-1] == name:
                return side.tok(c)
        return name

    # ------------------------------------------------------------ models and reports

    def _pair_items(self, a, b):
        x, y = self.old.items[a], self.new.items[b]
        details = []
        if x["name"] != y["name"] and not x.get("published"):
            details.append({"property": "name", "old": x["name"], "new": y["name"]})
        if self.compared(self.old, a):
            mine, theirs = x.get("props", {}), y.get("props", {})
            for key in sorted({*mine, *theirs}) if self._same_format_quiet(x, y) else ():
                if key not in _IGNORED and mine.get(key) != theirs.get(key):
                    details.append({"property": key, "old": mine.get(key), "new": theirs.get(key)})
        details += self._files(x, y) if self._same_format_quiet(x, y) else []
        if x["kind"] == "report":
            m, n = x.get("semanticModel"), y.get("semanticModel")
            if (self.old.tok(m) if m else m) != (self.new.tok(n) if n else n):
                details.append(
                    {"property": "semanticModel", "old": self.old.name(m), "new": self.new.name(n)}
                )
            if not self._gaps(x["id"], y["id"]):
                details += self._order(a, b)
        if details:
            change = "renamed" if details[0]["property"] == "name" else "changed"
            self.entry(change, x["kind"], self.pairs[a][1], part(self.old, a), part(self.new, b), details)

    @staticmethod
    def _same_format_quiet(x, y) -> bool:
        return x.get("format") == y.get("format")

    def _files(self, x, y) -> list:
        found = {}
        definitions = []
        for side, i in ((self.old, x), (self.new, y)):
            d = None
            if i["kind"] == "report" and x["id"] in self.pairs:
                d = self.definition(side, i["id"], self.by_name(x["id"], y["id"]))
            definitions.append({f: d.write(v) if d else v for f, v in i.get("files", {}).items()})
        for name in sorted({*definitions[0], *definitions[1]}):
            p, q = (_file_part(name, d.get(name)) for d in definitions)
            if p != q and name not in self.old.unread[x["id"]] and name not in self.new.unread[y["id"]]:
                found.setdefault(_file_kind(name), []).append(name)
        return [{"property": k, "files": v} for k, v in sorted(found.items())]

    # ------------------------------------------------------------ added and removed

    def _gaps(self, a, b) -> bool:
        """Whether a report has pages or visuals that couldn't be read, on either side."""
        sides = ((self.old, a), (self.new, b))
        return any(not p or "/pages/" in p or p == "report.json" for side, i in sides for p in side.unread[i])

    def _unpaired(self, side: Side, other: Side, paired: set, change: str):
        left = set(other.doc["selection"]["leftOut"])
        for oid in (*side.items, *side.objects):
            o = side.get(oid)
            if oid in paired or oid in left or o.get("published") or o.get("leftOut"):
                continue
            parent = o.get("parent")
            if parent and parent not in paired:
                continue  # counted in the entry of what it's in
            if oid in side.objects and (not self.compared(side, oid) or side.generated(oid)):
                continue
            item = o.get("item")
            if item and o["kind"] in REPORT_KINDS:
                there = self.pairs[item][0] if side is self.old else self.back[item]
                if self._gaps(*((item, there) if side is self.old else (there, item))):
                    continue
            me = part(side, oid)
            old, new = (me, None) if change == "removed" else (None, me)
            entry = self.entry(change, o["kind"], None, old, new)
            kinds = Counter(side.get(c)["kind"] for c in side.holds(oid))
            entry["holds"] = dict(sorted(kinds.items()))


_MAIN = {
    "expression",
    "filterExpression",
    "source.expression",
    "source.query",
    "refreshPolicy.sourceExpression",
}


def _report_filters(item: dict):
    files = item.get("files", {})
    for name, key in (("definition/report.json", "filterConfig"), ("report.json", "filters")):
        if isinstance(files.get(name), dict) and files[name].get(key):
            return _conditions(files[name][key])
    return None


def _file_part(name: str, value):
    """A file without what is compared elsewhere or says where someone left off."""
    if name == "definition/database.tmdl" and isinstance(value, str):
        return [
            x for x in value.split("\n") if "compatibilityLevel" not in x and not x.startswith("database")
        ]
    if not isinstance(value, dict):
        return value
    if name == "definition/report.json":
        return {k: v for k, v in value.items() if k not in ("filterConfig", "$schema")}
    if name == "report.json":
        return {k: v for k, v in value.items() if k not in ("filters", "sections")}
    if name in ("definition/pages/pages.json", "definition.pbir"):
        return None
    if name == ".platform":  # the item's name and ID are compared as its own
        return {k: v for k, v in (value.get("metadata") or {}).items() if k != "displayName"}
    return {k: v for k, v in value.items() if k != "$schema"}


def _file_kind(name: str) -> str:
    if name.startswith("definition/bookmarks/"):
        return "bookmarks"
    if name.startswith("Copilot/"):
        return "copilot"
    if name.startswith(("StaticResources/", "CustomVisuals/")):
        return "resources"
    if name == "diagramLayout.json":
        return "layout"
    return "settings" if _SETTINGS.fullmatch(name) else "otherFiles"


_SETTINGS = re.compile(
    r"\.platform|report\.json|definition\.\w+|definition/(?:report|version)\.json|definition/database\.tmdl"
)


def _values(o: dict, prop: str):
    """Where the values picked in a filter or slicer are, in what a property is made from."""
    d = o.get("definition", {})
    if prop == "filters":
        return d.get("filterConfig") or d.get("filters")
    if prop != "selection":
        return None
    v = d.get("visual") or (d.get("config") if isinstance(d.get("config"), dict) else {}).get("singleVisual")
    return v.get("objects") if isinstance(v, dict) else None


def _conditions(filters):
    """A list of filters without those that filter nothing: Power BI writes one for each field."""
    inside = filters.get("filters") if isinstance(filters, dict) else filters
    if not isinstance(inside, list):
        return filters or None
    return [f for f in inside if not isinstance(f, dict) or f.get("filter")] or None


def _cards(filters) -> list:
    """The filters that are hidden or locked."""
    inside = filters.get("filters") if isinstance(filters, dict) else filters
    out = []
    for f in inside if isinstance(inside, list) else ():
        marks = [k for k in ("isHiddenInViewMode", "isLockedInViewMode") if isinstance(f, dict) and f.get(k)]
        if marks:
            out.append([f.get("field") or f.get("expression"), marks])
    return out


def _fields(state) -> tuple:
    """(the fields of a visual, the names it shows them by)"""
    fields, names = {}, {}
    for role, x in state.items() if isinstance(state, dict) else ():
        some = x.get("projections") if isinstance(x, dict) else x
        if not isinstance(some, list):
            fields[role] = x
            continue
        rest = {k: v for k, v in x.items() if k != "projections"} if isinstance(x, dict) else {}
        kept = [
            {k: v for k, v in p.items() if k not in ("active", "displayName")}
            for p in some
            if isinstance(p, dict)
        ]
        fields[role] = {**rest, "projections": kept}
        shown = [p.get("displayName") for p in some if isinstance(p, dict)]
        if any(shown):
            names[role] = shown
    return fields or None, names or None


def _selection(o: dict, objects) -> tuple:
    """(what is picked in a slicer, its formatting without that)"""
    objects = objects if isinstance(objects, dict) else {}
    if not is_slicer(o) or not isinstance(objects.get("general"), list):
        return None, objects
    general, picked = [], []
    for x in objects["general"]:
        props = dict(x.get("properties") or {}) if isinstance(x, dict) else {}
        if "filter" in props:
            picked.append(props.pop("filter"))
            x = {**x, "properties": props}  # noqa: PLW2901
        general.append(x)
    kept = [x for x in general if x != {"properties": {}}]
    rest = {k: v for k, v in objects.items() if k != "general"}
    return picked or None, {**rest, "general": kept} if kept else rest


def is_slicer(o: dict) -> bool:
    return "slicer" in str(o.get("props", {}).get("visualType")).lower()


def selects(o: dict) -> bool:
    """Whether an object is a slicer in which something is picked."""
    if o.get("kind") != "visual" or not is_slicer(o):
        return False
    return bool((_PARTS["visual"](o)).get("selection"))


def _page_parts(o: dict) -> dict:
    d = dict(o.get("definition", {}))
    config = d.pop("config", None)
    if isinstance(config, dict):  # a legacy report's page
        return {
            "filters": _conditions(d.get("filters")),
            "filterCards": _cards(d.get("filters")),
            "formatting": config.get("objects"),
            "visibility": config.get("visibility"),
            "size": [d.get("width"), d.get("height"), d.get("displayOption")],
        }
    known = ("$schema", "name", "displayName", "filterConfig", "objects", "visibility", "width", "height")
    return {
        "filters": _conditions(d.get("filterConfig")),
        "filterCards": _cards(d.get("filterConfig")),
        "formatting": d.get("objects"),
        "visibility": d.get("visibility"),
        "size": [d.get("width"), d.get("height"), d.get("displayOption")],
        "visualInteractions": d.get("visualInteractions"),
        "pageBinding": d.get("pageBinding"),
        "type": d.get("type"),
        "other": {
            k: v
            for k, v in d.items()
            if k not in known and k not in ("visualInteractions", "pageBinding", "type", "displayOption")
        },
    }


def _visual_parts(o: dict) -> dict:
    d = o.get("definition", {})
    v = d.get("visual")
    if not isinstance(v, dict):
        return _legacy_visual_parts(o)
    query = v.get("query") if isinstance(v.get("query"), dict) else {}
    container = dict(v.get("visualContainerObjects") or {})
    link, tip = container.pop("visualLink", None), container.pop("visualTooltip", None)
    title = container.pop("title", None)
    fields, names = _fields(query.get("queryState"))
    selection, objects = _selection(o, v.get("objects"))
    return {
        "visualType": v.get("visualType"),
        "fields": fields,
        "fieldNames": names,
        "selection": selection,
        "sort": query.get("sortDefinition"),
        "filters": _conditions(d.get("filterConfig")),
        "filterCards": _cards(d.get("filterConfig")),
        "position": d.get("position"),
        "isHidden": bool(d.get("isHidden")),
        "parentGroupName": d.get("parentGroupName"),
        "link": [link, tip],
        "formatting": [objects, container, _without_text(title)],
        "mobile": o.get("mobile"),
        "other": [
            {
                k: x
                for k, x in v.items()
                if k not in ("visualType", "query", "objects", "visualContainerObjects")
            },
            {k: x for k, x in query.items() if k not in ("queryState", "sortDefinition")},
            {
                k: x
                for k, x in d.items()
                if k
                not in (
                    "$schema",
                    "name",
                    "visual",
                    "filterConfig",
                    "position",
                    "isHidden",
                    "parentGroupName",
                )
            },
        ],
    }


def _without_text(title):
    """A title's formatting. Its text is the visual's name."""
    if not isinstance(title, list):
        return title
    out = []
    for x in title:
        props = x.get("properties") if isinstance(x, dict) else None
        if isinstance(props, dict) and canon.literal(props, "text") is not None:
            out.append({**x, "properties": {k: v for k, v in props.items() if k != "text"}})
        else:
            out.append(x)
    return [x for x in out if x != {"properties": {}}] or None


def _legacy_visual_parts(o: dict) -> dict:
    d = o.get("definition", {})
    config = d.get("config") if isinstance(d.get("config"), dict) else {}
    v = config.get("singleVisual") if isinstance(config.get("singleVisual"), dict) else {}
    container = dict(v.get("vcObjects") or {})
    link, tip = container.pop("visualLink", None), container.pop("visualTooltip", None)
    title = container.pop("title", None)
    selection, objects = _selection(o, v.get("objects"))
    return {
        "visualType": v.get("visualType"),
        "fields": [_fields(v.get("projections"))[0], v.get("prototypeQuery")],
        "selection": selection,
        "filters": _conditions(d.get("filters")),
        "filterCards": _cards(d.get("filters")),
        "position": [d.get(k) for k in ("x", "y", "z", "width", "height")],
        "isHidden": (v.get("display") or {}).get("mode") == "hidden",
        "parentGroupName": config.get("parentGroupName"),
        "link": [link, tip],
        "formatting": [objects, container, _without_text(title)],
    }


def _group_parts(o: dict) -> dict:
    d = o.get("definition", {})
    g = d.get("visualGroup") if isinstance(d.get("visualGroup"), dict) else {}
    return {
        "position": d.get("position"),
        "isHidden": bool(d.get("isHidden")),
        "parentGroupName": d.get("parentGroupName"),
        "formatting": {k: v for k, v in g.items() if k != "displayName"},
    }


_PARTS = {"page": _page_parts, "visual": _visual_parts, "visualGroup": _group_parts}
