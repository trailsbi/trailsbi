# SPDX-License-Identifier: Apache-2.0
"""The Model view's Sort by: which table comes first. Runs the page's own code in Node.js."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from trailsbi.render import page_template

ROWS = [
    {"k": "model", "n": "Model", "d": 0, "t": "model"},
    {"k": "table", "n": "Few", "d": 0, "t": "table · import", "id": "few"},
    {"k": "partition", "n": "Few", "d": 1, "t": "partition · m", "x": "let", "l": "M"},
    {"k": "column", "n": "a", "d": 1, "t": "calculated column · Int64"},
    {"k": "column", "n": "b", "d": 1, "t": "calculated column"},
    {"k": "table", "n": "Many", "d": 0, "t": "table", "id": "many"},
    {"k": "column", "n": "c", "d": 1, "t": "column"},
    {"k": "column", "n": "d", "d": 1, "t": "column"},
    {"k": "column", "n": "e", "d": 1, "t": "column"},
    {"k": "hierarchy", "n": "h", "d": 1, "t": "hierarchy"},
    {"k": "level", "n": "l", "d": 2, "t": "level"},
    {"k": "table", "n": "Measures", "d": 0, "t": "table", "id": "measures"},
    {"k": "measure", "n": "m", "d": 1, "t": "measure"},
    {"k": "table", "n": "Same", "d": 0, "t": "table", "id": "same"},
    {"k": "relationship", "n": "r", "d": 0, "t": "relationship"},
]
STEPS = {"few": 2, "many": 5}


def order(tmp_path, by, way="desc"):
    """The rows after sorting: [(name, label)]."""
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is not installed")
    page = page_template()
    code = page[
        page.index("/* Inside a table: partitions") : page.index("/* A live-connected semantic model")
    ]
    harness = tmp_path / "t.js"
    harness.write_text(
        "function plural(n, a, b) { return n + ' ' + (n === 1 ? a : b); }\n"
        f"var steps = {json.dumps(STEPS)};\n"
        "var byId = new Map(Object.keys(steps).map(function (k) {"
        " return [k, {detail: {steps: new Array(steps[k]).fill({})}}]; }));\n"
        f"{code}\n"
        f"var out = mSortTables(mArrange({json.dumps(ROWS)}), {json.dumps(by)}, {json.dumps(way)});\n"
        "console.log(JSON.stringify(out.map(function (it) { return [it.n, it.t]; })));\n",
        encoding="utf-8",
    )
    done = subprocess.run([node, str(harness)], capture_output=True, encoding="utf-8", check=False)
    assert done.returncode == 0, done.stderr
    return [tuple(r) for r in json.loads(done.stdout)]


@pytest.mark.parametrize(
    "by, tables",
    [
        ("", ["Few", "Many", "Measures", "Same"]),  # as in the model
        ("steps", ["Many", "Few", "Measures", "Same"]),  # the same count: as in the model
        ("columns", ["Many", "Few", "Measures", "Same"]),
        ("calculated", ["Few", "Many", "Measures", "Same"]),
        ("measures", ["Measures", "Few", "Many", "Same"]),
    ],
)
def test_tables_with_the_most_come_first(tmp_path, by, tables):
    names = [n for n, _ in order(tmp_path, by)]
    assert [n for n in names if n in tables] == tables
    assert names[0] == "Model" and names[-1] == "r"  # what isn't a table stays where it is
    at = names.index("Many")
    assert names[at + 1 : at + 6] == ["c", "d", "e", "h", "l"]  # a table keeps what is in it


def test_a_table_says_the_number_it_is_sorted_by(tmp_path):
    assert "5 Power Query steps" in dict(order(tmp_path, "steps"))["Many"]
    assert "2 calculated columns" in dict(order(tmp_path, "calculated"))["Few"]
    assert "Power Query" not in dict(order(tmp_path, ""))["Many"]


def test_the_views_have_the_options(fixtures, build):
    page = build(fixtures / "Shop")[0].read_text(encoding="utf-8")
    # Sort by is its own menu, never the native picker (the user, 28 Dec 2026).
    assert '<select id="mdSort"' not in page and 'id="mdSortPop"' in page
    for value, label in (
        ("", "Model order"),
        ("steps", "Applied M steps"),
        ("columns", "Columns"),
        ("calculated", "Calculated columns"),
        ("measures", "Measures"),
    ):
        assert f'["{value}", "{label}"]' in page
    # Settings > Reports (30 Dec): non-data visuals show at first.
    assert '<input type="checkbox" role="switch" class="setsw" id="rpOther" checked>' in page


def test_sorting_by_calculated_columns_keeps_each_table_a_table(tmp_path):
    # The user, 28 Dec 2026: Most calculated columns turned every table's icon into a calculated table's,
    # because the icon read "calculated" in the count that Sort by adds to the line. The kind is the line's
    # first part.
    rows = dict(order(tmp_path, "calculated"))
    assert rows["Few"].endswith(" · 2 calculated columns")
    assert rows["Few"].split(" · ")[0] == "table"


@pytest.mark.parametrize(
    "by, tables",
    [
        ("", ["Same", "Measures", "Many", "Few"]),  # Model order, reversed
        ("columns", ["Measures", "Same", "Few", "Many"]),  # fewest first; the same count: as in the model
        ("measures", ["Few", "Many", "Same", "Measures"]),
    ],
)
def test_picking_the_same_option_again_puts_the_fewest_first(tmp_path, by, tables):
    names = [n for n, _ in order(tmp_path, by, "asc")]
    assert [n for n in names if n in tables] == tables
    assert names[0] == "Model" and names[-1] == "r"
