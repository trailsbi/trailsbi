# SPDX-License-Identifier: Apache-2.0
"""Saved runs: a snapshot of each run, kept on this machine to compare with later.

Each project has a folder of its own in the history, named after a hash of where the project is:

    project.json       where it is, and the last number given to a run
    000014.json.gz     run 14's snapshot
    000014.json        what there is to say about it: its hash, when, names, Git commit, selection, counts

Nothing is written anywhere else, and nothing leaves the machine.
"""

from __future__ import annotations

import datetime as _dt
import errno
import gzip
import hashlib
import json
import os
import re
import secrets
import shutil
import sys
import time
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path

from .project import ITEM_SUFFIX
from .snapshot import to_text
from .utils import joined

try:
    import msvcrt
except ImportError:
    msvcrt = None
    import fcntl

VARIABLE = "TRAILSBI_HISTORY"
KEPT = 20  # unnamed runs of a project and selection, and as many incomplete ones
_OFF = {"off", "0", "false", "no", "n", "none", "disabled"}
_BUILD_SERVERS = ("CI", "TF_BUILD", "GITHUB_ACTIONS")
_NAME = re.compile(r"[A-Za-z0-9_.][A-Za-z0-9_.-]*", re.A)
_RESERVED = {"last", "all"}
_LOCK_WAIT = 10  # seconds
_NUMBER = re.compile(r"\d{1,9}", re.A)
_FOLDER = re.compile(r"[0-9a-f]{16}", re.A)


class HistoryError(Exception):
    """A name that can't be used, a run that isn't there, or a history that can't be used."""


@dataclass
class Project:
    """What runs belong to: one report with its model, or the folders of a workspace run."""

    paths: list  # what tells it from other projects
    name: str
    folder: str  # where it is, as the user knows it
    dir: Path | None = None  # its folder in the history


@dataclass
class Run:
    number: int
    when: _dt.datetime
    dir: Path
    names: list = field(default_factory=list)
    complete: bool = True
    objects: int = 0
    readiness: int | None = None
    selection: dict = field(default_factory=dict)
    commit: str = ""
    branch: str = ""
    version: str = ""
    digest: str = ""  # of what is in the snapshot
    hash: str = ""  # of the snapshot's file, to see whether it was changed afterwards

    @property
    def file(self) -> Path:
        return self.dir / f"{self.number:06d}.json.gz"

    @property
    def about(self) -> Path:
        return self.dir / f"{self.number:06d}.json"


@dataclass
class Saved:
    number: int
    new: bool  # False: it changes nothing, so the run with this number stands for it
    first: bool  # the first run saved on this machine
    complete: bool
    name: str = ""  # what it's called now, which is another name when the one asked for was taken
    taken: int = 0  # the run that has the name asked for


# ---------------------------------------------------------------- where


def why_off() -> str:
    """Why runs aren't saved on this machine, or ""."""
    given = os.environ.get(VARIABLE, "").strip()
    if given:
        return f"{VARIABLE}={given} turns saved runs off" if given.lower() in _OFF else ""
    for v in _BUILD_SERVERS:
        if os.environ.get(v, "").strip().lower() not in ("", *_OFF):
            return f"saved runs are off on a build server ({v} is set)"
    return ""


def folder() -> Path | None:
    """The history, or None when runs aren't saved on this machine."""
    if why_off():
        return None
    given = os.environ.get(VARIABLE, "").strip()
    if given:
        place = _home(given)
        if not place.is_absolute():
            raise HistoryError(
                f"{VARIABLE} is {given}, which is not a full path. Set it to a full path, or to off."
            )
        inside = next((p for p in place.parts if ITEM_SUFFIX.search(p)), None)
        if inside:
            raise HistoryError(f"{VARIABLE} is inside {inside}. Set it to a folder outside your project.")
        return place
    return app_folder() / "runs"


def app_folder() -> Path:
    """TrailsBI's own folder on this machine, which holds the runs and agents' feedback."""
    if sys.platform == "win32":
        return _place("LOCALAPPDATA", "~/AppData/Local") / "TrailsBI"
    if sys.platform == "darwin":
        return _home("~/Library/Application Support") / "TrailsBI"
    return _place("XDG_DATA_HOME", "~/.local/share") / "trailsbi"


