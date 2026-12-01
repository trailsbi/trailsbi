# SPDX-License-Identifier: Apache-2.0
"""Stable IDs: what tells a renamed object from a deleted one and a new one.

An ID is ``item`` or ``item/object``, such as ``semanticModel:c8e1.../measure:938b...``. It is
made from what the project's files store, so a project gives the same IDs on any machine:

* the identifier Power BI keeps on the object (lineageTag, logicalId, a page's or visual's name
  in its file), which a rename does not change. Such an object sits directly under its item, so
  moving a measure to another table keeps its ID too;
* without one, its name inside the ID of what holds it. That part starts with ``~``, which says
  that it can change.

The page's own node ids (graph.py) are something else: they are made from names.
"""

from __future__ import annotations

import os
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field

from .objects import ObjectList
from .project import UNKNOWN_MODEL, Project, logical_id, platform_name

NO_LOGICAL_ID = "00000000-0000-0000-0000-000000000000"
TAGGED = {"table", "column", "measure", "hierarchy", "level", "expression", "function", "calendar"}
_LISTED = 5  # objects a note names

_UNSAFE = re.compile(r"[%/|\x00-\x1f\x7f]")


@dataclass(frozen=True)
class Stable:
    """One item or object. `item` and `parent` are IDs, empty for an item. `id_from` says what the
    last part of the ID was made from; `tag` is the lineageTag or logicalId it has to itself."""

    id: str
    kind: str
    name: str
    item: str
    parent: str
    id_from: str
    tag: str = ""


@dataclass
class Items:
    ids: dict = field(default_factory=dict)  # {report or model folder: Stable}
    model_of: dict = field(default_factory=dict)  # {report folder: its model's ID, "" when unknown}
    published: dict = field(default_factory=dict)  # {ID: Stable} of models the folders don't hold
    notes: list = field(default_factory=list)


def encode(text: str) -> str:
    """A name, path or identifier as it is written in an ID."""
    out = _UNSAFE.sub(lambda m: f"%{ord(m.group()):02X}", str(text))
    return "%7E" + out[1:] if out.startswith("~") else out


def _part(kind: str, text: str, changes: bool) -> str:
    return f"{kind}:{'~' if changes else ''}{encode(text)}"


