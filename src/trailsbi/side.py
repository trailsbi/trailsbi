# SPDX-License-Identifier: Apache-2.0
"""One side of a diff: a snapshot, indexed, with its objects paired with the other side's."""

from __future__ import annotations

import copy
from collections import defaultdict

from .objects import ModelObject
from .references import References

REPORT_KINDS = {"page", "visual", "visualGroup", "reportFilters"}


class Side:
    def __init__(self, doc: dict):
        self.doc = doc
        self.items = {i["id"]: i for i in doc["items"]}
        self.objects = {o["id"]: o for o in doc["objects"] if not o.get("external")}
        self.external = {o["id"] for o in doc["objects"] if o.get("external")}
        self.children = defaultdict(list)
        for o in self.objects.values():
            if o["item"]:
                self.children[o["parent"]].append(o["id"])
        self.out, self.into = defaultdict(list), defaultdict(list)
        for e in doc["edges"]:
            self.out[e["from"]].append(e)
            self.into[e["to"]].append(e)
        self.unread = defaultdict(set)
        for u in doc["unread"]:
            self.unread[u["item"]].add(u["path"])
        self.refs = {}  # {semantic model: References}
        self.nodes = {}  # {ID: ModelObject}
        self.local = defaultdict(dict)  # {report: {report measure's lower name: ID}}
        for i in self.items.values():
            if i["kind"] == "semanticModel":
                self.refs[i["id"]] = References(self._model_objects(i["id"]))
        for o in self.objects.values():
            if o.get("reportMeasure"):
                self.local[o["item"]][o["name"].lower()] = o["id"]
        self.token = {}  # {ID: what it is called on both sides}, set by match.py

    def _model_objects(self, item: str) -> list:
        """The model's objects as references.py knows them, what holds an object first."""
        out = []

        def add(parent, holder):
            for oid in self.children[parent]:
                o = self.objects[oid]
                node = ModelObject(o["kind"], o["name"], o.get("tag", ""), holder, sid=oid)
                node.props = o.get("props", {})
                node.expressions = o.get("expressions", [])
                self.nodes[oid] = node
                out.append(node)
                add(oid, node)

        add(item, None)
        return out

    # ------------------------------------------------------------ what is what

    def tok(self, oid: str) -> str:
        return self.token.get(oid, oid)

    def get(self, oid: str) -> dict:
        return self.objects.get(oid) or self.items.get(oid) or {}

    def name(self, oid: str) -> str:
        return self.get(oid).get("name", "")

    def model_of(self, oid: str) -> str | None:
        """The semantic model an object is in, or its report uses."""
        o = self.get(oid)
        item = self.items.get(o.get("item") or oid, {})
        return item.get("semanticModel") if item.get("kind") == "report" else item.get("id")

    def judged(self, model: str | None) -> bool:
        """Whether what the model has is known: it was read, whole, and isn't a live connection."""
        i = self.items.get(model or "", {})
        if not i or i.get("published") or i.get("leftOut") or i.get("live"):
            return False
        return not any(not p or p.endswith((".tmdl", ".bim")) for p in self.unread[model])

    def table_of(self, oid: str) -> str | None:
        while oid in self.objects and self.objects[oid]["kind"] != "table":
            oid = self.objects[oid]["parent"]
        return oid if oid in self.objects else None

    def generated(self, oid: str) -> bool:
        """Whether it's part of an automatic date table, or a relationship to one."""
        t = self.table_of(oid)
        if t:
            return bool(self.objects[t].get("generated"))
        o = self.objects.get(oid, {})
        if o.get("kind") != "relationship":
            return False
        ends = [self.table_of(o["props"].get(k, "")) for k in ("fromColumn", "toColumn")]
        return any(e and self.objects[e].get("generated") for e in ends)

    def page_of(self, oid: str) -> str | None:
        while oid in self.objects and self.objects[oid]["kind"] != "page":
            oid = self.objects[oid]["parent"]
        return oid if oid in self.objects else None

    def holds(self, oid: str) -> list:
        """Everything inside an item or object."""
        out = []
        for c in self.children[oid]:
            out += [c, *self.holds(c)]
        return out

    def with_data(self, visual: str) -> bool:
        return any(e["kind"] == "visual" for e in self.into[visual])

    def visuals(self, holder: str) -> set:
        """The visuals with data on a page or in a report."""
        return {v for v in self.holds(holder) if self.get(v)["kind"] == "visual" and self.with_data(v)}

    def home(self, oid: str) -> str:
        """The name of the table an object's DAX is read in."""
        o = self.objects[oid]
        if o["kind"] in ("table", "tablePermission"):
            return o["name"]
        if o.get("reportMeasure"):
            return o["props"].get("table", "")
        t = self.table_of(oid)
        return self.name(t) if t else ""

    def names_for(self, oid: str) -> tuple:
        """(References, report measures) that an object's DAX is read with."""
        return self.refs.get(self.model_of(oid)), self.local.get(self.objects[oid]["item"], {})


def copied(value):
    return copy.deepcopy(value)
