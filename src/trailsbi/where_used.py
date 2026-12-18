# SPDX-License-Identifier: Apache-2.0
"""Where a measure, column or table is used: by which measures, visuals, pages and report filters.

The answer to "where is X used?" as text an AI agent or a person can read, from the same lineage the
TrailsBI Lineage page draws: the DAX of measures, calculated columns and other model objects, and
every place a report names a field (values, filters, sorting, conditional formatting).
"""

from __future__ import annotations

import re
from collections import defaultdict
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from io import StringIO

from .graph import build_graph
from .project import resolve

FIELDS = ("measure", "column", "table", "query")
_SKIP = {"home", "contains"}  # a table holding its columns and measures is not a use
_NOT_PROPS = {"Table"}  # said in the object's name already
CODE_LIMIT = 20_000  # longest piece of code shown; the files hold the rest
_KIND = {"measure": "Measure", "column": "Column", "table": "Table", "query": "Query"}


@dataclass
class WhereUsed:
    """What where_used found. `found` lists each object that matched the name, with its uses."""

    name: str
    found: list = field(default_factory=list)
    text: str = ""

    def __str__(self) -> str:
        return self.text

    def _repr_markdown_(self) -> str:
        return "```\n" + self.text + "\n```"


def _split(name: str) -> tuple:
    """("Sales", "Total Sales") from "Sales[Total Sales]" or "'Sales'[Total Sales]"; ("", name) otherwise."""
    m = re.fullmatch(r"\s*'?(.*?)'?\s*\[(.+)\]\s*", name)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return "", name.strip().strip("[]'\"")


def _title(n: dict) -> str:
    kind = _KIND.get(n["type"], n["type"].title())
    if n.get("table") and n["type"] in ("measure", "column"):
        return f"{kind} {n['table']}[{n['label']}]"
    return f"{kind} {n['label']}"


def _where(n: dict) -> str:
    """Where a visual or page is, for a person: report and page."""
    if n["type"] == "visual":
        vid = next((v for k, v in (n.get("detail") or {}).get("props", []) if k == "Visual id"), "")
        what = n.get("vtype") or "visual"
        label = "" if re.fullmatch(re.escape(what) + r"( \d+)?", n["label"]) else n["label"]
        text = what + (f' "{label}"' if label else "")
        return text + (f" (visual id {vid})" if vid else "")
    if n.get("sub") == "report":
        return "report-level filters"
    return f'page "{n["label"]}" (its filters)'


def _match(G, table: str, name: str) -> list:
    low, tlow = name.lower(), table.lower()
    hits = [
        nid
        for nid, n in G.nodes.items()
        if n["type"] in FIELDS
        and n["label"].lower() == low
        and (not tlow or (n.get("table") or n["label"]).lower() == tlow or n["type"] == "table")
        and not (n["type"] == "table" and tlow and n["label"].lower() != tlow)
    ]
    if not hits and table and not name:
        return _match(G, "", table)
    return hits


def where_used(project, name: str) -> WhereUsed:
    """Where `name` is used in a Power BI project or a workspace folder.

    `name` is a measure, column or table, as `Units YoY Status`, `Calculations[Units YoY Status]` or
    `'Sales'[Amount]`. A name in several tables or models is answered for each.
    """
    with redirect_stdout(StringIO()):  # loading prints progress; an MCP server's stdout is the protocol
        from .cli import _load  # noqa: PLC0415 - the CLI imports this package

        target = resolve(project)
        models, reports = _load(target)
        G, _pages = build_graph(models, reports)
    descriptions = _descriptions(models)
    out = defaultdict(list)
    for (a, b), roles in G.edges.items():
        used = set(roles) - _SKIP
        if used:
            out[a].append((b, sorted(used)))
    into = defaultdict(list)  # what each node is made from: the other way along the same edges
    for (a, b), roles in G.edges.items():
        into[b].append((a, sorted(roles)))
    children = defaultdict(list)  # a table's columns and measures
    for (a, b), roles in G.edges.items():
        if roles & _SKIP and G.nodes[a]["type"] == "table":
            children[a].append(b)

    table, item = _split(name)
    result = WhereUsed(name)
    for nid in _match(G, table, item):
        n = G.nodes[nid]
        starts = [nid] + (children[nid] if n["type"] == "table" else [])
        uses, seen = {}, set(starts)
        queue = [(nid, None)] + [(c, _title(G.nodes[c])) for c in starts[1:]]
        while queue:
            cur, via = queue.pop(0)  # via: the object just before, when it isn't the one asked about
            for b, roles in out[cur]:
                nb = G.nodes[b]
                if nb["type"] not in ("visual", "page", "measure", "column", "table", "query"):
                    continue
                if nb["type"] not in ("visual", "page"):
                    if b in seen:
                        continue
                    seen.add(b)
                    nxt = [(b, _title(nb))] + [
                        (c, _title(nb)) for c in (children[b] if nb["type"] == "table" else [])
                    ]
                    seen.update(c for c, _ in nxt[1:])
                    queue += nxt
                _add(uses, b, nb, roles, via)
        direct = [u for u in uses.values() if u["roles"]]
        through = [u for u in uses.values() if not u["roles"]]
        inputs, sources = _upstream(G, nid, into)
        loaded = _loaded(G, n, into[nid])
        built, data = _chain(G, nid, into)
        detail = n.get("detail") or {}
        codes = [
            {"language": c.get("title", ""), "text": c["text"]}
            for c in detail.get("code", [])
            if c.get("text")
        ]
        code = codes[0] if codes else {}
        result.found.append(
            {
                "what": _title(n),
                "model": n.get("model", ""),
                "code": code.get("text", ""),
                "language": code.get("language", ""),
                "codes": codes,
                "steps": [
                    {"name": x.get("name", ""), "label": x.get("label", ""), "code": x.get("code", "")}
                    for x in detail.get("steps", [])
                ],
                "properties": [[k, v] for k, v in detail.get("props", []) if k not in _NOT_PROPS]
                + _description(n, detail, descriptions),
                "uses": inputs,
                "sources": sources,
                "loaded": loaded,
                "builds_on": built,
                "data_columns": data,
                "direct": direct,
                "through": through,
            }
        )
    result.text = _text(result, [r["name"] for r in reports])
    return result


