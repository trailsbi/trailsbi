# SPDX-License-Identifier: Apache-2.0
"""What the tiles on the Health and AI readiness pages counted in the last saved run, so a tile
can say how its count changed ("2 fewer than last run"). Counted from the run's snapshot, the same way
for the run before and this one, so the change is like for like. The page shows the change only when
this run's count here matches the tile's own number (no scope, search or filter narrows it)."""

from __future__ import annotations

from . import history

_LEVELS = ("error", "warning", "info")


def counts(doc: dict) -> dict:
    """The tiles' counts of one snapshot: Health and AI readiness by severity with the rules passed,
    and the readiness score. Summary shows no change (30 Dec): its sizes aren't counted here."""
    severity = {r["id"]: r["severity"] for r in doc.get("rules", [])}
    out = {}
    for area in ("health", "ai"):
        rules = [r for r in doc.get("rules", []) if r["area"] == area and r.get("checked")]
        hits = {}
        for f in doc.get("findings", []):
            if f.get("area") == area:
                hits[f["rule"]] = hits.get(f["rule"], 0) + 1
        tally = dict.fromkeys(_LEVELS, 0)
        for r in rules:
            tally[severity[r["id"]]] += hits.get(r["id"], 0)
        tally["pass"] = sum(1 for r in rules if not hits.get(r["id"]))
        out[area] = tally
    out["ai"]["score"] = (doc.get("readiness") or {}).get("score")
    return out


def compare(root, project, doc: dict) -> dict | None:
    """This run's counts beside those of the latest saved run of the project with the same selection,
    or None: on the first run, with --no-save, or when that run can't be read."""
    if not (root and project and doc):
        return None
    try:
        selection = history.selection_of(doc)
        like = [
            r
            for r in history.runs(history.stored(root, project))
            if history.same_selection(r.selection, selection)
        ]
        if not like:
            return None
        last = like[-1]
        then = counts(history.load(last))
    except Exception:  # an old or damaged run only means no change line
        return None
    when = last.when.astimezone()
    return {
        "number": last.number,
        "when": f"{when.day} {when:%b %H:%M}",
        "then": then,
        "now": counts(doc),
    }
