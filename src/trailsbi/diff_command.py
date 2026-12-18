# SPDX-License-Identifier: Apache-2.0
"""``trailsbi diff OLD NEW``: reads the two sides, compares them, prints the impact and writes it."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

from . import fail_on, history, outputs
from .impact import impact
from .impact_page import page
from .impact_text import markdown, terminal
from .record import NO_RUNS, stored_project
from .snapshot import to_text

_RUN = "run:"


class DiffError(Exception):
    """A side that can't be read, or a file that can't be written."""


@dataclass
class Read:
    doc: dict
    label: dict


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="trailsbi diff",
        description="Shows what changed between two versions of a project, what breaks, what may show "
        "different numbers and what was already broken. Old first, then new. Each is a project or "
        "folder, or a saved run: run:12, run:name or run:last. With one, it is the new version and is "
        "compared with the last run that differs; with one run, that is the old version.",
    )
    ap.add_argument("sides", nargs="*", metavar="OLD NEW", help="what to compare (default: the project here)")
    outputs.add_flags(ap, "TrailsBI Diff - <project> - <date time>.html")
    ap.add_argument(
        "--project",
        action="append",
        metavar="PATH",
        help="the project saved runs belong to (default: the other side when it's a path, else the one here)",
    )
    ap.add_argument(
        "--fail-on",
        action="append",
        metavar="CONDITION",
        help=f"ends with exit code 3 when this is met, to fail a build: {fail_on.WORDS}. A number after a "
        "colon is a limit (warning:10). Repeat it, or separate conditions with commas",
    )
    return ap


def diff_command(argv: list, read) -> int:
    """`read(targets, selection)` reads a project and returns its snapshot."""
    ap = build_parser()
    args = ap.parse_args(argv)
    if len(args.sides) > 2:
        ap.error("diff compares two versions: OLD and NEW.")
    try:
        conditions = fail_on.parse(args.fail_on)
    except fail_on.FailOnError as exc:
        ap.error(str(exc))
    kinds = outputs.formats(args) or ["html"]
    outputs.places(args, kinds, "Diff", "x")  # says what is wrong with -o before anything is read
    old, new, same = _sides(args, read)
    if old is None:  # nothing to compare with that differs
        print(same)
        return _failed(conditions, None, new.doc, None)
    doc = impact(old.doc, new.doc, old.label, new.label)
    print(terminal(doc), end="")
    files = outputs.places(args, kinds, "Diff", outputs.file_name(doc["project"]))
    texts = {"html": lambda: page(doc), "md": lambda: markdown(doc), "json": lambda: to_text(doc)}
    outputs.write(files, texts, args.open)
    return _failed(conditions, old.doc, new.doc, doc)


def _failed(conditions: list, old, new, doc) -> int:
    """Prints the --fail-on conditions that were met, and returns the exit code."""
    met, notes = fail_on.check(conditions, old, new, doc)
    if notes or met:
        print("", *notes, *met, sep="\n", file=sys.stderr)
    return fail_on.FAILED if met else 0


# ---------------------------------------------------------------- what it compares


def _sides(args, read) -> tuple:
    sides = list(args.sides)
    if len(sides) == 2:
        old, new = sides
        a = _document(old, args, new)
        b = _document(new, args, old)
        if a and b:
            return a, b, None
        # a project is read the way the run it's compared with was
        a = a or _project([old], read, b.doc["selection"] if b else None)
        b = b or _project([new], read, a.doc["selection"])
        return a, b, None
    if sides and sides[0].startswith(_RUN):
        a = _document(sides[0], args, None)
        return a, _project(args.project or ["."], read, a.doc["selection"]), None
    if sides:
        b = _project(sides, read, None)
        where = args.project or sides
    else:
        where = args.project or ["."]
        b = _project(where, read, None)
    return _last(where, b)


def _document(side: str, args, other) -> Read | None:
    """A side that is a saved run."""
    if not side.startswith(_RUN):
        return None
    path = other and not other.startswith(_RUN)
    return _run(side[len(_RUN) :], args.project or ([other] if path else ["."]))


def _project(targets: list, read, selection) -> Read:
    doc, name = read(targets, selection)
    return Read(doc, {"kind": "folder", "label": name})


def _check_version(doc, name):
    major = str(doc.get("schemaVersion", "")).partition(".")[0]
    if major != "1":
        raise DiffError(
            f"{name} was made by a newer version of TrailsBI. Update TrailsBI to compare with it."
        )


def _history(where: list) -> history.Project:
    try:
        root = history.there()
    except history.HistoryError as exc:
        raise DiffError(f"{exc} Or give two folders.") from None
    return stored_project(root, where)


def _of(run: history.Run) -> Read:
    doc = history.load(run)
    _check_version(doc, f"Run {run.number}")
    when = f"{run.when.astimezone():%d %b %Y %H:%M}"
    return Read(
        doc,
        {"kind": "run", "label": f"run {run.number}", "number": run.number, "names": run.names, "when": when},
    )


def _run(ref: str, where: list) -> Read:
    project = _history(where)
    some = history.runs(project)
    if ref.lower() != "last":
        found = history.find(project, ref)
        if not found:
            raise DiffError(f'No saved run called "{ref}".' if some else NO_RUNS)
        return _of(found)
    whole = [r for r in some if r.complete]
    if not whole:
        raise DiffError(_none(some))
    return _of(whole[-1])


def _none(some: list) -> str:
    """Why there is no run to compare with."""
    if not some:
        return (
            "No saved run to compare with. Run trailsbi on the project before you edit it, or give two "
            f"folders.\n{NO_RUNS}"
        )
    return (
        "The saved runs are all incomplete: some files could not be read. Give one by its number "
        '(run:12, "trailsbi runs" lists them), or give two folders.'
    )


def _last(where: list, new: Read) -> tuple:
    """(OLD, NEW, None): the latest complete run with the same selection that differs from NEW.

    (None, NEW, why) when there is none that differs."""
    everything = history.runs(_history(where))
    selection, digest = history.selection_of(new.doc), history.digest_of(new.doc)
    like = [r for r in everything if history.same_selection(r.selection, selection)]
    whole = [r for r in like if r.complete]
    for r in reversed(whole):
        if r.digest != digest:
            return _of(r), new, None
    if whole:
        return (
            None,
            new,
            f"Nothing changed since run {whole[-1].number}, and there is no earlier run that differs.",
        )
    if everything and not like:
        raise DiffError(
            'No saved run of this selection. Others can be given by number: "trailsbi runs" lists them.'
        )
    raise DiffError(_none(like))
