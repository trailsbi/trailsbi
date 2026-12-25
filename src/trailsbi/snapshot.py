# SPDX-License-Identifier: Apache-2.0
"""A run's snapshot: everything TrailsBI knows about a project, as one JSON document.

The format is described in docs/runs.md and docs/schemas. The same project gives the same
bytes on any machine: there is no date in it and nothing about where the project is. What is in the
project's files is kept as it is; imported data isn't in them.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import files
from .brand import VERSION
from .dax import dax_clean
from .embed import is_trailsbi_visual
from .graph import NS_SEP, SEP, cid, id_namespace, mid, qid, tid
from .ids import Items, live_id, model_ids, outside_id, report_ids, source_id
from .project import platform_description
from .references import References, missing
from .report import DATE_HIERARCHY
from .uses import uses
from .utils import UNREAD, WARNINGS, is_auto_table, loads_maybe, plain_text, read_json

FORMAT = "trailsbi-snapshot"
SCHEMA_VERSION = "1.0"

# OpenLineage's transformations, the most direct first.
_HOW = [
    "DIRECT/IDENTITY",
    "DIRECT/TRANSFORMATION",
    "INDIRECT/FILTER",
    "INDIRECT/SORT",
    "INDIRECT/CONDITIONAL",
]
_CONDITIONAL = ("Formatting", "Other", "Page formatting", "Page parameter", "Drillthrough", "Tooltip")
_SEVERITY = {3: "error", 2: "warning", 1: "info"}
# A folder of this machine, in a message. What follows it, the name of a file or folder, stays.
_PLACE = re.compile(r"""(?:[A-Za-z]:[\\/]+|\\\\|(?<![\w.~/\\])/)(?=\S)(?:[^\\/:*?"<>|,;\r\n]+[\\/]+)+""")


@dataclass
class Selection:
    """What was asked for: the flags, and the --filter file's rules."""

    models: list = field(default_factory=list)
    reports: list = field(default_factory=list)
    workspaces: list = field(default_factory=list)
    with_reports: bool = False
    filter: dict | None = None


def to_text(doc: dict) -> str:
    """The document as JSON, with each element of its lists on a line of its own."""

    def one(value) -> str:
        return json.dumps(value, ensure_ascii=False)

    parts = []
    for key, value in doc.items():
        if isinstance(value, list) and value:
            parts.append(f"{one(key)}: [\n" + ",\n".join(map(one, value)) + "\n]")
        else:
            parts.append(f"{one(key)}: {one(value)}")
    return "{\n" + ",\n".join(parts) + "\n}\n"


def identify(items: Items, models: list, reports: list) -> list:
    """Sets the IDs of everything that was read; returns the notes. Call it before a filter takes
    pages and visuals out, so that what is built doesn't change an ID."""
    notes = list(items.notes)
    for m in models:
        item = items.ids[m["dir"]]
        m["stable"], found = model_ids(item, m["model"].objects)
        notes += found
    for r in reports:
        r["stable"], found = report_ids(items.ids[r["dir"]], r)
        notes += found
    return notes


def snapshot(
    project, workspace, items, models, reports, every_report, graph, rules, selection, notes
) -> dict:
    """The document. `every_report` holds the reports before a filter took anything out; `rules` is
    (Health's, AI Readiness's)."""
    return _Builder(project, workspace, items, models, reports, every_report, graph, selection).build(
        rules, notes
    )


def _sorted_keys(value):
    """Nested keys in a fixed order: Power BI may write them in another one tomorrow. And without
    the numbers that JSON doesn't have."""
    if isinstance(value, dict):
        return {k: _sorted_keys(value[k]) for k in sorted(value)}
    if isinstance(value, list):
        return [_sorted_keys(x) for x in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value.replace("\r\n", "\n") if isinstance(value, str) else value


class _Builder:
    def __init__(self, project, workspace, items, models, reports, every_report, graph, selection):
        self.project, self.workspace, self.items = project, workspace, items
        self.models, self.reports, self.every_report = models, reports, every_report
        self.graph, self.selection = graph, selection
        self.objects, self.edges, self.broken = {}, {}, {}
        self.refs = {}  # {model key: References}
        self.nodes = {}  # {graph node: ID}
        self.places = {}  # {(what holds them, kind): how many there are so far}
        self.parameters = {}  # {(model key, parameter's node): ID}

    def build(self, rules, notes) -> dict:
        for m in self.models:
            self.add_model(m)
        for m in self.models:
            self.add_queries(m)
        for r in self.reports:
            self.add_report(r)
        listed = [self.model_item(m) for m in self.models] + [self.report_item(r) for r in self.reports]
        listed += self.unread_items()
        listed += self.other_models(listed)
        found_rules, findings, readiness = self.findings(*rules)
        spaces = [sp[0] for sp in self.project.spaces] if self.workspace else []
        return {
            "format": FORMAT,
            "schemaVersion": SCHEMA_VERSION,
            "generator": {"name": "TrailsBI", "version": VERSION},
            "project": {"name": self.project.name, "workspace": bool(self.workspace), "workspaces": spaces},
            "selection": self.selected(),
            "items": sorted(listed, key=lambda i: i["id"]),
            "objects": [self.objects[k] for k in sorted(self.objects)],
            "edges": [self.edges[k] for k in sorted(self.edges)],
            "broken": [self.broken[k] for k in sorted(self.broken)],
            "unread": self.unread(),
            "rules": found_rules,
            "findings": findings,
            "readiness": readiness,
            "notes": self.notes(notes),
        }

    # ------------------------------------------------------------ small parts

    def object(self, s, **more) -> dict:
        out = {
            "id": s.id,
            "kind": s.kind,
            "name": s.name,
            "item": s.item,
            "parent": s.parent,
            "idFrom": s.id_from,
        }
        if s.tag:
            out["tag"] = s.tag
        out.update({k: _sorted_keys(v) for k, v in more.items()})
        self.objects[s.id] = out
        return out

    def edge(self, a, b, kind, transformation=None, role=None, prop=None, ambiguous=False):
        if a == b:
            return
        key = (a, b, kind, prop or "")
        e = self.edges.setdefault(key, {"from": a, "to": b, "kind": kind})
        if role:
            e["roles"] = sorted({*e.get("roles", []), role})
        if prop:
            e["property"] = prop
        if transformation:  # a field used in several ways: what it does most directly
            e["transformation"] = min(e.get("transformation", transformation), transformation, key=_HOW.index)
        if ambiguous:
            e["ambiguous"] = True

    def missing(self, holder, where, what, role=None, prop=None):
        key = (holder, where, what["kind"], what["table"], what["name"], prop or "")
        b = self.broken.setdefault(key, {"from": holder, "in": where, "missing": what})
        if prop:
            b["property"] = prop
        if role:
            b["roles"] = sorted({*b.get("roles", []), role})

    # ------------------------------------------------------------ semantic models

    def add_model(self, m):
        item, model = self.items.ids[m["dir"]], m["model"]
        refs = self.refs[m["key"]] = References(model.objects)
        stable = {s.id: s for s in m["stable"]}
        by_table = {}
        for o in model.objects:
            if o.parent and o.kind in ("partition", "calculationItem"):
                by_table.setdefault(id(o.parent), []).append(o)
        with id_namespace(m["key"] + NS_SEP):
            for o in model.objects:
                self.add_node(o, m, model)
        for o in model.objects:
            s = stable[o.sid]
            expressions = [{k: e[k] for k in ("property", "language", "text")} for e in o.expressions]
            props = self.props(o, refs)
            if len(o.tags) > 1:
                props["lineageTags"] = list(o.tags)
            more = {"props": props}
            if expressions:
                more["expressions"] = expressions
            if o.kind == "table":
                more["tableKind"] = _table_kind(o, by_table.get(id(o), ()))
                if is_auto_table(o.name):
                    more["generated"] = True
            elif o.kind == "expression" and model.expressions.get(o.name, {}).get("is_param"):
                more["parameter"] = True
            self.object(s, **more)
            self.model_edges(o, refs)
        self.add_uses(m)
        if model.live_ref:
            ref = model.live_ref
            self.object(
                live_id(ref),
                connector=ref["connector"],
                address=[x for x in (ref["server"], ref["database"]) if x],
            )
            self.edge(live_id(ref).id, item.id, "data", "DIRECT/TRANSFORMATION", "source")

    def add_node(self, o, m, model):
        """The graph's node for this object, so that links and findings lead here."""
        if o.kind == "table":
            self.nodes[tid(o.name)] = o.sid
        elif o.kind == "column":
            self.nodes[cid(o.parent.name, o.name)] = o.sid
        elif o.kind in ("measure", "calculationItem"):
            self.nodes[mid(o.parent.name, o.name)] = o.sid
        elif o.kind == "expression":
            self.nodes[qid(o.name)] = o.sid
            e = model.expressions.get(o.name)
            if e and e["is_param"]:
                self.parameters[m["key"], "p:" + o.name + SEP + (e["value"] or "")] = o.sid

    def props(self, o, refs) -> dict:
        props = dict(o.props)
        table = o.parent.name if o.parent else ""
        if o.kind == "column" and props.get("sortByColumn"):
            props["sortByColumn"] = _sid(refs.column(table, props["sortByColumn"])) or props["sortByColumn"]
        elif o.kind == "level" and props.get("column"):
            props.setdefault("ordinal", self.place(o))
            props["column"] = _sid(refs.column(o.parent.parent.name, props["column"])) or props["column"]
        elif o.kind == "relationship":
            ft, fc, tt, tc = o.ends
            props = {
                "crossFilteringBehavior": "oneDirection",
                "fromCardinality": "many",
                "isActive": True,
                "toCardinality": "one",
                **props,
                "fromColumn": _sid(refs.column(ft, fc)) or f"{ft}[{fc}]",
                "toColumn": _sid(refs.column(tt, tc)) or f"{tt}[{tc}]",
            }
        elif o.kind == "calculationItem":
            props.setdefault("ordinal", self.place(o))
        return props

    def place(self, o) -> int:
        """Where an object is among those of its kind in what holds it: TMDL says it by their order."""
        n = self.places.get((id(o.parent), o.kind), 0)
        self.places[id(o.parent), o.kind] = n + 1
        return n

    def model_edges(self, o, refs):
        sid, table = o.sid, o.parent.name if o.parent else ""
        if o.kind == "column":
            self.edge(o.parent.sid, sid, "contains", "DIRECT/IDENTITY")
            sort = o.props.get("sortByColumn")
            if sort and refs.column(table, sort):
                self.edge(refs.column(table, sort).sid, sid, "sort", "INDIRECT/SORT")
            elif sort:
                self.missing(sid, "sort", missing("column", table, sort), prop="sortByColumn")
        elif o.kind == "measure":
            self.edge(o.parent.sid, sid, "home")
        elif o.kind == "calculationItem":
            self.edge(sid, o.parent.sid, "contains", "DIRECT/IDENTITY")
        elif o.kind == "level":
            home, column = o.parent.parent.name, str(o.props.get("column") or "")
            if refs.column(home, column):
                self.edge(refs.column(home, column).sid, sid, "contains", "DIRECT/IDENTITY")
            elif column:
                self.missing(sid, "hierarchy", missing("column", home, column), prop="column")
        elif o.kind == "relationship":
            for prop, t, c in (("fromColumn", *o.ends[:2]), ("toColumn", *o.ends[2:])):
                if t.lower() not in refs.tables:
                    self.missing(sid, "relationship", missing("table", t, t), prop=prop)
                elif not refs.column(t, c):
                    self.missing(sid, "relationship", missing("column", t, c), prop=prop)
        elif o.kind == "tablePermission":
            if o.name.lower() not in refs.tables:
                self.missing(sid, "property", missing("table", o.name, o.name), prop="tablePermission")
        elif o.kind == "partition":
            source = o.props.get("source") if isinstance(o.props.get("source"), dict) else {}
            shared = source.get("expressionSource")
            if shared and shared.lower() not in refs.expressions:
                self.missing(sid, "query", missing("expression", "", shared), prop="source.expressionSource")

    def add_uses(self, m):
        """What DAX names, and what properties name."""
        for u in uses(m["model"].objects, self.refs[m["key"]]):
            prop = None if u.prop in ("expression", "source.expression") else u.prop
            if u.missing:
                self.missing(u.holder.sid, "dax" if u.dax else "property", u.missing, prop=prop)
                continue
            # What a calculated table's partition reads, the table reads.
            to = u.holder.parent.sid if u.holder.kind == "partition" else u.holder.sid
            if u.dax or u.prop == "alternateOf":
                how = "DIRECT/TRANSFORMATION"
            else:
                how = "INDIRECT/CONDITIONAL"
            kind = "dax" if u.dax else "reference"
            self.edge(u.dep.sid, to, kind, how, prop=prop, ambiguous=u.ambiguous)

    def add_queries(self, m):
        """What feeds queries and tables: the part of the lineage that comes from Power Query."""
        prefix = m["key"] + NS_SEP
        for (a, b), roles in self.graph.edges.items():
            if not b[2:].startswith(prefix) or b not in self.nodes:
                continue
            source = self.parameters.get((m["key"], a)) or self.nodes.get(a)
            found = [self.add_source(s) for s in self.graph.sources.get((a, b), ())]
            for role in roles & {"source", "parameter", "reference", "direct lake"}:
                how = "INDIRECT/CONDITIONAL" if role == "parameter" else "DIRECT/TRANSFORMATION"
                for s in found or [source]:
                    if s:
                        self.edge(s, self.nodes[b], "data", how, role)

    def add_source(self, src) -> str:
        s = source_id(src)
        if s.id not in self.objects:
            self.object(s, connector=src["connector"], address=list(src["args"]))
        return s.id

    def model_item(self, m) -> dict:
        out = self.item(self.items.ids[m["dir"]], m)
        if m["model"].live_ref:
            ref = m["model"].live_ref
            out["live"] = {k: ref[k] for k in ("connector", "connectionType", "server", "database", "cube")}
        props = dict(m["model"].objects.props)
        if m["model"].objects.unknown:
            props["otherObjects"] = {f"{k} {n}": text for k, n, text in m["model"].objects.unknown}
        out["props"] = _sorted_keys(props)
        out["files"] = self.files(m["dir"])
        return out

    def unread_items(self) -> list:
        """The models and reports that couldn't be read at all."""
        out, failed = [], {p for p, _message in UNREAD}
        read = {x["dir"] for x in (*self.models, *self.reports)}
        for folder, s in self.items.ids.items():
            if folder in failed and folder not in read:
                space = self.project.space_of(folder) if self.workspace else ""
                rel = self.project.label(folder)[1]
                out.append(self.item(s, {"dir": folder, "rel": rel, "space": space, "format": None}))
                out[-1]["files"] = self.files(folder, every=True)
                if s.kind == "report":
                    out[-1]["semanticModel"] = self.items.model_of.get(folder) or None
        return out

    def item(self, s, loaded) -> dict:
        out = {"id": s.id, "kind": s.kind, "name": s.name, "idFrom": s.id_from}
        if s.tag:
            out["tag"] = s.tag
        description = platform_description(loaded["dir"])
        if description:
            out["description"] = description
        out.update({"path": loaded["rel"], "workspace": loaded["space"], "format": loaded["format"]})
        if any(p == loaded["dir"] for p, _message in UNREAD):
            out["unread"] = True
        return out

    def other_models(self, listed) -> list:
        """The models reports use that weren't read: published ones, and those left out."""
        have, out = {i["id"] for i in listed}, {}
        for r in self.reports:
            ident = self.items.model_of.get(r["dir"])
            if not ident or ident in have:
                continue
            if ident in self.items.published:
                s, why = self.items.published[ident], "published"
            else:
                s, why = next(x for x in self.items.ids.values() if x.id == ident), "leftOut"
            out[ident] = {"id": s.id, "kind": s.kind, "name": s.name, "idFrom": s.id_from, why: True}
            if s.tag:
                out[ident]["tag"] = s.tag
        return list(out.values())

    # ------------------------------------------------------------ reports

    def report_item(self, r) -> dict:
        out = self.item(self.items.ids[r["dir"]], r)
        out["semanticModel"] = self.items.model_of.get(r["dir"]) or None

        found = self.files(r["dir"])
        if r["format"] == "PBIR-Legacy":
            rest = {k: v for k, v in r["json"].items() if k != "sections"}
            found["report.json"] = _sorted_keys(unpacked(rest))
        self.leave_out_trailsbi(r, found)
        out["files"] = dict(sorted(found.items()))
        return out

    def leave_out_trailsbi(self, r, files):
        """Takes the page and visual --embed adds out of the report's settings."""
        ours = set(r.get("trailsbi_pages", ()))
        pages = files.get("definition/pages/pages.json")
        if isinstance(pages, dict) and ours:
            if isinstance(pages.get("pageOrder"), list):
                pages["pageOrder"] = [p for p in pages["pageOrder"] if p not in ours]
            if pages.get("activePageName") in ours:
                del pages["activePageName"]
        for name in ("definition/report.json", "report.json"):
            settings = files.get(name)
            packages = settings.get("resourcePackages") if isinstance(settings, dict) else None
            if isinstance(packages, list):
                kept = [
                    p for p in packages if not (isinstance(p, dict) and is_trailsbi_visual(p.get("name")))
                ]
                if kept:
                    settings["resourcePackages"] = kept
                else:
                    del settings["resourcePackages"]

    def add_report(self, r):
        item = self.items.ids[r["dir"]]
        stable = {s.id: s for s in r["stable"]}
        refs = self.refs.get(r["model"]) if r["model"] else None
        if refs is not None and not refs.tables:
            refs = None  # a live connection: what the model has isn't known
        rkey = r["key"]
        local = {}
        extensions = r["dir"] / "definition" / "reportExtensions.json"
        measures_known = extensions not in {p for p, _message in UNREAD}
        for x in r["measures"]:
            local.setdefault(str(x["name"]).lower(), x["sid"])
            self.nodes.setdefault(f"rm:{_namespace(r)}{rkey}{SEP}{x['name']}", x["sid"])

        def use(kind, table, name, to, edge_kind, role, where):
            """Draws the link from a field to what uses it, or notes that the field is missing."""
            if kind == DATE_HIERARCHY:
                return  # the diff reads these from the definition (see impact.py)
            how = _role_transformation(role)
            if kind == "measure" and str(name or "").lower() in local:
                self.edge(local[str(name).lower()], to, edge_kind, how, role)
            elif refs is None:
                self.edge(self.outside(r, item, kind, table, name), to, edge_kind, how, role)
            else:
                found, gone = refs.field(kind, table, name)
                if found:
                    self.edge(found.sid, to, edge_kind, how, role)
                elif kind != "measure" or measures_known:
                    self.missing(to, where, gone, role)

        report_filters = f"{item.id}/filters"
        self.object(stable[report_filters])
        for kind, table, name, _role in r["filters"]:
            use(kind, table, name, report_filters, "page", "Filter", "filter")
        for x in r["measures"]:
            self.add_report_measure(r, item, x, stable, refs, local)
        position = {p["sid"]: i for i, p in enumerate(self.page_order(r))}
        for page in r["pages"]:
            s = stable[page["sid"]]
            self.object(s, props={"order": position[s.id]}, definition=unpacked(page["json"]))
            self.nodes.setdefault(f"pg:{rkey}{SEP}{page['id']}", s.id)
            for kind, table, name, _role in page["filters"]:
                use(kind, table, name, s.id, "page", "Filter", "filter")
            for kind, table, name, role in page["uses"]:
                use(kind, table, name, s.id, "page", role, "field")
            for v in page["visuals"]:
                vs = stable[v["sid"]]
                more = {
                    "props": {"visualType": v["type"]} if v["type"] else {},
                    "definition": unpacked(v["json"]),
                }
                mobile = r["dir"].joinpath(
                    "definition", "pages", page["place"], "visuals", v["place"], "mobile.json"
                )
                if mobile.is_file():
                    more["mobile"] = read_json(mobile)
                self.object(vs, **more)
                self.nodes.setdefault(f"v:{rkey}{SEP}{page['id']}{SEP}{v['id']}", vs.id)
                self.edge(vs.id, s.id, "page")
                for kind, table, name, role in v["fields"]:
                    use(kind, table, name, vs.id, "visual", role, "filter" if role == "Filter" else "field")
            for g in page["groups"]:
                self.object(stable[g["sid"]], definition=unpacked(g["json"]))
        self.nodes.setdefault(f"pg:{rkey}{SEP}__report__", report_filters)

    def page_order(self, r) -> list:
        """The pages in order: those the file lists, then the rest by name, as Microsoft says."""
        full = next(x for x in self.every_report if x["dir"] == r["dir"])
        listed = sorted((p for p in full["pages"] if p["order"] < 999), key=lambda p: p["order"])
        rest = [p for p in full["pages"] if p["order"] >= 999]
        return listed + sorted(rest, key=lambda p: (str(p["name"]).lower(), p["place"]))

    def add_report_measure(self, r, item, x, stable, refs, local):
        props = {k: v for k, v in x["json"].items() if k not in ("name", "expression", "references")}
        code = plain_text(x["expr"])
        expressions = [{"property": "expression", "language": "DAX", "text": code}]
        self.object(
            stable[x["sid"]],
            props={**props, "table": x["table"]},
            expressions=expressions,
            reportMeasure=True,
        )
        own = {k: v for k, v in local.items() if v != x["sid"]}
        if refs is not None:
            found, gone = refs.dax(code, x["table"], own)
            for dep, ambiguous in found.items():
                uid = dep if isinstance(dep, str) else dep.sid
                self.edge(uid, x["sid"], "dax", "DIRECT/TRANSFORMATION", ambiguous=ambiguous)
            for what in gone:
                self.missing(x["sid"], "dax", what)
        for ref in x["refs"]:
            low = str(ref["name"]).lower()
            if low in own:
                self.edge(own[low], x["sid"], "dax", "DIRECT/TRANSFORMATION")
            elif refs is None:
                dep = self.outside(r, item, "measure", ref["table"] or x["table"], ref["name"])
                self.edge(dep, x["sid"], "dax", "DIRECT/TRANSFORMATION")

    def outside(self, r, item, kind, table, name) -> str:
        """A field of a model that wasn't read: all that is known of it is its name."""
        holder = self.items.model_of.get(r["dir"]) or item.id
        if kind == "level":
            name = name[1] or name[0]
        s = outside_id(holder, "column" if kind == "level" else kind, table, str(name or ""))
        if s.id not in self.objects:
            self.object(s, external=True)
        return s.id

    # ------------------------------------------------------------ files, findings, notes

    def files(self, folder: Path, every=False) -> dict:
        """The item's other files: what isn't an object already, and what couldn't be read as one."""
        out, unread = {}, {p for p, _message in UNREAD}
        for f in files.item_files(folder):
            rel = f.relative_to(folder).as_posix()
            if _HOLDS_OBJECTS.fullmatch(rel) and f not in unread and not every:
                continue
            raw = f.read_bytes()
            if files.is_ours(raw):
                continue
            found, whole = files.read(f.relative_to(folder), raw)
            if not whole and f not in unread:
                UNREAD.append((f, ""))
            out[rel] = _sorted_keys(found)
        return out

    def findings(self, health, ai) -> tuple:
        model_id = {m["key"]: self.items.ids[m["dir"]].id for m in self.models}
        rules, found = [], []
        for area, some in (("health", health), ("ai", ai)):
            for r in some:
                rules.append(
                    {
                        "id": r["id"],
                        "area": area,
                        "category": r["category"],
                        "severity": _SEVERITY[r["severity"]],
                        "name": r["name"],
                        "scored": area == "ai" and r.get("scored", True) is not False,
                        "checked": bool(r["checked"]),
                    }
                )
                for x in r["items"]:
                    node, mkey = x.get("id") or "", x.get("mkey") or ""
                    if node.startswith("M:"):
                        obj = None
                    else:
                        obj = self.parameters.get((mkey, node)) or self.nodes.get(node)
                    if not obj:
                        obj = next((s for (_k, n), s in self.parameters.items() if n == node), None)
                    if obj not in self.objects:
                        obj = None
                    item = model_id.get(mkey) or (self.objects[obj]["item"] if obj else None) or None
                    found.append(
                        {
                            "rule": r["id"],
                            "area": area,
                            "object": obj,
                            "item": item,
                            "label": str(x["label"]),
                            "table": str(x.get("table") or ""),
                            "note": str(x.get("note") or ""),
                        }
                    )
        found.sort(
            key=lambda f: [
                str(f[k] or "") for k in ("area", "rule", "item", "table", "label", "object", "note")
            ]
        )
        readiness = None
        if any(r["checked"] and r["id"] != "AI_REPORT_MEASURES" for r in ai):
            scored = [r for r in ai if r["checked"] and r.get("scored", True) is not False]
            passed = sum(not r["items"] for r in scored)
            score = int(100 * passed / len(scored) + 0.5) if scored else 0
            readiness = {"score": score, "passed": passed, "scored": len(scored)}
        return sorted(rules, key=lambda r: (r["area"], r["id"])), found, readiness

    def selected(self) -> dict:
        s, left = self.selection, set()
        built = {m["dir"] for m in self.models} | {r["dir"] for r in self.reports}
        unread = {p for p, _message in UNREAD}
        for folder, stable in self.items.ids.items():
            if folder not in built and folder not in unread:
                left.add(stable.id)
        kept = set(self.objects)
        for r in self.every_report:
            if self.items.ids[r["dir"]].id in left:
                continue
            for page in r["pages"]:
                left.update(
                    x["sid"] for x in (page, *page["visuals"], *page["groups"]) if x["sid"] not in kept
                )
        return {
            "models": list(s.models),
            "reports": list(s.reports),
            "workspaces": list(s.workspaces),
            "withReports": bool(s.with_reports),
            "filter": s.filter,
            "leftOut": sorted(left),
        }

    def unread(self) -> list:
        out = set()
        for path, _message in UNREAD:
            for folder, s in self.items.ids.items():
                try:
                    rel = path.relative_to(folder).as_posix()
                    out.add((s.id, "" if rel == "." else rel))
                    break
                except ValueError:
                    continue
            else:
                out.add(("", path.name))
        return [{"item": item or None, "path": path} for item, path in sorted(out)]

    def notes(self, notes) -> list:
        """What the run had to say, without the files listed as unread and without local paths."""
        said = {message for _path, message in UNREAD}
        out = {w for w in WARNINGS if w not in said} | set(notes)
        roots = sorted({str(f) for f in self.items.ids} | {str(f.parent) for f in self.items.ids}, key=len)
        for root in reversed(roots):
            out = {n.replace(root.replace("\\", "\\\\"), "").replace(root, "") for n in out}
        return sorted(_PLACE.sub("", n) for n in out)


def _sid(o):
    return o.sid if o else None


def _namespace(r) -> str:
    return (r["model"] + NS_SEP) if r["model"] else f"ext{NS_SEP}{r['external']['label']}{NS_SEP}"


def _role_transformation(role: str) -> str:
    if role == "Filter":
        return "INDIRECT/FILTER"
    if role == "Sort":
        return "INDIRECT/SORT"
    return "INDIRECT/CONDITIONAL" if role in _CONDITIONAL else "DIRECT/IDENTITY"


def _table_kind(table, held) -> str:
    if "calculationGroup" in table.props or any(o.kind == "calculationItem" for o in held):
        return "calculationGroup"
    code = [e["text"] for o in held for e in o.expressions if o.props.get("sourceType") == "calculated"]
    if not code:
        return "data"
    names_fields = any(_NAMEOF.search(dax_clean(c)) for c in code)
    return "fieldParameter" if names_fields else "calculated"


_NAMEOF = re.compile(r"(?i)\bNAMEOF\s*\(")

# The files whose contents are objects of their own in the document.
_HOLDS_OBJECTS = re.compile(
    r"definition/(?!database\.tmdl$).*\.tmdl|model\.bim|report\.json|definition/reportExtensions\.json"
    r"|definition/pages/[^/]+/(?:page\.json|visuals/[^/]+/(?:visual|mobile)\.json)"
)
_JSON_TEXT = {"config", "filters", "query", "dataTransforms"}  # a legacy report keeps JSON in these


def unpacked(value):
    """A report's JSON, with the JSON that a legacy report keeps in text as JSON."""
    if isinstance(value, list):
        return [unpacked(x) for x in value]
    if not isinstance(value, dict):
        return value
    out = {}
    for key, v in value.items():
        inside = loads_maybe(v) if key in _JSON_TEXT and isinstance(v, str) else None
        out[key] = unpacked(inside if isinstance(inside, (dict, list)) else v)
    return out