def _place(variable: str, otherwise: str) -> Path:
    given = Path(os.environ.get(variable, "").strip())
    return given if given.is_absolute() else _home(otherwise)


def _home(text: str) -> Path:
    try:
        return Path(text).expanduser()
    except RuntimeError:
        raise HistoryError(
            f"there is no home folder to save runs in. Set {VARIABLE} to a folder, or to off."
        ) from None


def there() -> Path:
    """The history, for a command that can't do without it."""
    off = why_off()
    if off:
        raise HistoryError(f"{off[0].upper()}{off[1:]}. Set {VARIABLE} to a folder to save runs there.")
    try:
        root = folder()
    except HistoryError as exc:
        raise HistoryError(f"{str(exc)[0].upper()}{str(exc)[1:]}") from None
    if root.exists() and not root.is_dir():
        raise HistoryError(f"{root}, where runs are saved, is not a folder.")
    return root


def same_path(path) -> str:
    return os.path.normcase(str(path))


def _dir(root: Path, project: Project) -> Path:
    key = "\n".join(sorted(map(same_path, project.paths)))
    return root / hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()[:16]


def _make(path: Path) -> None:
    """A folder only the user can read (on Windows, the profile already is)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.mkdir(mode=0o700, exist_ok=True)


def _create(path: Path, data: bytes) -> None:
    """Writes a file that must not be there yet, and that only the user can read."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    with open(os.open(path, flags, 0o600), "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def _write(path: Path, data: bytes) -> None:
    """Writes a file whole or not at all."""
    part = path.with_name(f"{path.name}.{secrets.token_hex(4)}.part")
    _create(part, data)
    os.replace(part, path)


def _write_json(path: Path, value: dict) -> None:
    _write(path, json.dumps(value, ensure_ascii=False, indent=1).encode("utf-8", "backslashreplace"))


def _read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


# ---------------------------------------------------------------- one at a time


def _try_lock(fd: int) -> bool | None:
    """Whether the file is locked now, for as long as this process has it open; None where files
    can't be locked. The system lets go of it when a process stops, however it stops."""
    try:
        if msvcrt:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        busy = (errno.EACCES, errno.EAGAIN, getattr(errno, "EDEADLK", 0), getattr(errno, "EDEADLOCK", 0))
        return False if exc.errno in busy else None
    return True


@contextmanager
def _locked(root: Path):
    """Keeps other runs out while this one changes the history. Gives whether that worked."""
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(root / "lock", flags, 0o600)
    try:
        deadline = time.monotonic() + _LOCK_WAIT
        while (got := _try_lock(fd)) is False:
            if time.monotonic() > deadline:
                raise HistoryError(f"{root} is in use: another TrailsBI is saving or deleting runs.")
            time.sleep(0.02)
        try:
            yield bool(got)
        finally:
            if got and msvcrt:
                with suppress(OSError):
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    finally:
        os.close(fd)


# ---------------------------------------------------------------- names


def check_name(name: str) -> None:
    if re.fullmatch(r"\d+", name, re.A):
        raise HistoryError(
            f"{name} is a run number, and TrailsBI gives those itself. "
            f"Use a name, such as --run release-{name}."
        )
    if name.lower() in _RESERVED or not _NAME.fullmatch(name):
        raise HistoryError(
            f'"{name}" can\'t be the name of a run. Use letters, digits, ".", "_" and "-", '
            'not starting with "-", and not "last" or "all".'
        )


# ---------------------------------------------------------------- reading


def projects(root: Path | None = None) -> list:
    """Every project with saved runs, by where it is."""
    root = root or folder()
    out = []
    for about in sorted(root.glob("*/project.json")) if root and root.is_dir() else []:
        d = _read_json(about)
        if d.get("paths") and next(about.parent.glob("*.json.gz"), None):
            out.append(Project(d["paths"], d.get("name", ""), d.get("folder", ""), about.parent))
    return sorted(out, key=lambda p: (same_path(p.folder), p.paths))


def stored(root: Path, project: Project) -> Project:
    """The project with its folder in the history, whether or not that is there yet."""
    return Project(project.paths, project.name, project.folder, _dir(root, project))


