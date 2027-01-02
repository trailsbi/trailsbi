# SPDX-License-Identifier: Apache-2.0
"""Builds the lineage graph: sources -> queries -> tables -> columns -> measures -> visuals -> pages."""

from __future__ import annotations

import re
from collections import defaultdict
from contextlib import contextmanager

from . import dax_code
from .bpa import bpa_evaluate, polled
from .dax import calls, dax_clean, dax_refs
from .icons import visual_icon
from .powerquery import analyze_m
from .references import References
from .report import DATE_HIERARCHY, pretty_visual, visual_labels
from .uses import uses
from .utils import is_auto_table, warn

SEP = "\u241f"


NS_SEP = "\u241e"
# Node ids carry the key of the semantic model (or the published model) they
# belong to. Set it with id_namespace() while building that model's nodes.
_NS = [""]


@contextmanager
def id_namespace(prefix: str):
    """Node ids made inside the block start with `prefix`."""
    old = _NS[0]
    _NS[0] = prefix
    try:
        yield
    finally:
        _NS[0] = old


def tid(t):
    return "t:" + _NS[0] + t


def cid(t, c):
    return f"c:{_NS[0]}{t}{SEP}{c}"


def mid(t, m):
    return f"m:{_NS[0]}{t}{SEP}{m}"


def qid(n):
    return "q:" + _NS[0] + n


def pid_(n):
    return "p:" + _NS[0] + n


class Graph:
    def __init__(self):
        self.nodes = {}
        self.edges = {}
        # {(source node, what it feeds): what powerquery.analyze_m found}. One node may stand for
        # several sources, such as models of one name in different workspaces.
        self.sources = defaultdict(list)
        self.secured = set()  # tables that a role filters, columns that detect data changes reads
        self.keys = set()  # columns of a relationship, other than one with an automatic date table

    def node(self, nid, ntype, label, **kw):
        if nid not in self.nodes:
            self.nodes[nid] = {"id": nid, "type": ntype, "label": label}
        self.nodes[nid].update({k: v for k, v in kw.items() if v not in (None, "", False)})
        return self.nodes[nid]

    def edge(self, a, b, role=""):
        if a != b and a in self.nodes and b in self.nodes:
            self.edges.setdefault((a, b), set()).add(role)


class Resolver:
    def __init__(self, model):
        self.model = model
        self.tables = {n.lower(): n for n in model.tables}
        self.measures, self.cols = {}, {}
        self.col_by_name = defaultdict(list)
        for t in model.tables.values():
            for c in t["columns"]:
                self.cols[(t["name"].lower(), c.lower())] = (t["name"], c)
                self.col_by_name[c.lower()].append((t["name"], c))
            for m, md in t["measures"].items():
                if not md.get("calc_item"):
                    self.measures[m.lower()] = (t["name"], m)
        self.functions = {
            o.name.lower(): o.expressions[0]["text"]
            for o in model.objects
            if o.kind == "function" and o.expressions
        }
        self.calendars = {o.name.lower(): o.parent.name for o in model.objects if o.kind == "calendar"}
        self._of_function, self._own = {}, {}
        self.with_dates = {  # columns with an automatic date hierarchy, or another variation
            (o.parent.name.lower(), o.name.lower())
            for o in model.objects
            if o.kind == "column" and o.props.get("variations")
        }
        self.refs = References(model.objects)

    def no_dates(self, table, col):
        """The column, when it's there and has no date hierarchy; its `Date Hierarchy` is gone then."""
        c = self.column(table, col)
        return c if c and (c[0].lower(), c[1].lower()) not in self.with_dates else None

    def table(self, name):
        return self.tables.get((name or "").lower())

    def column(self, table, col):
        tt = self.table(table)
        return self.cols.get((tt.lower(), (col or "").lower())) if tt else None

    def function(self, name):
        """What a DAX function uses, and so does whoever calls it: its own, and that of the functions
        it calls."""
        if name not in self._of_function:
            seen, todo, deps = {name}, [name], set()
            while todo:
                n = todo.pop()
                if n not in self._own:
                    text = self.functions[n]
                    self._own[n] = self._named(text), calls(dax_clean(text)) & self.functions.keys()
                deps |= self._own[n][0]
                todo += self._own[n][1] - seen
                seen |= self._own[n][1]
            self._of_function[name] = deps
        return self._of_function[name]

    def dax(self, expr, home=None):
        deps = self._named(expr, home)
        if self.functions:
            for name in calls(dax_clean(expr or "")) & self.functions.keys():
                deps |= self.function(name)
        return deps

    def with_functions(self, expr):
        """The formula and the DAX functions it calls, without comments and text."""
        todo, seen, out = [dax_clean(expr or "")], set(), []
        while todo:
            out.append(todo.pop())
            more = (calls(out[-1]) & self.functions.keys()) - seen
            seen |= more
            todo += [dax_clean(self.functions[name]) for name in more]
        return "\n".join(out)

    def _named(self, expr, home=None):
        qual, bare, tbls = dax_refs(expr)
        deps = set()
        for t, n in qual:
            c = self.column(t, n)
            if c:
                deps.add(cid(*c))
            elif self.table(t) and n.lower() in self.measures:
                deps.add(mid(*self.measures[n.lower()]))
        for n in bare:
            low = n.lower()
            if low in self.measures:
                deps.add(mid(*self.measures[low]))
            elif home and (home.lower(), low) in self.cols:
                deps.add(cid(*self.cols[(home.lower(), low)]))
            elif len(self.col_by_name[low]) == 1:
                deps.add(cid(*self.col_by_name[low][0]))
        for t in tbls:
            tt = self.table(t) or self.calendars.get(t.lower())
            if tt:
                deps.add(tid(tt))
        return deps


_SELECTED = re.compile(
    r"(?i)\b(SELECTEDMEASURE|SELECTEDMEASURENAME|ISSELECTEDMEASURE|SELECTEDMEASUREFORMATSTRING)\s*\("
)


