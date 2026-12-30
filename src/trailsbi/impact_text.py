# SPDX-License-Identifier: Apache-2.0
"""The impact report as text: for the terminal, and as Markdown for pull requests and tickets."""

from __future__ import annotations

import difflib
import re
from collections import defaultdict

from .impact import _PLURAL, count, noun
from .report import pretty_visual
from .rules import rule_url

LIMIT = 50  # lines in a list
MARKDOWN_LIMIT = 59_000  # a GitHub comment takes 65,536 characters; some tickets take fewer
_CODE_LINES = 20  # of changed code per object
_CODE_WIDTH = 160
_VERBS = {
    "removed": "Removing",
    "renamed": "Renaming",
    "moved": "Moving",
    "rewritten": "Rewriting",
    "recreated": "Recreating",
    "changed": "Changing",
    "added": "Adding",
}
_PROPS = {
    "name": "name",
    "fields": "fields",
    "fieldNames": "field names",
    "filterCards": "hidden or locked filters",
    "filters": "filters",
    "formatting": "formatting",
    "position": "position",
    "isHidden": "visibility",
    "visibility": "visibility",
    "visualType": "visual type",
    "visualInteractions": "interactions",
    "pageBinding": "page parameters",
    "parentGroupName": "group",
    "link": "button or tooltip",
    "sort": "sort order",
    "sortByColumn": "sort by column",
    "dataType": "data type",
    "formatString": "format",
    "formatStringDefinition": "dynamic format",
    "displayFolder": "display folder",
    "sourceColumn": "source column",
    "summarizeBy": "summarization",
    "isActive": "active",
    "crossFilteringBehavior": "cross filter direction",
    "kpi.targetExpression": "KPI target",
    "kpi.statusExpression": "KPI status",
    "kpi.trendExpression": "KPI trend",
    "kpi": "KPI",
    "filterExpression": "filter",
    "expression": "DAX",
    "source.expression": "source",
    "order": "order",
    "semanticModel": "semantic model",
    "copilot": "Prep data for AI",
    "resources": "images and themes",
    "mobile": "mobile layout",
    "layout": "diagram layout",
    "otherFiles": "other files",
    "otherObjects": "other objects",
    "lineageTags": "lineage tags",
    "calculationGroup": "calculation group",
    "tag": "ID",
    "modelPermission": "permission",
    "size": "size",
}
_SEVERITY = [("error", "error", "errors"), ("warning", "warning", "warnings"), ("info", "info", "info")]


def prop_name(prop: str) -> str:
    if prop in _PROPS:
        return _PROPS[prop]
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", prop.replace(".", ", ")).lower()


# Control characters, and those that turn text around, could make a terminal or page show
# something else than what is there.
_CONTROL = re.compile("[\\x00-\\x08\\x0b-\\x1f\\x7f-\\x9f\\u200e\\u200f\\u202a-\\u202e\\u2066-\\u2069]")


def one_line(text) -> str:
    """Text on one line, without control characters."""
    return _CONTROL.sub("", " ".join(str(text).split()))


class _Plain:
    """Names as they are, on one line."""

    least = 0  # how many names and lines are given, also where fewer would do

    text = staticmethod(one_line)

    @staticmethod
    def name(text: str) -> str:
        return one_line(text) or '""'


