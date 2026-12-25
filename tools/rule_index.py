#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Writes docs/rules/rules.json: every Health and AI Readiness rule, for the rule pages on trailsbi.com.

    python tools/rule_index.py

Run it after adding or changing a rule. tests/test_rule_pages.py fails when the file is out of date.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trailsbi.rules import all_rules  # noqa: E402

FILE = ROOT / "docs" / "rules" / "rules.json"


def text() -> str:
    return json.dumps({"rules": all_rules()}, indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(text(), encoding="utf-8", newline="\n")
    print(f"{len(all_rules())} rules in {FILE.relative_to(ROOT)}")