def calc_group_name_column(t):
    """The column that lists a calculation group's items: the one fed by Name, else the first text column."""
    cols = list(t["columns"].values())
    for c in cols:
        if (c.get("source") or "").lower() == "name" and not c["expr"]:
            return c["name"]
    for c in cols:
        if (c.get("dataType") or "").lower() == "string":
            return c["name"]
    return cols[0]["name"] if cols else None


def _build_model_part(G, model):
    R = Resolver(model)
    params = {n: e for n, e in model.expressions.items() if e["is_param"]}
    queries = {n: e for n, e in model.expressions.items() if not e["is_param"]}

    # --- node ids for M references (queries and M-based tables share a namespace)
    m_names = {n: qid(n) for n in queries}
    for tname, t in model.tables.items():
        if any(p["kind"] == "m" for p in t["partitions"]):
            m_names.setdefault(tname, tid(tname))

    param_ids = {}
    for n, e in params.items():
        param_ids[n] = "p:" + n + SEP + (e["value"] or "")
        G.node(
            param_ids[n],
            "query",
            n,
            sub="parameter",
            icon="parameter",
            value=e["value"] or "",
            detail={
                "props": [["Kind", "Parameter"], ["Current value", e["value"] or "(unknown)"]]
                + ([["Group", e["group"]]] if e["group"] else []),
                "code": [{"title": "Definition (M)", "text": e["code"]}],
            },
        )
    m_analysis = {}
    for n, e in queries.items():
        a = analyze_m(e["code"], n, m_names, params)
        m_analysis[qid(n)] = a
        props = [["Kind", "Power Query query (not a model table)"]]
        if e["group"]:
            props.append(["Group", e["group"]])
        if a["nav"]:
            props.append(["Source objects", ", ".join(a["nav"])])
        code = [{"title": "Power Query (M)", "text": e["code"]}]
        if a["native_sql"]:
            code.append({"title": "Native SQL", "text": a["native_sql"]})
        G.node(
            qid(n),
            "query",
            n,
            sub="query",
            icon="query",
            fn=(a["sources"][0]["fn"] if a["sources"] else ""),
            nsteps=len(a["steps"]),
            objects=", ".join(a["nav"]),
            detail={"props": props, "steps": a["steps"], "code": code},
        )

    # --- tables, columns, measures
    rel_by_table = defaultdict(list)
    for r in model.relationships:
        arrow = "↔" if (r["cross"] or "").lower() == "bothdirections" else "→"
        txt = (
            f"{r['from_table']}[{r['from_col']}] ({r['from_card']}) {arrow} "
            f"{r['to_table']}[{r['to_col']}] ({r['to_card']})" + ("" if r["active"] else "  · inactive")
        )
        rel_by_table[r["from_table"]].append(txt)
        rel_by_table[r["to_table"]].append(txt)
    rel_cols = {(r["from_table"], r["from_col"]) for r in model.relationships} | {
        (r["to_table"], r["to_col"]) for r in model.relationships
    }
    own_rel_cols = {
        end
        for r in model.relationships
        if not is_auto_table(r["from_table"]) and not is_auto_table(r["to_table"])
        for end in ((r["from_table"], r["from_col"]), (r["to_table"], r["to_col"]))
    }

    table_m, field_param_tables = {}, {}
    for tname, t in model.tables.items():
        parts = t["partitions"]
        kinds = {p["kind"] for p in parts}
        mode = next((p["mode"] for p in parts if p["mode"]), None)
        dax_src = " ".join(p["source"] or "" for p in parts if p["kind"] == "calculated")
        is_field_param = bool(re.search(r"(?i)\bNAMEOF\s*\(", dax_src))
        if t["calc_group"] or "calculationgroup" in kinds:
            sub, kind_label = "calcgroup", "Calculation group"
        elif is_field_param:
            sub, kind_label = "fieldparam", "Field parameter"
        elif "calculated" in kinds:
            sub, kind_label = "calculated", "Calculated table (DAX)"
        elif "entity" in kinds:
            sub, kind_label = "entity", "Direct Lake / entity table"
        elif "m" in kinds:
            sub, kind_label = "m", "Power Query table"
        else:
            sub, kind_label = "", "Table"
        auto = is_auto_table(tname)
        props = [["Type", kind_label]]
        if mode:
            props.append(["Storage mode", mode])
        ncalc = sum(1 for c in t["columns"].values() if c["expr"])
        props.append(["Columns", f"{len(t['columns'])} ({ncalc} calculated)"])
        props.append(["Measures", str(len(t["measures"]))])
        code, steps, nav = [], [], []
        for i, p in enumerate(parts):
            if p["kind"] == "m" and p["source"]:
                a = analyze_m(p["source"], tname, m_names, params)
                if i == 0 or tname not in table_m:
                    table_m[tname] = a
                    steps = a["steps"]
                else:
                    table_m[tname]["sources"] += a["sources"]
                    table_m[tname]["refs"] |= a["refs"]
                    table_m[tname]["params"] |= a["params"]
                nav += a["nav"]
                title = "Power Query (M)" + (f" · partition {p['name']}" if len(parts) > 1 else "")
                code.append({"title": title, "text": p["source"]})
                if a["native_sql"]:
                    code.append({"title": "Native SQL", "text": a["native_sql"]})
            elif p["kind"] == "calculated" and p["source"]:
                code.append({"title": "DAX table expression", "text": p["source"]})
            elif p["kind"] == "entity":
                nav.append(".".join(x for x in (p["schema"], p["entity"]) if x))
        if nav:
            props.append(["Source objects", ", ".join(dict.fromkeys(nav))])
        if t["hidden"]:
            props.append(["Hidden", "Yes"])
        if t["description"]:
            props.append(["Description", t["description"]])
        for r in model.rls:
            if r["table"] == tname:
                code.append({"title": f"Row-level security · {r['role']}", "text": r["expr"]})
        lists = []
        if rel_by_table[tname]:
            lists.append({"title": "Relationships", "items": rel_by_table[tname]})
        if sub == "calcgroup":
            items = [m for m, md in t["measures"].items() if md["calc_item"]]
            gprops = [["Type", "Calculation group"]]
            gprops.append(
                ["Precedence", str(t["precedence"]) if t["precedence"] is not None else "Not set (0)"]
            )
            gprops.append(["Calculation items", str(len(items))])
            name_col = calc_group_name_column(t)
            if name_col:
                gprops.append(["Column", name_col])
            if t["hidden"]:
                gprops.append(["Hidden", "Yes"])
            if t["description"]:
                gprops.append(["Description", t["description"]])
            G.node(
                tid(tname),
                "calcgroup",
                tname,
                hidden=t["hidden"],
                icon="calcgroup",
                prec=t["precedence"] if t["precedence"] is not None else 0,
                nitems=len(items),
                namecol=name_col or "",
                detail={"props": gprops, "code": code},
            )
        else:
            G.node(
                tid(tname),
                "table",
                tname,
                sub=sub,
                hidden=t["hidden"],
                auto=auto,
                icon="fieldparam"
                if sub == "fieldparam"
                else ("calctable" if sub == "calculated" else "table"),
                mode=(mode or ("DAX table" if sub == "calculated" else "")),
                detail={"props": props, "steps": steps, "code": code, "lists": lists},
            )

        if sub == "fieldparam":
            field_param_tables[tname] = tid(tname)
            continue  # its columns are an implementation detail
        for cname, c in t["columns"].items():
            calc = bool(c["expr"])
            cprops = [["Table", tname], ["Kind", "Calculated column (DAX)" if calc else "Data column"]]
            for label, key in (
                ("Data type", "dataType"),
                ("Source column", "source"),
                ("Sort by", "sortBy"),
                ("Format", "format"),
                ("Display folder", "folder"),
            ):
                if c.get(key):
                    cprops.append([label, c[key]])
            if (tname, cname) in own_rel_cols:
                G.keys.add(cid(tname, cname))
            if (tname, cname) in rel_cols:
                cprops.append(["Relationship key", "Yes"])
            if c["hidden"]:
                cprops.append(["Hidden", "Yes"])
            G.node(
                cid(tname, cname),
                "column",
                cname,
                sub="calculated" if calc else "data",
                icon="calccolumn" if calc else "column",
                dtype=c["dataType"] or "",
                table=tname,
                hidden=c["hidden"],
                auto=auto,
                relkey=(tname, cname) in rel_cols,
                detail={"props": cprops, "code": [{"title": "DAX", "text": c["expr"]}] if calc else []},
            )

        for i, (mname, md) in enumerate(t["measures"].items()):
            if md["calc_item"]:
                iprops = [
                    ["Calculation group", tname],
                    ["Kind", "Calculation item"],
                    ["Position", str(i + 1)],
                ]
                if md.get("desc"):
                    iprops.append(["Description", md["desc"]])
                icode = [{"title": "DAX", "text": md["expr"]}]
                if md.get("fsExpr"):
                    icode.append({"title": "Dynamic format string", "text": md["fsExpr"]})
                G.node(
                    mid(tname, mname),
                    "calcitem",
                    mname,
                    table=tname,
                    icon="calcitem",
                    order=i,
                    auto=auto,
                    selm=bool(_SELECTED.search(R.with_functions(md["expr"]))),
                    detail={"props": iprops, "code": icode},
                )
                continue
            mprops = [["Table", tname], ["Kind", "Measure"]]
            for label, key in (("Format", "format"), ("Display folder", "folder")):
                if md.get(key):
                    mprops.append([label, md[key]])
            if md["hidden"]:
                mprops.append(["Hidden", "Yes"])
            mcode = [{"title": "DAX", "text": md["expr"]}]
            if md.get("fsExpr"):
                mcode.append({"title": "Dynamic format string", "text": md["fsExpr"]})
            G.node(
                mid(tname, mname),
                "measure",
                mname,
                table=tname,
                icon="calcitem" if md["calc_item"] else "measure",
                sub="calcitem" if md["calc_item"] else "measure",
                hidden=md["hidden"],
                auto=auto,
                detail={"props": mprops, "code": mcode},
            )

    # --- M edges: sources, parameters, query references
    def wire_m(target, a):
        for s in a["sources"]:
            sid = "s:" + s["key"]
            G.sources[sid, target].append(s)
            sprops = [["Connector", s["connector"]]]
            if s["fn"]:
                sprops.append(["Function", s["fn"]])
            for i, v in enumerate(s["args"]):
                sprops.append([("Server / path", "Database / option")[min(i, 1)], v])
            if s.get("dataset"):
                sprops = [["Connector", s["connector"]], ["Semantic model", s["dataset"]["model"]]]
                if s["dataset"]["workspace"]:
                    sprops.append(["Workspace", s["dataset"]["workspace"]])
            G.node(
                sid,
                "source",
                s["label"],
                sub=s["connector"],
                icon=s["icon"],
                name=s["name"],
                detail={"props": sprops},
                dataset=s.get("dataset"),
            )
            G.edge(sid, target, "source")
        for pn in a["params"]:
            G.edge(param_ids.get(pn, pid_(pn)), target, "parameter")
        for rn in a["refs"]:
            G.edge(m_names[rn], target, "reference")

    for qid_, a in m_analysis.items():
        wire_m(qid_, a)
    for tname, a in table_m.items():
        wire_m(tid(tname), a)
    for tname, t in model.tables.items():
        for p in t["partitions"]:
            es = p["expressionSource"]
            if es and qid(es) in G.nodes:
                G.edge(qid(es), tid(tname), "direct lake")

    # --- DAX edges
    for tname, t in model.tables.items():
        for p in t["partitions"]:
            if p["kind"] == "calculated" and p["source"]:
                for dep in R.dax(p["source"], tname):
                    if dep != tid(tname) and not dep.startswith(f"c:{tname}{SEP}"):
                        G.edge(dep, tid(tname), "DAX")
        group = G.nodes.get(tid(tname), {}).get("type") == "calcgroup"
        name_col = G.nodes[tid(tname)].get("namecol") if group else None
        items = [mid(tname, m) for m, md in t["measures"].items() if md["calc_item"]] if group else []
        for cname, c in t["columns"].items():
            me = cid(tname, cname)
            if group and cname == name_col and items:
                # A calculation group's column lists its items: each item feeds it, and
                # visuals, slicers and filters use the items through it.
                for it in items:
                    G.edge(it, me, "item")
            else:
                G.edge(tid(tname), me, "contains")
            if c["expr"]:
                for dep in R.dax(c["expr"], tname):
                    G.edge(dep, me, "DAX")
            if c.get("sortBy"):
                sb = R.column(tname, c["sortBy"])
                if sb and cid(*sb) in G.nodes:
                    G.nodes[me]["sortby"] = sb[1]
                    G.nodes[me]["sortbyId"] = cid(*sb)
        for mname, md in t["measures"].items():
            me = mid(tname, mname)
            for dep in R.dax(md["expr"], tname) | R.dax(md.get("fsExpr") or "", tname):
                G.edge(dep, me, "DAX")
            # A measure lives in its home table: deleting the table deletes the measure,
            # so the table owns it in lineage too (a measures-only table is not empty).
            G.edge(tid(tname), me, "item" if md["calc_item"] else "home")
    _wire_refresh_policies(G, model, wire_m, m_names, params)
    _wire_uses(G, model, R)
    return R, field_param_tables, list(param_ids.values())