def span(text: str) -> str:
    """Text in a code span of Markdown, so that nothing in it turns into formatting or a mention."""
    text = one_line(text) or "(blank)"
    text = text.replace("|", "\\|")
    longest = max((len(x) for x in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}"


class _Spans:
    """Names in code spans."""

    least = 0
    name = staticmethod(span)

    @staticmethod
    def text(text: str) -> str:
        """A sentence, in a code span when something in it could be more than text."""
        return span(text) if re.search(r"[`*_<>@#|\\&~\[\]]|://", text) else one_line(text)

    @staticmethod
    def rule(rule_id: str, name: str) -> str:
        """A rule's name, linked to the page that says how to fix it."""
        return f"[{name}]({rule_url(rule_id)})"


class Report:
    """The sentences the texts and the page are made of."""

    def __init__(self, doc: dict, style):
        self.doc, self.n, self.text, self.least = doc, style.name, style.text, style.least
        self.rule = getattr(style, "rule", lambda _id, name: name)
        # A name with the kind of object it is, for a style that shows it (the page draws its icon).
        kinded = getattr(style, "kinded", None)
        self.k = kinded or (lambda text, _kind: self.n(text))
        self.called, self.where = {}, {}  # of each model and report, when there are several of its kind
        for kind, word in (("semanticModel", "model"), ("report", "report")):
            some = [i for i in doc["items"] if i["kind"] == kind]
            names = [i["name"] for i in some]
            for i in some if len(some) > 1 else ():
                name = self.k(i["path"] if names.count(i["name"]) > 1 else i["name"], kind)
                for oid in (i["id"], i["was"]):
                    self.called[oid], self.where[oid] = name, f" ({word} {name})"
        self.called.pop(None, None)
        self.where.pop(None, None)

    def some(self, names: list, limit: int) -> str:
        return _some(names, max(limit, self.least))

    def on(self, b) -> str:
        """The page something is on, and its report when there are several."""
        report = self.called.get(b.get("item")) if b["report"] else None
        return f"page {self.k(b['page'], 'page')}" + (f" in report {report}" if report else "")

    def pages(self, visuals: list) -> list:
        """Visuals, one line for each page."""
        found = defaultdict(dict)
        for v in visuals:
            found[v.get("pageId") or v["page"]].setdefault(v["object"], v)
        out = []
        for some in found.values():
            names = [self.k(v["name"] or pretty_visual(v.get("visualType")), "visual") for v in some.values()]
            out.append(f"{first(self.on(next(iter(some.values()))))}: {self.some(names, 12)}")
        return out

    def unread(self) -> list:
        out = []
        for x in self.doc["incomplete"]:
            name = self.called.get(x["item"]) or (self.n(x["name"]) if x["name"] else "")
            parts = [p for p in (name, self.n(x["path"]) if x["path"] else "") if p]
            out.append(f"{': '.join(parts)} ({x['side']})")
        return out

    def what(self, kind, name, parent="", visual_type=None) -> str:
        if kind == "visual" and not name:
            return f"{noun(kind)} {self.k(pretty_visual(visual_type), kind)}"
        inside = f" in {self.k(parent, _PARENT.get(kind, 'table'))}" if parent and kind in _INSIDE else ""
        return f"{noun(kind)} {self.k(name, kind)}{inside}" if name else noun(kind) + inside

    def subject(self, c) -> str:
        """What a change is about, and in which model or report when there are several."""
        me = c["new"] or c["old"]
        return self._subject(c, me) + self.where.get((me.get("item") or {}).get("id"), "")

    def _subject(self, c, me) -> str:
        if c["change"] == "renamed" and c["old"]["name"] != c["new"]["name"]:
            kind, up = c["kind"], _PARENT.get(c["kind"], "table")
            inside = f" in {self.k(me['parentName'], up)}" if kind in _INSIDE and me["parentName"] else ""
            old, new = (self.k(c[side]["name"], kind) for side in ("old", "new"))
            text = f"{noun(kind)} {old} to {new}{inside}"
            return text + (" (probably: it has no ID)" if c["match"] == "probable" else "")
        if c["change"] == "moved":
            up = _PARENT.get(c["kind"], "table")
            a, b = (self.k(c[k]["parentName"], up) for k in ("old", "new"))
            return f"{noun(c['kind'])} {self.k(me['name'], c['kind'])} from {a} to {b}"
        return self.what(c["kind"], me["name"], me["parentName"])

    def effect(self, c) -> str:
        touched = count(len(c["touches"]), "visual")
        if c["effect"] == "breaks":
            broken = {(b["object"], b["kind"]) for b in self.doc["broken"] if b.get("cause") == c["id"]}
            return f"breaks {counts([k for _o, k in broken])}"
        if c["effect"] == "security":
            return "changes row-level security" + (f", for {touched}" if c["touches"] else "")
        if c["effect"] == "numbers":
            return f"{touched} may show different numbers"
        if (
            c["effect"] == "display"
            and c["change"] == "renamed"
            and c["touches"]
            and c["kind"] not in _REPORT
        ):
            return f"{touched} {'follows' if len(c['touches']) == 1 else 'follow'} the new name"
        if c["effect"] == "display" and c["touches"] and c["kind"] not in _REPORT:
            return f"{touched} may look different"
        return ""

    def details(self, c) -> str:
        names = []
        for d in c["details"]:
            if d["property"] == "name" and c["change"] == "renamed":
                continue
            if d["property"] == "expression" and c["change"] == "rewritten" and len(c["details"]) == 1:
                continue
            text = prop_name(d["property"])
            text = text if re.fullmatch(r"[\w ,]+", text) else self.n(text)
            old, new = d.get("old"), d.get("new")
            if (
                "old" in d
                and _short(old)
                and _short(new)
                and "." not in d["property"]
                and d["property"] != "expression"
            ):
                text += f" {self.n(_value(old))} to {self.n(_value(new))}"
            if d.get("values"):
                text += " (" + "; ".join(map(self.values, d["values"])) + ")"
            if d["property"] == "otherFiles":
                text += " (" + self.some([self.n(f) for f in d["files"]], 5) + ")"
            names.append(text)
        if c["holds"]:
            names.append("with " + ", ".join(count(n, k) for k, n in c["holds"].items()))
        return ", ".join(names)

    def values(self, v) -> str:
        """What was picked for a field before and after."""
        old, new = (self.some([self.n(x) for x in v[k]], 5) or "all" for k in ("old", "new"))
        return f"{self.n(v['field'])} {old} to {new}"

    def causes(self) -> list:
        """[(sentence, the breaks it causes)] with the cause that breaks most first."""
        by_cause = defaultdict(list)
        for b in self.doc["broken"]:
            by_cause[b.get("cause") or ""].append(b)
        entries = {c["id"]: c for c in self.doc["changes"]}
        out = []
        for cause, some in by_cause.items():
            c = entries.get(cause)
            if not c:
                text = "These are broken:"
            elif c["change"] in ("added", "changed") and c["kind"] in _REPORT:
                text = f"The {'new ' if c['change'] == 'added' else ''}{self.subject(c)} is broken:"
            else:
                text = f"{_VERBS[c['change']]} {self.subject(c)} breaks:"
            out.append((-len({b["object"] for b in some}), text, some))
        return [(text, some) for _n, text, some in sorted(out, key=lambda x: x[:2])]

    def broken_lines(self, some: list) -> list:
        """What broke, one line for each object of the model, and one for each page."""
        lines = [self.reference(b) for b in some if b["kind"] != "visual" and b["in"] != "via"]
        via = [b for b in some if b["in"] == "via" and b["kind"] != "visual"]
        for b in via:
            lines.append(
                f"{first(self.what(b['kind'], b['name'], b.get('table')))} uses something that broke"
            )
        return lines + self.pages([b for b in some if b["kind"] == "visual"])

    def reference(self, b) -> str:
        me = first(self.what(b["kind"], b["name"], b.get("table")))
        what = {
            "dax": "refers to it",
            "field": "shows it",
            "filter": "filters by it",
            "relationship": "connects it",
            "hierarchy": "is a level made of it",
            "sort": "is sorted by it",
            "query": "reads it",
            "link": "opens it",
            "model": "can't open without it",
        }.get(b["in"], "uses it")
        return f"{me} {what}"

    def missing(self, b) -> str:
        m = b.get("missing")
        if not m:
            return "uses something that is broken"
        name = f"{m['table']}[{m['name']}]" if m["table"] and m["kind"] != "table" else m["name"]
        return f"{noun(m['kind'])} {self.k(name, m['kind'])} isn't there"

    def broken_one(self, b) -> str:
        where = f" on {self.on(b)}" if b["page"] and b["kind"] != "page" else ""
        where = where or self.where.get(b.get("item"), "")
        me = first(self.what(b["kind"], b["name"], b.get("table"), b.get("visualType")))
        return f"{me}{where}: {self.missing(b)}"

    def finding(self, f, link=True) -> str:
        where = f" in {self.k(f['table'], 'table')}" if f["table"] else ""
        gone = " (it was removed)" if f.get("removed") else ""
        rule = self.rule(f["rule"], f["name"]) if link else f["name"]
        kind = (f.get("object") or "").rpartition("/")[2].partition(":")[0]
        return f"{rule}: {self.k(f['label'], kind)}{where}{self.where.get(f['item'], '')}{gone}"

    def findings(self, limit: int) -> list:
        """New and fixed findings, each as many as the limit."""
        out = []
        for key, word in (("new", "New"), ("fixed", "Fixed")):
            found = self.doc["findings"][key]
            out += _cut([f"{word}: {self.finding(f, key == 'new')}" for f in found], limit)
        return out

    # ------------------------------------------------------------ the numbers at the top

    def numbers(self) -> list:
        s = self.doc["summary"]
        out = []
        if s["changes"]:
            n = sum(s["changes"].values())
            kinds = ", ".join(f"{v} {k}" for k, v in s["changes"].items())
            out.append(f"{n} change{'' if n == 1 else 's'}: {kinds}")
        if s["touchedVisuals"]:
            out.append(
                f"{count(s['touchedVisuals'], 'visual')} touched, on {count(s['touchedPages'], 'page')} "
                f"in {count(s['touchedReports'], 'report')}"
            )
        if s["alreadyBroken"]:
            out.append(f"Already broken before: {s['alreadyBroken']}")
        if s["fixed"]:
            out.append(f"Fixed: {s['fixed']}")
        health = self.health()
        if health:
            out.append(health)
        return out

    def health(self) -> str:
        f, parts = self.doc["summary"]["findings"], []
        for key, word in (("new", "new"), ("fixed", "fixed")):
            for severity, one, more in _SEVERITY:
                n = f[key].get(severity)
                if n:
                    noun_ = one if n == 1 else more
                    parts.append(f"{n} {word} {noun_}" if key == "new" else f"{n} {noun_} {word}")
        text = "Health: " + ", ".join(parts) if parts else ""
        a, b = self.doc["readiness"]["old"], self.doc["readiness"]["new"]
        if a is not None and b is not None and a != b:
            text += (". " if text else "") + f"Structural readiness {a}% → {b}%"
        return text


# What the object a kind sits in is, when there is one: a visual is on a page, a column is in a table.
_PARENT = {
    "visual": "page",
    "visualGroup": "page",
    "calculationItem": "calculationGroup",
    "level": "hierarchy",
}
_INSIDE = {"measure", "column", "calculationItem", "hierarchy", "level", "visual", "visualGroup", "partition"}
_REPORT = {"page", "visual", "visualGroup", "report", "reportFilters"}


def first(text: str) -> str:
    return text[:1].upper() + text[1:]


def _some(names: list, limit: int) -> str:
    if len(names) <= limit:
        return ", ".join(names)
    return ", ".join(names[: limit - 1]) + f" and {len(names) - limit + 1} more"


def counts(kinds: list) -> str:
    order = [k for k in _PLURAL if k in kinds and k != "visual"] + (["visual"] if "visual" in kinds else [])
    order = [*order, *sorted({k for k in kinds if k not in order})]
    parts = [count(kinds.count(k), k) for k in order]
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def _short(value) -> bool:
    return (
        value is None
        or isinstance(value, (bool, int, float))
        or (isinstance(value, str) and len(value) <= 60 and "\n" not in value)
    )


def _value(value) -> str:
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def label(side: dict) -> str:
    if side["kind"] != "run":
        return side["label"]
    names = f' "{", ".join(side["names"])}"' if side["names"] else ""
    return f"{side['label']}{names}" + (f", {side['when']}" if side.get("when") else "")


def code_lines(c: dict) -> list:
    """The lines of a change's code that differ, with one line around them: (sign, text)."""
    out = []
    for d in c["details"]:
        old, new = d.get("old"), d.get("new")
        is_code = d["property"] == "expression" or "xpression" in d["property"] or "." in d["property"]
        if not is_code or not isinstance(old, str) or not isinstance(new, str) or old == new:
            continue
        rows = []
        old, new = _CONTROL.sub("", old), _CONTROL.sub("", new)
        for ln in list(difflib.unified_diff(old.split("\n"), new.split("\n"), n=1, lineterm=""))[2:]:
            if ln.startswith("@@"):
                if rows:
                    rows.append((" ", "…"))
                continue
            rows.append((ln[0], ln[1:] if len(ln) <= _CODE_WIDTH else ln[1:_CODE_WIDTH] + "…"))
        if rows and "\n" in old + new and len(rows) < len(old.split("\n")):
            rows.append((" ", "…"))
        if len(rows) > _CODE_LINES:
            rows = [*rows[:_CODE_LINES], (" ", f"… {len(rows) - _CODE_LINES} more lines")]
        out += rows
    out += [(" ", d["note"]) for d in c["details"] if d.get("note")]
    return out


# ---------------------------------------------------------------- the terminal


def _cut(lines: list, limit: int = LIMIT) -> list:
    return lines if len(lines) <= limit else [*lines[:limit], f"{len(lines) - limit} more"]


def terminal(doc: dict) -> str:
    r = Report(doc, _Plain)
    out = [f"Before: {label(doc['old'])}", f"After:  {label(doc['new'])}", ""]
    out += ["  " + x for x in [doc["headline"], *r.numbers()]]
    if doc["incomplete"]:
        out += ["", "Could not be read"]
        out += ["  " + x for x in _cut(r.unread())]
    if doc["broken"]:
        out += ["", "Broken by this change"]
        causes = r.causes()
        for text, some in causes[:LIMIT]:
            out.append("  " + text)
            out += ["    " + x for x in _cut(r.broken_lines(some), 20)]
        out += [f"  {len(causes) - LIMIT} more causes"] if len(causes) > LIMIT else []
    if doc["changes"]:
        out += ["", "What changed"]
        for c in doc["changes"][:LIMIT]:
            effect, details = r.effect(c), r.details(c)
            text = f"  {first(c['change']):<9} {r.subject(c)}"
            out.append(text + (f": {effect}" if effect else ""))
            if details:
                out.append(f"    {details}")
            out += [f"    {sign} {ln}".rstrip() for sign, ln in code_lines(c)]
        if len(doc["changes"]) > LIMIT:
            out.append(f"  {len(doc['changes']) - LIMIT} more")
    for key, title in (("alreadyBroken", "Already broken before"), ("fixed", "Fixed by this change")):
        if doc[key]:
            out += ["", title]
            out += ["  " + x for x in _cut([r.broken_one(b) for b in doc[key]], 20)]
    if r.findings(20):
        out += ["", "Health", *("  " + x for x in r.findings(20))]
    out += ["", "What this report checked"]
    out += ["  " + x for x in checked(r, doc)]
    return "\n".join(out) + "\n"


def checked(r: Report, doc: dict) -> list:
    out = (
        ["Reports read: " + r.some([r.k(x, "report") for x in doc["checked"]["reports"]], 20)]
        if doc["checked"]["reports"]
        else []
    )
    limit = max(20, r.least)
    out += ["Not checked: " + r.text(x) for x in _cut(doc["checked"]["notChecked"], limit)]
    return out + ["Note: " + r.text(x) for x in _cut(doc["notes"], limit)]


# ---------------------------------------------------------------- Markdown


def markdown(doc: dict) -> str:
    """The report in Markdown, without HTML. When it would be too long, code goes first, then the
    ends of its lists."""
    for limit, code in ((LIMIT, True), (LIMIT, False), (25, False), (10, False), (3, False)):
        text = _markdown(doc, limit, code)
        if len(text) < MARKDOWN_LIMIT:
            return text
    return text[:MARKDOWN_LIMIT] + "\n"


def _markdown(doc: dict, limit: int, code: bool) -> str:
    r = Report(doc, _Spans)
    head = f"## Impact of {r.n(label(doc['old']))} → {r.n(label(doc['new']))}: {doc['headline']}"
    out = [head, ""]
    if r.numbers():
        out += ["- " + x for x in r.numbers()] + [""]

    def section(title, lines, most=limit):
        if lines:
            out.extend([f"### {title}", "", *["- " + x for x in _cut(lines, most)], ""])

    section("Could not be read", r.unread())
    if doc["broken"]:
        out.extend(["### Broken by this change", ""])
        causes = r.causes()
        for text, some in causes[:limit]:
            out.extend([text, "", *["- " + x for x in _cut(r.broken_lines(some), limit)], ""])
        if len(causes) > limit:
            out.extend([f"{len(causes) - limit} more causes", ""])
    if doc["changes"]:
        out.extend(["### What changed", "", "| Change | What | Effect |", "|---|---|---|"])
        for c in doc["changes"][:limit]:
            effect, details = first(r.effect(c)), r.details(c)
            text = r.subject(c) + (f": {details}" if details else "")
            out.append(f"| {first(c['change'])} | {text} | {effect} |")
        if len(doc["changes"]) > limit:
            out.append(f"| | {len(doc['changes']) - limit} more | |")
        out.append("")
        if code:
            for c in doc["changes"][:limit]:
                rows = code_lines(c)
                if rows:
                    fence = "`" * max(
                        3, 1 + max((len(x) for _s, t in rows for x in re.findall(r"`+", t)), default=0)
                    )
                    out.extend([f"{first(r.subject(c))}:", "", f"{fence}diff"])
                    out.extend(f"{s} {t}".rstrip() for s, t in rows)
                    out.extend([fence, ""])
    section("Already broken before", [r.broken_one(b) for b in doc["alreadyBroken"]])
    section("Fixed by this change", [r.broken_one(b) for b in doc["fixed"]])
    section("Health and readiness", r.findings(limit), 2 * limit + 2)
    section("What this report checked", checked(r, doc), 60)
    return "\n".join(out).rstrip() + "\n"
