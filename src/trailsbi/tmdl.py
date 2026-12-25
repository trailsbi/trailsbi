# SPDX-License-Identifier: Apache-2.0
"""Parser for TMDL (Tabular Model Definition Language) files."""

from __future__ import annotations

import re
import textwrap

from .utils import unquote

TMDL_OBJECTS = {
    "table",
    "column",
    "measure",
    "partition",
    "expression",
    "relationship",
    "hierarchy",
    "level",
    "calculationItem",
    "model",
    "database",
    "role",
    "tablePermission",
    "columnPermission",
    "perspective",
    "perspectiveTable",
    "perspectiveColumn",
    "perspectiveMeasure",
    "perspectiveHierarchy",
    "cultureInfo",
    "linguisticMetadata",
    "translation",
    "annotation",
    "extendedProperty",
    "changedProperty",
    "variation",
    "dataSource",
    "queryGroup",
    "function",
    "calendar",
    "roleMembership",
    "alternateOf",
    "member",
}

_DECL_RE = re.compile(
    r"^(?P<kw>[A-Za-z]+)[ \t]+(?P<name>'(?:[^']|'')*'|[^\s='][^\s=]*)"
    r"(?:[ \t]*=[ \t]*(?P<rest>.*))?$"
)
_PROP_RE = re.compile(r"^(?P<key>[A-Za-z_]\w*)[ \t]*(?P<sep>[:=])[ \t]*(?P<val>.*)$")


def _indent(line):
    tabs = spaces = 0
    for ch in line:
        if ch == "\t":
            tabs += 1
        elif ch == " ":
            spaces += 1
        else:
            break
    return tabs + spaces // 4


def dedent(buf):
    fixed = [re.sub(r"^\t+", lambda m: "    " * len(m.group()), ln) for ln in buf]
    return textwrap.dedent("\n".join(fixed)).strip("\n")


def _is_structural(stripped):
    m = _DECL_RE.match(stripped)
    if m and m.group("kw") in TMDL_OBJECTS:
        return True
    p = _PROP_RE.match(stripped)
    return bool(p and p.group("sep") == ":")


def _gather_indented(lines, i, min_indent, stop_on_structure=False):
    buf = []
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s:
            d = _indent(ln)
            if d < min_indent:
                break
            if stop_on_structure and d == min_indent and _is_structural(s):
                break
        buf.append(ln)
        i += 1
    while buf and not buf[-1].strip():
        buf.pop()
    return dedent(buf), i


def _gather_fenced(lines, i):
    buf = []
    while i < len(lines):
        ln = lines[i]
        i += 1
        if ln.strip().startswith("```"):
            break
        buf.append(ln)
    return dedent(buf), i


def _peek_indent(lines, i):
    while i < len(lines) and not lines[i].strip():
        i += 1
    return _indent(lines[i]) if i < len(lines) else -1


def _note(blocks: list, indent: int, key: str, val) -> list:
    """Adds a property to the innermost open block and opens it: what is indented below goes inside."""
    inside = []
    if blocks:
        blocks[-1][1].append((key, val, inside))
        blocks.append((indent, inside))
    return inside


def _own(entries: list) -> dict:
    """(key, value, entries inside it) as a dict; a key that repeats holds a list."""
    out, seen = {}, set()
    for key, text, inside in entries:
        val = text
        if inside:
            val = {**({} if text is True else {"value": text}), **_own(inside)}
        if key in seen:
            if not isinstance(out[key], list):
                out[key] = [out[key]]
            out[key].append(val)
        else:
            out[key] = val
        seen.add(key)
    return out


def parse_tmdl_text(text: str, unknown: list | None = None) -> list:
    """Returns a tree of {kw, name, rest, expr, props, own, children}.

    `props` holds an object's properties with those of its unnamed blocks, such as a measure's kpi,
    flattened in. `own` keeps the blocks apart, as the file has them. `unknown` gets the (kind, name,
    lines) of objects at the top of the file that aren't known.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    roots, stack = [], []
    blocks, objects = [], []  # (indent, entries) of what is open, for `own`
    i = 0
    pending_desc = []
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("///"):
            # only spaces and tabs: a control character at either end is part of what is wrong with it
            pending_desc.append(ln.strip(" \t\r")[3:].strip(" \t"))
            i += 1
            continue
        if not s or s.startswith("//"):
            i += 1
            continue
        d = _indent(ln)
        while stack and stack[-1][0] >= d:
            stack.pop()
        parent = stack[-1][1] if stack else None
        while blocks and blocks[-1][0] >= d:
            blocks.pop()

        m = _DECL_RE.match(s)
        if m and m.group("kw") in TMDL_OBJECTS:
            kw = m.group("kw")
            obj = {
                "kw": kw,
                "name": unquote(m.group("name")),
                "rest": None,
                "expr": None,
                "props": {},
                "children": [],
                "desc": "\n".join(pending_desc),
            }
            pending_desc = []
            rest = m.group("rest")
            i += 1
            if rest is not None:
                rest = rest.strip()
                if kw == "partition":
                    obj["rest"] = rest
                elif rest.startswith("```"):
                    obj["expr"], i = _gather_fenced(lines, i)
                elif rest == "":
                    if _peek_indent(lines, i) >= d + 2:
                        obj["expr"], i = _gather_indented(lines, i, d + 2)
                    else:
                        obj["expr"], i = _gather_indented(lines, i, d + 1, True)
                else:
                    obj["expr"] = rest
            (parent["children"] if parent else roots).append(obj)
            stack.append((d, obj))
            entries = []
            blocks.append((d, entries))
            objects.append((obj, entries))
            continue

        if m and parent is None and not d and unknown is not None and m.group("kw") != "ref":
            below = range(i + 1, len(lines))
            end = next((k for k in below if lines[k].strip() and not _indent(lines[k])), None)
            unknown.append((m.group("kw"), unquote(m.group("name")), "\n".join(lines[i:end]).rstrip()))

        p = _PROP_RE.match(s)
        if p and parent is not None:
            key, sep, val = p.group("key"), p.group("sep"), p.group("val").strip()
            i += 1
            if sep == "=":
                if val.startswith("```"):
                    val, i = _gather_fenced(lines, i)
                elif val == "":
                    val, i = _gather_indented(lines, i, d + 1)
            parent["props"][key] = val
            _note(blocks, d, key, val)
            continue

        if parent is not None and re.fullmatch(r"[A-Za-z_]\w*", s):
            parent["props"][s] = True  # flag such as isHidden / calculationGroup
            inside = _note(blocks, d, s, True)
            if pending_desc and s in ("kpi", "calculationGroup"):
                inside.append(("description", "\n".join(pending_desc), []))
                pending_desc = []
        elif parent is not None and m and m.group("rest") is None and m.group("kw") != "ref":
            _note(blocks, d, m.group("kw"), True).append(("name", unquote(m.group("name")), []))
        elif blocks and not p:
            blocks.append((d, []))  # a line that isn't understood: what is inside it is not its parent's
        i += 1
    for obj, entries in objects:
        obj["own"] = _own(entries)
    return roots


def split_col_ref(ref: str) -> tuple:
    """'Dim Customer'.'Customer Key'  ->  ('Dim Customer', 'Customer Key')"""
    m = re.match(r"^\s*('(?:[^']|'')*'|[^.]+)\.(.+?)\s*$", ref or "")
    if not m:
        return "", ""
    return unquote(m.group(1)), unquote(m.group(2))
