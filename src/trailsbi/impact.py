# SPDX-License-Identifier: Apache-2.0
"""The impact of a change: what changed between two snapshots, what it breaks, what it touches, what
was already broken, and what it does to Health and readiness.

``impact(old, new, ...)`` makes the document docs/impact.md describes.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from . import canon
from .brand import VERSION
from .changes import Changes, is_slicer, selects, weight
from .dax import dax_clean
from .history import same_selection, selection_of
from .match import pair
from .side import Side

FORMAT = "trailsbi-impact"
SCHEMA_VERSION = "1.0"

_SPREADS = {"data", "contains", "dax", "sort", "visual", "page"}
_EFFECTS = ["breaks", "security", "numbers", "display", "other", "none"]
_COUNTED = ["visual", "measure", "page"]  # what a headline counts first
_PLURAL = {
    "visual": "visuals",
    "measure": "measures",
    "page": "pages",
    "column": "columns",
    "table": "tables",
    "relationship": "relationships",
    "expression": "queries",
    "hierarchy": "hierarchies",
    "level": "levels",
    "role": "roles",
    "tablePermission": "role filters",
    "calculationItem": "calculation items",
    "function": "functions",
    "partition": "partitions",
    "reportFilters": "report filters",
    "report": "reports",
    "semanticModel": "semantic models",
}
_SINGULAR = {
    "expression": "query",
    "tablePermission": "role filter",
    "calculationItem": "calculation item",
    "reportFilters": "report filter",
    "semanticModel": "semantic model",
    "visualGroup": "visual group",
    "cultureInfo": "translation",
    "queryGroup": "query group",
    "dataSource": "data source",
    "source": "data source",
}


def noun(kind: str, n: int = 1) -> str:
    if n != 1:
        return _PLURAL.get(kind) or noun(kind) + "s"
    return _SINGULAR.get(kind, kind)


def count(n: int, kind: str) -> str:
    return f"{n} {noun(kind, n)}"


# A date column's part, such as Sales[Day].[Year].
_DATE_PART = re.compile(r"(?:'((?:[^']|'')+)'|([^\W\d]\w*))\[((?:[^\]]|\]\])+)\]\s*\.\s*\[")
_MADE_BY_DAX = re.compile(r"value\d*|date")


def _only_named(entry: dict) -> bool:
    """Whether only a name or description changed."""
    return bool(entry["details"]) and {d["property"] for d in entry["details"]} <= {"name", "description"}


def _model_path(item: dict) -> str:
    """The path of the semantic model that a report's definition.pbir gives."""
    pbir = item.get("files", {}).get("definition.pbir") if item.get("kind") == "report" else None
    ref = pbir.get("datasetReference") if isinstance(pbir, dict) else None
    path = ref.get("byPath") if isinstance(ref, dict) else None
    return str(path.get("path") or "") if isinstance(path, dict) else ""


def _item(i: dict) -> dict:
    return {k: i.get(k, "") for k in ("id", "kind", "name", "path")}


def impact(old_doc: dict, new_doc: dict, old_label: dict, new_label: dict) -> dict:
    return _Impact(old_doc, new_doc).document(old_label, new_label)


def _order(b: dict) -> list:
    keys = ("cause", "report", "page", "kind", "name", "object", "in")
    return [*(str(b.get(k) or "") for k in keys), str(b["missing"])]


