# SPDX-License-Identifier: Apache-2.0
"""Loads report definitions (PBIR folders or legacy report.json): pages, visuals and the
fields each visual uses."""

from __future__ import annotations

import re
from pathlib import Path

from .embed import drop_trailsbi_visuals
from .utils import loads_maybe, read_json, warn_unread

VISUAL_NAMES = {
    "tableEx": "Table",
    "pivotTable": "Matrix",
    "cardVisual": "Card",
    "multiRowCard": "Multi-row card",
    "kpi": "KPI",
    "advancedSlicerVisual": "Button slicer",
    "actionButton": "Button",
    "textbox": "Text box",
    "basicShape": "Shape",
    "shape": "Shape",
    "image": "Image",
    "pageNavigator": "Page navigator",
    "bookmarkNavigator": "Bookmark navigator",
    "listSlicer": "List slicer",
    "textSlicer": "Text slicer",
}


def pretty_visual(vtype):
    if not vtype:
        return "Visual"
    if vtype in VISUAL_NAMES:
        return VISUAL_NAMES[vtype]
    if re.match(r"(?i)^pbi_cv_", vtype) or re.search(r"[0-9A-F]{12}", vtype):
        return "Custom visual"
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", vtype).lower()
    return words[:1].upper() + words[1:]


def visual_labels(page: dict) -> dict:
    """Visual id to the name TrailsBI shows: the title, or else the type, numbered per type for
    visuals with data, in reading order. Worked out on the full page, so a --filter rule and the
    lineage graph always agree on names."""
    labels = {}
    counter: dict = {}
    for v in sorted(page["visuals"], key=lambda v: (v["y"], v["x"])):
        vtype = pretty_visual(v["type"])
        if not v["fields"]:
            labels[v["id"]] = v["title"] or vtype
            continue
        counter[vtype] = counter.get(vtype, 0) + 1
        labels[v["id"]] = v["title"] or f"{vtype} {counter[vtype]}"
    return labels


def _entity(expr, aliases):
    if not isinstance(expr, dict):
        return None
    sr = expr.get("SourceRef")
    if isinstance(sr, dict):
        return sr.get("Entity") or aliases.get(sr.get("Source"))
    return None


def _role_from_path(path):
    keys = [k for k in path if isinstance(k, str)]
    low = [k.lower() for k in keys]
    if any("filter" in k for k in low):
        return "Filter"
    if "querystate" in low:
        idx = low.index("querystate")
        if idx + 1 < len(keys):
            return keys[idx + 1]
    if "sortdefinition" in low:
        return "Sort"
    if any(k in ("objects", "visualcontainerobjects", "vcobjects") for k in low):
        return "Formatting"
    return "Other"


DATE_HIERARCHY = "dateHierarchy"  # the kind of a use of a column's automatic date hierarchy


# ---------------------------------------------------------------- what a filter keeps

_CMP = {0: "is", 1: ">", 2: "\u2265", 3: "<", 4: "\u2264"}


def _literal(x) -> str | None:
    """A literal as the Filters pane shows it: 'New Store' as New Store, 12L as 12, a date as its day."""
    if not isinstance(x, dict):
        return None
    lit = x.get("Literal")
    if not isinstance(lit, dict):
        return None
    v = str(lit.get("Value"))
    if v == "null":
        return "(Blank)"
    if v.startswith("datetime'") and v.endswith("'"):
        return v[9:-1].split("T", maxsplit=1)[0]
    if len(v) > 1 and v[0] == "'" and v[-1] == "'":
        return v[1:-1].replace("''", "'")
    if v[-1:] in ("L", "D", "M") and v[:-1].replace(".", "", 1).lstrip("-").isdigit():
        return v[:-1]
    return v


def _values(rows, most: int = 2) -> str:
    vals = [_literal(r[0]) if isinstance(r, list) and r else _literal(r) for r in rows or []]
    vals = [v for v in vals if v is not None]
    if len(vals) > most:
        return ", ".join(vals[:most]) + f" and {len(vals) - most} more"
    return " or ".join(vals)