def _wire_refresh_policies(G, model, wire_m, m_names, params):
    """The Power Query code of an incremental refresh policy feeds its table too."""
    for o in model.objects:
        if o.kind != "table" or tid(o.name) not in G.nodes:
            continue
        for e in o.expressions:
            if e["language"] == "M":
                wire_m(tid(o.name), analyze_m(e["text"], o.name, m_names, params))


# Where a use that isn't ordinary DAX is, as the lines on the map call it.
_USE_NAMES = {
    "kpi": "KPI",
    "detailRowsDefinition": "detail rows",
    "defaultDetailRowsDefinition": "detail rows",
    "calculationGroup.noSelectionExpression": "no selection",
    "calculationGroup.multipleOrEmptySelectionExpression": "multiple selection",
    "filterExpression": "row-level security",
    "variations": "variation",
    "alternateOf": "alternate of",
    "relatedColumnDetails": "group by",
    "calendarColumnGroups": "calendar",
    "parameterValuesColumn": "parameter values",
    "columnPermissions": "column security",
    "dataCoverageDefinition": "data coverage",
}
SAME_NAME = "same name"  # from a measure to a missing field that has its name
# Uses that don't make a measure a helper of another one.
USE_ROLES = {*_USE_NAMES.values(), SAME_NAME}


