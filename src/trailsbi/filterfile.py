# SPDX-License-Identifier: Apache-2.0
"""The --filter file: which semantic models and reports to build ("scope"), and which reports,
pages and visuals to leave out of the analysis ("filter")."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .report import pretty_visual, visual_labels
from .utils import warn
from .workspace import sel_match


class FilterError(ValueError):
    """The filter file can't be used; the message says how to fix it."""


@dataclass
class FilterSpec:
    file: str
    scope: dict = field(default_factory=lambda: {"workspaces": [], "models": [], "reports": []})
    mode: str | None = None
    reports: list = field(default_factory=list)
    pages: dict = field(default_factory=dict)
    visuals: dict = field(default_factory=dict)


def _names(value, key: str) -> list:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise FilterError(f'"{key}" must be a list of names.')
    return list(value)


def _pages(value) -> dict:
    if value is None:
        return {}
    msg = '"pages" maps a report name to a list of page names.'
    if not isinstance(value, dict):
        raise FilterError(msg)
    out = {}
    for report, pages in value.items():
        if not isinstance(pages, list) or not all(isinstance(p, str) for p in pages):
            raise FilterError(msg)
        out[report] = list(pages)
    return out


def _visuals(value) -> dict:
    if value is None:
        return {}
    msg = '"visuals" maps a report name to a page name to a list of visual names.'
    if not isinstance(value, dict):
        raise FilterError(msg)
    out = {}
    for report, pages in value.items():
        if not isinstance(pages, dict):
            raise FilterError(msg)
        out[report] = {}
        for page, visuals in pages.items():
            if not isinstance(visuals, list) or not all(isinstance(v, str) for v in visuals):
                raise FilterError(msg)
            out[report][page] = list(visuals)
    return out


def read_filter(path) -> FilterSpec:
    """Reads and checks a filter file."""
    path = Path(path)
    name = path.name
    try:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise FilterError(f"Could not read the filter file {name}: {exc}") from None
    if not isinstance(obj, dict):
        raise FilterError(f'The filter file {name} must be a JSON object with "scope" and/or "filter".')
    if "scope" not in obj and "filter" not in obj:
        if any(k in obj for k in ("models", "reports", "workspaces")):
            raise FilterError(
                f"{name} is an --include file from an earlier version. Put its lists under "
                '"scope": {"scope": {"models": [...], "reports": [...]}}.'
            )
        raise FilterError(f'The filter file {name} has neither "scope" nor "filter".')

    spec = FilterSpec(file=name)
    scope = obj.get("scope") or {}
    if not isinstance(scope, dict):
        raise FilterError('"scope" must be an object with "workspaces", "models" and "reports" lists.')
    spec.scope = {k: _names(scope.get(k), k) for k in ("workspaces", "models", "reports")}

    if "filter" in obj:
        flt = obj["filter"]
        keys = [k for k in ("include", "exclude") if isinstance(flt, dict) and k in flt]
        if len(keys) != 1:
            raise FilterError('"filter" must hold either "include" or "exclude", not both and not neither.')
        spec.mode = keys[0]
        rules = flt[spec.mode] or {}
        if not isinstance(rules, dict):
            raise FilterError(f'"{spec.mode}" must be an object with "reports", "pages" and "visuals".')
        spec.reports = _names(rules.get("reports"), "reports")
        spec.pages = _pages(rules.get("pages"))
        spec.visuals = _visuals(rules.get("visuals"))
    return spec


def name_match(pat: str, name: str) -> bool:
    """A page or visual name against a rule: case does not matter, and only * and ? are wildcards
    (so "Sales [old]" means exactly that)."""
    rx = re.escape(pat.strip()).replace(r"\*", ".*").replace(r"\?", ".")
    return re.fullmatch(rx, (name or "").strip(), re.I | re.S) is not None


def _rules(spec: FilterSpec) -> list:
    rules = [("report", r, "", "") for r in spec.reports]
    rules += [("page", r, p, "") for r, pages in spec.pages.items() for p in pages]
    rules += [("visual", r, p, v) for r, pages in spec.visuals.items() for p, vs in pages.items() for v in vs]
    return rules


def _box(v: dict, label: str) -> dict:
    return {
        "label": label,
        "type": pretty_visual(v["type"]),
        "data": bool(v["fields"]),
        **{k: round(float(v.get(k) or 0), 1) for k in ("x", "y", "w", "h")},
    }


