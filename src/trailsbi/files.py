# SPDX-License-Identifier: Apache-2.0
"""The files of a report or semantic model, as the snapshot and the scan read them."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

from .embed import is_embedded_tmdl, is_trailsbi_visual
from .utils import is_link

JSON_FILES = {".json", ".pbir", ".pbism", ".bim", ".platform", ".pbidataset"}
# Power BI's imported data and personal settings, and Git's own files.
_SKIPPED = {".pbi", ".git"}
_OURS = re.compile(
    rb'\A\s*\{\s*"format":\s*"trailsbi-|\A## (?:Impact of|Scan of) '
    rb"|(?:Trails for Power BI|TrailsBI (?:Lineage|Diff|Scan))</title>"
)


def item_files(folder: Path) -> list:
    """The files in an item's folder. Links aren't followed: what they lead to isn't in the project."""
    out = []
    for here, dirs, names in os.walk(folder):
        dirs[:] = [
            d for d in dirs if d not in _SKIPPED and not is_link(Path(here, d)) and not is_trailsbi_visual(d)
        ]
        files = (Path(here, n) for n in names if not n.lower().endswith(".abf"))
        out += [f for f in files if not is_link(f) and f.is_file()]
    return sorted(out, key=lambda f: f.as_posix())


def is_ours(raw: bytes) -> bool:
    """Whether TrailsBI made the file: a snapshot or report, or the table --embed adds."""
    start = raw[:4000]
    return bool(_OURS.search(start)) or (b"TrailsBI" in start and is_embedded_tmdl(as_text(raw) or ""))


def as_text(raw: bytes) -> str | None:
    """A file's text, with its lines ending in one way, or None when it isn't text."""
    if b"\0" in raw:
        return None
    try:
        return raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeDecodeError:
        return None


def is_json(f: Path) -> bool:
    return f.suffix.lower() in JSON_FILES or f.name == ".platform"


def read(f: Path, raw: bytes) -> tuple:
    """(what the file holds, whether it could be read): JSON, or its text, or a fingerprint when it's
    neither. JSON that is broken is kept as text."""
    text = as_text(raw)
    if text is None:
        return {"fingerprint": fingerprint(raw)}, not is_json(f)
    if "CustomVisuals" in f.parts:  # the code of a visual somebody else made
        return {"fingerprint": fingerprint(text.encode("utf-8"))}, True
    if not is_json(f):
        return text, True
    try:
        found = json.loads(text)
    except (ValueError, RecursionError):
        return text, False
    return (text, False) if _too_deep(found) else (found, True)


def _too_deep(value, limit: int = 1000) -> bool:
    """Whether JSON is nested deeper than Python reads it everywhere: Python 3.14 on Linux reads
    far deeper, and what TrailsBI keeps of a file is the same on every Python."""
    todo = [(value, 1)]
    while todo:
        v, depth = todo.pop()
        if isinstance(v, (dict, list)):
            if depth > limit:
                return True
            todo += [(x, depth + 1) for x in (v.values() if isinstance(v, dict) else v)]
    return False


def fingerprint(raw: bytes) -> str:
    """A short code that changes when a file does."""
    return hashlib.sha256(raw).hexdigest()[:16]
