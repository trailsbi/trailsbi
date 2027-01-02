# SPDX-License-Identifier: Apache-2.0
"""End-to-end: build the synthetic projects and check what the page carries."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from trailsbi.cli import main

SRC = Path(__file__).resolve().parents[1] / "src"


def rule(data, rid, section="health"):
    return next(r for r in data[section] if r["id"] == rid)


def labels(r):
    return sorted(i["label"] for i in r["items"])


def test_counts(build, fixtures):
    _, data = build(fixtures / "Shop" / "Shop.pbip")
    c = data["meta"]["counts"]
    assert (c["model"], c["report"]) == (1, 1)
    assert (c["table"], c["page"], c["visual"]) == (3, 2, 3)
    assert data["meta"]["modelFormat"] == "TMDL"
    assert data["meta"]["reportFormat"] == "PBIR"


def test_lineage_runs_from_source_to_page(build, fixtures):
    _, data = build(fixtures / "Shop" / "Shop.pbip")
    nodes = {n["id"]: n for n in data["nodes"]}
    out = {}
    for a, b, _role in data["edges"]:
        out.setdefault(a, set()).add(b)

    def reach(start):
        seen, todo = set(), [start]
        while todo:
            for nxt in out.get(todo.pop(), ()):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return seen

    source = next(n for n in nodes.values() if n["type"] == "source")
    reached = {nodes[x]["label"] for x in reach(source["id"])}
    assert {"Sales", "Amount", "Total Sales", "Sales Growth %", "Overview"} <= reached


def test_findings(build, fixtures):
    _, data = build(fixtures / "Shop" / "Shop.pbip")
    assert labels(rule(data, "MISSING_FIELDS")) == ["Missing Measure"]
    assert labels(rule(data, "MEASURES_NOT_USED_IN_REPORTS")) == ["Unused Measure"]
    assert "prod_name" in labels(rule(data, "AI_TECHNICAL_NAMES", "ai"))
    assert all(r["id"] != "MODELS_WITH_NO_REPORTS" for r in data["health"])


def test_legacy_formats(build, fixtures):
    _, data = build(fixtures / "Legacy" / "Legacy.pbip")
    assert data["meta"]["modelFormat"] == "model.bim (TMSL)"
    assert data["meta"]["reportFormat"] == "PBIR-Legacy"
    visual = next(n for n in data["nodes"] if n["type"] == "visual")
    feeds = {a for a, b, _ in data["edges"] if b == visual["id"]}
    names = {n["label"] for n in data["nodes"] if n["id"] in feeds}
    assert {"Units", "Name"} <= names


def test_page_is_self_contained(build, fixtures):
    out, _ = build(fixtures / "Shop" / "Shop.pbip")
    html = out.read_text(encoding="utf-8")
    assert not re.search(r'<(script|img|iframe)[^>]+src="https?:', html)
    assert not re.search(r'<link[^>]+href="https?:', html)
    assert "fetch(" not in html and "XMLHttpRequest" not in html
    assert "__DATA__" not in html and "__SCRIPT__" not in html


def test_project_defaults_to_the_current_folder(fixtures, tmp_path, monkeypatch, capsys):
    from trailsbi.cli import main

    monkeypatch.chdir(fixtures / "Shop")
    assert main(["-o", str(tmp_path)]) == 0
    capsys.readouterr()
    pages = list(tmp_path.glob("TrailsBI Lineage - Shop - *.html"))
    assert len(pages) == 1
    assert not list(tmp_path.glob("*.csv"))


def test_same_project_gives_the_same_page(fixtures, tmp_path):
    """Set iteration order changes with the hash seed; the page must not."""
    pages = []
    for seed in ("1", "2"):
        out = tmp_path / f"run{seed}" / "page.html"  # the same file name: it is the page's name too
        out.parent.mkdir()
        env = dict(os.environ, PYTHONHASHSEED=seed, PYTHONPATH=str(SRC))
        subprocess.run(
            [sys.executable, "-m", "trailsbi", str(fixtures / "Shop"), "-o", str(out)],
            check=True,
            env=env,
            capture_output=True,
        )
        html = out.read_text(encoding="utf-8")
        pages.append(re.sub(r'"generated": "[^"]*"', "", html))
    assert pages[0] == pages[1]


def test_cli_exit_codes(fixtures, tmp_path, capsys):
    assert main([str(fixtures / "Shop"), "-o", str(tmp_path / "a.html")]) == 0
    assert main([str(fixtures / "TwoProjects"), "--embed"]) == 2
    assert "one report at a time" in capsys.readouterr().err
    assert main([str(tmp_path / "missing")]) == 2


def test_live_connected_report(build, tmp_path):
    proj = tmp_path / "Live"
    defn = proj / "Live.Report" / "definition"
    page = defn / "pages" / "p1"
    (page / "visuals" / "v1").mkdir(parents=True)
    conn = "Data Source=powerbi://api.powerbi.com/v1.0/myorg/Finance;Initial Catalog=Finance Model"
    (proj / "Live.Report" / "definition.pbir").write_text(
        json.dumps({"datasetReference": {"byConnection": {"connectionString": conn}}})
    )
    (proj / "Live.pbip").write_text(json.dumps({"artifacts": [{"report": {"path": "Live.Report"}}]}))
    (defn / "pages" / "pages.json").write_text(json.dumps({"pageOrder": ["p1"]}))
    (page / "page.json").write_text(json.dumps({"name": "p1", "displayName": "Revenue"}))
    field = {"Measure": {"Expression": {"SourceRef": {"Entity": "Sales"}}, "Property": "Revenue"}}
    visual = {
        "name": "v1",
        "position": {"x": 0, "y": 0, "width": 100, "height": 100},
        "visual": {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [{"field": field}]}}},
        },
    }
    (page / "visuals" / "v1" / "visual.json").write_text(json.dumps(visual))
    _, data = build(proj)
    assert data["meta"]["counts"]["model"] == 0
    assert data["meta"]["reports"][0]["external"] == "Finance Model"
    revenue = next(n for n in data["nodes"] if n["label"] == "Revenue" and n["type"] == "measure")
    assert revenue.get("extmodel") == "Finance Model"


def _live_project(tmp_path, measures, visual_measure):
    proj = tmp_path / "Live"
    defn = proj / "Live.Report" / "definition"
    page = defn / "pages" / "p1"
    (page / "visuals" / "v1").mkdir(parents=True)
    conn = "Data Source=powerbi://api.powerbi.com/v1.0/myorg/Finance;Initial Catalog=Finance Model"
    (proj / "Live.Report" / "definition.pbir").write_text(
        json.dumps({"datasetReference": {"byConnection": {"connectionString": conn}}})
    )
    (proj / "Live.pbip").write_text(json.dumps({"artifacts": [{"report": {"path": "Live.Report"}}]}))
    (defn / "pages" / "pages.json").write_text(json.dumps({"pageOrder": ["p1"]}))
    (page / "page.json").write_text(json.dumps({"name": "p1", "displayName": "Revenue"}))
    field = {"Measure": {"Expression": {"SourceRef": {"Entity": "Sales"}}, "Property": visual_measure}}
    visual = {
        "name": "v1",
        "position": {"x": 0, "y": 0, "width": 100, "height": 100},
        "visual": {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [{"field": field}]}}},
        },
    }
    (page / "visuals" / "v1" / "visual.json").write_text(json.dumps(visual))
    ext = {"name": "extension", "entities": [{"name": "Sales", "measures": measures}]}
    (defn / "reportExtensions.json").write_text(json.dumps(ext))
    return proj


def test_report_measures(build, tmp_path):
    measures = [
        {
            "name": "Revenue LY",
            "dataType": "Double",
            "expression": "CALCULATE([Revenue], SAMEPERIODLASTYEAR('Date'[Date]))",
            "formatString": "#,0",
            "references": {"measures": [{"entity": "Sales", "name": "Revenue"}]},
        },
        {
            "name": "Revenue vs LY",
            "dataType": "Double",
            "expression": "[Revenue] - [Revenue LY]",
            "references": {
                "measures": [
                    {"entity": "Sales", "name": "Revenue"},
                    {"schema": "extension", "entity": "Sales", "name": "Revenue LY"},
                ]
            },
        },
        {"name": "Unused here", "dataType": "Double", "expression": "1"},
    ]
    _, data = build(_live_project(tmp_path, measures, "Revenue vs LY"))
    nodes = {n["id"]: n for n in data["nodes"]}
    rms = {n["label"]: n for n in nodes.values() if n["type"] == "measure" and n.get("sub") == "report"}
    assert set(rms) == {"Revenue LY", "Revenue vs LY", "Unused here"}
    model_rev = next(n for n in nodes.values() if n["label"] == "Revenue" and n["type"] == "measure")
    assert model_rev.get("sub") != "report" and model_rev.get("extmodel") == "Finance Model"
    edges = {(a, b) for a, b, *_ in data["edges"]}
    vs, ly = rms["Revenue vs LY"]["id"], rms["Revenue LY"]["id"]
    assert (ly, vs) in edges and (model_rev["id"], vs) in edges and (model_rev["id"], ly) in edges
    date = next(n for n in nodes.values() if n["label"] == "Date" and n["type"] == "column")
    assert (date["id"], ly) in edges
    visual = next(n for n in nodes.values() if n["type"] == "visual")
    assert (vs, visual["id"]) in edges
    assert not any(n.get("broken") for n in nodes.values())
    rule = next(r for r in data["health"] if r["id"] == "REPORT_MEASURES_IN_MODEL")
    assert {i["label"] for i in rule["items"]} == set(rms)
    unused = next(r for r in data["health"] if r["id"] == "MEASURES_NOT_USED_IN_REPORTS")
    assert [i["label"] for i in unused["items"]] == ["Unused here"]
    ai = next(r for r in data["ai"] if r["id"] == "AI_REPORT_MEASURES")
    assert ai["checked"] and {i["label"] for i in ai["items"]} == set(rms)
    assert all(i["id"] in nodes for i in ai["items"])


def test_no_report_measures_no_rule(build, tmp_path, fixtures):
    _, data = build(fixtures / "Shop")
    assert not any(r["id"] == "REPORT_MEASURES_IN_MODEL" for r in data["health"])


def test_legacy_report_measures(tmp_path):
    from trailsbi.report import _extension_measures

    cfg = [
        {
            "name": "extension",
            "entities": [{"name": "Sales", "measures": [{"name": "X", "expression": "[A]"}]}],
        }
    ]
    [m] = _extension_measures(cfg)
    assert (m["table"], m["name"], m["expr"]) == ("Sales", "X", "[A]")


def test_names_cannot_break_the_page(build, tmp_path, fixtures):
    import shutil

    proj = tmp_path / "Odd"
    shutil.copytree(fixtures / "Shop", proj)
    tbl = proj / "Shop.SemanticModel" / "definition" / "tables" / "Product.tmdl"
    text = tbl.read_text(encoding="utf-8").replace("column Category", "column '</script><!--__DATA__'")
    tbl.write_text(text, encoding="utf-8")
    out, data = build(proj)
    html = out.read_text(encoding="utf-8")
    assert html.count("</script>") == html.count("<script")
    assert any(n["label"] == "</script><!--__DATA__" for n in data["nodes"])


def test_output_into_a_folder(fixtures, tmp_path, capsys):
    assert main([str(fixtures / "Shop"), "-o", str(tmp_path)]) == 0
    [page] = tmp_path.glob("TrailsBI Lineage - Shop - *.html")
    assert re.fullmatch(r"TrailsBI Lineage - Shop - \d{4}-\d{2}-\d{2} \d{2}-\d{2}\.html", page.name)


def test_output_name_names_the_page(fixtures, tmp_path, capsys):
    """-o's file name is also the name in the browser title, the loading screen and the header."""
    page = tmp_path / "Sales & Returns.html"
    assert main([str(fixtures / "Shop"), "-o", str(page)]) == 0
    html = page.read_text(encoding="utf-8")
    assert "<title>Sales &amp; Returns – TrailsBI Lineage</title>" in html
    assert re.search(r'<div id="boot".*?<h2>Sales &amp; Returns</h2>', html, re.S)
    assert '<h1 class="tb-appbar__project" title="Sales &amp; Returns">Sales &amp; Returns</h1>' in html
    blob = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1)
    assert json.loads(blob)["meta"]["name"] == "Sales & Returns"