def apply_filter(spec: FilterSpec, reports: list, quiet: bool = False) -> tuple:
    """Leaves the filter's reports, pages and visuals out of `reports` (the dicts the loader
    returns; they are not changed). Returns (what is left, the summary the page shows).

    With `quiet`, rules that match nothing don't warn and an include that keeps nothing is not an
    error: `--split` filters each page apart and checks the whole run once first.
    """
    names = [[visual_labels(p) for p in r["pages"]] for r in reports]
    hits = {"r": set(), "p": set(), "v": set()}  # (report index[, page index[, visual id]])
    summary_rules, said = [], set()

    def say(msg):
        if not quiet and msg not in said:
            said.add(msg)
            warn(msg)

    for kind, rpat, ppat, vpat in _rules(spec):
        n = {"reports": 0, "pages": 0, "visuals": 0}
        rs = [i for i, r in enumerate(reports) if sel_match([rpat], r["name"], r["rel"])]
        if not rs:
            say(f"No report matches {rpat!r} in the filter")
        for i in rs:
            pages = reports[i]["pages"]
            if kind == "report":
                hits["r"].add(i)
                n["reports"] += 1
                n["pages"] += len(pages)
                n["visuals"] += sum(len(p["visuals"]) for p in pages)
                continue
            ps = [j for j, p in enumerate(pages) if name_match(ppat, p["name"])]
            if not ps:
                say(f"No page matches {ppat!r} in report {reports[i]['name']!r}")
            for j in ps:
                if kind == "page":
                    hits["p"].add((i, j))
                    n["pages"] += 1
                    n["visuals"] += len(pages[j]["visuals"])
                    continue
                vs = [v["id"] for v in pages[j]["visuals"] if name_match(vpat, names[i][j][v["id"]])]
                if not vs:
                    say(
                        f"No visual matches {vpat!r} on page {pages[j]['name']!r} "
                        f"of report {reports[i]['name']!r}"
                    )
                for vid in vs:
                    hits["v"].add((i, j, vid))
                n["visuals"] += len(vs)
        summary_rules.append({"kind": kind, "report": rpat, "page": ppat, "visual": vpat, **n})

    include = spec.mode == "include"
    kept, out = [], []
    for i, r in enumerate(reports):
        whole_in = i in hits["r"]
        kept_pages, out_pages = [], []
        for j, p in enumerate(r["pages"]):
            label = names[i][j]
            if include:
                page_in = whole_in or (i, j) in hits["p"]
                keep_v = [v for v in p["visuals"] if page_in or (i, j, v["id"]) in hits["v"]]
                keep_page = page_in or bool(keep_v)
            else:
                keep_page = not whole_in and (i, j) not in hits["p"]
                keep_v = [v for v in p["visuals"] if (i, j, v["id"]) not in hits["v"]]
            kept_ids = {id(v) for v in keep_v} if keep_page else set()
            gone = [v for v in p["visuals"] if id(v) not in kept_ids]
            if keep_page:  # each kept visual keeps the name it has on the full page
                kept_pages.append({**p, "visuals": [{**v, "label": label[v["id"]]} for v in keep_v]})
            if gone or not keep_page:
                out_pages.append(
                    {
                        "id": p["id"],
                        "name": p["name"],
                        "width": p["width"],
                        "height": p["height"],
                        "whole": not keep_page,
                        "visuals": [
                            _box(v, label[v["id"]]) for v in sorted(gone, key=lambda v: (v["y"], v["x"]))
                        ],
                    }
                )
        # A report is left out whole when the filter took all its pages (or, including, named none).
        report_in = (bool(kept_pages) or (whole_in and include)) if r["pages"] else (whole_in or not include)
        if report_in:
            kept.append({**r, "pages": kept_pages})
        if out_pages or not report_in:
            out.append(
                {
                    "key": r["key"],
                    "name": r["name"],
                    "model": r.get("model"),
                    "external": (r.get("external") or {}).get("label"),
                    "whole": not report_in,
                    "pages": out_pages,
                }
            )

    if include and not kept and not quiet:
        raise FilterError("The filter keeps nothing: no report, page or visual matches its include list.")
    return kept, {"file": spec.file, "mode": spec.mode, "rules": summary_rules, "out": out}