def _use_name(prop: str) -> str | None:
    for start, name in _USE_NAMES.items():
        if prop == start or prop.startswith(start + "."):
            return name
    return None


def _wire_uses(G, model, R):
    """The uses that aren't in the DAX of measures and columns (see uses.py).

    A use that would close a circle, such as a KPI target worked out from the measure it's the
    target of, isn't a line. It's listed in the details of both, and Health counts it.
    """

    def node(o):
        if o.kind == "column":
            return cid(o.parent.name, o.name)
        if o.kind in ("measure", "calculationItem"):
            return mid(o.parent.name, o.name)
        if o.kind == "expression":
            e = model.expressions.get(o.name) or {}
            return "p:" + o.name + SEP + (e.get("value") or "") if e.get("is_param") else qid(o.name)
        if o.kind in ("table", "tablePermission"):
            return tid(o.name)
        if o.kind in ("calendar", "partition"):
            return tid(o.parent.name)
        return None

    out = defaultdict(set)
    for a, b in G.edges:
        out[a].add(b)

    def reaches(start, end):
        seen, stack = {start}, [start]
        while stack:
            x = stack.pop()
            if x == end:
                return True
            stack += out[x] - seen
            seen |= out[x]
        return False

    needs = defaultdict(set)
    every = uses(model.objects)
    calls_ = defaultdict(set)  # DAX function -> the functions it calls
    gone = defaultdict(list)  # DAX function -> what is missing in it
    for u in every:
        if u.holder.kind == "function":
            if u.missing:
                gone[u.holder].append(u.missing)
            elif u.dep and u.dep.kind == "function":
                calls_[u.holder].add(u.dep)

    def gone_in(function):
        """What is missing in a DAX function and in those it calls."""
        seen, todo = {function}, [function]
        while todo:
            more = calls_[todo.pop()] - seen
            seen |= more
            todo += more
        return [what for f in seen for what in gone[f]]

    for u in every:
        name = _use_name(u.prop)
        if u.missing:
            b = node(u.holder)
            if b in G.nodes and not G.nodes[b].get("auto"):
                G.edge(_missing_node(G, **u.missing), b, name or "DAX")
            continue
        if u.dep and u.dep.kind == "function":
            b = node(u.holder)
            if b in G.nodes and not G.nodes[b].get("auto"):
                for what in gone_in(u.dep):
                    G.edge(_missing_node(G, **what), b, name or "DAX")
        if not name or not u.dep or u.ambiguous:
            continue
        if u.dep.kind == "column" and is_auto_table(u.dep.parent.name):
            continue  # a date column's automatic date table, which nobody can clean up
        b = node(u.holder)
        if u.prop == "filterExpression":
            G.secured.add(b)
        some = R.function(u.dep.name.lower()) if u.dep.kind == "function" else {node(u.dep)}
        for a in sorted(x for x in some if x):
            if a not in G.nodes or b not in G.nodes or a == b:
                continue
            if (a, b) in G.edges or not reaches(b, a):
                G.edge(a, b, name)
                out[a].add(b)
            else:
                needs[b].add(a)
    for o in model.objects:
        b = node(o)
        if b not in G.nodes or G.nodes[b].get("auto"):
            continue
        for e in o.expressions:
            if e["language"] == "DAX":
                for table, col in dax_code.date_parts(dax_code.tokens(e["text"])):
                    c = R.no_dates(table, col)
                    if c:
                        G.edge(_missing_node(G, "hierarchy", c[0], c[1] + ".Date Hierarchy"), b, "DAX")
    back = defaultdict(set)
    for b, some in needs.items():
        G.nodes[b]["needs"] = sorted(some)
        for a in some:
            back[a].add(b)
    for title, lists in (("Also needs", needs), ("Also needed by", back)):
        for nid, ids in lists.items():
            G.nodes[nid]["detail"].setdefault("links", []).append({"title": title, "ids": sorted(ids)})


