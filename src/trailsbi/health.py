# SPDX-License-Identifier: Apache-2.0
"""The Health view: Best Practice Analyzer results plus lineage checks."""

from __future__ import annotations

from collections import defaultdict, deque

from .bpa import BPA_RULES
from .graph import Graph

# The checks of this module's own, next to the Best Practice Analyzer's. --fail-on knows rules by these.
# id: (category, severity 1=info 2=warning 3=error, name, description)
LINEAGE_RULES = {
    "MISSING_FIELDS": (
        "Error Prevention",
        3,
        "Fields missing from the semantic model",
        "Visuals, filters or DAX name these, but the semantic model has no such field where they look for "
        "it. The visuals and formulas will show an error.",
    ),
    "MEASURES_NOT_USED_IN_REPORTS": (
        "Maintenance",
        2,
        "Measures not used in the report",
        "No visual, filter or other used measure depends on these.",
    ),
    "REPORT_MEASURES_IN_MODEL": (
        "Maintenance",
        2,
        "Keep measures in the model",
        "These measures are defined in a report, not in the semantic model it connects to. Only that "
        "report can use them: other reports, Excel, Copilot and data agents can't, and a copy in each "
        "report drifts apart over time. Move them into the semantic model.",
    ),
    "COLUMNS_NOT_USED_IN_REPORTS": (
        "Maintenance",
        2,
        "Columns not used in the report",
        "Not used by visuals, filters, used measures or relationships. Removing unused columns shrinks "
        "the model.",
    ),
    "TABLES_NOT_USED_IN_REPORTS": (
        "Maintenance",
        2,
        "Tables not used in the report",
        "Nothing on any page depends on these tables.",
    ),
    "CALC_GROUPS_NOT_USED_IN_REPORTS": (
        "Maintenance",
        2,
        "Calculation groups not used in the report",
        "No visual, slicer or filter uses the column of these calculation groups, so their items "
        "are never applied there.",
    ),
    "WS_MODELS_WITHOUT_REPORTS": (
        "Maintenance",
        1,
        "Semantic models no report here uses",
        "No report in this folder uses these semantic models. Reports elsewhere, Excel or other tools "
        "may still use them. If nothing does, they only cost refresh time and capacity.",
    ),
    "WS_REPEATED_REPORT_MEASURES": (
        "Maintenance",
        2,
        "The same report measure in several reports",
        "Several reports define their own measure with this name. Each copy can drift from the others; "
        "one measure in the semantic model would give every report the same number.",
    ),
    "CALC_GROUPS_SAME_PRECEDENCE": (
        "Error Prevention",
        2,
        "Calculation groups with the same precedence",
        "Each calculation group needs a precedence of its own: it decides which applies first when more "
        "than one changes a measure. Power BI and Analysis Services can refuse a model where two are the "
        "same.",
    ),
    "CALC_ITEMS_IGNORE_THE_MEASURE": (
        "DAX Expressions",
        1,
        "Calculation items that ignore the measure",
        "These items never call SELECTEDMEASURE() or ask which measure it is, so every measure they apply "
        "to shows the same value. "
        "That is rarely intended; check the expression.",
    ),
    "QUERIES_NOT_REFERENCED": (
        "Maintenance",
        1,
        "Queries and parameters not referenced",
        "Power Query items that no table or other query uses.",
    ),
}


def is_workspace(models, reports):
    return len(models) + len(reports) > 2 or len(reports) > 1


def on_reported_model(models, reports, key):
    """Whether some report here uses the model, so what no report shows can be called not used."""
    # A report that uses a published model says nothing about the model beside it.
    paired = not is_workspace(models, reports) and not any(r.get("external") for r in reports)
    return paired or any(r.get("model") == key for r in reports if r.get("model"))


