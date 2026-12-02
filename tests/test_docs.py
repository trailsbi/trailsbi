# SPDX-License-Identifier: Apache-2.0
"""The docs (docs/*.md): the commands in them work, and every option of every command is described."""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path

import pytest

from trailsbi import cli, diff_command, runs_command, scan_command

DOCS = Path(__file__).parents[1] / "docs"
PARSERS = {
    "": cli.build_parser,
    "diff": diff_command.build_parser,
    "scan": scan_command.build_parser,
    "runs": runs_command.build_parser,
}
FILES = sorted(DOCS.glob("*.md"))


def commands(text: str) -> list:
    """The commands in a file's code blocks: a line that starts with trailsbi, without what is said
    about it after two spaces."""
    found = []
    for lang, block in re.findall(r"^ *```(\w*)\n(.*?)^ *```", text, re.M | re.S):
        if lang != "text":
            found += [re.split(r" {2,}", ln.strip())[0] for ln in block.splitlines()]
    return [re.sub(r"^- run: ", "", c) for c in found if re.match(r"(- run: )?trailsbi( |$)", c)]


@pytest.mark.parametrize("file", FILES, ids=lambda f: f.name)
def test_the_commands_in_the_docs_exist(file):
    for command in commands(file.read_text(encoding="utf-8")):
        args = shlex.split(command.replace("\\", "/"))[1:]
        name = args[0] if args and args[0] in PARSERS else ""
        parser = PARSERS[name]()
        _known, unknown = parser.parse_known_args(args[1:] if name else args)
        assert not unknown, f"{file.name}: {command}"


@pytest.mark.parametrize("name", list(PARSERS))
def test_every_option_is_in_commands_md(name):
    text = (DOCS / "commands.md").read_text(encoding="utf-8")
    part = text.split(f"## trailsbi {name}".rstrip() + "\n", 1)[1].split("\n## ", 1)[0]
    for action in PARSERS[name]()._actions:
        option = next((o for o in action.option_strings if o.startswith("--")), None)
        short = next((o for o in action.option_strings if not o.startswith("--")), None)
        if option and option != "--help" or option == "--help" and not name:
            assert f"`{option}" in part or f"`{short}`" in part, f"trailsbi {name}: {option}"


def test_nav_json_lists_every_file():
    nav = json.loads((DOCS / "nav.json").read_text(encoding="utf-8"))
    listed = [p["file"] for s in nav["sections"] for p in s["pages"] if "file" in p]
    assert sorted(listed) == [f.name for f in FILES] and len(set(listed)) == len(listed)