def _missing_node(G, kind, table, name, **more):
    """The node of something that is named and isn't in the semantic model."""
    label = "Table" if kind == "table" else "Hierarchy" if kind == "hierarchy" else kind.title()
    shown = "column" if kind == "hierarchy" else kind
    xid = f"x:{shown}:{_NS[0]}{table}{SEP}{name}"
    props = [["Table", table]] if table and kind != "table" else []
    G.node(
        xid,
        shown,
        name,
        table="" if kind == "table" else table,
        broken=True,
        icon=shown,
        sub="missing",
        detail={"props": [*props, ["Kind", label], ["Status", "Not found in the semantic model"]]},
        **more,
    )
    return xid


def _build_report_part(G, rep, model, R, page_rows, field_params):
    """Adds pages, visuals and filters of one report. model/R are None when the
    report uses a published semantic model rather than one in the project."""
    model_loaded = bool(model and model.tables)
    live = getattr(model, "live_ref", None) if model else None
    ext_where = (
        ("In " + (live["database"] or live["server"]) + ", which this semantic model connects to live")
        if live
        else "In the published semantic model the report connects to"
    )
    rkey = rep["key"]
    ext = rep.get("external")

    # Report-level measures: measures the report adds to the model it connects to. They
    # are the report's, not the model's, so they get nodes of their own (sub "report").
    report_measures = {}
    for rm in rep.get("measures") or []:
        nid = f"rm:{_NS[0]}{rkey}{SEP}{rm['name']}"
        props = [
            ["Table", rm["table"]],
            ["Kind", "Report measure"],
            ["Defined in", f"the report {rep['name']}, not the semantic model"],
        ]
        for label, key in (("Format", "format"), ("Display folder", "folder"), ("Description", "desc")):
            if rm.get(key):
                props.append([label, rm[key]])
        if rm["hidden"]:
            props.append(["Hidden", "Yes"])
        G.node(
            nid,
            "measure",
            rm["name"],
            table=rm["table"],
            sub="report",
            icon="rmeasure",
            hidden=rm["hidden"],
            rkeys=[rkey],
            mkey=rep["model"],
            reportname=rep["name"],
            detail={
                "props": props,
                "code": [{"title": "DAX", "text": rm["expr"]}] if rm["expr"] else [],
                "note": "This measure lives in the report, so only this report can use it. "
                "Other reports, Excel and Copilot see the semantic model only.",
            },
        )
        report_measures[rm["name"].lower()] = (nid, rm)

    def in_report(xid):
        n = G.nodes[xid]
        n["mkey"] = rep["model"]
        n.setdefault("rkeys", [])
        if rkey not in n["rkeys"]:
            n["rkeys"].append(rkey)
        return xid

    def asked(fields):
        """The fields in order. A date hierarchy counts only when the column no longer has it."""
        for kind, ent, prop, role in sorted(fields, key=str):
            if kind != DATE_HIERARCHY:
                yield kind, ent, prop, role
            elif R is not None and model_loaded and R.table(ent) not in field_params:
                c = R.no_dates(ent, prop)
                if c:
                    yield DATE_HIERARCHY, c[0], c[1] + ".Date Hierarchy", role

    def note_of(notes, kind, ent, prop):
        """[what the filter keeps, locked, hidden] for the Filters pane (board R01), or None."""
        n = (notes or {}).get((kind, ent, prop))
        if n is None and kind == DATE_HIERARCHY:
            n = (notes or {}).get(("column", ent, str(prop).removesuffix(".Date Hierarchy")))
        return [n["cond"], n["locked"], n["hidden"]] if n else None

    def field_node(kind, ent, prop, dax=False):
        """The node of a field. A visual stores the table a measure is in, and shows an error when the
        measure is somewhere else; DAX finds a measure by its name alone (`dax`)."""
        if kind == DATE_HIERARCHY:
            return in_report(_missing_node(G, "hierarchy", ent, prop))
        if kind == "measure" and (prop or "").lower() in report_measures:
            return report_measures[prop.lower()][0]
        if R is None:
            if kind == "level":
                prop, kind = prop[1], "column"
            xid = f"x:{kind}:{_NS[0]}{ent}{SEP}{prop}"
            n = G.node(
                xid,
                kind,
                prop,
                table=ent,
                external=True,
                sub="external",
                icon="measure" if kind == "measure" else "column",
                extmodel=ext["label"],
                detail={
                    "props": [
                        ["Table", ent],
                        ["Kind", kind.title()],
                        ["Semantic model", ext["label"] + " (published)"],
                    ]
                },
            )
            n.setdefault("rkeys", [])
            if rkey not in n["rkeys"]:
                n["rkeys"].append(rkey)
            return xid
        if kind == "level":
            hname, level = prop
            tt = R.table(ent)
            col = None
            if tt:
                for hn, levels in model.tables[tt]["hierarchies"].items():
                    if hn.lower() == (hname or "").lower():
                        col = next((c for ln, c in levels if ln.lower() == (level or "").lower()), None)
            if not col and model_loaded and tt not in field_params:
                return in_report(_missing_node(G, "hierarchy", ent, f"{hname}.{level}"))
            prop, kind = (col or level), "column"
        tt = R.table(ent)
        if tt and tt in field_params:
            return field_params[tt]
        if kind == "column":
            c = R.column(ent, prop)
            if c:
                return cid(*c)
        same_name = R.measures.get((prop or "").lower())
        if same_name and dax:
            return mid(*same_name)
        if kind == "measure" and R.table(ent):
            md = model.tables[R.table(ent)]["measures"]
            hit = next((m for m in md if m.lower() == (prop or "").lower()), None)
            if hit:
                return mid(R.table(ent), hit)
        xid = f"x:{kind}:{_NS[0]}{ent}{SEP}{prop}"
        G.node(
            xid,
            kind,
            prop,
            table=ent,
            broken=model_loaded,
            external=not model_loaded,
            icon="measure" if kind == "measure" else "column",
            sub="missing" if model_loaded else "external",
            detail={
                "props": [
                    ["Table", ent],
                    ["Kind", kind.title()],
                    ["Status", "Not found in the semantic model" if model_loaded else ext_where],
                ]
            },
        )
        if same_name and model_loaded:
            # Most likely what the visual means, so it isn't unused; the visual shows an error all the same.
            now = "Measure with this name"
            props = G.nodes[xid]["detail"]["props"]
            if not any(p[0] == now for p in props):
                props.append([now, f"In the table {same_name[0]}"])
            G.edge(mid(*same_name), xid, SAME_NAME)
        return in_report(xid)

    # What each report measure uses: the measures its references list (model measures, or
    # other report measures), and the columns its DAX names.
    for nid, rm in report_measures.values():
        used = set()
        for r in rm["refs"]:
            used.add(r["name"].lower())
            if r["name"].lower() in report_measures:
                G.edge(report_measures[r["name"].lower()][0], nid, "DAX")
            else:
                G.edge(field_node("measure", r["table"] or rm["table"], r["name"], dax=True), nid, "DAX")
        qual, bare, tables = dax_refs(rm["expr"])
        made = []  # the names its strings give to columns
        dax_clean(rm["expr"], made)
        made = {s.lower() for s in made}
        for name in bare:  # [Measure] with no table: a measure
            low = name.lower()
            if (
                low in used
                or low in made
                and not (R and low in R.measures)
                or low in report_measures
                and report_measures[low][0] == nid
            ):
                continue
            used.add(low)
            if low in report_measures:
                G.edge(report_measures[low][0], nid, "DAX")
            else:
                G.edge(field_node("measure", rm["table"], name, dax=True), nid, "DAX")
        for t, name in qual:
            low = name.lower()
            if low in used or low in report_measures:
                continue
            if R is not None and low in R.measures and not R.column(t, name):
                G.edge(field_node("measure", t, name, dax=True), nid, "DAX")
            else:
                G.edge(field_node("column", t, name), nid, "DAX")
        if R is None or not model_loaded:
            continue
        for t in tables:  # whole tables, such as COUNTROWS(Sales)
            if R.table(t):
                G.edge(tid(R.table(t)), nid, "DAX")
        _found, gone = R.refs.dax(rm["expr"] or "", rm["table"], dict.fromkeys(report_measures, nid))
        # A column of a table that is gone is missing already, unlike a measure that names it
        shown = {t.lower() for t, n in qual if n.lower() not in R.measures}
        for what in gone:
            if what["kind"] == "table" and what["name"].lower() not in shown:
                G.edge(in_report(_missing_node(G, **what)), nid, "DAX")
        for table, col in dax_code.date_parts(dax_code.tokens(rm["expr"])):
            c = R.no_dates(table, col)
            if c:
                G.edge(field_node(DATE_HIERARCHY, c[0], c[1] + ".Date Hierarchy"), nid, "DAX")

    if rep["filters"]:
        rid = f"pg:{rkey}{SEP}__report__"
        G.node(
            rid,
            "page",
            "All pages (report filters)",
            order=-1,
            sub="report",
            icon="allpages",
            detail={"props": [["Kind", "Report-level filters"]], "fnotes": {}},
        )
        for kind, ent, prop, _role in asked(rep["filters"]):
            fid = field_node(kind, ent, prop)
            G.edge(fid, rid, "Filter")
            note = note_of(rep.get("filterNotes"), kind, ent, prop)
            if note:
                G.nodes[rid]["detail"]["fnotes"][fid] = note
    for page in sorted(rep["pages"], key=lambda p: p["order"]):
        pid = f"pg:{rkey}{SEP}{page['id']}"
        plabel = page["name"]
        data_visuals = [v for v in page["visuals"] if v["fields"]]
        pprops = [["Visuals", f"{len(page['visuals'])} ({len(data_visuals)} use data)"]]
        if page["kind"]:
            pprops.append(["Page type", page["kind"]])
        if page["hidden"]:
            pprops.append(["Hidden", "Yes"])
        G.node(
            pid,
            "page",
            plabel,
            order=page["order"],
            hidden=page["hidden"],
            icon="page",
            detail={"props": pprops},
        )
        prow = {
            "id": pid,
            "label": plabel,
            "name": page["name"],
            "rkey": rkey,
            "hidden": page["hidden"],
            "kind": page["kind"],
            "visuals": [],
            "filters": [],
            "fnotes": {},
            "other": 0,
            "width": page["width"],
            "height": page["height"],
            "layout": [],
        }
        for kind, ent, prop, _role in asked(page["filters"]):
            fid = field_node(kind, ent, prop)
            G.edge(fid, pid, "Page filter")
            prow["filters"].append(fid)
            note = note_of(page.get("filterNotes"), kind, ent, prop)
            if note:
                prow["fnotes"][fid] = note
        for kind, ent, prop, role in asked(page["uses"]):
            G.edge(field_node(kind, ent, prop), pid, role)
        names = visual_labels(page)
        for v in sorted(page["visuals"], key=lambda v: (v["y"], v["x"])):
            box = {
                "x": round(v["x"], 1),
                "y": round(v["y"], 1),
                "w": round(v["w"], 1),
                "h": round(v["h"], 1),
                "z": v["z"],
                "hidden": v["hidden"],
                "type": pretty_visual(v["type"]),
                "icon": visual_icon(v["type"]),
            }
            if not v["fields"]:
                prow["other"] += 1
                box.update({"id": None, "label": v.get("label") or names[v["id"]]})
                prow["layout"].append(box)
                continue
            vtype = pretty_visual(v["type"])
            label = v.get("label") or names[v["id"]]  # a filtered page keeps its full-page names
            vid = f"v:{rkey}{SEP}{page['id']}{SEP}{v['id']}"
            fields, fnotes = [], {}
            for kind, ent, prop, role in asked(v["fields"]):
                fields.append({"role": role, "id": field_node(kind, ent, prop)})
                note = note_of(v.get("filterNotes"), kind, ent, prop) if role == "Filter" else None
                if note:
                    fnotes[fields[-1]["id"]] = note
            G.node(
                vid,
                "visual",
                label,
                page=plabel,
                order=page["order"],
                icon=visual_icon(v["type"]),
                hidden=v["hidden"],
                vtype=vtype,
                pos=v["y"],
                detail={
                    "props": [
                        ["Page", plabel],
                        ["Visual type", vtype],
                        ["Title", v["title"] or "(none)"],
                        ["Position", f"x {v['x']:.0f}, y {v['y']:.0f}"],
                        ["Size", f"{v['w']:.0f} × {v['h']:.0f}"],
                        ["Visual id", v["id"]],
                    ]
                    + ([["Hidden", "Yes"]] if v["hidden"] else []),
                    "fields": fields,
                }
                | ({"fnotes": fnotes} if fnotes else {}),
            )
            for f in fields:
                G.edge(f["id"], vid, f["role"])
            G.edge(vid, pid, "on page")
            prow["visuals"].append(vid)
            G.nodes[pid]["nvis"] = len(prow["visuals"])
            box.update({"id": vid, "label": label})
            prow["layout"].append(box)
        page_rows.append(prow)