def health(G: Graph, models: list, reports: list) -> list:
    """The Health view's rules with their findings.

    Marks every node `used` when a visual or page depends on it, then runs the
    lineage checks and gathers the Best Practice Analyzer results per rule.
    """
    rev = defaultdict(list)
    fwd = defaultdict(list)
    alternates = defaultdict(list)  # what is asked for -> the columns that aggregate it
    for (a, b), roles in G.edges.items():
        rev[b].append(a)
        fwd[a].append(b)
        if "alternate of" in roles:
            alternates[a].append(b)
    used = set()
    dq = deque(n for n, d in G.nodes.items() if d["type"] in ("visual", "page"))
    while dq:
        x = dq.popleft()
        for y in rev[x]:
            if y not in used:
                used.add(y)
                dq.append(y)
    # A column that sorts a used column is used too: without it the sort order breaks. So is what
    # something used needs without a line on the map (see graph._wire_uses).
    # So is an aggregation of something used: queries go to it without naming it.
    # And what row-level security filters: without it, people see nothing, or everything.
    # And a calculation group that changes measures with nothing selected, with its columns.
    if any(n["type"] == "visual" for n in G.nodes.values()):
        used |= G.secured & G.nodes.keys()
        always = {(n.get("mkey"), n["label"]) for n in G.nodes.values() if n.get("always")}
        used |= {
            i
            for i, n in G.nodes.items()
            if n.get("always") or (n["type"] == "column" and (n.get("mkey"), n.get("table")) in always)
        }
    dq = deque(used)
    while dq:
        x = dq.popleft()
        also = [G.nodes[x].get("sortbyId"), *G.nodes[x].get("needs", ()), *rev[x], *alternates[x]]
        for y in also:
            if y and y not in used:
                used.add(y)
                dq.append(y)
    # A relationship's columns are used, and so are the columns and measures a calculated one is made
    # of. Their tables aren't: a relationship alone gives a table no use.
    if any(n["type"] == "visual" for n in G.nodes.values()):
        dq = deque(G.keys & G.nodes.keys())
        used |= set(dq)
        while dq:
            for y in rev[dq.popleft()]:
                if y not in used and G.nodes[y]["type"] in ("column", "measure"):
                    used.add(y)
                    dq.append(y)
    for n in G.nodes.values():
        if n["type"] not in ("visual", "page"):
            n["used"] = n["id"] in used

    def items(pred, note=None):
        out = []
        for n in G.nodes.values():
            if n.get("auto"):  # generated date tables are not yours to fix
                continue
            if pred(n):
                out.append(
                    {
                        "id": n["id"],
                        "label": n["label"],
                        "table": n.get("table", ""),
                        "mkey": n.get("mkey", ""),
                        "note": note(n) if note else "",
                    }
                )
        return sorted(out, key=lambda x: (x["table"].lower(), x["label"].lower()))

    has_report = any(n["type"] == "visual" for n in G.nodes.values())
    workspace = is_workspace(models, reports)
    # Models some report here uses: the "not used in the report" checks only make sense for those.
    reported = {r.get("model") for r in reports if r.get("model")}

    def about_reported(n):
        return on_reported_model(models, reports, n.get("mkey"))

    rules = []

    def own(rid, found):
        category, severity, name, desc = LINEAGE_RULES[rid]
        rules.append(
            {
                "id": rid,
                "category": category,
                "severity": severity,
                "name": name,
                "desc": desc,
                "source": "lineage",
                "checked": True,
                "items": found,
            }
        )

    own(
        "MISSING_FIELDS",
        items(lambda n: n.get("broken"), lambda n: f"{len(fwd[n['id']])} use(s)"),
    )
    if has_report:
        own(
            "MEASURES_NOT_USED_IN_REPORTS",
            items(
                lambda n: (
                    n["type"] == "measure"
                    and n.get("sub") in ("measure", "report")
                    and not n.get("used")
                    and not n.get("auto")
                    and (n.get("sub") == "report" or about_reported(n))
                ),
                lambda n: "hidden" if n.get("hidden") else "",
            ),
        )
        if any(n["type"] == "measure" and n.get("sub") == "report" for n in G.nodes.values()):
            own(
                "REPORT_MEASURES_IN_MODEL",
                items(
                    lambda n: n["type"] == "measure" and n.get("sub") == "report",
                    lambda n: "in report " + n.get("reportname", ""),
                ),
            )
        own(
            "COLUMNS_NOT_USED_IN_REPORTS",
            items(
                lambda n: (
                    n["type"] == "column"
                    and not n.get("used")
                    and not n.get("auto")
                    and not n.get("broken")
                    and not n.get("external")
                    and about_reported(n)
                ),
                lambda n: "calculated" if n.get("sub") == "calculated" else "",
            ),
        )
        own(
            "TABLES_NOT_USED_IN_REPORTS",
            items(
                lambda n: (
                    n["type"] == "table"
                    and not n.get("used")
                    and not n.get("auto")
                    and not n.get("broken")
                    and about_reported(n)
                )
            ),
        )
        own(
            "CALC_GROUPS_NOT_USED_IN_REPORTS",
            items(
                lambda n: (
                    n["type"] == "calcgroup"
                    and not n.get("used")
                    and about_reported(n)
                )
            ),
        )
    if workspace:
        unused_models = [
            {"id": "", "label": m["name"], "table": "", "mkey": m["key"], "note": m["key"], "kind": "model"}
            for m in models
            if m["key"] not in reported
        ]
        own(
            "WS_MODELS_WITHOUT_REPORTS",
            sorted(unused_models, key=lambda x: x["label"].lower()),
        )
        by_name = defaultdict(list)
        for n in G.nodes.values():
            if n["type"] == "measure" and n.get("sub") == "report":
                by_name[(n.get("table", "").lower(), n["label"].lower())].append(n)
        repeated = [
            {
                "id": n["id"],
                "label": n["label"],
                "table": n.get("table", ""),
                "mkey": n.get("mkey") or "",
                "note": f"in {len(group)} reports: "
                + ", ".join(sorted(g.get("reportname", "") for g in group)),
            }
            for group in by_name.values()
            if len({g.get("reportname") for g in group}) > 1
            for n in group[:1]
        ]
        if repeated:
            own(
                "WS_REPEATED_REPORT_MEASURES",
                sorted(repeated, key=lambda x: (x["table"].lower(), x["label"].lower())),
            )
    groups_by_model = defaultdict(list)
    for n in G.nodes.values():
        if n["type"] == "calcgroup":
            groups_by_model[n.get("mkey", "")].append(n)
    shared = []
    for groups in groups_by_model.values():
        by_prec = defaultdict(list)
        for g in groups:
            by_prec[g.get("prec", 0)].append(g)
        shared += [g for gs in by_prec.values() if len(gs) > 1 for g in gs]
    shared_ids = {g["id"] for g in shared}
    own(
        "CALC_GROUPS_SAME_PRECEDENCE",
        items(lambda n: n["id"] in shared_ids, lambda n: f"precedence {n.get('prec', 0)}"),
    )
    own(
        "CALC_ITEMS_IGNORE_THE_MEASURE",
        items(lambda n: n["type"] == "calcitem" and not n.get("selm")),
    )
    own(
        "QUERIES_NOT_REFERENCED",
        items(lambda n: n["type"] == "query" and not fwd[n["id"]]),
    )

    # Microsoft's Best Practice Analyzer rules
    for rid, category, severity, name, desc in BPA_RULES:
        found, ran = [], False
        for m in models:
            if rid not in m.get("bpa_skipped", set()) and m.get("bpa") is not None:
                ran = True
            for f in m.get("bpa", {}).get(rid, []):
                found.append(
                    {
                        "id": f.get("id", ""),
                        "label": f["name"],
                        "table": f["table"],
                        "mkey": m["key"],
                        "note": f["note"],
                        "kind": f["kind"],
                    }
                )
        found.sort(key=lambda x: (x["table"].lower(), x["label"].lower()))
        rules.append(
            {
                "id": rid,
                "category": category,
                "severity": severity,
                "name": name,
                "desc": desc,
                "source": "bpa",
                "checked": ran,
                "items": found,
            }
        )
    return rules