_GUID = re.compile(r"(?i)[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def _same_case(ident: str) -> str:
    """An identifier as IDs have it: tools write GUIDs in either letter case."""
    return ident.lower() if _GUID.fullmatch(ident) else ident


class _Unique:
    """Hands out IDs, and numbers one that was handed out before."""

    def __init__(self):
        self.seen = set()

    def __call__(self, ident: str) -> str:
        out, n = ident, 1
        while out in self.seen:
            n += 1
            out = f"{ident}|{n}"
        self.seen.add(out)
        return out


def _shared(pairs) -> list:
    """The things, in lists, that have the same key: pairs is (key, thing), and no key is ""."""
    by_key = defaultdict(list)
    for key, thing in pairs:
        if key:
            by_key[key].append(thing)
    return [things for things in by_key.values() if len(things) > 1]


def _and(names: list) -> str:
    if len(names) > _LISTED:
        names = names[: _LISTED - 1] + [f"{len(names) - _LISTED + 1} more"]
    return ", ".join(names[:-1]) + " and " + names[-1]


# ---------------------------------------------------------------- items


def item_ids(target) -> Items:
    """The IDs of every report and semantic model in a Project or Workspace. Call it before a
    selection leaves items out, so that what is built does not change an item's ID."""
    if isinstance(target, Project):
        models = [target.model_dir] if target.model_dir else []
        bound = [(target.report_dir, target.model_dir, target.external_model)] if target.report_dir else []
    else:
        models, bound = target.models, target.reports
    out = Items()
    _add_items(out, target, "semanticModel", models)
    _add_items(out, target, "report", [r for r, _m, _p in bound])
    _add_published(out, bound)
    return out


def _add_items(out: Items, target, kind: str, folders: list) -> None:
    logical = {f: _same_case(logical_id(f)) for f in folders}
    logical = {f: "" if ident == NO_LOGICAL_ID else ident for f, ident in logical.items()}
    for same in _shared((ident, f) for f, ident in logical.items()):
        out.notes.append(
            f"{_and([target.label(f)[1] for f in same])} have the same logicalId, so they are told "
            "apart by their paths."
        )
        logical.update(dict.fromkeys(same, ""))
    paths = _paths(target, [f for f in folders if not logical[f]])
    unique = _Unique()
    for f in sorted(folders, key=lambda f: f.as_posix()):
        tag = logical[f]
        ident = unique(_part(kind, tag, False) if tag else _part(kind, paths[f], True))
        out.ids[f] = Stable(ident, kind, platform_name(f), "", "", "logicalId" if tag else "path", tag)


def _paths(target, folders: list) -> dict:
    """{folder: its path}. From its workspace's folder where that tells it apart, so that a Test and
    a Production copy of a workspace give the same IDs; else from the folder that holds them all."""
    spaces = sorted((f for _name, f in getattr(target, "spaces", [])), key=lambda f: -len(f.parts))
    root = getattr(target, "root", None)

    def path(f, start):
        try:
            rel = os.path.relpath(f, start) if start else f.name
        except ValueError:  # another drive
            rel = f.name
        return unicodedata.normalize("NFC", rel.replace(os.sep, "/"))

    full = {f: path(f, root) for f in folders}
    if len(spaces) < 2:
        return full
    found = {f: path(f, next((s for s in spaces if s in f.parents), root)) for f in folders}
    while True:
        clash = {f for same in _shared((p, f) for f, p in found.items()) for f in same}
        clash = {f for f in clash if found[f] != full[f]}
        if not clash:
            return found
        found.update({f: full[f] for f in clash})


def _add_published(out: Items, bound: list) -> None:
    """The model each report uses, and the published ones the folders don't hold."""
    places = defaultdict(set)  # where the published models with a name are
    for _report, model, pub in bound:
        if not model and pub and not pub.get("id"):
            places[pub["label"]].add((pub.get("workspace", ""), pub.get("server", "")))
    for report, model, pub in bound:
        if model in out.ids:
            out.model_of[report] = out.ids[model].id
            continue
        if not pub or (pub["label"] == UNKNOWN_MODEL and not pub.get("id")):
            out.model_of[report] = ""
            continue
        ident, label = _same_case(pub.get("id") or ""), pub["label"]
        if ident:
            part = _part("published", ident, False)
        else:
            part = _part("published", label, True)
            where = pub.get("workspace") or pub.get("server")
            if len(places[label]) > 1 and where:
                part = f"published:~{encode(where)}|{encode(label)}"
        out.model_of[report] = part
        id_from = "connection" if ident else "name"
        out.published.setdefault(part, Stable(part, "semanticModel", label, "", "", id_from, ident or ""))


# ---------------------------------------------------------------- objects


def model_ids(item: Stable, objects: ObjectList) -> tuple:
    """(IDs of a semantic model's objects, notes). Also sets each object's `sid`."""
    notes, shared = [], set()
    for o in objects:
        o.tag = _same_case(o.tag)
        if len(o.tags) > 1:
            notes.append(
                f"{item.name}: {o.kind} {o.name} has {len(o.tags)} lineageTags in its files; its ID is "
                "made from the first one."
            )
    for same in _shared(((o.kind, o.tag) if o.tag else "", o) for o in objects if o.kind in TAGGED):
        shared.update(id(o) for o in same)
        listed = _and(sorted(f"{o.kind} {o.name}" for o in same))
        notes.append(f"{item.name}: {listed} have the same lineageTag, so they are followed by name.")
    rels = [o for o in objects if o.kind == "relationship"]
    by_ends = {id(o) for same in _shared((o.name, o) for o in rels) for o in same}

    unique = _Unique()
    of = {}  # {id(object): its Stable}
    tables = {o.name.lower(): o for o in objects if o.kind == "table"}

    def key(o) -> tuple:
        """(the last part of an object's ID without its kind, whether it can change, id_from, tag)"""
        if o.kind in TAGGED and o.tag and id(o) not in shared:
            return o.tag, False, "lineageTag", o.tag
        return o.name, True, "name", ""

    for o in objects:
        parent = of[id(o.parent)].id if o.parent else item.id
        text, changes, id_from, tag = key(o)
        holder = parent if changes else item.id
        if o.kind == "relationship":
            if o.name and id(o) not in by_ends:
                part, id_from = _part(o.kind, _same_case(o.name), False), "relationshipName"
            else:
                part, id_from = f"{o.kind}:~" + "|".join(map(encode, o.ends)), "ends"
        elif o.kind == "tablePermission":  # known by its table, so renaming the table changes nothing
            holder = parent
            table = tables.get(o.name.lower())
            if table:
                text, changes, id_from, _tag = key(table)
            part = _part(o.kind, text, changes)
        else:
            part = _part(o.kind, text, changes)
        o.sid = ident = unique(f"{holder}/{part}")
        of[id(o)] = Stable(ident, o.kind, o.name, item.id, parent, id_from, tag)
    return list(of.values()), sorted(notes)


def report_ids(item: Stable, report: dict) -> tuple:
    """(IDs of a report's objects, notes). Visuals without data are objects too. Also sets the
    "sid" of each page, visual, group and report measure."""
    out, notes, unique = [], [], _Unique()
    place_from = "position" if report["format"] == "PBIR-Legacy" else "path"

    def add(kind, name, parent, part, id_from):
        out.append(Stable(unique(f"{parent}/{part}"), kind, str(name), item.id, parent, id_from))
        return out[-1]

    def repeated(things) -> set:
        """Those that share a name. Power BI names a folder after what is in it, so the one in the
        folder of that name is the original, and only its copies lose the identifier."""
        out = set()
        for same in _shared((x["id"], x) for x in things if x["named"]):
            first = [x for x in same if x["place"] == x["id"]]
            out.update(id(x) for x in same if x not in first)
        return out

    def place(kind, name, parent, x, repeats):
        if x["named"] and id(x) not in repeats:
            s = add(kind, name, parent, _part(kind, x["id"], False), "pbirName")
        else:
            s = add(kind, name, parent, _part(kind, x["place"], True), place_from)
        x["sid"] = s.id
        return s

    add("reportFilters", "", item.id, "filters", "fixed")
    for m in report["measures"]:
        m["sid"] = add("measure", m["name"], item.id, _part("measure", m["name"], True), "name").id
    same_page = repeated(report["pages"])
    told_apart = "have the same name in their files, so they are told apart by place."
    if same_page:
        names = [f"page {p['name']}" for p in report["pages"] if id(p) in same_page]
        notes.append(f"{item.name}: {_and(names)} {told_apart}")
    for p in report["pages"]:
        page = place("page", p["name"], item.id, p, same_page)
        repeats = repeated(p["visuals"])
        if repeats:
            notes.append(f"{item.name}: {len(repeats)} visuals on the page {p['name']} {told_apart}")
        for v in p["visuals"]:
            place("visual", v["title"] or "", page.id, v, repeats)
        repeats = repeated(p["groups"])
        for g in p["groups"]:
            place("visualGroup", g["name"], page.id, g, repeats)
    return out, notes


def source_id(source: dict) -> Stable:
    """A data source analyze_m found: its connector and the parts of its address."""
    ds = source.get("dataset")
    if ds:
        parts = ["dataset", ds["workspace"].lower(), ds["model"].lower()]
    elif not source.get("fn"):
        parts = [source["key"]]
    else:
        parts = [source["fn"].lower(), *map(_address, source.get("parts", ()))]
    ident = "source:~" + "|".join(map(encode, parts))
    return Stable(ident, "source", source["name"], "", "", "address")


def _address(value) -> str:
    """Part of an address. Letter case doesn't matter in a server's name, and can in a path."""
    if value is None:
        return "?"
    url = re.match(r"(?i)[a-z]+://[^/?#]*", value)
    return value[: url.end()].lower() + value[url.end() :] if url else value.lower()


def live_id(ref: dict) -> Stable:
    """What a live-connected semantic model points at (model.read_model_reference)."""
    server, database = ref["server"], ref["database"]
    ident = "source:~" + "|".join(map(encode, ("live", server.lower(), database.lower())))
    return Stable(ident, "source", database or server, "", "", "address")


def outside_id(holder: str, kind: str, table: str, name: str) -> Stable:
    """A field of a model that isn't read. `holder` is the model's ID, or the report's when the
    model can't be told."""
    ident = f"{holder}/{_part('table', table, True)}/{_part(kind, name, True)}"
    return Stable(ident, kind, name, holder, holder, "name")