def _live_source(G, m):
    """The one node a live-connected semantic model contributes: the model it
    points at. There is no TMDL to read, so nothing else about it is known."""
    ref = m["model"].live_ref
    sid = "s:live|" + (ref["server"] + "|" + ref["database"]).lower()
    props = [["Connector", ref["connector"]], ["Server", ref["server"] or "—"]]
    if ref["database"]:
        props.append(["Database", ref["database"]])
    if ref["cube"]:
        props.append(["Perspective", ref["cube"]])
    if ref["workspace"]:
        props.append(["Workspace", ref["workspace"]])
    if ref["connectionType"]:
        props.append(["Connection", ref["typeLabel"]])
    G.node(
        sid,
        "source",
        ref["label"],
        sub=ref["connector"],
        icon=ref["icon"],
        name=ref["database"] or ref["server"],
        live=1,
        detail={
            "props": props,
            "note": f"{m['name']} is a live connection to this model, so its tables, "
            "columns and measures are defined there rather than in the project. "
            "Only the fields the reports ask for can be listed here.",
        },
        dataset=(
            {"model": ref["database"], "workspace": ref["workspace"]}
            if ref["isDataset"] and ref["database"]
            else None
        ),
    )
    n = G.nodes[sid]
    n.setdefault("mkeys", [])
    if m["key"] not in n["mkeys"]:
        n["mkeys"].append(m["key"])
    return sid