def _condition(c) -> str | None:
    """A filter's condition in words, or None for a shape this doesn't know."""
    if not isinstance(c, dict):
        return None
    if "In" in c:
        return "is " + _values((c["In"] or {}).get("Values"))
    if "Not" in c:
        inner = _condition((c["Not"] or {}).get("Expression"))
        return ("is not " + inner[3:]) if inner and inner.startswith("is ") else None
    if "Comparison" in c:
        k = c["Comparison"] or {}
        right = _literal(k.get("Right"))
        op = _CMP.get(k.get("ComparisonKind"))
        return f"{op} {right}" if op and right is not None else None
    for key, word in (("Contains", "contains"), ("StartsWith", "starts with"), ("EndsWith", "ends with")):
        if key in c:
            right = _literal((c[key] or {}).get("Right"))
            return f"{word} {right}" if right is not None else None
    for key, word in (("And", " and "), ("Or", " or ")):
        if key in c:
            left, right = _condition((c[key] or {}).get("Left")), _condition((c[key] or {}).get("Right"))
            return word.join(x for x in (left, right) if x) or None
    return None


def filter_notes(config) -> dict:
    """What each filter in a filter list keeps, and whether it is locked or hidden (the Filters pane on the
    Reports board R01). Keyed by (kind, table, name), as walk_fields names a field."""
    inside = config.get("filters") if isinstance(config, dict) else config
    out = {}
    for f in inside if isinstance(inside, list) else ():
        if not isinstance(f, dict):
            continue
        found = set()
        walk_fields(f.get("field") or f.get("expression"), found, role="Filter")
        if not found:
            continue
        where = ((f.get("filter") or {}).get("Where") or []) if isinstance(f.get("filter"), dict) else []
        conds = [_condition(w.get("Condition")) for w in where if isinstance(w, dict)]
        conds = [x for x in conds if x]
        kind = f.get("type")
        cond = (
            " and ".join(conds) if conds else ("Top N" if kind == "TopN" else "Filtered" if where else "All")
        )
        note = {
            "cond": cond,
            "locked": bool(f.get("isLockedInViewMode")),
            "hidden": bool(f.get("isHiddenInViewMode")),
        }
        for k, ent, prop, _r in found:
            out.setdefault((k, ent, prop), note)
    return out


def walk_fields(node, out, path=(), aliases=None, role=None):
    """Collects every column / measure / hierarchy-level reference in a JSON tree."""
    aliases = aliases or {}
    if isinstance(node, dict):
        if isinstance(node.get("From"), list):
            aliases = dict(aliases)
            for f in node["From"]:
                if isinstance(f, dict) and f.get("Name"):
                    aliases[f["Name"]] = f.get("Entity")
        r = role or _role_from_path(path)
        for kind in ("Column", "Measure"):
            x = node.get(kind)
            if isinstance(x, dict) and "Property" in x:
                ent = _entity(x.get("Expression"), aliases)
                if ent:
                    out.add((kind.lower(), ent, x["Property"], r))
        group = node.get("GroupRef")  # a column that groups the values of others
        if isinstance(group, dict) and "Property" in group:
            ent = _entity(group.get("Expression"), aliases)
            if ent:
                out.add(("column", ent, group["Property"], r))
        hl = node.get("HierarchyLevel")
        if isinstance(hl, dict):
            h = (hl.get("Expression") or {}).get("Hierarchy") or {}
            hexpr = h.get("Expression") or {}
            pvs = hexpr.get("PropertyVariationSource")
            if isinstance(pvs, dict):
                ent = _entity(pvs.get("Expression"), aliases)
                if ent:
                    out.add(("column", ent, pvs.get("Property"), r))
                    # the date hierarchy itself is there only while the column has it (see graph.py)
                    out.add((DATE_HIERARCHY, ent, pvs.get("Property"), r))
            else:
                ent = _entity(hexpr, aliases)
                if ent:
                    out.add(("level", ent, (h.get("Hierarchy"), hl.get("Level")), r))
        for k, v in node.items():
            if k == "selector":
                # A formatting selector only says which data point a colour or label applies
                # to. Power BI ignores one that points at a field that no longer exists, so it
                # is neither a dependency nor a missing field.
                continue
            walk_fields(v, out, path + (k,), aliases, role)
    elif isinstance(node, list):
        for i, item in enumerate(node):
            walk_fields(item, out, path + (i,), aliases, role)


