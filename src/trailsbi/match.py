# SPDX-License-Identifier: Apache-2.0
"""Pairs the objects of a diff's two sides: by the identifier Power BI keeps, else by name, else by
what they are made of."""

from __future__ import annotations

import json
from collections import defaultdict

from . import canon
from .side import Side

_KEPT = {"lineageTag", "pbirName", "relationshipName"}


def pair(old: Side, new: Side) -> dict:
    """{old ID: (new ID, how)} where how is id, name, recreated or probable. Sets each side's
    tokens: a paired object goes by its new ID on both."""
    pairs: dict = {}
    _items(old, new, pairs)
    _sources(old, new, pairs)
    _set_tokens(old, new, pairs)
    _kept_ids(old, new, pairs)
    while True:
        before = len(pairs)
        _by_name(old, new, pairs)
        _set_tokens(old, new, pairs)
        _probable(old, new, pairs)
        _set_tokens(old, new, pairs)
        if len(pairs) == before:
            return pairs


def _set_tokens(old: Side, new: Side, pairs: dict) -> None:
    old.token = {o: pairs[o][0] if o in pairs else "old:" + o for o in (*old.items, *old.objects)}
    new.token = {n: n for n in (*new.items, *new.objects)}
    for a, (b, _how) in pairs.items():  # fields of models that weren't read go by name
        if a in old.items and b in new.items:
            for x in old.external:
                if x.startswith(a + "/"):
                    old.token[x] = b + x[len(a) :]


def _free(side: Side, taken: set, ids) -> list:
    return [i for i in ids if i not in taken]


def _items(old: Side, new: Side, pairs: dict) -> None:
    taken = set()

    def link(a, b, how):
        pairs[a] = (b, how)
        taken.add(b)

    def by(key, how, fits=lambda a, b: True):
        index = defaultdict(list)
        for i in new.items.values():
            if i["id"] not in taken and key(i):
                index[i["kind"], key(i)].append(i)
        for i in list(old.items.values()):
            found = index.get((i["kind"], key(i)), []) if i["id"] not in pairs and key(i) else []
            found = [x for x in found if x["id"] not in taken and fits(i, x)]
            if len(found) == 1:
                link(i["id"], found[0]["id"], how)

    read = lambda i: not i.get("published") and not i.get("leftOut")  # noqa: E731
    by(lambda i: i.get("tag") or "", "id")
    by(lambda i: i["id"] if not read(i) else "", "id")
    by(lambda i: i.get("path", "").lower(), "name")
    by(lambda i: i["name"].lower(), "name", lambda a, b: read(a) == read(b))
    for kind in ("semanticModel", "report"):
        a = [i for i in old.items.values() if i["kind"] == kind and i["id"] not in pairs and read(i)]
        b = [i for i in new.items.values() if i["kind"] == kind and i["id"] not in taken and read(i)]
        alone = all(sum(i["kind"] == kind for i in s.items.values()) == 1 for s in (old, new))
        if len(a) == len(b) == 1 and (alone or not (a[0].get("tag") and b[0].get("tag"))):
            link(a[0]["id"], b[0]["id"], "name")
    for i in old.items.values():  # published models, by the reports that connect to them
        if i["id"] in pairs or not i.get("published"):
            continue
        for r in old.items.values():
            if r.get("semanticModel") == i["id"] and r["id"] in pairs:
                m = new.items.get(new.items[pairs[r["id"]][0]].get("semanticModel") or "")
                if m and m.get("published") and m["id"] not in taken:
                    link(i["id"], m["id"], "name")
                    break


def _kept_ids(old: Side, new: Side, pairs: dict) -> None:
    """Objects with the same identifier in paired items."""
    for a in [i for i in old.items if i in pairs]:
        b = pairs[a][0]
        mine, theirs = {}, {}
        for side, item, found in ((old, a, mine), (new, b, theirs)):
            for oid in side.holds(item):
                o = side.objects[oid]
                if o["idFrom"] in _KEPT and o["kind"] != "tablePermission":
                    page = side.page_of(o["parent"])  # a visual's name is unique on its page
                    page = side.objects[page]["id"].rsplit("/", 1)[1] if page else ""
                    found[o["kind"], page, oid.rsplit("/", 1)[1]] = oid
        for key, oid in mine.items():
            if key in theirs:
                pairs[oid] = (theirs[key], "id")
        fixed = f"{a}/filters", f"{b}/filters"
        if fixed[0] in old.objects and fixed[1] in new.objects:
            pairs[fixed[0]] = (fixed[1], "id")