def test_page_script_is_valid_javascript(tmp_path):
    import shutil

    import pytest

    from trailsbi.render import page_template

    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is not installed")
    m = re.search(r"<script>\n(\(function \(\) \{.*?)</script>", page_template(), re.S)
    js = tmp_path / "page.js"
    js.write_text(m.group(1), encoding="utf-8")
    subprocess.run([node, "--check", str(js)], check=True)


def test_page_script_never_writes_markup():
    """Views are built from elements, so nothing read from a project can become markup."""
    from trailsbi.render import page_template

    m = re.search(r"<script>\n(\(function \(\) \{.*?)</script>", page_template(), re.S)
    js = m.group(1)
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "DOMParser", "eval("):
        assert banned not in js, banned


def test_icons_are_element_trees():
    from trailsbi.icons import ICONS, icon_trees

    trees = icon_trees()
    assert set(ICONS) <= set(trees) and "_logo" in trees
    tag, attrs = trees["db"][0][:2]
    assert tag == "ellipse" and attrs["rx"] == "8"


def test_page_has_the_graph_view():
    from trailsbi.render import page_template

    page = page_template()
    for part in (
        'id="lnGraph"',
        'id="gcanvas"',
        'id="gLocal"',
        "function graphRebuild(",
        "function ringLayout(",
    ):
        assert part in page, part


