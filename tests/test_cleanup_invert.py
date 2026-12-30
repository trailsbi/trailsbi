# SPDX-License-Identifier: Apache-2.0
"""Cleanup: switching between Leave out marked and Keep only marked inverts the marks, so the same
reports, pages and visuals stay left out. Runs the page's own code in Node.js."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from trailsbi.render import page_template

CATALOG = [
    {
        "key": "R1",
        "pages": [
            {"name": "Overview", "visuals": [{"label": "Card"}, {"label": "Chart"}, {"label": "Table"}]},
            {"name": "Detail", "visuals": [{"label": "Matrix"}]},
            {"name": "Empty", "visuals": []},
        ],
    },
    {"key": "R2", "pages": [{"name": "Only", "visuals": [{"label": "Map"}]}]},
    {
        "key": "R3",
        "pages": [{"name": "A", "visuals": [{"label": "X"}]}, {"name": "B", "visuals": [{"label": "Y"}]}],
    },
]


def function(page, name):
    """One top-level function of the page's code, by name."""
    m = re.search(rf"^function {name}\(.*?^}}\n", page, re.M | re.S)
    assert m, name
    return m.group(0)


def flip(tmp_path, mode, marks, to):
    """What is left out before and after switching, and the marks after: (before, after, marks)."""
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is not installed")
    page = page_template()
    code = "\n".join(
        function(page, n)
        for n in ("cleanKey", "cleanIndex", "cleanInherited", "cleanLeftOut", "cleanReport", "cleanInvertTo")
    )
    harness = tmp_path / "t.js"
    harness.write_text(
        'var CSEP = "\\u241f";\n'
        f"var CLEAN = {{mode: {json.dumps(mode)}, marks: new Set()}};\n"
        "var CLEAN_IDX = {inR: new Set(), inP: new Set()};\n"
        f"var CAT = {json.dumps(CATALOG)};\n"
        "function cleanCatalog() { return CAT; }\nfunction cleanPaint() {}\n"
        f"{code}\n"
        f"{json.dumps(marks)}.forEach(function (k) {{ CLEAN.marks.add(cleanKey.apply(null, k)); }});\n"
        "function out() { cleanIndex(); var o = [];\n"
        "  CAT.forEach(function (r) { if (cleanLeftOut('r', r.key)) o.push(r.key);\n"
        "    r.pages.forEach(function (p) { if (cleanLeftOut('p', r.key, p.name)) o.push(r.key + '/' + p.name);\n"
        "      p.visuals.forEach(function (v) { if (cleanLeftOut('v', r.key, p.name, v.label)) o.push(r.key + '/' + p.name + '/' + v.label); });\n"
        "    }); }); return o; }\n"
        "var before = out();\n"
        f"{json.dumps(to if isinstance(to, list) else [to])}.forEach(cleanInvertTo);\n"
        "var after = out();\n"
        "console.log(JSON.stringify([before, after, Array.from(CLEAN.marks).map(function (k) { return k.split(CSEP); }).sort(), CLEAN.mode]));\n",
        encoding="utf-8",
    )
    done = subprocess.run(
        [node, str(harness)], capture_output=True, encoding="utf-8", check=False, timeout=60
    )
    assert done.returncode == 0, done.stderr
    before, after, marks_after, now = json.loads(done.stdout)
    assert now == (to[-1] if isinstance(to, list) else to)
    return before, after, marks_after


@pytest.mark.parametrize(
    "mode, to, marks",
    [
        ("exclude", "include", [["v", "R1", "Overview", "Chart"], ["p", "R1", "Detail"]]),
        ("exclude", "include", [["r", "R2"]]),
        ("exclude", "include", [["p", "R3", "A"], ["p", "R3", "B"]]),
        ("include", "exclude", [["v", "R1", "Overview", "Card"]]),
        ("include", "exclude", [["r", "R1"], ["p", "R3", "B"]]),
    ],
)
def test_the_same_items_stay_left_out(tmp_path, mode, to, marks):
    before, after, _ = flip(tmp_path, mode, marks, to)
    assert after == before


def test_marks_go_to_the_highest_level_that_says_it(tmp_path):
    """Leaving out one chart and one page: keep the rest of that page's visuals, the empty page and the other reports."""
    _, _, marks = flip(
        tmp_path, "exclude", [["v", "R1", "Overview", "Chart"], ["p", "R1", "Detail"]], "include"
    )
    assert marks == sorted(
        [
            ["v", "R1", "Overview", "Card"],
            ["v", "R1", "Overview", "Table"],
            ["p", "R1", "Empty"],
            ["r", "R2"],
            ["r", "R3"],
        ]
    )


def test_switching_back_gives_the_marks_again(tmp_path):
    first = [["v", "R1", "Overview", "Chart"], ["p", "R1", "Detail"]]
    _, _, inverted = flip(tmp_path, "exclude", first, "include")
    _, _, again = flip(tmp_path, "include", inverted, "exclude")
    assert again == sorted(first)


def test_everything_left_out_survives_switching_there_and_back(tmp_path):
    """With every report left out, Keep only marked has nothing to mark; switching back restores the marks."""
    every = [["r", "R1"], ["r", "R2"], ["r", "R3"]]
    _, _, kept = flip(tmp_path, "exclude", every, "include")
    assert kept == []
    before, after, again = flip(tmp_path, "exclude", every, ["include", "exclude"])
    assert again == sorted(every)
    assert after == before


def test_switching_there_and_back_keeps_the_marks_as_made(tmp_path):
    """A visual marked on its own stays a visual mark after switching there and back."""
    first = [["v", "R2", "Only", "Map"], ["v", "R1", "Overview", "Chart"]]
    _, _, again = flip(tmp_path, "exclude", first, ["include", "exclude"])
    assert again == sorted(first)


def test_with_nothing_marked_only_the_mode_changes(tmp_path):
    before, after, marks = flip(tmp_path, "exclude", [], "include")
    assert marks == []
