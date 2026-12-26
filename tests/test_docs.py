# SPDX-License-Identifier: Apache-2.0
"""The docs (docs/*.md): the commands in them work, and every option of every command is described."""

from __future__ import annotations

import ast
import inspect
import json
import re
import shlex
from pathlib import Path

import pytest

import trailsbi
from trailsbi import cli, diff_command, fabric, mcp_server, runs_command, scan_command

DOCS = Path(__file__).parents[1] / "docs"
PARSERS = {
    "": cli.build_parser,
    "lineage": lambda: cli.build_parser("trailsbi lineage"),
    "diff": diff_command.build_parser,
    "scan": scan_command.build_parser,
    "runs": runs_command.build_parser,
    "mcp": mcp_server.build_parser,
}
FILES = sorted(DOCS.glob("*.md"))
README = DOCS.parent / "README.md"
COMPONENTS = ("lineage", "diff", "scan", "runs", "mcp")


def commands(text: str) -> list:
    """The commands in a file's code blocks: a line that starts with trailsbi, without what is said
    about it after two spaces."""
    found = []
    for lang, block in re.findall(r"^ *```(\w*)\n(.*?)^ *```", text, re.M | re.S):
        if lang != "text":
            found += [re.split(r" {2,}", ln.strip())[0] for ln in block.splitlines()]
    return [re.sub(r"^- run: ", "", c) for c in found if re.match(r"(- run: )?trailsbi( |$)", c)]


@pytest.mark.parametrize("file", [*FILES, README], ids=lambda f: f.name)
def test_the_commands_in_the_docs_exist(file):
    for command in commands(file.read_text(encoding="utf-8")):
        args = shlex.split(command.replace("\\", "/"))[1:]
        name = args[0] if args and args[0] in PARSERS else ""
        parser = PARSERS[name]()
        _known, unknown = parser.parse_known_args(args[1:] if name else args)
        assert not unknown, f"{file.name}: {command}"


@pytest.mark.parametrize("name", COMPONENTS)
def test_every_option_is_in_commands_md(name):
    text = (DOCS / "commands.md").read_text(encoding="utf-8")
    part = text.split(f"## trailsbi {name}\n", 1)[1].split("\n## ", 1)[0]
    for action in PARSERS[name]()._actions:
        option = next((o for o in action.option_strings if o.startswith("--")), None)
        short = next((o for o in action.option_strings if not o.startswith("--")), None)
        if option and option != "--help" or option == "--help" and name == "lineage":
            assert f"`{option}" in part or f"`{short}`" in part, f"trailsbi {name}: {option}"


def test_nav_json_lists_every_file():
    nav = json.loads((DOCS / "nav.json").read_text(encoding="utf-8"))
    listed = [p["file"] for s in nav["sections"] for p in s["pages"] if "file" in p]
    assert sorted(listed) == [f.name for f in FILES] and len(set(listed)) == len(listed)


def test_examples_name_a_command():
    """Examples use "trailsbi lineage"; one line in commands.md shows that "trailsbi PATH" still works."""
    bare = []
    for file in [*FILES, README]:
        for command in commands(file.read_text(encoding="utf-8")):
            args = shlex.split(command.replace("\\", "/"))[1:]
            if not args or args[0] not in COMPONENTS:
                bare.append((file.name, command))
    assert bare == [("commands.md", r'trailsbi "D:\Reports\Sales"')]


def test_menu_groups_by_component():
    nav = json.loads((DOCS / "nav.json").read_text(encoding="utf-8"))
    names = [s["name"] for s in nav["sections"]]
    assert names == ["Get started", "Scan", "Lineage", "Diff", "Reference", "Help"]
    files = {s["name"]: [p["file"] for p in s["pages"] if "file" in p] for s in nav["sections"]}
    assert files["Lineage"] == ["workspaces.md", "cleanup.md", "embed.md", "saved-runs.md"]
    # The docs home shows Lineage's six views as cards (the user, 9 Dec 2026); the guides stay in the menu.
    lineage = next(s for s in nav["sections"] if s["name"] == "Lineage")["pages"]
    views = [p["url"] for p in lineage if "url" in p]
    assert views == [
        f"/lineage/{v}/" for v in ("graph", "workspace", "model", "reports", "health", "ai-readiness")
    ]
    assert all(p.get("art") for p in lineage if "url" in p)
    assert not any(p.get("art") for p in lineage if "file" in p)
    assert files["Diff"] == ["impact.md", "build-servers.md"]
    assert files["Scan"] == ["scan.md"]


def test_package_describes_the_suite():
    text = (DOCS.parent / "pyproject.toml").read_text(encoding="utf-8")
    description = re.search(r'^description = "(.*)"$', text, re.M).group(1)
    assert all(name in description for name in ("TrailsBI", "Lineage", "Scan", "Diff")), description
    keywords = json.loads(re.search(r"^keywords = (.*)$", text, re.M).group(1))
    assert {"diff", "compare", "scan", "secrets"} <= set(keywords), keywords


PYTHON = {
    "trailsbi.lineage": (trailsbi.lineage, "Lineage options"),
    "trailsbi.scan": (trailsbi.scan, "Scan options"),
    "trailsbi.diff": (trailsbi.diff, "Diff options"),
    "trailsbi.where_used": (trailsbi.where_used, "Where used"),
    "fabric.download": (fabric.download, "A Fabric workspace"),
}


@pytest.mark.parametrize("name", PYTHON)
def test_every_python_option_is_in_python_md(name):
    function, heading = PYTHON[name]
    text = (DOCS / "python.md").read_text(encoding="utf-8")
    part = text.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]
    for option in inspect.signature(function).parameters:
        if option not in ("projects", "project", "api"):  # api: the address, for tests
            assert f"`{option}`" in part, f"{name}: {option}"


def test_the_python_in_python_md_calls_functions_as_they_are():
    text = (DOCS / "python.md").read_text(encoding="utf-8")
    called = set()
    for block in re.findall(r"^```python\n(.*?)^```", text, re.M | re.S):
        if block.startswith("%"):  # %pip, in a notebook
            continue
        for node in ast.walk(ast.parse(block)):
            if isinstance(node, ast.Call) and ast.unparse(node.func) in PYTHON:
                name = ast.unparse(node.func)
                called.add(name)
                inspect.signature(PYTHON[name][0]).bind(*node.args, **{k.arg: k.value for k in node.keywords})
    assert called == set(PYTHON)