def test_filtered_page_has_the_chip_and_data(fixtures, tmp_path, build):
    f = tmp_path / "f.json"
    f.write_text('{"filter": {"exclude": {"pages": {"Shop": ["Detail"]}}}}', encoding="utf-8")
    out, data = build(fixtures / "Shop", filter_file=str(f))
    html = out.read_text(encoding="utf-8")
    assert 'id="filterChip"' in html and 'id="filterPop"' in html
    assert data["meta"]["filter"]["out"][0]["pages"][0]["name"] == "Detail"


def test_filter_chip_sits_in_the_toolbar(fixtures, build):
    out, _ = build(fixtures / "Shop")
    html = out.read_text(encoding="utf-8")
    # The toolbar is the title row's actions: View options, Cleanup, then the chip (board R04, 2 Jan 2027).
    toolbar = html.index('id="toolbar"')
    chip = html.index('id="filterChip"')
    assert (
        html.index('id="viewTitle"')
        < toolbar
        < html.index('id="setBtn"')
        < html.index('id="cleanBtn"')
        < chip
    )


def test_scope_comes_first_in_the_toolbar(fixtures, build):
    out, _ = build(fixtures / "Shop")
    html = out.read_text(encoding="utf-8")
    scope = html.index('id="scopeBox"')
    assert scope < html.index('id="types"') and scope < html.index('id="mdTypes"')
    assert scope < html.index('id="wsTypes"')


def test_cleanup_controls_are_in_the_page(fixtures, build):
    out, _ = build(fixtures / "Shop")
    html = out.read_text(encoding="utf-8")
    assert 'id="cleanBtn"' in html and 'id="cleanBar"' in html and 'id="cleanPop"' in html
    assert "var CAN_DOWNLOAD = true" in html


def test_docs_document_filter_not_include():
    text = (Path(__file__).parents[1] / "docs" / "commands.md").read_text(encoding="utf-8")
    assert "--filter" in text and "--include" not in text