def _add(uses: dict, nid: str, n: dict, roles: list, via) -> None:
    """Adds one use of the object asked about, merging the uses of one visual or object."""
    u = uses.get(nid)
    if not u:
        u = uses[nid] = {
            "what": _title(n) if n["type"] not in ("visual", "page") else _where(n),
            "kind": n["type"],
        }
        u.update(report=n.get("report", ""), page=n.get("page") or n["label"], model=n.get("model", ""))
        u.update(roles=[], through={})
    if via:
        u["through"][via] = sorted(set(u["through"].get(via, [])) | set(roles))
    else:
        u["roles"] = sorted(set(u["roles"]) | set(roles))


def _prop(n: dict, name: str) -> str:
    return next((v for k, v in (n.get("detail") or {}).get("props", []) if k == name), "")


def _loaded(G, n: dict, into: list) -> dict:
    """For a data column: its source column, its table, and the queries the table is loaded with."""
    column = _prop(n, "Source column")
    if n["type"] != "column" or not column:
        return {}
    table = next((G.nodes[a] for a, roles in into if "contains" in roles), None)
    codes = [
        {"language": c.get("title", ""), "text": c["text"]}
        for c in ((table or {}).get("detail") or {}).get("code", [])
        if c.get("text")
    ]
    return {"column": column, "table": _title(table) if table else "", "codes": codes}


def _block(language: str, text: str) -> list:
    """Code as the person wrote it, in a fenced block."""
    if len(text) > CODE_LIMIT:
        text = text[:CODE_LIMIT] + "\n[cut here: the file holds the rest]"
    fence = (
        "dax"
        if "DAX" in language
        else "sql"
        if "SQL" in language
        else "powerquery"
        if "M" in language
        else ""
    )
    return [f"{language}:", f"```{fence}", text.rstrip(), "```"]


CHAIN_LIMIT = 25  # most measures and columns shown in "how it is calculated"


def _descriptions(models: list) -> dict:
    """{(model, table, name): description} of measures and columns (the graph keeps only tables')."""
    out = {}
    for m in models:
        for t in (getattr(m["model"], "bpa_inv", None) or {}).get("tables", []):
            for o in list(t.get("measures", [])) + list(t.get("columns", [])):
                if o.get("desc"):
                    out[(m["name"], t["name"], o["name"])] = o["desc"]
    return out


def _description(n: dict, detail: dict, descriptions: dict) -> list:
    if n["type"] not in ("measure", "column") or any(k == "Description" for k, _ in detail.get("props", [])):
        return []
    text = descriptions.get((n.get("model", ""), n.get("table", ""), n["label"]))
    return [["Description", text]] if text else []


def _chain(G, nid: str, into: dict) -> tuple:
    """What its DAX builds on, all the way down: ([measures and calculated columns with their code],
    [the data columns underneath]), nearest first."""
    built, data, seen, queue = [], [], {nid}, [nid]
    while queue:
        for a, roles in into[queue.pop(0)]:
            na = G.nodes[a]
            if a in seen or "DAX" not in roles or na["type"] not in ("measure", "column", "table"):
                continue
            seen.add(a)
            code = next((c for c in (na.get("detail") or {}).get("code", []) if c.get("text")), None)
            if code:
                built.append({"what": _title(na), "language": code.get("title", ""), "text": code["text"]})
                queue.append(a)
            else:
                data.append(_title(na))
    return built, data


