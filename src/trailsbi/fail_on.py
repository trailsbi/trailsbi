# SPDX-License-Identifier: Apache-2.0
"""``--fail-on``: conditions that end ``trailsbi diff`` with exit code 3, so a build can fail.

A condition is a word, or a word and a limit after a colon (``warning:10``), because ``<`` and ``>``
would be taken by the shell. ``parse`` reads them before anything else is, and ``check`` says which
were met. docs/build-servers.md is the reference.
"""

from __future__ import annotations

from dataclasses import dataclass

from .ai_readiness import AI_RULES
from .bpa import BPA_RULES
from .health import LINEAGE_RULES
from .history import same_selection, selection_of

FAILED = 3  # done and everything was written, but a condition was met

_SEVERITIES = ("info", "warning", "error")  # mildest first
_NOW = {*_SEVERITIES, "broken", "readiness"}
_CHANGE = {"new-broken", "readiness-drop", *(f"new-{s}" for s in _SEVERITIES)}
_NO_LIMIT = {"broken", "new-broken"}
_LIMIT_NEEDED = {"readiness"}
WORDS = (
    "error, warning, info, broken, readiness:N, new-broken, new-error, new-warning, new-info, "
    "readiness-drop, or a rule's ID"
)


class FailOnError(ValueError):
    """A condition that isn't one."""


@dataclass(frozen=True)
class Condition:
    word: str  # a word above, or a rule's ID
    limit: int | None
    text: str  # as it was given

    @property
    def rule(self) -> bool:
        return self.word not in _NOW | _CHANGE


def rules() -> set:
    """The IDs of every Health and AI Readiness rule."""
    return {r[0] for r in (*BPA_RULES, *AI_RULES)} | set(LINEAGE_RULES)


def parse(values: list | None) -> list:
    """The conditions of every --fail-on, each repeatable or comma-separated, in the order given."""
    known = rules()
    out = []
    for value in values or []:
        for text in (t.strip() for t in value.split(",")):
            if not text:
                continue
            word, colon, limit = text.partition(":")
            word = word.strip().lower()
            if word not in _NOW | _CHANGE:
                if word.upper() not in known:
                    raise FailOnError(f'--fail-on: "{text}" is no condition. Give {WORDS}.')
                word = word.upper()
            out.append(Condition(word, _limit(word, text, colon, limit.strip()), text))
    return out


def _limit(word: str, text: str, colon: str, limit: str) -> int | None:
    if word in _NO_LIMIT and colon:
        raise FailOnError(f'--fail-on: {word} takes no number ("{text}").')
    if not colon:
        if word in _LIMIT_NEEDED:
            raise FailOnError(
                "--fail-on: readiness needs the lowest score that passes, such as readiness:75."
            )
        return None
    if not limit.isdigit():
        raise FailOnError(f'--fail-on: "{text}" needs a whole number after the colon, such as {word}:5.')
    n = int(limit)
    if word == "readiness" and n > 100:
        raise FailOnError(f'--fail-on: readiness is a score out of 100 ("{text}").')
    return n


def check(conditions: list, old: dict | None, new: dict, doc: dict | None) -> tuple:
    """(what was met, notes) for the conditions, as lines to print.

    `old` and `new` are the snapshots and `doc` the impact. Without `old`, nothing changed, and only
    the conditions on the new version are checked.
    """
    met, notes = [], []
    for c in conditions:
        if c.word in _CHANGE:
            why = _change(c, old, new, doc) if doc else None
        else:
            why = _now(c, new, doc, notes)
        if why:
            met.append(f"--fail-on {c.text}: {why}")
    return met, notes


# ---------------------------------------------------------------- on the new version


def _more(n: int, limit: int | None) -> bool:
    return n > (limit or 0)


def _than(limit: int | None) -> str:
    return f", more than {limit}" if limit else ""


def _unread(new: dict, doc: dict | None) -> int:
    return len(doc["incomplete"]) if doc else len(new["unread"])


def _files(n: int) -> str:
    return "1 file couldn't be read" if n == 1 else f"{n} files couldn't be read"


def _now(c: Condition, new: dict, doc: dict | None, notes: list) -> str | None:
    if c.word == "broken":
        unread = _unread(new, doc)
        if unread:
            return f"{_files(unread)}."
        n = len(new["broken"])
        return f"{n} {'reference is' if n == 1 else 'references are'} broken." if n else None
    if c.word == "readiness":
        score = (new["readiness"] or {}).get("score")
        if score is None:
            notes.append(
                f"--fail-on {c.text}: there is no structural readiness score, because no AI Readiness "
                "rule was checked, so it doesn't fail."
            )
            return None
        return f"structural readiness is {score}." if score < c.limit else None
    severity = {r["id"]: r["severity"] for r in new["rules"]}
    if c.rule:
        n = sum(f["rule"] == c.word for f in new["findings"])
        return f"{_findings(n)} of {c.word}{_than(c.limit)}." if _more(n, c.limit) else None
    worse = _SEVERITIES[_SEVERITIES.index(c.word) :]
    n = sum(f["area"] == "health" and severity.get(f["rule"]) in worse for f in new["findings"])
    if not _more(n, c.limit):
        return None
    return f"{_findings(n, 'Health ')} at {c.word} or worse{_than(c.limit)}."


def _findings(n: int, area: str = "") -> str:
    return f"{n} {area}finding" if n == 1 else f"{n} {area}findings"


# ---------------------------------------------------------------- on the change


def _change(c: Condition, old: dict, new: dict, doc: dict) -> str | None:
    if doc["incomplete"]:
        return f"{_files(len(doc['incomplete']))}, so it counts as met."
    if c.word == "new-broken":
        return f"{doc['headline']}." if doc["broken"] else None  # the headline counts what breaks
    if not same_selection(selection_of(old), selection_of(new)):
        return "the two sides are of different selections, so they weren't compared, and it counts as met."
    if c.word == "readiness-drop":
        a, b = doc["readiness"]["old"], doc["readiness"]["new"]
        if a is None or b is None:
            return None
        return f"structural readiness fell from {a} to {b}." if a - b > (c.limit or 0) else None
    worse = _SEVERITIES[_SEVERITIES.index(c.word[len("new-") :]) :]
    n = sum(f["area"] == "health" and f["severity"] in worse for f in doc["findings"]["new"])
    if not _more(n, c.limit):
        return None
    return f"this change brings {_findings(n, 'new Health ')} at {c.word[4:]} or worse{_than(c.limit)}."