def _literal_title(objs):
    try:
        v = objs["title"][0]["properties"]["text"]["expr"]["Literal"]["Value"]
    except (KeyError, IndexError, TypeError):
        return None
    if isinstance(v, str) and len(v) >= 2 and v[0] == "'" and v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return v if isinstance(v, str) else None


def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _box(pos):
    pos = pos or {}
    return {
        "x": _num(pos.get("x")),
        "y": _num(pos.get("y")),
        "z": _num(pos.get("z")),
        "w": _num(pos.get("width")),
        "h": _num(pos.get("height")),
    }


def _resolve_group_offsets(items, groups, page_w, page_h):
    """PBIR can store a grouped visual's position relative to its group.
    Keep the stored position if it already lies inside its group, otherwise add
    the group's offset (walking up nested groups)."""

    def absolute(name, seen=()):
        g = groups.get(name)
        if not g or name in seen:
            return None
        parent = g.get("parent")
        box = dict(g["box"])
        if parent:
            pb = absolute(parent, seen + (name,))
            if pb and not _inside(box, pb):
                box["x"] += pb["x"]
                box["y"] += pb["y"]
        return box

    for it in items:
        parent = it.pop("parent", None)
        gb = absolute(parent) if parent else None
        if gb and not _inside(it, gb):
            shifted = dict(it, x=it["x"] + gb["x"], y=it["y"] + gb["y"])
            if _inside(shifted, gb) or not _inside(it, {"x": 0, "y": 0, "w": page_w, "h": page_h}):
                it["x"], it["y"] = shifted["x"], shifted["y"]


def _inside(b, outer, tol=2.0):
    return (
        b["x"] >= outer["x"] - tol
        and b["y"] >= outer["y"] - tol
        and b["x"] + b["w"] <= outer["x"] + outer["w"] + tol
        and b["y"] + b["h"] <= outer["y"] + outer["h"] + tol
    )


def _extension_measures(extensions) -> list:
    """Report-level measures: the measures a report adds to the semantic model it connects to.

    PBIR keeps them in definition/reportExtensions.json; a legacy report.json keeps the same
    shape under "modelExtensions" in its config. Each entity names the model table the
    measures sit on; references list the model measures (and other report measures,
    schema "extension") each one uses.
    """
    out = []
    for ext in extensions or []:
        if not isinstance(ext, dict):
            continue
        for ent in ext.get("entities") or []:
            if not isinstance(ent, dict):
                continue
            table = ent.get("extends") or ent.get("name") or ""
            for m in ent.get("measures") or []:
                if not isinstance(m, dict) or not m.get("name"):
                    continue
                refs = []
                for r in (m.get("references") or {}).get("measures") or []:
                    if isinstance(r, dict) and r.get("name"):
                        refs.append(
                            {
                                "report": bool(r.get("schema")),
                                "table": r.get("entity") or "",
                                "name": r["name"],
                            }
                        )
                out.append(
                    {
                        "table": table,
                        "name": m["name"],
                        "expr": m.get("expression") or "",
                        "format": m.get("formatString") or "",
                        "folder": m.get("displayFolder") or "",
                        "desc": m.get("description") or "",
                        "hidden": bool(m.get("hidden")),
                        "refs": refs,
                        "json": m,
                    }
                )
    return out


