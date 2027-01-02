# SPDX-License-Identifier: Apache-2.0
"""The graph's circles, Health by item and the Summary. Runs the page's own code in Node.js."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from trailsbi.render import page_template


def run(tmp_path, first, last, js, before=""):
    """What `js` returns, with the page's code from `first` up to `last`."""
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is not installed")
    page = page_template()
    start = page.index(first)
    code = page[start : page.index(last, start)]
    harness = tmp_path / "t.js"
    helpers = "var TAU = Math.PI * 2;\nfunction plural(n, a, b) { return n + ' ' + (n === 1 ? a : b); }\n"
    harness.write_text(
        f"{helpers}{before}{code}\nconsole.log(JSON.stringify((function () {{ {js} }})()));\n",
        encoding="utf-8",
    )
    done = subprocess.run(
        [node, str(harness)], capture_output=True, encoding="utf-8", check=False, timeout=60
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


# ---------------------------------------------------------------- graph


def test_the_graph_keeps_its_default_look_and_only_the_arrows_choice(tmp_path):
    """The Graph boards (1 Jan 2027): no display sliders, so sizes set before are not used; Arrows is kept."""
    saved = json.dumps(json.dumps({"v": 2, "nodeSize": 2, "textFade": 1, "arrows": 1}))
    storage = f"var localStorage = {{getItem: function () {{ return {saved}; }}}};\n"
    now = run(tmp_path, "var GS_KEY", "function gsSave", "return GS;", storage)
    assert now == {"textFade": 0, "nodeSize": 1, "linkWidth": 1, "arrows": 1}


def pack(tmp_path, sizes, base=30):
    """[(x, y, radius, model)] of tables given as (radius, model)."""
    js = f"""var t = {json.dumps(sizes)}.map(function (s) {{ return {{cr: s[0], n: {{mkey: s[1]}}}}; }});
      packTables(t, {base});
      return t.map(function (b) {{ return [b.tr * Math.cos(b.ang), b.tr * Math.sin(b.ang), b.cr, b.n.mkey]; }});"""
    return run(tmp_path, "/* Packs the tables", "/* Shares the pages", js)


@pytest.mark.parametrize("models", [1, 3, 12])
def test_tables_fill_the_middle_without_touching(tmp_path, models):
    sizes = [(20 + (i * 37) % 60, f"m{i % models}") for i in range(60)]
    placed = pack(tmp_path, sizes)
    for i, (x, y, r, _) in enumerate(placed):
        assert math.hypot(x, y) >= 30 + r - 0.01  # clear of the sources in the middle
        for x2, y2, r2, _ in placed[:i]:
            assert math.hypot(x - x2, y - y2) >= r + r2 + 10
    reach = max(math.hypot(x, y) + r for x, y, r, _ in placed)
    assert sum(r * r for _, _, r, _ in placed) / reach**2 > 0.35  # one ring of them would fill far less


def test_a_small_model_stays_near_the_big_ones(tmp_path):
    placed = pack(tmp_path, [(60, "big")] * 30 + [(12, "small")])
    reach = max(math.hypot(x, y) + r for x, y, r, _ in placed)
    assert reach < 700


def pages(tmp_path, runs, r0=300):
    js = f"""var h = {json.dumps(runs)}.map(function (n) {{ return {{slotsN: n}}; }});
      return pageCircles(h, {r0}).map(function (c) {{ return [c.r, c.h.map(function (p) {{ return p.slotsN; }})]; }});"""
    return run(tmp_path, "/* Shares the pages", "function ringLayout", js)


def test_a_few_pages_stay_on_one_circle(tmp_path):
    assert pages(tmp_path, [8, 8, 8]) == [[300, [8, 8, 8]]]


@pytest.mark.parametrize("runs", [[8] * 100, [250, 5, 5], [3] * 2000])
def test_many_pages_go_on_several_circles_with_room_for_each(tmp_path, runs):
    circles = pages(tmp_path, runs)
    assert sorted(n for _, h in circles for n in h) == sorted(runs)
    assert all(sum(h) * 24 <= math.tau * r + 0.01 for r, h in circles)
    if len(runs) > 3:
        assert max(r for r, _ in circles) < sum(runs) * 24 / math.tau  # closer than one circle would be


# ---------------------------------------------------------------- Health by item


def finding(label, table="", **more):
    return {"id": more.pop("id", None), "label": label, "table": table, "mkey": "m", **more}


def test_findings_are_grouped_by_model_table_and_item(tmp_path):
    rules = [
        {
            "id": "INFO",
            "severity": 1,
            "items": [finding("Qty", "Sales", id="c:Qty"), finding("Sales", id="t:Sales", kind="table")],
        },
        {
            "id": "WARN",
            "severity": 2,
            "items": [
                finding("Qty", "Sales", id="c:Qty"),
                finding("Name", "Product", id="c:Name"),
                finding("p1", "Sales", id="t:Sales", kind="partition"),
                finding("A to B", kind="relationship"),
                finding("Total", "Sales", id="m:r", mkey="other"),
            ],
        },
    ]
    js = f"""return byItem({json.dumps(rules)}, function (it) {{ return it.mkey; }}).map(function (g) {{
      return [g.key, g.count, g.tables.map(function (t) {{
        return [t.name, t.counts, t.own.map(function (x) {{ return x.rule.id; }}),
                t.items.map(function (i) {{ return [i.it.label, i.found.map(function (x) {{ return x.rule.id; }})]; }})];
      }})];
    }});"""
    assert run(tmp_path, "/* The findings by what", "function sevPills", js) == [
        ["m", 6, [
            ["", {"1": 0, "2": 1, "3": 0}, [], [["A to B", ["WARN"]]]],  # the model itself comes first
            ["Sales", {"1": 2, "2": 2, "3": 0}, ["WARN", "INFO"], [["Qty", ["WARN", "INFO"]]]],
            ["Product", {"1": 0, "2": 1, "3": 0}, [], [["Name", ["WARN"]]]],
        ]],
        ["other", 1, [["Sales", {"1": 0, "2": 1, "3": 0}, [], [["Total", ["WARN"]]]]]],
    ]  # fmt: skip


# ---------------------------------------------------------------- Summary

MODEL = {"key": "m", "name": "Secret model", "outline": [
    {"k": "model", "n": "Model", "d": 0, "t": "model"},
    {"k": "table", "n": "Secret table", "d": 0, "t": "table · import", "id": "t:1"},
    {"k": "partition", "n": "p", "d": 1, "t": "partition · m", "x": "let", "l": "M"},
    {"k": "column", "n": "a", "d": 1, "t": "column · int64", "id": "c:a"},
    {"k": "column", "n": "b", "d": 1, "t": "calculated column", "id": "c:b"},
    {"k": "measure", "n": "x", "d": 1, "t": "measure", "id": "m:x"},
    {"k": "measure", "n": "y", "d": 1, "t": "measure", "id": "m:y"},
    {"k": "measure", "n": "z", "d": 1, "t": "measure", "id": "m:z"},
    {"k": "table", "n": "LocalDateTable_1", "d": 0, "t": "table", "auto": 1, "id": "t:2"},
    {"k": "column", "n": "Date", "d": 1, "t": "column", "auto": 1},
    {"k": "relationship", "n": "r", "d": 0, "t": "relationship"},
    {"k": "relationship", "n": "s", "d": 0, "t": "relationship", "auto": 1},
    {"k": "expression", "n": "q", "d": 0, "t": "expression", "x": "let", "l": "M", "id": "q:1"},
    {"k": "expression", "n": "p", "d": 0, "t": "parameter", "x": "1", "l": "M"},
]}  # fmt: skip
NODES = [
    {"id": "t:1", "type": "table", "mkey": "m", "detail": {"steps": [1, 2, 3]}},
    {"id": "q:1", "type": "query", "mkey": "m", "detail": {"steps": [1, 2]}},
    {"id": "c:a", "type": "column", "sub": "data", "mkey": "m"},
    {"id": "c:b", "type": "column", "sub": "calculated", "mkey": "m"},
    {"id": "m:x", "type": "measure", "mkey": "m"},
    {"id": "m:y", "type": "measure", "mkey": "m"},
    {"id": "m:z", "type": "measure", "mkey": "m"},
    {"id": "s:1", "type": "source", "mkeys": ["m"]},
    {"id": "v:1", "type": "visual", "rkey": "r"},
]
EDGES = [["c:a", "c:b"], ["c:b", "m:x"], ["m:x", "m:y"], ["m:y", "v:1"], ["c:a", "v:1"]]
PAGES = [{"rkey": "r", "visuals": ["v:1"], "other": 4}, {"rkey": "r", "visuals": [], "other": 0}]


def summary(tmp_path, js):
    data = {"nodes": NODES, "edges": EDGES, "pages": PAGES}
    data |= {
        "models": [MODEL],
        "reports": [{"key": "r", "name": "Secret report", "model": "m"}],
        "workspaces": 2,
    }
    return run(
        tmp_path,
        "/* What the Summary counts",
        "/* The Summary page",
        f"var S = summaryOf({json.dumps(data)}); {js}",
    )


def test_the_summary_counts_what_was_analysed(tmp_path):
    s = summary(tmp_path, "return S;")
    assert s["total"] == {
        "workspaces": 2, "models": 1, "tables": 1, "columns": 1, "calculated": 1, "measures": 3, "relationships": 1,
        "sources": 1, "queries": 2, "steps": 5, "reports": 1, "pages": 2, "visuals": 1, "other": 4, "autoDate": 1,
    }  # fmt: skip
    assert s["models"][0]["tables"] == [{"columns": 1, "calculated": 1, "measures": 3, "steps": 3}]
    assert s["models"][0]["depth"] == {
        "0": 1,
        "2": 1,
        "3": 1,
    }  # z uses nothing; x is on a calculated column; y on x
    assert s["reports"] == [{"name": "Secret report", "model": 1, "pages": [
        {"visuals": 1, "other": 4, "fields": [2]}, {"visuals": 0, "other": 0, "fields": []}]}]  # fmt: skip


def test_only_the_anonymized_summary_leaves_the_names_out(tmp_path):
    named, hidden = summary(tmp_path, "return [summaryText(S, false), summaryText(S, true)];")
    assert "Secret model" in named and "Secret" not in hidden
    assert "| Model 1 | 1 | 1 | 1 | 3 | 1 | 2 | 5 |" in hidden


def test_the_summary_is_of_everything_whatever_the_scope(tmp_path):
    before = """var none = {has: function () { return false; }}, state = {scopeModels: none, scopeReports: none};
      var inScope = function () { return false; }, WORKSPACE = {}, D = {nodes: [1, 2], edges: [], pages: []};
      var MODELS = [{key: "a", space: "One"}, {key: "b", space: "Two"}], REPORTS = [{key: "r", space: "Two"}];
      var summaryOf = function (d) { return [d.nodes.length, d.models.length, d.reports.length, d.workspaces]; };\n"""
    assert run(tmp_path, "/* The Summary page", "function buildSummary", "return summaryNow();", before) == [
        2,
        2,
        1,
        2,
    ]


def test_the_summary_leaves_out_steps_non_data_visuals_and_percentiles(tmp_path):
    tiles, spread, text = summary(
        tmp_path,
        "return [SUM_TILES.map(function (t) { return t[0]; }), sumSpread(S), summaryText(S, false)];",
    )
    assert not {"steps", "other"} & set(tiles)
    assert spread[0] == ["Data columns per table", 1, 1, 1]
    assert "| Smallest | Typical | Largest |" in text


@pytest.mark.parametrize("depths, says", [
    ([{"0": 1, "1": 4, "2": 10, "3": 6}, {"4": 1}], "Measures are typically 2 steps from the data columns, and at most 4."),
    ([{"0": 9, "1": 2}], "Measures are at most 1 step from the data columns."),
    ([{"0": 9}], ""),
    ([], ""),
])  # fmt: skip
def test_measure_depth_is_a_sentence(tmp_path, depths, says):
    models = json.dumps([{"depth": d} for d in depths])
    js = f"return sumDepth({{models: {models}}});"
    assert run(tmp_path, "/* What the Summary counts", "/* The Summary page", js) == says


def test_the_views_have_their_switches(fixtures, build):
    page = build(fixtures / "Shop")[0].read_text(encoding="utf-8")
    bar = page[page.index('id="toolbar"') : page.index('id="tab-graph"')]
    # One gear opens the view's Settings page (30 Dec), before the switches at the right end.
    assert bar.index('id="setBtn"') < bar.index('id="ruleModeSeg"') and bar.index('id="setBtn"') < bar.index(
        'id="mdModeSeg"'
    )
    assert 'id="hvViewBox"' not in page and 'id="mdViewBox"' not in page and 'id="viewPop"' not in page
    assert 'id="sumDoc"' in page
    # 2.0 (the tool boards, 26 Dec 2026): Summary at the foot of the sidebar, after the views; About at the
    # right of the app bar (Appearance is in Settings since 30 Dec).
    body = page[page.index("<body") :]  # the design system's comments in <style> show the markup too
    side = body[body.index('<aside class="tb-sidebar') : body.index("</aside>")]
    order = [
        side.index(x) for x in ('data-tab="graph"', 'data-tab="ai"', "tb-sidebar__spacer", 'data-tab="sum"')
    ]
    assert order == sorted(order)
    bar = body[body.index('<header class="tb-appbar"') : body.index("</header>")]
    assert bar.index('id="metaGen"') < bar.index('id="aboutBtn"') and 'id="themeBtn"' not in bar


def test_each_script_file_has_its_own_number():
    """They are joined in name order, so two with one number are in order only by chance."""
    from trailsbi import render

    numbers = [
        f.name.split("-")[0] for f in sorted((Path(render.__file__).parent / "web" / "js").glob("*.js"))
    ]
    assert numbers == [f"{i:02}" for i in range(len(numbers))]