def build_graph(models: list, reports: list) -> tuple:
    """models: dicts with key, name, model. reports: dicts from the report
    loaders plus key, name, model (model key or None) and external."""
    G = Graph()
    by_key = {}
    for m in models:
        with id_namespace(m["key"] + NS_SEP):
            before = set(G.nodes)
            R, fps, pids = _build_model_part(G, m["model"])
            for t in (getattr(m["model"], "bpa_inv", None) or {}).get("tables", ()):
                G.secured |= {cid(t["name"], name) for name in polled(t)}
                if t.get("noSelection") and tid(t["name"]) in G.nodes:
                    G.nodes[tid(t["name"])]["always"] = True  # changes measures with nothing selected
            by_key[m["key"]] = (m["model"], R, fps)
            m["live_src"] = _live_source(G, m) if getattr(m["model"], "live_ref", None) else None
            for it in getattr(m["model"], "outline", []):
                k, n, tb = it["k"], it["n"], it.get("tb")
                cands = []
                if k == "table":
                    cands = [tid(n)]
                elif k == "column" and tb:
                    cands = [cid(tb, n), tid(tb)]
                elif k in ("measure", "calculationItem") and tb:
                    cands = [mid(tb, n)]
                elif k == "expression":
                    cands = [qid(n)] + [pid for pid in pids if pid.startswith("p:" + n + SEP)]
                nid = next((c for c in cands if c in G.nodes), None)
                if nid:
                    it["id"] = nid
            m["bpa"] = {}
            m["bpa_skipped"] = set()
            if getattr(m["model"], "bpa_inv", None):
                try:
                    own = [r for r in reports if r["model"] == m["key"]]
                    extra = [x["expr"] for r in own for x in r.get("measures") or ()]
                    found, skipped = bpa_evaluate(m["model"].bpa_inv, extra)
                except Exception as exc:
                    warn(f"Best practice rules failed on {m['name']}: {exc}")
                    found, skipped = {}, set()
                for _rule, lst in found.items():
                    for f in lst:
                        cand = None
                        if f["kind"] == "table":
                            cand = tid(f["name"])
                        elif f["kind"] == "column" and f["table"]:
                            cand = cid(f["table"], f["name"])
                        elif f["kind"] in ("measure", "calculationItem") and f["table"]:
                            cand = mid(f["table"], f["name"])
                        elif f["kind"] in ("partition", "tablePermission") and f["table"]:
                            cand = tid(f["table"])
                        if cand and cand in G.nodes:
                            f["id"] = cand
                m["bpa"], m["bpa_skipped"] = found, skipped
            for nid in set(G.nodes) - before:
                n = G.nodes[nid]
                if n["type"] == "source" or n.get("sub") == "parameter":
                    continue  # data sources and parameters are listed per model in mkeys
                n["mkey"], n["model"] = m["key"], m["name"]
            for pid in pids:  # a parameter belongs to every model that defines it
                n = G.nodes[pid]
                n.setdefault("mkeys", [])
                if m["key"] not in n["mkeys"]:
                    n["mkeys"].append(m["key"])
            for a, b in G.edges:
                na = G.nodes[a]
                if (na["type"] == "source" or na.get("sub") == "parameter") and G.nodes[b].get("mkey") == m[
                    "key"
                ]:
                    na.setdefault("mkeys", [])
                    if m["key"] not in na["mkeys"]:
                        na["mkeys"].append(m["key"])
    page_rows = []
    for rep in reports:
        model, R, fps = by_key.get(rep["model"], (None, None, {}))
        prefix = (rep["model"] + NS_SEP) if rep["model"] else f"ext{NS_SEP}{rep['external']['label']}{NS_SEP}"
        before = set(G.nodes)
        with id_namespace(prefix):
            _build_report_part(G, rep, model, R, page_rows, fps)
        for nid in set(G.nodes) - before:
            n = G.nodes[nid]
            if n.get("mkey") and not n.get("model"):
                n["model"] = next((m["name"] for m in models if m["key"] == n["mkey"]), "")
            if n["type"] in ("visual", "page"):
                n["rkey"], n["report"] = rep["key"], rep["name"]
    # A live-connected model has no tables of its own, so the only fields known
    # about it are the ones the reports ask for. Hang those off its source node
    # so the map still reads source -> field -> visual -> page.
    for m in models:
        sid = m.get("live_src")
        if not sid:
            continue
        for nid, n in G.nodes.items():
            if n.get("external") and n.get("mkey") == m["key"] and n["type"] in ("column", "measure"):
                G.edge(sid, nid, "live connection")
    for (a, _b), roles in G.edges.items():
        if G.nodes[a]["type"] in ("column", "measure") and any("filter" in r.lower() for r in roles):
            G.nodes[a]["filtered"] = True
    calc_group_reach(G)
    # Some edges come from sets, whose order changes between runs. A fixed order
    # makes the same project give the same page every time.
    G.edges = dict(sorted(G.edges.items()))
    return G, page_rows


