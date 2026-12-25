# SPDX-License-Identifier: Apache-2.0
"""Every Health and AI Readiness rule in one list, and the address of its page on trailsbi.com.

The pages are docs/rules/<slug>.md. `ruleUrl` in web/js/17-health.js makes the same address.
"""

from __future__ import annotations

import re

from .ai_readiness import AI_RULES, UNSCORED_CATEGORIES
from .bpa import BPA_RULES, BPA_STATS_RULES
from .health import LINEAGE_RULES

RULES_URL = "https://trailsbi.com/rules/"
_SEVERITY = {1: "info", 2: "warning", 3: "error"}


def rule_slug(rule_id: str) -> str:
    """The rule's ID as it is in its page's address: lower case, everything else a hyphen."""
    return re.sub(r"[^a-z0-9]+", "-", rule_id.lower()).strip("-")


def rule_url(rule_id: str) -> str:
    return f"{RULES_URL}{rule_slug(rule_id)}/"


def all_rules() -> list:
    """Every rule, in the order its view lists them."""
    rows = [(*r, "health", "bpa") for r in BPA_RULES]
    rows += [(rid, *r, "health", "lineage") for rid, r in LINEAGE_RULES.items()]
    rows += [(*r, "ai", "ai") for r in AI_RULES]
    return [
        {
            "id": rid,
            "slug": rule_slug(rid),
            "name": name,
            "category": category,
            "severity": _SEVERITY[severity],
            "view": view,
            "source": source,
            "needsStatistics": rid in BPA_STATS_RULES,
            "scored": view == "ai" and category not in UNSCORED_CATEGORIES,
        }
        for rid, category, severity, name, _desc, view, source in rows
    ]