def load_pbir(def_dir: Path, report_name: str) -> dict:
    pages_dir = def_dir / "pages"
    meta = read_json(pages_dir / "pages.json") if (pages_dir / "pages.json").exists() else {}
    order = (meta or {}).get("pageOrder") or []
    report_filters, report_notes = set(), {}
    rj = def_dir / "report.json"
    if rj.exists():
        walk_fields((read_json(rj) or {}).get("filterConfig"), report_filters, role="Filter")
        report_notes = filter_notes((read_json(rj) or {}).get("filterConfig"))
    pages = []
    for pdir in sorted(p for p in pages_dir.iterdir() if p.is_dir()) if pages_dir.is_dir() else []:
        pj = read_json(pdir / "page.json") if (pdir / "page.json").exists() else None
        if pj is None:
            continue
        pid = pj.get("name") or pdir.name
        filters = set()
        walk_fields(pj.get("filterConfig"), filters, role="Filter")
        binding = (pj.get("pageBinding") or {}).get("type")
        uses = set()
        role = binding if binding in ("Drillthrough", "Tooltip") else "Page parameter"
        walk_fields((pj.get("pageBinding") or {}).get("parameters"), uses, role=role)
        uses = {u for u in uses if (*u[:3], "Filter") not in filters}  # mostly bound to a page filter
        walk_fields(pj.get("objects"), uses, role="Page formatting")
        page = {
            "id": pid,
            "name": pj.get("displayName") or pid,
            "order": order.index(pid) if pid in order else 999 + len(pages),
            "hidden": pj.get("visibility") == "HiddenInViewMode",
            "kind": binding or ("Tooltip" if pj.get("type") == "Tooltip" else ""),
            "width": _num(pj.get("width"), 1280.0),
            "height": _num(pj.get("height"), 720.0),
            "filters": filters,
            "filterNotes": filter_notes(pj.get("filterConfig")),
            "uses": uses,  # fields the page itself uses, other than in its filters
            "visuals": [],
            "groups": [],
            "named": bool(pj.get("name")),
            "place": pdir.name,
            "json": pj,
        }
        vroot = pdir / "visuals"
        groups = {}
        for vdir in sorted(vroot.iterdir()) if vroot.is_dir() else []:
            vf = vdir / "visual.json"
            if not vf.exists():
                continue
            vj = read_json(vf) or {}
            name = vj.get("name") or vdir.name
            v = vj.get("visual")
            if not isinstance(v, dict):
                if isinstance(vj.get("visualGroup"), dict):
                    groups[name] = {"box": _box(vj.get("position")), "parent": vj.get("parentGroupName")}
                    page["groups"].append(
                        {
                            "id": name,
                            "name": vj["visualGroup"].get("displayName") or "",
                            "parent": vj.get("parentGroupName"),
                            "named": bool(vj.get("name")),
                            "place": vdir.name,
                            "json": vj,
                        }
                    )
                continue
            fields = set()
            walk_fields(vj, fields)
            item = _box(vj.get("position"))
            item.update(
                {
                    "id": name,
                    "type": v.get("visualType"),
                    "title": _literal_title(v.get("visualContainerObjects") or {}),
                    "fields": fields,
                    "filterNotes": filter_notes(vj.get("filterConfig")),
                    "hidden": bool(vj.get("isHidden")),
                    "parent": vj.get("parentGroupName"),
                    "named": bool(vj.get("name")),
                    "place": vdir.name,
                    "json": vj,
                }
            )
            page["visuals"].append(item)
        _resolve_group_offsets(page["visuals"], groups, page["width"], page["height"])
        pages.append(page)
    ext_file = def_dir / "reportExtensions.json"
    measures = _extension_measures([read_json(ext_file) or {}]) if ext_file.exists() else []
    return {
        "name": report_name,
        "format": "PBIR",
        "pages": pages,
        "filters": report_filters,
        "filterNotes": report_notes,
        "measures": measures,
    }