def calc_group_reach(G: Graph) -> None:
    """Which measures each calculation group, and each of its items, can change.

    A calculation group changes the measures it is evaluated with: those in a visual
    that has its column, and every measure on a page where a slicer or a filter
    selects from it (every page, for a report filter). An item that names measures
    with ISSELECTEDMEASURE changes only those. Listed in the details, not drawn as
    lines, since a measure does not depend on the group that changes it.
    """
    col_group = {}
    for nid, n in G.nodes.items():
        if n["type"] == "calcgroup" and n.get("namecol"):
            col_group[nid.replace("t:", "c:", 1) + SEP + n["namecol"]] = nid
    if not col_group:
        return
    out, inn = defaultdict(list), defaultdict(list)
    for (a, b), roles in G.edges.items():
        out[a].append((b, roles))
        inn[b].append(a)

    def measures_of(vid):
        return {a for a in inn[vid] if G.nodes[a]["type"] == "measure" and not G.nodes[a].get("broken")}

    def visuals_on(pid):
        return [a for a in inn[pid] if G.nodes[a]["type"] == "visual"]

    reach = defaultdict(set)
    for col, gid in col_group.items():
        for target, _roles in out.get(col, ()):
            t = G.nodes[target]
            if t["type"] == "visual":
                reach[gid] |= measures_of(target)
                if "slicer" in (t.get("vtype") or "").lower():
                    for pid, _r in out.get(target, ()):
                        for v in visuals_on(pid):
                            reach[gid] |= measures_of(v)
            elif t["type"] == "page":
                pages = [target]
                if t.get("sub") == "report":
                    pages = [
                        p
                        for p, n in G.nodes.items()
                        if n["type"] == "page" and n.get("rkey") == t.get("rkey")
                    ]
                for pid in pages:
                    for v in visuals_on(pid):
                        reach[gid] |= measures_of(v)
    by_measure = defaultdict(set)
    for gid, found in reach.items():
        g = G.nodes[gid]
        ms = sorted(found, key=lambda m: G.nodes[m]["label"].lower())
        g["detail"].setdefault("links", []).append({"title": "Measures it can change", "ids": ms})
        for m in ms:
            by_measure[m].add(gid)
        for iid in [a for a in (b for b, _r in out.get(gid, ())) if G.nodes[a]["type"] == "calcitem"]:
            named = [a for a in inn[iid] if G.nodes[a]["type"] == "measure"]
            code = (G.nodes[iid]["detail"].get("code") or [{}])[0].get("text") or ""
            mine = [m for m in ms if m in named] if re.search(r"(?i)\bISSELECTEDMEASURE\s*\(", code) else ms
            G.nodes[iid]["detail"].setdefault("links", []).append(
                {"title": "Measures it can change", "ids": mine}
            )
    for m, gids in by_measure.items():
        G.nodes[m]["detail"].setdefault("links", []).append(
            {"title": "Calculation groups that can change it", "ids": sorted(gids)}
        )


def downstream_counts(G: Graph) -> None:
    """Per node: what depends on it (by type, plus totals) and how much feeds it."""
    out, inn = defaultdict(list), defaultdict(list)
    for a, b in G.edges:
        out[a].append(b)
        inn[b].append(a)
    order, seen, stack = [], set(), []
    for nid in G.nodes:
        if nid in seen:
            continue
        stack.append((nid, False))
        while stack:
            cur, done = stack.pop()
            if done:
                order.append(cur)
                continue
            if cur in seen:
                continue
            seen.add(cur)
            stack.append((cur, True))
            for nxt in out.get(cur, ()):
                if nxt not in seen:
                    stack.append((nxt, False))
    desc = {}
    for nid in order:  # children are finished first
        s = set()
        for nxt in out.get(nid, ()):
            s.add(nxt)
            s |= desc.get(nxt, set())
        desc[nid] = s
    anc = {}
    for nid in reversed(order):  # parents are finished first
        a = set()
        for prev in inn.get(nid, ()):
            a.add(prev)
            a |= anc.get(prev, set())
        anc[nid] = a
    for nid, n in G.nodes.items():
        c = defaultdict(int)
        for d in desc.get(nid, ()):
            c[G.nodes[d]["type"]] += 1
        n["down"] = [c["column"], c["measure"], c["visual"], c["query"], c["table"]]
        n["nup"] = len(anc.get(nid, ()))
        n["ndown"] = len(desc.get(nid, ()))