class _Impact:
    def __init__(self, old_doc, new_doc):
        self.old, self.new = Side(old_doc), Side(new_doc)
        self.seen = {}  # what was worked out already, for each side
        self.pairs = pair(self.old, self.new)
        self.back = {b: a for a, (b, _how) in self.pairs.items()}
        self.changes = Changes(self.old, self.new, self.pairs)
        self.entries = self.changes.entries
        self.incomplete = [
            {"side": name, "item": u["item"], "path": u["path"], "name": side.name(u["item"] or "")}
            for name, side in (("old", self.old), ("new", self.new))
            for u in side.doc["unread"]
        ]
        self.find_broken()
        self.find_touches()
        self.find_effects()

    # ------------------------------------------------------------ what is broken

    def references(self, side: Side) -> dict:
        """{(holder's token, where, property, what is missing): the reference} on one side."""
        out = {}

        def add(holder, where, missing, roles=None, prop=None):
            key = self.key(side, holder, where, missing, prop)
            b = out.setdefault(key, {"object": holder, "in": where, "missing": missing, "roles": set()})
            b["roles"].update(roles or ())
            if prop:
                b["property"] = prop

        for b in side.doc["broken"]:
            if side.judged(side.model_of(b["from"])):
                add(b["from"], b["in"], b["missing"], b.get("roles"), b.get("property"))
        for i in side.items.values():
            path = _model_path(i)
            if path and not i.get("semanticModel"):
                add(i["id"], "model", {"kind": "semanticModel", "table": "", "name": path})
        for oid, o in side.objects.items():
            for where, table, name in self.dates(side, oid, o):
                add(oid, where, {"kind": "hierarchy", "table": table, "name": name})
            if o["kind"] != "visual":
                continue
            for what, name in canon.links(o.get("definition", {})):
                if not self.target(side, o["item"], what, name):
                    add(oid, "link", {"kind": what, "table": "", "name": str(name)})
        return out

    def key(self, side: Side, holder: str, where: str, missing: dict, prop=None) -> tuple:
        """What tells a reference from others, on both sides: a table goes by what both call it."""
        refs = side.refs.get(side.model_of(holder) or "")
        table = refs.tables.get(missing["table"].lower()) if refs else None
        table = side.tok(table.sid) if table else missing["table"].lower()
        return side.tok(holder), where, prop or "", missing["kind"], table, missing["name"].lower()

    @staticmethod
    def dates(side: Side, oid: str, o: dict) -> list:
        """[(where, table, name)] of the automatic date hierarchies that are used and aren't there."""
        model = side.model_of(oid)
        refs = side.refs.get(model or "")
        if not refs or not side.judged(model):
            return []
        used = [("field", *x) for x in canon.date_hierarchies(o["definition"])] if "definition" in o else []
        for e in o.get("expressions", ()):
            if e["language"] == "DAX" and "]" in e["text"]:
                found = _DATE_PART.findall(dax_clean(e["text"]))
                used += [
                    ("dax", (q or w).replace("''", "'"), c.replace("]]", "]"), "Date Hierarchy")
                    for q, w, c in found
                ]
        out = []
        for where, table, name, hierarchy in used:
            column = refs.column(table, name)
            if column and not column.props.get("variations"):
                out.append((where, table, f"{column.name}.{hierarchy}"))
        return out

    @staticmethod
    def target(side: Side, report: str, what: str, name: str) -> bool:
        """Whether the page or bookmark a link opens is there (or may be: a page couldn't be read)."""
        if what == "bookmark":
            return (
                any(
                    isinstance(v, dict) and v.get("name") == name
                    for f, v in side.items[report].get("files", {}).items()
                    if f.startswith("definition/bookmarks/")
                )
                or side.items[report].get("format") != "PBIR"
            )
        pages = [c for c in side.children[report] if side.objects[c]["kind"] == "page"]
        return any(side.objects[c]["definition"].get("name") == name for c in pages) or bool(
            side.unread[report]
        )

    def newly_unresolved(self) -> dict:
        """References that resolved in OLD and don't in NEW. Knowing what each name meant in OLD,
        this needs none of the care one side alone has to take."""
        out = {}
        for a, (b, _how) in self.pairs.items():
            o = self.new.objects.get(b)
            if not o or not o.get("expressions") or not self.comparable(b):
                continue
            for e in o["expressions"]:
                found = self._dax_gone(a, b, e) if e["language"] == "DAX" else self._m_gone(b, e)
                for where, missing in found:
                    prop = None if e["property"] in ("expression", "source.expression") else e["property"]
                    key = self.key(self.new, b, where, missing, prop)
                    out[key] = {"object": b, "in": where, "missing": missing, "roles": set()}
                    if prop:
                        out[key]["property"] = prop
        return out

    def _dax_gone(self, a, b, e) -> list:
        old_refs, old_local = self.old.names_for(a)
        new_refs, new_local = self.new.names_for(b)
        if not old_refs or not new_refs:
            return []
        home, out, said = self.old.home(a), [], []
        dax_clean(e["text"], said)
        said = {s.lower() for s in said}
        for t in canon.dax_tokens(e["text"], self.new.home(b), new_refs, new_local):
            if not isinstance(t, canon.Named):
                continue
            if t.kind in ("table", "word"):
                if not t.id and old_refs.table_or_calendar(t.name):
                    out.append(("dax", {"kind": "table", "table": t.name, "name": t.name}))
            elif t.kind == "call":
                if t.name.lower() in old_refs.functions:
                    out.append(("dax", {"kind": "function", "table": "", "name": t.name}))
            elif t.kind == "column":
                was = canon._qualified(t.table, t.name, old_refs, old_local)
                if was.id and (not t.id or self.now_a_measure(was.id, t.id)):
                    out.append(("dax", {"kind": "column", "table": t.table, "name": t.name}))
            elif t.kind == "measure":
                was = canon._bare(t.name, home, old_refs, old_local)
                if was.id and self.made_by_dax(a, was, t.name.lower(), said):
                    continue
                was_measure = was.id and self.old.get(was.id).get("kind") == "measure"
                taken = was.id and t.id and self.now_a_measure(was.id, t.id)
                if (not t.id and was.id) or (was_measure and not t.exact) or taken:
                    out.append(("dax", {"kind": "measure", "table": "", "name": t.name}))
        return out

    def made_by_dax(self, holder: str, was, name: str, said: set) -> bool:
        """Whether a name without a table is that of a column the expression makes itself, and not
        what it would have meant elsewhere. `said` is what its strings say."""
        o = self.old.get(holder)
        if o["kind"] == "partition" and self.old.get(was.id).get("parent") == o["parent"]:
            return True  # a calculated table can't use its own columns
        if not was.exact and (_MADE_BY_DAX.fullmatch(name) or name in said):
            return True
        return name in said and was.id in self.pairs

    def now_a_measure(self, was: str, now: str) -> bool:
        """Whether a name that was a column's is a measure's: DAX can't use one for the other."""
        return self.old.get(was).get("kind") == "column" and self.new.get(now).get("kind") == "measure"

    def _m_gone(self, b, e) -> list:
        model = self.new.model_of(b)
        was = canon.m_names(self.old, self.back.get(model))
        now = canon.m_names(self.new, model)
        gone = {n for n in was if n not in now}
        return [
            ("query", {"kind": "expression", "table": "", "name": name})
            for _j, name in canon.m_references(e["text"], gone)
        ]

    def comparable(self, new_id: str) -> bool:
        a, model = self.back.get(new_id), self.new.model_of(new_id)
        return bool(a) and self.new.judged(model) and self.old.judged(self.old.model_of(a))

    def find_broken(self):
        was, now = self.references(self.old), self.references(self.new)
        for key, b in self.newly_unresolved().items():
            same = [k for k in now if k[0] == key[0] and k[1] == key[1] and k[2] == key[2] and k[5] == key[5]]
            if not same:
                now[key] = b
        self.broken, self.already, self.fixed = [], [], []
        new_direct, old_direct = defaultdict(list), set()
        for key, b in was.items():
            old_direct.add(b["object"])
            known = b["in"] == "model" or self.can_tell(b["object"])
            if key not in now and b["object"] in self.pairs and known:
                self.fixed.append(self.told(self.old, b))
        for key, b in now.items():
            if key in was:
                self.already.append(self.told(self.new, b))
            elif (
                b["object"] in self.back
                and b["in"] not in ("link", "model")
                and not self.can_tell(self.back[b["object"]])
            ):
                found = self.told(self.new, b)
                found["why"] = "Its semantic model couldn't be checked in the old version."
                self.already.append(found)
            else:
                found = self.told(self.new, b)
                found["cause"] = self.cause(b)
                new_direct[b["object"]].append(found)
                self.broken.append(found)
        self.spread(new_direct, old_direct)
        for some in (self.broken, self.already, self.fixed):
            some.sort(key=_order)

    def can_tell(self, old_id: str) -> bool:
        return self.old.judged(self.old.model_of(old_id)) and (
            old_id not in self.pairs or self.new.judged(self.new.model_of(self.pairs[old_id][0]))
        )

    @staticmethod
    def place(side: Side, oid: str) -> dict:
        """What an object is called, and where it is."""
        o = side.get(oid)
        page = side.page_of(oid)
        item = side.items.get(o.get("item") or "", {})
        out = {
            "object": oid,
            "kind": o["kind"],
            "name": o["name"],
            "table": side.name(side.table_of(o.get("parent") or "") or "") or None,
            "page": side.name(page) if page else None,
            "pageId": page,
            "report": item.get("name") if item.get("kind") == "report" else None,
            "item": item.get("id"),
        }
        if o["kind"] == "visual":
            out["visualType"] = o.get("props", {}).get("visualType")
        return out

    def told(self, side: Side, b: dict) -> dict:
        out = self.place(side, b["object"])
        out |= {"in": b["in"], "missing": b.get("missing"), "roles": sorted(b.get("roles", ()))}
        if b.get("property"):
            out["property"] = b["property"]
        return out

    def cause(self, b: dict) -> str | None:
        """The change that removed, renamed or moved what a reference points at; else the change to
        what holds the reference."""
        holder, missing = b["object"], b["missing"]
        meant = None
        a = self.back.get(holder)
        if b["in"] == "model":
            entry = self.entries.get(self.old.tok(self.old.get(a).get("semanticModel") or "")) if a else None
            entry = entry or self.holder_entry(holder)
            return entry["id"] if entry else None
        if b["in"] == "link":
            report = self.back.get(self.new.objects[holder]["item"])
            if missing["kind"] == "page" and report:
                for c in self.old.children[report]:
                    o = self.old.objects[c]
                    if o["kind"] == "page" and o["definition"].get("name") == missing["name"]:
                        meant = c
            elif report:
                meant = report
        else:
            model = self.back.get(self.new.model_of(holder) or "")
            refs = self.old.refs.get(model)
            report = self.back.get(self.new.objects[holder]["item"], "")
            meant = self.old.local[report].get(missing["name"].lower()) if report in self.old.local else None
            if refs and not meant:
                meant = self._meant(refs, missing, self.old.home(a) if a else "")
        while meant:
            entry = self.entries.get(self.old.tok(meant))
            if entry and entry["change"] != "added":
                return entry["id"]
            meant = self.old.get(meant).get("parent")
            if meant in self.old.items and meant not in self.entries:
                break
        entry = self.holder_entry(holder)
        return entry["id"] if entry else None

    @staticmethod
    def _meant(refs, missing, home):
        kind, table, name = missing["kind"], missing["table"], missing["name"]
        low = name.lower()
        if kind == "table":
            found = refs.table_or_calendar(table)
        elif kind == "expression":
            found = refs.expressions.get(low) or refs.tables.get(low)
        elif kind == "function":
            found = refs.functions.get(low)
        elif kind == "level":
            h, _, lv = name.partition(".")
            found = refs.levels.get((table.lower(), h.lower(), lv.lower())) or refs.hierarchies.get(
                (table.lower(), h.lower())
            )
        elif kind == "hierarchy":
            found = refs.hierarchies.get((table.lower(), low))
            found = found or refs.column(table, name.rpartition(".")[0])  # an automatic date hierarchy
        else:
            found = refs.column(table or home, name) or refs.measure_by_name.get(low)
            if not found and len(refs.columns_by_name.get(low, ())) == 1:
                found = refs.columns_by_name[low][0][1]
        return (
            (found or refs.tables.get(table.lower())).sid if found or refs.tables.get(table.lower()) else None
        )

    def holder_entry(self, oid):
        """The entry of an object of NEW, or of what it's in."""
        while oid:
            if oid in self.entries:
                return self.entries[oid]
            oid = self.new.get(oid).get("parent")
        return None

    @staticmethod
    def next(side: Side, oid: str) -> list:
        """What depends on an object, in the sense that it breaks with it."""
        out = []
        for e in side.out[oid]:
            if e["kind"] == "page" and not e.get("roles"):
                continue  # a page holds a broken visual; it isn't broken
            if e["kind"] in _SPREADS:
                out.append(e["to"])
        o = side.objects.get(oid, {})
        return [*out, o["parent"]] if o.get("kind") == "partition" else out

    def spread(self, direct: dict, old_direct: set):
        was, todo = set(old_direct), list(old_direct)
        while todo:
            for x in self.next(self.old, todo.pop()):
                if x not in was:
                    was.add(x)
                    todo.append(x)
        reached = {}
        todo = [(o, o) for o in sorted(direct)]
        seen = set(direct)
        while todo:
            oid, start = todo.pop(0)
            for x in sorted(self.next(self.new, oid)):
                if x in seen or x not in self.new.objects:
                    continue
                seen.add(x)
                reached[x] = start
                todo.append((x, start))
        for oid, start in reached.items():
            if self.new.generated(oid):
                continue
            found = self.told(self.new, {"object": oid, "in": "via", "missing": None})
            found["via"] = start
            if self.back.get(oid) in was:
                self.already.append(found)
            else:
                found["cause"] = direct[start][0]["cause"]
                self.broken.append(found)

    # ------------------------------------------------------------ what is touched

    def find_touches(self):
        for entry in self.entries.values():
            touched, security = set(), False
            for side, me in ((self.old, entry["old"]), (self.new, entry["new"])):
                if me:
                    found, secure = self.touched(side, me["id"], entry)
                    touched |= {self.new_id(side, v) for v in found}
                    security |= secure
            entry["touches"] = sorted(touched)
            entry["_security"] = security

    def new_id(self, side: Side, oid: str) -> str:
        return oid if side is self.new else self.pairs.get(oid, (oid,))[0]

    def touched(self, side: Side, oid: str, entry: dict) -> tuple:
        """(visuals, whether row-level security depends on it) on one side."""
        o = side.get(oid)
        kind = o["kind"]
        if kind in ("role", "tablePermission"):
            return (set(), False) if _only_named(entry) else (self.everything(side, side.model_of(oid)), True)
        if kind == "relationship":
            visuals, secured = self.through(side, o)
            return visuals, secured and (
                entry["change"] in ("added", "removed")
                or any(weight(d["property"]) == "numbers" for d in entry["details"])
            )
        if kind == "visual":
            picks = entry["change"] in ("added", "removed") and selects(o)
            if picks or any(d["property"] == "selection" for d in entry["details"]):
                entry["_picks"] = True
                return side.visuals(side.page_of(oid)), False
            return {oid} if side.with_data(oid) else set(), False
        if kind in ("visualGroup", "page", "reportFilters", "report"):
            whole = entry["change"] in ("added", "removed") or any(
                weight(d["property"], kind) == "numbers" for d in entry["details"]
            )
            place = o["item"] if kind == "reportFilters" else oid
            return side.visuals(place) if whole and kind != "visualGroup" else set(), False
        if kind == "semanticModel":
            whole = any(weight(d["property"]) == "numbers" for d in entry["details"])
            return self.everything(side, oid) if whole else set(), False
        start = [oid]
        if kind in ("partition", "calendar"):
            start = [o["parent"]]
        elif kind == "hierarchy":
            start = list(side.children[oid])
        elif kind in ("perspective", "cultureInfo", "queryGroup"):
            start = []
        numbers = entry["change"] in ("removed", "added", "moved", "recreated") or any(
            weight(d["property"], kind) == "numbers" for d in entry["details"]
        )
        visuals, security = self.downstream(side, start, numbers)
        # New data in a table a role filters is no change to who sees what.
        return visuals, security and kind not in ("source", "expression", "partition", "table")

    def downstream(self, side: Side, start: list, numbers: bool) -> tuple:
        seen, todo, visuals, security = set(start), list(start), set(), False
        while todo:
            oid = todo.pop()
            o = side.get(oid)
            if not o:
                continue
            if o["kind"] == "visual":
                visuals.add(oid)
                page = side.page_of(oid)
                if numbers and page and is_slicer(o):
                    visuals |= side.visuals(page)
                continue
            if o["kind"] == "tablePermission":
                security = True
                continue
            if o["kind"] == "page":
                visuals |= side.visuals(oid) if numbers else set()
                continue
            if o["kind"] == "reportFilters":
                visuals |= side.visuals(o["item"]) if numbers else set()
                continue
            for e in side.out[oid]:
                if e["kind"] in (*_SPREADS, "reference") and e["to"] not in seen:
                    seen.add(e["to"])
                    todo.append(e["to"])
        if security and numbers and start:
            visuals |= self.everything(side, side.model_of(start[0]))
        return visuals, security and numbers

    @staticmethod
    def everything(side: Side, model: str | None) -> set:
        out = set()
        for i in side.items.values():
            if i["kind"] == "report" and model and i.get("semanticModel") == model:
                out |= side.visuals(i["id"])
        return out

    def through(self, side: Side, rel: dict) -> tuple:
        """(the visuals whose numbers filters could reach through a relationship, whether a role's
        filter could)"""
        model = rel["item"]
        flow = defaultdict(set)
        for c in side.children[model]:
            o = side.objects[c]
            if o["kind"] == "relationship":
                for a, b in self.flows(side, o):
                    flow[a].add(b)
        behind = defaultdict(set)
        for a, bs in flow.items():
            for b in bs:
                behind[b].add(a)

        def reach(start, graph):
            seen, todo = {start}, [start]
            while todo:
                for x in graph[todo.pop()] - seen:
                    seen.add(x)
                    todo.append(x)
            return seen

        out, secured = set(), set()
        for o in side.objects.values():
            if o["kind"] == "tablePermission" and o["item"] == model and o.get("expressions"):
                t = side.refs[model].tables.get(o["name"].lower())
                secured |= {t.sid} if t else set()
        security = False
        for a, b in self.flows(side, rel):
            reached, sources = reach(b, flow), reach(a, behind)
            security |= bool(secured & sources)
            for v in self.everything(side, model):
                used = self.tables(side, v)
                if used & reached and (used | self.filtered_by(side, side.page_of(v))) & sources:
                    out.add(v)
        return out, security

    def filtered_by(self, side: Side, page: str) -> set:
        """The tables that a page's and its report's filters and slicers are on."""
        if (side, page) not in self.seen:
            out = set()
            for e in (*side.into[page], *side.into[f"{side.objects[page]['item']}/filters"]):
                if e.get("roles"):
                    out |= self.tables_behind(side, e["from"])
            for other in side.children[page]:
                if is_slicer(side.objects[other]):
                    out |= self.tables(side, other)
            self.seen[side, page] = out
        return self.seen[side, page]

    @staticmethod
    def flows(side: Side, rel: dict) -> list:
        """[(table filters come from, table they reach)]"""
        p = rel["props"]
        many, one = (side.table_of(p.get(k, "")) for k in ("fromColumn", "toColumn"))
        if not many or not one:
            return []
        both = p.get("crossFilteringBehavior") in ("bothDirections", "automatic")
        both = both or p.get("fromCardinality") == p.get("toCardinality")
        return [(one, many), (many, one)] if both else [(one, many)]

    def tables(self, side: Side, visual: str) -> set:
        if (side, visual) not in self.seen:
            out = set()
            for e in side.into[visual]:
                if e["kind"] == "visual":
                    out |= self.tables_behind(side, e["from"])
            self.seen[side, visual] = out
        return self.seen[side, visual]

    def tables_behind(self, side: Side, oid: str) -> set:
        """The tables a field's numbers come from."""
        if (side, oid) not in self.seen:
            self.seen[side, oid] = self._tables_behind(side, oid)
        return self.seen[side, oid]

    @staticmethod
    def _tables_behind(side: Side, oid: str) -> set:
        seen, todo, out = {oid}, [oid], set()
        while todo:
            x = todo.pop()
            o = side.get(x)
            if o.get("kind") == "table":
                out.add(x)
                continue
            for e in side.into[x]:
                if e["kind"] in ("dax", "contains", "sort") and e["from"] not in seen:
                    seen.add(e["from"])
                    todo.append(e["from"])
            if o.get("kind") == "measure" and not side.into[x]:
                continue
        return out

    # ------------------------------------------------------------ what it does

    def find_effects(self):
        causes = {b["cause"] for b in self.broken if b.get("cause")}
        for entry in self.entries.values():
            security = entry.pop("_security")
            effect = self.effect(entry, security)
            entry["effect"] = "breaks" if entry["id"] in causes else effect

    def effect(self, entry: dict, security: bool) -> str:
        kind, change = entry["kind"], entry["change"]
        weights = {weight(d["property"], kind) for d in entry["details"]}
        if kind in ("role", "tablePermission"):
            return "none" if _only_named(entry) else "security"
        if change in ("added", "removed"):
            if kind in ("page", "visual", "report", "visualGroup"):
                return "numbers" if entry.pop("_picks", False) else "display"
            if security:
                return "security"
            changes = change == "removed" or kind in ("relationship", "partition", "calculationItem")
            return "numbers" if changes and entry["touches"] else "none"
        entry.pop("_picks", None)
        if security:
            return "security"
        if "numbers" in weights and entry["touches"]:
            return "numbers"
        if kind in ("page", "visual", "visualGroup", "report") and weights & {"numbers", "display"}:
            return "display"
        if kind in ("perspective", "cultureInfo") and weights & {"numbers", "display"}:
            return "display"
        if "display" in weights and entry["touches"]:
            return "display"
        if change == "moved" and entry["touches"]:
            return "display"
        if "other" in weights:
            return "other"
        return "display" if kind == "hierarchy" and entry["touches"] else "none"

    # ------------------------------------------------------------ Health and readiness

    def findings(self) -> tuple:
        if self.incomplete:
            return [], [], ["Health findings weren't compared, because some files couldn't be read."]
        if not self.same_selection():
            return [], [], [
                "The two sides are of different selections (--model, --report, --workspace, --filter), so "
                "Health findings and readiness weren't compared."
            ]  # fmt: skip
        notes = []
        a, b = (s.doc["generator"]["version"] for s in (self.old, self.new))
        both = {r["id"] for r in self.old.doc["rules"]} & {r["id"] for r in self.new.doc["rules"]}
        if a != b:
            notes.append(
                f"One side was read with TrailsBI {a} and the other with {b}. "
                "Health rules only one of them has weren't compared."
            )
        else:
            both = {r["id"] for s in (self.old, self.new) for r in s.doc["rules"]}
        unchecked = [{r["id"] for r in s.doc["rules"] if not r["checked"]} for s in (self.old, self.new)]
        rules = {r["id"]: r for s in (self.old, self.new) for r in s.doc["rules"]}
        severity = {k: r["severity"] for k, r in rules.items()}
        names = {k: r["name"] for k, r in rules.items()}
        was, now = (self.found(s) for s in (self.old, self.new))
        new = [
            {**f, "name": names[f["rule"]], "severity": severity[f["rule"]]}
            for k, f in now.items()
            if k not in was and f["rule"] in both and f["rule"] not in unchecked[0]
        ]
        fixed = [
            {
                **f,
                "name": names[f["rule"]],
                "severity": severity[f["rule"]],
                "removed": bool(f["object"]) and f["object"] not in self.pairs,
            }
            for k, f in was.items()
            if k not in now and f["rule"] in both and f["rule"] not in unchecked[1]
        ]
        order = lambda f: [f["severity"], f["rule"], f["table"], f["label"], str(f["object"])]  # noqa: E731
        return sorted(new, key=order), sorted(fixed, key=order), notes

    def same_selection(self) -> bool:
        return same_selection(*(selection_of(s.doc) for s in (self.old, self.new)))

    @staticmethod
    def relationship(side: Side, f: dict) -> tuple | None:
        """The ends of the relationship a finding is on, as both sides call them."""
        refs = side.refs.get(f["item"] or "")
        ends = [re.fullmatch(r"(.+?)(?:\[(.+)\])?", x) for x in f["label"].split(" → ")]
        if not refs or len(ends) != 2 or not all(ends):
            return None
        found = [refs.column(m[1], m[2]) if m[2] else refs.tables.get(m[1].lower()) for m in ends]
        return tuple(side.tok(o.sid) for o in found) if all(found) else None

    @classmethod
    def found(cls, side: Side) -> dict:
        out = {}
        for f in side.doc["findings"]:
            what = side.tok(f["object"]) if f["object"] else cls.relationship(side, f)
            what = what or (f["table"].lower(), f["label"].lower())
            out[f["rule"], side.tok(f["item"] or ""), what] = f
        return out

    # ------------------------------------------------------------ the document

    def document(self, old_label, new_label) -> dict:
        changes = self.changes.ordered()
        changes.sort(
            key=lambda c: (_EFFECTS.index(c["effect"]), c["kind"], (c["new"] or c["old"])["name"], c["id"])
        )
        new, fixed, notes = self.findings()
        summary = self.summary(changes, new, fixed)
        ready = [s.doc["readiness"]["score"] if s.doc["readiness"] else None for s in (self.old, self.new)]
        if not self.same_selection():
            ready = [None, None]
        return {
            "format": FORMAT,
            "schemaVersion": SCHEMA_VERSION,
            "generator": {"name": "TrailsBI", "version": VERSION},
            "old": old_label,
            "new": new_label,
            "project": self.new.doc["project"]["name"],
            "headline": self.headline(changes, summary),
            "incomplete": self.incomplete,
            "summary": summary,
            "changes": changes,
            "items": self.items(),
            "visuals": self.visuals(changes),
            "broken": self.broken,
            "alreadyBroken": self.already,
            "fixed": self.fixed,
            "findings": {"new": new, "fixed": fixed},
            "readiness": {"old": ready[0], "new": ready[1]},
            "checked": self.checked(),
            "notes": sorted({*self.new.doc["notes"], *self.old.doc["notes"], *self.changes.notes, *notes}),
        }

    def items(self) -> list:
        """The models and reports that were read, with the ID each had on the old side."""
        out = []
        for side in (self.new, self.old):
            for oid, i in side.items.items():
                if side is self.new:
                    out.append({**_item(i), "was": self.back.get(oid)})
                elif oid not in self.pairs:
                    out.append({**_item(i), "was": oid})
        return sorted(out, key=lambda i: (i["kind"], i["path"], i["id"]))

    def visuals(self, changes) -> dict:
        """{ID: what it's called and where it is} of every visual that is touched."""
        out = {}
        for v in sorted({v for c in changes for v in c["touches"]}):
            out[v] = self.place(self.new if v in self.new.objects else self.old, v)
        return out

    def summary(self, changes, new, fixed) -> dict:
        touched = {v for c in changes for v in c["touches"]}
        pages, reports = set(), set()
        for v in touched:
            side = self.new if v in self.new.objects else self.old
            pages.add(self.new_id(side, side.page_of(v)))
            reports.add(self.new_id(side, side.objects[v]["item"]))
        broken = Counter(k for _o, k in {(b["object"], b["kind"]) for b in self.broken})
        return {
            "changes": dict(sorted(Counter(c["change"] for c in changes).items())),
            "effects": dict(sorted(Counter(c["effect"] for c in changes).items())),
            "broken": dict(sorted(broken.items())),
            "alreadyBroken": len({b["object"] for b in self.already}),
            "fixed": len({b["object"] for b in self.fixed}),
            "touchedVisuals": len(touched),
            "touchedPages": len(pages),
            "touchedReports": len(reports),
            "findings": {
                "new": dict(sorted(Counter(f["severity"] for f in new).items())),
                "fixed": dict(sorted(Counter(f["severity"] for f in fixed).items())),
            },
        }

    def headline(self, changes, summary) -> str:
        rest = self._headline(changes, summary)
        if not self.incomplete:
            return rest
        n = len(self.incomplete)
        files = "1 file couldn't be read" if n == 1 else f"{n} files couldn't be read"
        return f"Incomplete: {files}. In the rest: {rest[0].lower()}{rest[1:]}"

    def _headline(self, changes, summary) -> str:
        broken = summary["broken"]
        if broken:
            kinds = [k for k in _COUNTED if k in broken] + [k for k in broken if k not in _COUNTED]
            parts = [count(broken[k], k) for k in kinds]
            text = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
            return f"{text} {'breaks' if sum(broken.values()) == 1 else 'break'}"
        if not changes:
            return "No changes"
        checked = "Nothing TrailsBI checks breaks"
        if any(c["effect"] == "security" for c in changes):
            return f"{checked}. Row-level security changed."
        for effect, text in (("numbers", "may show different numbers"), ("display", "may look different")):
            visuals = {v for c in changes if c["effect"] == effect for v in c["touches"]}
            if visuals:
                return f"{checked}. {count(len(visuals), 'visual')} {text}."
        settings = {d["property"] for c in changes if c["kind"] == "report" for d in c["details"]}
        if settings & {"settings", "resources"}:
            return f"{checked}. Report settings changed."
        return f"{checked}, and no visual {'changes' if summary['touchedVisuals'] else 'is touched'}."

    def checked(self) -> dict:
        not_checked = [
            "Reports and models outside what was read, Excel files and paginated reports.",
            "Whether numbers are right: TrailsBI reads the files and doesn't run the report.",
            "The contents of bookmarks and mobile layouts: that they changed is noticed, "
            "what they use isn't checked.",
            "Models that read another semantic model: what they show wasn't followed.",
        ]
        for i in self.new.items.values():
            if i["kind"] == "report" and not self.new.judged(i.get("semanticModel")):
                model = self.new.name(i.get("semanticModel") or "") or "its semantic model"
                not_checked.append(f"What breaks in the report {i['name']}: {model} wasn't read.")
        reports = sorted(i["name"] for i in self.new.items.values() if i["kind"] == "report")
        return {"reports": reports, "notChecked": not_checked}