def load_legacy_report(path: Path, report_name: str) -> dict:
    rj = read_json(path) or {}
    report_filters = set()
    walk_fields(loads_maybe(rj.get("filters")), report_filters, role="Filter")
    report_notes = filter_notes(loads_maybe(rj.get("filters")))
    pages = []
    for idx, sec in enumerate(rj.get("sections", [])):
        filters = set()
        walk_fields(loads_maybe(sec.get("filters")), filters, role="Filter")
        scfg = loads_maybe(sec.get("config")) or {}
        uses = set()
        walk_fields(scfg.get("objects"), uses, role="Page formatting")
        page = {
            "id": sec.get("name") or f"page{idx}",
            "name": sec.get("displayName") or f"Page {idx + 1}",
            "order": sec.get("ordinal", idx),
            "hidden": scfg.get("visibility") == 1,
            "kind": "",
            "filters": filters,
            "filterNotes": filter_notes(loads_maybe(sec.get("filters"))),
            "uses": uses,
            "visuals": [],
            "groups": [],
            "named": bool(sec.get("name")),
            "place": str(idx),
            "json": {k: v for k, v in sec.items() if k != "visualContainers"},
            "width": _num(sec.get("width"), 1280.0),
            "height": _num(sec.get("height"), 720.0),
        }
        for n, vc in enumerate(sec.get("visualContainers", [])):
            cfg = loads_maybe(vc.get("config")) or {}
            sv = cfg.get("singleVisual")
            if not isinstance(sv, dict):
                group = cfg.get("singleVisualGroup")
                if isinstance(group, dict):
                    page["groups"].append(
                        {
                            "id": cfg.get("name") or f"{idx}-{n}",
                            "name": group.get("displayName") or "",
                            "parent": cfg.get("parentGroupName"),
                            "named": bool(cfg.get("name")),
                            "place": str(n),
                            "json": vc,
                        }
                    )
                continue
            fields = set()
            proto = sv.get("prototypeQuery") or {}
            aliases = {f.get("Name"): f.get("Entity") for f in proto.get("From", []) if isinstance(f, dict)}
            ref_role = {}
            for role, items in (sv.get("projections") or {}).items():
                for it in items or []:
                    ref_role.setdefault(it.get("queryRef"), role)
            for item in proto.get("Select", []) or []:
                walk_fields(item, fields, aliases=aliases, role=ref_role.get(item.get("Name"), "Field"))
            rest = {k: v for k, v in sv.items() if k != "prototypeQuery"}
            walk_fields(rest, fields, path=("singleVisual",), aliases=aliases)
            walk_fields(loads_maybe(vc.get("filters")), fields, role="Filter")
            item = _box(vc)
            item.update(
                {
                    "id": cfg.get("name") or f"{idx}-{n}",
                    "type": sv.get("visualType"),
                    "title": _literal_title(sv.get("vcObjects") or {}),
                    "fields": fields,
                    "filterNotes": filter_notes(loads_maybe(vc.get("filters"))),
                    "hidden": ((sv.get("display") or {}).get("mode") == "hidden"),
                    "named": bool(cfg.get("name")),
                    "place": str(n),
                    "json": vc,
                }
            )
            page["visuals"].append(item)
        pages.append(page)
    cfg = loads_maybe(rj.get("config")) or {}
    measures = _extension_measures(cfg.get("modelExtensions") if isinstance(cfg, dict) else None)
    return {
        "name": report_name,
        "format": "PBIR-Legacy",
        "json": rj,
        "pages": pages,
        "filters": report_filters,
        "filterNotes": report_notes,
        "measures": measures,
    }


def load_report_dir(rdir: Path) -> dict | None:
    name = rdir.name[: -len(".Report")] if rdir.name.lower().endswith(".report") else rdir.name
    if (rdir / "definition" / "pages").is_dir():
        report = load_pbir(rdir / "definition", name)
    elif (rdir / "report.json").exists():
        report = load_legacy_report(rdir / "report.json", name)
    else:
        warn_unread(rdir, f"No report definition found in {rdir}")
        return None
    drop_trailsbi_visuals(report)  # the TrailsBI visual shows this analysis; it is not part of it
    return report