def _files(project: Project) -> list:
    """What is said about each of the project's runs that has its snapshot, oldest first."""
    found = project.dir.glob("*.json") if project.dir and project.dir.is_dir() else []
    found = [f for f in found if _NUMBER.fullmatch(f.stem) and f.with_name(f.name + ".gz").is_file()]
    return sorted(found, key=lambda f: int(f.stem))


def runs(project: Project) -> list:
    """The project's runs, oldest first."""
    return [r for r in map(_run, _files(project)) if r]


def latest(project: Project) -> tuple:
    """(how many runs the project has, the latest one)"""
    found = _files(project)
    return len(found), _run(found[-1]) if found else None


_KEPT_OF_A_RUN = (
    *("names", "complete", "objects", "readiness", "selection"),
    *("commit", "branch", "version", "digest", "hash"),
)


def _run(about: Path) -> Run | None:
    d = _read_json(about)
    try:
        when = _dt.datetime.fromisoformat(d["when"])
        return Run(int(about.stem), when, about.parent, **{k: d[k] for k in _KEPT_OF_A_RUN})
    except (KeyError, TypeError, ValueError):  # one that another version made
        return None


def find(project: Project, ref: str) -> Run | None:
    """The run with this number or name."""
    for r in runs(project):
        if ref == str(r.number) or ref.lower() in (n.lower() for n in r.names):
            return r
    return None


def load(run: Run) -> dict:
    """A run's snapshot, if it's the one that was saved."""
    raw = run.file.read_bytes()
    if hashlib.sha256(raw).hexdigest() != run.hash:
        raise HistoryError(
            f"Run {run.number} was changed after it was saved: its hash doesn't match. It can't be used. "
            f'"trailsbi runs" with --delete {run.number} deletes it.'
        )
    return json.loads(gzip.decompress(raw))


# ---------------------------------------------------------------- saving


def selection_of(doc: dict) -> dict:
    """What was asked for. Like is compared with like: runs of one selection."""
    return {k: v for k, v in doc["selection"].items() if k != "leftOut"}


def same_selection(a: dict, b: dict) -> bool:
    """Whether two selections are one: names are matched in any order and letter case."""

    def plain(value):
        if isinstance(value, dict):
            return {k.lower(): plain(v) for k, v in value.items()}
        if isinstance(value, list):
            return sorted({str(x).lower() for x in value})
        return value

    return plain(a) == plain(b)


def digest_of(doc: dict) -> str:
    """What tells two snapshots of a project and selection apart: everything but the version of
    TrailsBI, and how the project and the selection were spelled."""
    content = {k: v for k, v in doc.items() if k not in ("generator", "project", "selection")}
    content["leftOut"] = doc["selection"].get("leftOut")
    return hashlib.sha256(to_text(content).encode("utf-8", "surrogatepass")).hexdigest()


def _about(run: Run) -> dict:
    return {"when": run.when.isoformat(), **{k: getattr(run, k) for k in _KEPT_OF_A_RUN}}


def save(root: Path, project: Project, doc: dict, name: str | None = None, git=("", "")) -> Saved:
    """Saves a run, unless nothing changed since the latest one with the same selection. A name
    then goes to that one."""
    if name is not None:
        check_name(name)
    digest, selection = digest_of(doc), selection_of(doc)
    packed = gzip.compress(to_text(doc).encode("utf-8", "backslashreplace"), mtime=0)
    _make(root)
    project = stored(root, project)
    with _locked(root):
        first = next(root.glob("*/*.json.gz"), None) is None
        _make(project.dir)
        before = runs(project)
        like = [r for r in before if same_selection(r.selection, selection)]
        new = not like or like[-1].digest != digest
        found = None if new else like[-1]
        given, taken = _free_name(name, before, found) if name else ("", 0)
        if new:
            found = Run(
                0,
                _dt.datetime.now(_dt.timezone.utc),
                project.dir,
                [given] if given else [],
                not doc["unread"],
                len(doc["objects"]),
                (doc["readiness"] or {}).get("score"),
                selection,
                git[0],
                git[1],
                doc["generator"].get("version", ""),
                digest,
                hashlib.sha256(packed).hexdigest(),
            )
            _add(project, found, packed)
        elif given and given not in found.names:
            found.names = [*found.names, given]
            _write_json(found.about, _about(found))
        _prune(project, selection)
    return Saved(found.number, new, first, found.complete, given, taken)


