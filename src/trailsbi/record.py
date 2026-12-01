# SPDX-License-Identifier: Apache-2.0
"""Takes a run's snapshot, and keeps it with the saved runs."""

from __future__ import annotations

import os
from pathlib import Path

from . import history
from .ids import item_ids
from .project import Project, ProjectError, expand, resolve
from .snapshot import Selection, identify, snapshot


class Recorder:
    """Follows one run. A snapshot that was asked for has to work; a fault while only saving the
    run is told at the end and never stops the build."""

    def __init__(self, keep: bool, name: str | None = None, keep_document=False):
        self.name = name
        self.asked = keep_document  # it has to work
        self.root = self.no_place = self.fault = self.place = None
        self.off = history.why_off() if keep else ""
        try:
            self.root = history.folder() if keep else None
        except (history.HistoryError, OSError) as exc:
            self.no_place = exc
        self.doc = self.items = self.project = None
        self.notes = []

    @property
    def wanted(self) -> bool:
        return bool(self.asked or self.root) and self.fault is None

    def do(self, step, *args):
        if not self.wanted:
            return None
        try:
            return step(*args)
        except Exception as exc:
            if self.asked:
                raise
            self.fault = exc
            return None

    def start(self, project, targets: list, selection: Selection) -> None:
        """Before a selection leaves items out, so that what is built doesn't change an ID."""
        self.selection = selection
        self.do(self._start, project, targets)

    def _start(self, project, targets):
        self.items = item_ids(project)
        self.project = history_project(project, targets)
        self.place = project.root or Path(targets[0]).expanduser().resolve()

    def identify(self, models, reports) -> None:
        """Before a filter takes pages and visuals out, for the same reason."""
        self.notes = self.do(lambda: identify(self.items, models, reports)) or []

    def take(self, project, workspace, models, reports, every_report, graph, rules) -> None:
        self.doc = self.do(
            lambda: snapshot(
                project,
                workspace,
                self.items,
                models,
                reports,
                every_report,
                graph,
                rules,
                self.selection,
                self.notes,
            )
        )

    def save(self) -> None:
        """Saves the run and says so."""
        if self.off and self.name:
            print(f"\nThis run was not saved as {self.name}: {self.off}.")
        if not self.root and not self.no_place:
            return
        try:
            if self.no_place or self.fault:
                raise self.no_place or self.fault
            saved = history.save(self.root, self.project, self.doc, self.name, self._git())
        except Exception as exc:
            print(f"\nThis run could not be saved: {exc}")
            return
        print()
        if saved.first:
            print(
                f"TrailsBI saves a snapshot of each run, so you can compare with it later:\n  {self.root}\n"
                "It holds what is in the project's files. TrailsBI never reads imported data, but what\n"
                "someone typed into the project, such as a password, is in it. Nothing leaves this machine.\n"
                f"--no-save skips one run; {history.VARIABLE}=off turns it off."
            )
        if saved.new:
            name = f" ({saved.name})" if saved.name else ""
            part = "" if saved.complete else ", marked incomplete: some files could not be read"
            print(f"Saved run {saved.number}{name}{part}")
        elif saved.name:
            print(f"Nothing changed since run {saved.number}, so it is now also called {saved.name}")
        else:
            print(f"Nothing changed since run {saved.number}, so no new run was saved")
        if saved.taken:
            print(f"Run {saved.taken} is called {self.name} already, so this one is called {saved.name}.")

    def _git(self) -> tuple:
        try:
            return history.git_head(self.place)
        except Exception:  # nothing that is wrong in .git is worth losing the run for
            return "", ""


def history_project(project, targets: list) -> history.Project:
    """What the run belongs to. A report is the same project whether its folder, its .pbip file or
    the folder around it was given."""
    if isinstance(project, Project):
        own = project.report_dir or project.root
        return history.Project([str(own)], project.name, str(project.root))
    folders = _given(targets)
    return history.Project(folders, project.name, "; ".join(folders))


def _given(targets: list) -> list:
    return sorted({str(Path(t).expanduser().resolve()) for t in targets})


def stored_project(root: Path, targets: list) -> history.Project:
    """The project whose runs are meant; one that isn't there any more is found by where it was."""
    targets = expand([str(t) for t in targets])
    try:
        return history.stored(root, history_project(resolve(targets), targets))
    except ProjectError:
        found = _gone(history.projects(root), {history.same_path(p) for p in _given(targets)})
        if not found:
            raise
        return found


def _gone(known: list, want: set) -> history.Project | None:
    """The project that was there: all its paths have to be the same."""
    found = [p for p in known if set(map(history.same_path, p.paths)) == want]
    found = found or [p for p in known if len(p.paths) == 1 and want in _other_ways(p)]
    if len(found) > 1:
        raise history.HistoryError(
            "There are saved runs of several reports that were here. Give the one you mean:\n"
            + "\n".join(f"  {shown(p.paths[0])}" for p in found)
        )
    return found[0] if found else None


def _other_ways(project: history.Project) -> list:
    """Other paths a report could be given by: the folder around it, and its .pbip file."""
    folder = history.same_path(project.folder)
    return [{folder}, {os.path.join(folder, os.path.normcase(f"{project.name}.pbip"))}]


NO_RUNS = (
    "No saved runs of this project. Were they saved when its folder held more or fewer reports? "
    "Then give the path of the report, or of every folder, that they are of."
)


def shown(text: str) -> str:
    """Text from a file as the terminal can show it: nothing in it is a command to the terminal."""
    return "".join(c if c.isprintable() else "?" for c in text)
