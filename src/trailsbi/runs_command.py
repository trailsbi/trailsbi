# SPDX-License-Identifier: Apache-2.0
"""``trailsbi runs``: lists and deletes the saved runs."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from . import history
from .record import NO_RUNS, shown, stored_project


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="trailsbi runs", description="Lists the runs TrailsBI saved on this machine, or deletes them."
    )
    ap.add_argument("project", nargs="*", help="the project, as you give it to trailsbi (default: here)")
    ap.add_argument("--all", action="store_true", help="list every project with saved runs")
    ap.add_argument(
        "--delete",
        metavar="RUN",
        help='delete the run with this number or name, or "all" of the project\'s runs (with --all, '
        "the runs of every project)",
    )
    return ap


def runs_command(argv: list) -> int:
    args = build_parser().parse_args(argv)
    root = history.there()
    if args.all:
        if args.project:
            raise history.HistoryError("--all means every project. Give --all or a project, not both.")
        return _every_project(root, args.delete)
    project = stored_project(root, args.project or ["."])
    if args.delete == "all":
        return _say_deleted(history.delete_all(project))
    if args.delete is not None:
        run = history.delete(project, args.delete)
        if not run:
            raise history.HistoryError(f'No saved run called "{args.delete}".')
        print(f"Deleted run {run.number}" + (f" ({', '.join(run.names)})" if run.names else ""))
    elif not _list(project):
        print(NO_RUNS)
    return 0


def _every_project(root: Path, delete) -> int:
    if delete not in (None, "all"):
        raise history.HistoryError("With --all, --delete takes only all: it deletes every project's runs.")
    if delete:
        return _say_deleted(history.delete_everything(root))
    found = history.projects(root)
    if not found:
        print("No saved runs.")
    folders = Counter(p.folder for p in found)
    for p in found:
        n, last = history.latest(p)
        name = f" ({p.name})" if folders[p.folder] > 1 else ""
        when = f", the latest on {_when(last)}" if last else ""
        print(f"{shown(p.folder + name)}\n  {_count(n)}{when}")
    return 0


def _count(n: int) -> str:
    return f"{n} run" + ("" if n == 1 else "s")


def _say_deleted(n: int) -> int:
    print(f"Deleted {_count(n)}")
    return 0


def _when(run: history.Run) -> str:
    return f"{run.when.astimezone():%d %b %Y %H:%M}"


def _asked_for(selection: dict) -> str:
    out = []
    for key, flag in (("workspaces", "--workspace"), ("models", "--model"), ("reports", "--report")):
        out += [f"{flag} {name}" for name in selection.get(key) or []]
    if selection.get("withReports"):
        out.append("--with-reports")
    if selection.get("filter"):
        out.append("--filter")
    return " ".join(out)


def _list(project: history.Project) -> bool:
    rows = []
    for r in reversed(history.runs(project)):
        notes = [x for x in (_asked_for(r.selection), "" if r.complete else "incomplete") if x]
        ready = "" if r.readiness is None else f"{r.readiness}%"
        cells = (str(r.number), _when(r), ", ".join(r.names), str(r.objects), ready, ", ".join(notes))
        rows.append([shown(x) for x in cells])
    if not rows:
        return False
    head = ("#", "When", "Name", "Objects", "Readiness", "")
    width = [max(len(row[i]) for row in (head, *rows)) for i in range(len(head))]
    for row in (head, *rows):
        cells = [x.rjust(w) if i in (0, 3, 4) else x.ljust(w) for i, (x, w) in enumerate(zip(row, width))]
        print("  ".join(cells).rstrip())
    return True
