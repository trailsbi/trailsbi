# SPDX-License-Identifier: Apache-2.0
"""docs/rules: every Health and AI Readiness rule has a page that says how to fix it, and the page and
the diff's Markdown link to it."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

from trailsbi import fail_on
from trailsbi.impact_text import Report, _Plain, _Spans
from trailsbi.rules import all_rules, rule_slug, rule_url

ROOT = Path(__file__).parents[1]
RULES = ROOT / "docs" / "rules"
FILES = sorted(RULES.glob("*.md"))
NEEDED = ["What it checks", "Why it matters", "Example", "How to fix it", "When to leave it"]
MAY = ["Good to know", "Related rules", "Links"]


def test_every_rule_has_a_page_and_every_page_a_rule():
    slugs = [r["slug"] for r in all_rules()]
    assert len(set(slugs)) == len(slugs) == len(fail_on.rules())
    assert sorted(slugs) == [f.stem for f in FILES]


def test_rules_json_is_up_to_date():
    code = "import rule_index as r, sys; sys.exit(r.text() != r.FILE.read_text(encoding='utf-8'))"
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "tools", check=False)
    assert done.returncode == 0, "run python tools/rule_index.py"


@pytest.mark.parametrize("rule", all_rules(), ids=lambda r: r["slug"])
def test_a_rule_page_is_complete(rule):
    text = (RULES / f"{rule['slug']}.md").read_text(encoding="utf-8")
    lines = text.split("\n")
    assert lines[0] == f"# {rule['name']}"
    assert 50 <= len(lines[2]) <= 160, f"the first sentence, for search results, has {len(lines[2])}"
    assert not re.search(r"[`*\[]", lines[2]), "the first sentence is plain text"
    prose = re.sub(r"^```.*?^```", "", text, flags=re.M | re.S)
    sections = re.findall(r"^## (.+)$", prose, re.M)
    assert [s for s in sections if s in NEEDED] == NEEDED
    assert sections == [s for s in NEEDED + MAY if s in sections]
    assert all(part.strip() for part in re.split(r"^## .+$", text, flags=re.M)[1:]), "an empty section"
    assert text.count("```") % 2 == 0


@pytest.mark.parametrize("file", FILES, ids=lambda f: f.stem)
def test_links_between_rule_pages_lead_somewhere(file):
    for link in re.findall(r"\]\(([^)#]+)[^)]*\)", file.read_text(encoding="utf-8")):
        if not link.startswith("https://"):
            assert (RULES / link).resolve().is_file(), link
            assert (RULES / link).resolve() != file.resolve(), "a link to itself"


def test_the_address_has_only_the_rule_in_it():
    assert rule_slug("AVOID_USING_'1-(X/Y)'_SYNTAX") == "avoid-using-1-x-y-syntax"
    assert rule_slug("MONTH_(AS_A_STRING)_MUST_BE_SORTED") == "month-as-a-string-must-be-sorted"
    assert all(
        re.fullmatch(r"https://trailsbi\.com/rules/[a-z0-9-]+/", rule_url(r["id"])) for r in all_rules()
    )


def test_markdown_links_a_finding_to_its_rule_and_the_terminal_doesnt():
    finding = {
        "rule": "MISSING_FIELDS",
        "name": "Fields missing",
        "label": "Total",
        "table": "Sales",
        "item": None,
    }
    doc = {"items": []}
    linked = "[Fields missing](https://trailsbi.com/rules/missing-fields/): `Total` in `Sales`"
    assert Report(doc, _Spans).finding(finding) == linked
    assert Report(doc, _Plain).finding(finding) == "Fields missing: Total in Sales"