def _sources(old: Side, new: Side, pairs: dict) -> None:
    for oid, o in old.objects.items():
        if o["kind"] == "source" and oid in new.objects:
            pairs[oid] = (oid, "id")


def _names(side: Side, oid: str) -> list:
    """The names an object can be found by inside what holds it, the surest first."""
    o = side.objects[oid]
    if o["kind"] == "tablePermission":
        t = side.refs.get(side.model_of(oid))
        t = t.tables.get(o["name"].lower()) if t else None
        return [("table", side.tok(t.sid))] if t else [("name", o["name"].lower())]
    if o["kind"] == "relationship":
        ends = [side.tok(o["props"].get(k, "")) for k in ("fromColumn", "toColumn")]
        return [("ends", *ends)]
    # Where it is comes first for what has nothing surer: it's all that tells copies apart.
    place = [("place", oid.rsplit("/", 1)[1])] if o["idFrom"] in ("path", "position") else []
    if o["kind"] == "visual":
        # its name in the file is the same on a page that was renamed in its own
        place = place or [("id", oid.rsplit("/", 1)[1])]
        title = [("title", o["name"], o.get("props", {}).get("visualType"))] if o["name"] else []
        return place + title
    if o["kind"] == "reportFilters":
        return []
    out = [*place, ("name", o["name"].lower())]
    return [*out, ("only",)] if o["kind"] == "partition" else out


def _by_name(old: Side, new: Side, pairs: dict) -> None:
    taken = {b for b, _how in pairs.values()}
    todo = [(a, pairs[a][0]) for a in old.items if a in pairs]
    while todo:
        a, b = todo.pop()
        mine = [c for c in old.children[a] if c not in pairs]
        theirs = [c for c in new.children[b] if c not in taken]
        for step in range(2):
            index = defaultdict(lambda: ([], []))
            for side, ids, at in ((old, mine, 0), (new, theirs, 1)):
                for c in ids:
                    names = _names(side, c)
                    if step < len(names) and (c not in pairs if at == 0 else c not in taken):
                        index[side.objects[c]["kind"], names[step]][at].append(c)
            for left, right in index.values():
                if len(left) == len(right) == 1:
                    x, y = old.objects[left[0]], new.objects[right[0]]
                    again = x.get("tag") and y.get("tag") and x["tag"] != y["tag"]
                    pairs[left[0]] = (right[0], "recreated" if again else "name")
                    taken.add(right[0])
        todo += [(c, pairs[c][0]) for c in old.children[a] if c in pairs]


def _made_of(side: Side, oid: str):
    """What tells an object apart when its name doesn't: its code, or where its data comes from."""
    o = side.objects[oid]
    code = [(e["property"], canon.expression(side, oid, e)) for e in o.get("expressions", [])]
    if o["kind"] in ("measure", "calculationItem"):
        return code or None
    if o["kind"] == "column":
        p = o["props"]
        source = code or p.get("sourceColumn")
        return [source, p.get("dataType"), side.tok(o["parent"])] if source else None
    if o["kind"] == "role":
        rules = []
        for c in side.children[oid]:
            rule = side.objects[c]
            rules.append(
                [_names(side, c), [canon.expression(side, c, e) for e in rule.get("expressions", [])]]
            )
        return sorted(rules, key=str) or None
    return None


def _probable(old: Side, new: Side, pairs: dict) -> None:
    """A renamed object without an identifier, when exactly one new object is made of the same."""
    taken = {b for b, _how in pairs.values()}
    index = defaultdict(lambda: ([], []))
    for side, at in ((old, 0), (new, 1)):
        for oid, o in side.objects.items():
            if (oid in pairs if at == 0 else oid in taken) or side.generated(oid):
                continue
            made = _made_of(side, oid)
            if made is None:
                continue
            place = side.tok(o["parent"]) if o["kind"] != "measure" else side.tok(o["item"])
            index[o["kind"], place, json.dumps(made, default=str)][at].append(oid)
    for left, right in index.values():
        if len(left) == len(right) == 1:
            x, y = old.objects[left[0]], new.objects[right[0]]
            if not (x.get("tag") and y.get("tag")):
                pairs[left[0]] = (right[0], "probable")
