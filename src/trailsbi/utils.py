# SPDX-License-Identifier: Apache-2.0
"""Small helpers shared by every module: warnings, file reading and value coercion."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

WARNINGS = []
UNREAD = []  # (file, warning) for each file that could not be read


def warn(msg: str) -> None:
    WARNINGS.append(msg)
    print(f"  ! {msg}", file=sys.stderr)


def warn_unread(path, msg: str) -> None:
    UNREAD.append((Path(path), msg))
    warn(msg)


_REPARSE_LINKS = {0xA0000003, 0xA000000C}  # Windows junctions and symbolic links


def is_link(path) -> bool:
    try:
        at = os.lstat(path)
    except (OSError, ValueError):
        return False
    return os.path.islink(path) or getattr(at, "st_reparse_tag", 0) in _REPARSE_LINKS


def elsewhere(base: Path, text) -> bool:
    """Whether a path that a file holds leads to another machine. Windows signs the user in there as
    soon as anything looks at such a path, so it must not be touched."""
    if not isinstance(text, str) or not re.match(r"[\\/]{2}", text):
        return False
    anchor = Path(text).anchor.replace("\\", "/").lower()
    # what the project itself is on is all right
    same = anchor.startswith("//") and anchor == base.anchor.replace("\\", "/").lower()
    return not same or anchor.startswith(("//?/", "//./"))


def joined(base: Path, text) -> Path | None:
    """`text`, a path that a file in `base` holds, or None when there is nothing to look at there."""
    if not isinstance(text, str) or not text or "\0" in text or elsewhere(base, text):
        return None
    return base / text


def decoded(raw: bytes) -> str:
    """A file's text, with its lines ending in one way."""
    return raw.decode("utf-8-sig", "replace").replace("\r\n", "\n").replace("\r", "\n")


def read_text(path) -> str:
    return decoded(Path(path).read_bytes())


def read_json(path):
    try:
        return json.loads(read_text(path))
    except (OSError, ValueError, RecursionError) as exc:
        warn_unread(path, f"Could not parse {path}: {exc}")
        return None


def loads_maybe(value):
    """Legacy report.json nests JSON documents inside strings."""
    if isinstance(value, (dict, list)):
        return value
    if not isinstance(value, str) or not value:
        return None
    try:
        return json.loads(value)
    except (ValueError, RecursionError):
        return None


def as_text(value):
    """model.bim stores long expressions as a string or a list of lines."""
    if value is None:
        return None
    if isinstance(value, list):
        return "\n".join(str(v) for v in value)
    return str(value)


def plain_text(value) -> str:
    """Text or a number as text, and "" for anything else a file may hold in its place."""
    if isinstance(value, str):
        return value
    return str(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else ""


def truthy(value) -> bool:
    return value is True or str(value).strip().lower() == "true"


def unquote(name: str) -> str:
    name = (name or "").strip()
    if len(name) >= 2 and name[0] == "'" and name[-1] == "'":
        return name[1:-1].replace("''", "'")
    return name


def is_auto_table(name: str) -> bool:
    """Auto date/time tables Power BI adds for each date column."""
    return name.startswith(("LocalDateTable_", "DateTableTemplate_"))