def _upstream(G, nid: str, into: dict) -> tuple:
    """(what it names directly, the data sources it comes from in the end)."""
    inputs = []
    for a, roles in into[nid]:
        na = G.nodes[a]
        if "home" in roles or na["type"] not in (*FIELDS, "source"):  # a measure's home table isn't an input
            continue
        how = ["its table" if r == "contains" else r for r in roles]
        inputs.append({"what": _title(na) if na["type"] != "source" else na["label"], "roles": how})
    sources, seen, queue = [], {nid}, [nid]
    while queue:
        for a, roles in into[queue.pop(0)]:
            if a in seen or roles == ["home"]:
                continue
            seen.add(a)
            if G.nodes[a]["type"] == "source":
                sources.append(G.nodes[a]["label"])
            elif G.nodes[a]["type"] in FIELDS:
                queue.append(a)
    return inputs, sorted(set(sources))


def _lines(uses: list, indent: str) -> list:
    lines = []
    for u in uses:
        if u["kind"] not in ("visual", "page"):
            lines.append(f"{indent}- {u['what']}{_how(u)}")
    by_page = defaultdict(list)
    for u in uses:
        if u["kind"] in ("visual", "page"):
            by_page[(u["report"], u["page"] if u["kind"] == "visual" else "")].append(u)
    for (report, page), us in by_page.items():
        lines.append(f'{indent}- Report "{report}"' + (f', page "{page}":' if page else ":"))
        lines += [f"{indent}  - {u['what']}{_how(u)}" for u in us]
    return lines


def _how(u: dict) -> str:
    """: Values, Sort; through Measure X (Tooltips)."""
    parts = [", ".join(u["roles"])] if u["roles"] else []
    parts += [f"through {via} ({', '.join(roles)})" for via, roles in u["through"].items()]
    return ": " + "; ".join(parts)


def _n(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def _text(result: WhereUsed, reports: list) -> str:
    if not result.found:
        return (
            f"Nothing named {result.name} in this project: no measure, column, table or query has that name. "
            "Check the spelling, or give it as Table[Name]."
        )
    parts = []
    for f in result.found:
        visuals = list(
            {
                (u["report"], u["page"], u["what"]): u
                for u in f["direct"] + f["through"]
                if u["kind"] == "visual"
            }.values()
        )
        model = f["model"]
        head = f["what"] + (f' (semantic model "{model}")' if model else "")
        pages = {(u["report"], u["page"]) for u in visuals}
        head += (
            f": used by {_n(len(visuals), 'visual')} on {_n(len(pages), 'page')}"
            if visuals
            else ": no visual uses it"
        )
        lines = [head]
        if f["properties"]:
            lines.append("Properties: " + "; ".join(f"{k}: {v}" for k, v in f["properties"]))
        for c in f["codes"]:
            lines += _block(c["language"] or "Code", c["text"])
        if f["steps"]:
            lines.append("Power Query steps:")
            lines += [f"  {i}. {x['name']} ({x['label']}): {x['code']}" for i, x in enumerate(f["steps"], 1)]
        if f["uses"]:
            lines.append("It uses: " + "; ".join(f"{u['what']} ({', '.join(u['roles'])})" for u in f["uses"]))
        if f["sources"]:
            lines.append("Its data comes from: " + "; ".join(f["sources"]))
        if f["loaded"]:
            ld = f["loaded"]
            lines.append(
                f'It is source column "{ld["column"]}" of {ld["table"]}'
                + (", loaded with:" if ld["codes"] else ".")
            )
            for c in ld["codes"]:
                lines += _block(c["language"], c["text"])
        if f["builds_on"]:
            lines.append(
                "How it is calculated: the measures, columns and tables its DAX builds on, nearest first:"
            )
            for b in f["builds_on"][:CHAIN_LIMIT]:
                lines += _block(f"{b['what']} ({b['language']})", b["text"])
            if len(f["builds_on"]) > CHAIN_LIMIT:
                lines.append(f"... and {len(f['builds_on']) - CHAIN_LIMIT} more: ask about them by name.")
        if f["data_columns"]:
            lines.append("The data columns underneath: " + "; ".join(f["data_columns"]))
        if f["direct"]:
            lines.append("Used directly by:")
            lines += _lines(f["direct"], "  ")
        if f["through"]:
            lines.append("Used only through other measures and columns:")
            lines += _lines(f["through"], "  ")
        if not f["direct"] and not f["through"]:
            lines.append("Nothing uses it: no measure, column, visual or filter names it.")
        parts.append("\n".join(lines))
    checked = ", ".join(reports) if reports else "none"
    parts.append(
        "Roles say how it is used: Values, Y, Category and so on are fields of the visual; Filter is a "
        "filter; Sort sorts by it; Formatting is conditional formatting (colours, titles); DAX is a "
        f"formula that names it. Reports read: {checked}."
    )
    return "\n\n".join(parts)