def _free_name(name: str, others: list, found: Run | None) -> tuple:
    """(the name, or name-1, name-2 and so on when another run has it, the run that has it). `found`
    is the run that will have the name, when it's an earlier one."""
    of = {n.lower(): r for r in others for n in r.names}
    n, out = 0, name
    while out.lower() in of and of[out.lower()] is not found:
        n += 1
        out = f"{name}-{n}"
    return out, of[name.lower()].number if n else 0


def _add(project: Project, run: Run, packed: bytes) -> None:
    """Writes a new run. A number is never given twice: not even when two runs save at the same
    moment where files can't be locked."""
    number = _next_number(project)
    while True:
        run.number = number
        about = {"paths": project.paths, "name": project.name, "folder": project.folder, "last": number}
        _write_json(project.dir / "project.json", about)
        try:
            _create(run.file, packed)
            break
        except FileExistsError:
            number += 1
    _write_json(run.about, _about(run))


def _prune(project: Project, selection: dict) -> None:
    unnamed = [r for r in runs(project) if same_selection(r.selection, selection) and not r.names]
    for complete in (True, False):
        for r in [r for r in unnamed if r.complete is complete][:-KEPT]:
            with suppress(OSError):  # the new run is saved, and the next one tries again
                _remove(r)


def _next_number(project: Project) -> int:
    used = [int(m[1]) for f in project.dir.iterdir() if (m := re.match(r"(\d{1,9})\.json", f.name, re.A))]
    return max([*used, _read_json(project.dir / "project.json").get("last") or 0]) + 1


# ---------------------------------------------------------------- deleting


def _remove(run: Run) -> None:
    """The snapshot goes first: while it's there, the run is listed and can be deleted again."""
    run.file.unlink()
    run.about.unlink()


def delete(project: Project, ref: str) -> Run | None:
    """Deletes the run with this number or name."""
    if not project.dir.is_dir():
        return None
    with _locked(project.dir.parent):
        run = find(project, ref)
        if run:
            _remove(run)
        return run


def delete_all(project: Project) -> int:
    """Deletes a project's folder in the history; returns how many runs were in it."""
    if not project.dir.is_dir():
        return 0
    with _locked(project.dir.parent):
        return _delete_folder(project.dir)


def delete_everything(root: Path) -> int:
    if not root.is_dir():
        return 0
    with _locked(root):
        return sum(_delete_folder(d) for d in root.iterdir() if _FOLDER.fullmatch(d.name))


def _delete_folder(dir: Path) -> int:
    n = len(list(dir.glob("*.json.gz")))
    shutil.rmtree(dir)
    return n


# ---------------------------------------------------------------- Git

_REF = re.compile(r"refs/[^\x00-\x20\x7f~^:?*\[\\]+")


def git_head(start: Path | None) -> tuple:
    """(commit, branch) of the Git folder `start` is in, read from its files; "" for what isn't known.

    They are files somebody else may have made, so nothing is followed that leads to another machine."""
    for d in (start, *start.parents) if start else ():
        place = d / ".git"
        if not place.exists():
            continue
        if place.is_file():  # a worktree or submodule
            place = joined(d, (_git_file(place) or "").partition("gitdir:")[2].strip())
        head = _git_file(place / "HEAD") if place else None
        if not head or _is_commit(head):
            return head or "", ""
        ref = head.partition("ref:")[2].strip()
        if not _REF.fullmatch(ref) or ".." in ref:
            break
        return _commit_of(place, ref), ref.partition("refs/heads/")[2]
    return "", ""


def _git_file(f: Path) -> str | None:
    """The text of an ordinary file of Git's."""
    return f.read_text(encoding="utf-8").strip() if f.is_file() else None


def _is_commit(text: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", text))


def _commit_of(place: Path, ref: str) -> str:
    places = [place]
    common = joined(place, _git_file(place / "commondir"))
    if common:
        places.append(common)
    for p in places:
        text = _git_file(p / ref)
        if text is not None:
            return text if _is_commit(text) else ""
        for line in (_git_file(p / "packed-refs") or "").splitlines():
            commit, _, name = line.partition(" ")
            if name.strip() == ref and _is_commit(commit):
                return commit
    return ""
