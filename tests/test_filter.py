# SPDX-License-Identifier: Apache-2.0
"""The --filter file: reading it, labelling visuals, and leaving reports, pages and visuals out."""

from __future__ import annotations

import json

import pytest

from trailsbi.filterfile import FilterError, read_filter


def write(tmp_path, obj, name="f.json"):
    p = tmp_path / name
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj), encoding="utf-8")
    return p


def test_reads_scope_and_exclude(tmp_path):
    spec = read_filter(
        write(
            tmp_path,
            {
                "scope": {"models": ["Sales Model"], "reports": ["Sales Review"]},
                "filter": {
                    "exclude": {
                        "reports": ["Margin Check"],
                        "pages": {"Sales Review": ["Test*"]},
                        "visuals": {"Sales Review": {"Overview": ["Debug card"]}},
                    }
                },
            },
            "sales.filter.json",
        )
    )
    assert spec.file == "sales.filter.json"
    assert spec.scope == {"workspaces": [], "models": ["Sales Model"], "reports": ["Sales Review"]}
    assert spec.mode == "exclude"
    assert spec.reports == ["Margin Check"]
    assert spec.pages == {"Sales Review": ["Test*"]}
    assert spec.visuals == {"Sales Review": {"Overview": ["Debug card"]}}


def test_scope_only_and_filter_only(tmp_path):
    assert read_filter(write(tmp_path, {"scope": {"reports": ["A"]}})).mode is None
    spec = read_filter(write(tmp_path, {"filter": {"include": {"pages": {"A": ["P"]}}}}))
    assert spec.mode == "include" and spec.scope["reports"] == []


def test_a_notepad_bom_is_fine(tmp_path):
    p = tmp_path / "bom.json"
    p.write_bytes(b"\xef\xbb\xbf" + json.dumps({"scope": {"models": ["A"]}}).encode())
    assert read_filter(p).scope["models"] == ["A"]


@pytest.mark.parametrize(
    "obj, words",
    [
        ("{not json", "Could not read"),
        ([1, 2], "JSON object"),
        ({}, "neither"),
        ({"models": ["A"], "reports": ["B"]}, 'under "scope"'),
        ({"filter": {"include": {}, "exclude": {}}}, "either"),
        ({"filter": {}}, "either"),
        ({"filter": {"exclude": {"pages": ["A/P"]}}}, "report name to a list"),
        ({"filter": {"exclude": {"visuals": {"A": ["V"]}}}}, "page name to a list"),
        ({"filter": {"exclude": {"reports": "A"}}}, "list"),
        ({"scope": {"models": "A"}}, "list"),
    ],
)
def test_bad_files_say_how_to_fix_them(tmp_path, obj, words):
    with pytest.raises(FilterError, match=words):
        read_filter(write(tmp_path, obj))


def test_missing_file(tmp_path):
    with pytest.raises(FilterError, match="Could not read"):
        read_filter(tmp_path / "nope.json")


def test_visual_labels_number_untitled_data_visuals_in_reading_order():
    from trailsbi.report import visual_labels

    page = {
        "visuals": [
            {"id": "b", "type": "card", "title": "", "fields": [1], "x": 0, "y": 50},
            {"id": "a", "type": "card", "title": "", "fields": [1], "x": 0, "y": 0},
            {"id": "c", "type": "card", "title": "Total sales", "fields": [1], "x": 9, "y": 0},
            {"id": "t", "type": "textbox", "title": "", "fields": [], "x": 0, "y": 90},
        ]
    }
    # Titled visuals still take a number, as the lineage graph has always counted them.
    assert visual_labels(page) == {"a": "Card 1", "c": "Total sales", "b": "Card 3", "t": "Text box"}


# --- Applying the filter ---------------------------------------------------------------------

from trailsbi.filterfile import FilterSpec, apply_filter  # noqa: E402


def vis(vid, title="", vtype="card", y=0, x=0, fields=True):
    return {
        "id": vid,
        "type": vtype,
        "title": title,
        "fields": {1} if fields else set(),
        "x": x,
        "y": y,
        "w": 10,
        "h": 10,
    }


def pg(name, visuals, pid=None):
    return {"id": pid or name.lower(), "name": name, "width": 1280, "height": 720, "visuals": visuals}


def rep(name, pages, rel=None):
    rel = rel or f"{name}.Report"
    return {"key": rel, "name": name, "rel": rel, "pages": pages, "filters": set()}


def spec(mode="exclude", reports=(), pages=None, visuals=None):
    return FilterSpec(
        file="f.json", mode=mode, reports=list(reports), pages=pages or {}, visuals=visuals or {}
    )


def shape(kept):
    """{report: {page: [visual ids]}} of what is left."""
    return {r["name"]: {p["name"]: [v["id"] for v in p["visuals"]] for p in r["pages"]} for r in kept}


def sales():
    return [
        rep(
            "Sales Review",
            [
                pg("Overview", [vis("o1", y=0), vis("o2", "Debug card", y=10), vis("o3", y=20)]),
                pg("Test - DAX", [vis("t1")]),
                pg("Detail", [vis("d1", vtype="tableEx")]),
            ],
        ),
        rep("Margin Check", [pg("Margins", [vis("m1")])]),
    ]


def test_exclude_page_and_visual():
    reports = sales()
    kept, summary = apply_filter(
        spec(pages={"Sales Review": ["Test - DAX"]}, visuals={"Sales Review": {"Overview": ["Debug card"]}}),
        reports,
    )
    assert shape(kept) == {
        "Sales Review": {"Overview": ["o1", "o3"], "Detail": ["d1"]},
        "Margin Check": {"Margins": ["m1"]},
    }
    assert len(reports[0]["pages"]) == 3 and len(reports[0]["pages"][0]["visuals"]) == 3  # not mutated
    assert [(r["kind"], r["pages"], r["visuals"]) for r in summary["rules"]] == [
        ("page", 1, 1),
        ("visual", 0, 1),
    ]


def test_exclude_report():
    kept, summary = apply_filter(spec(reports=["Margin Check"]), sales())
    assert list(shape(kept)) == ["Sales Review"]
    out = summary["out"][0]
    assert out["name"] == "Margin Check" and out["whole"] and out["pages"][0]["whole"]
    assert summary["rules"][0] == {
        "kind": "report",
        "report": "Margin Check",
        "page": "",
        "visual": "",
        "reports": 1,
        "pages": 1,
        "visuals": 1,
    }


def test_include_keeps_listed_and_inside():
    kept, _ = apply_filter(spec("include", pages={"Sales Review": ["Overview"]}), sales())
    assert shape(kept) == {"Sales Review": {"Overview": ["o1", "o2", "o3"]}}


def test_include_visual_keeps_page_and_report_only_that_visual():
    kept, summary = apply_filter(
        spec("include", visuals={"Sales Review": {"Overview": ["Debug card"]}}), sales()
    )
    assert shape(kept) == {"Sales Review": {"Overview": ["o2"]}}
    whole = {(r["name"], r["whole"]) for r in summary["out"]}
    assert whole == {("Sales Review", False), ("Margin Check", True)}


def test_include_report_keeps_it_whole():
    kept, _ = apply_filter(spec("include", reports=["margin check"]), sales())
    assert shape(kept) == {"Margin Check": {"Margins": ["m1"]}}


def test_report_with_no_pages_left_is_out_whole():
    kept, summary = apply_filter(spec(pages={"Margin Check": ["Margins"]}), sales())
    assert "Margin Check" not in shape(kept)
    assert [r["name"] for r in summary["out"] if r["whole"]] == ["Margin Check"]


def test_include_that_keeps_nothing_is_an_error():
    with pytest.raises(FilterError, match="keeps nothing"):
        apply_filter(spec("include", reports=["Nope"]), sales())


def test_rule_matching_nothing_warns():
    from trailsbi.utils import WARNINGS

    WARNINGS.clear()
    _, summary = apply_filter(
        spec(
            reports=["Nope"],
            pages={"Sales Review": ["Gone"]},
            visuals={"Sales Review": {"Overview": ["Ghost"]}},
        ),
        sales(),
    )
    assert all(r["reports"] == r["pages"] == r["visuals"] == 0 for r in summary["rules"])
    assert WARNINGS == [
        "No report matches 'Nope' in the filter",
        "No page matches 'Gone' in report 'Sales Review'",
        "No visual matches 'Ghost' on page 'Overview' of report 'Sales Review'",
    ]


def test_quiet_does_not_warn_or_fail():
    from trailsbi.utils import WARNINGS

    WARNINGS.clear()
    kept, _ = apply_filter(spec("include", reports=["Nope"]), sales(), quiet=True)
    assert kept == [] and WARNINGS == []


def test_wildcards_and_case():
    kept, _ = apply_filter(spec(pages={"sales review": ["test*"]}), sales())
    assert list(shape(kept)["Sales Review"]) == ["Overview", "Detail"]


def test_brackets_are_literal():
    reports = [rep("R", [pg("Sales [old]", [vis("a")]), pg("Sales o", [vis("b")])])]
    kept, _ = apply_filter(spec(pages={"R": ["Sales [old]"]}), reports)
    assert list(shape(kept)["R"]) == ["Sales o"]


def test_duplicate_visual_titles_both_match():
    reports = [rep("R", [pg("P", [vis("a", "Total sales"), vis("b", "Total sales", y=5), vis("c", y=9)])])]
    kept, summary = apply_filter(spec(visuals={"R": {"P": ["Total sales"]}}), reports)
    assert shape(kept) == {"R": {"P": ["c"]}} and summary["rules"][0]["visuals"] == 2


def test_labels_do_not_shift_when_an_earlier_visual_is_out():
    reports = [rep("R", [pg("P", [vis("a", y=0), vis("b", y=5), vis("c", y=9)])])]
    kept, summary = apply_filter(spec(visuals={"R": {"P": ["Card 1", "Card 3"]}}), reports)
    assert shape(kept) == {"R": {"P": ["b"]}}
    assert [v["label"] for v in summary["out"][0]["pages"][0]["visuals"]] == ["Card 1", "Card 3"]


def test_report_rules_match_like_report_flag():
    reports = [
        rep("Monthly", [pg("P", [vis("a")])], rel="Finance/Monthly.Report"),
        rep("Monthly", [pg("P", [vis("b")])], rel="Sales/Monthly.Report"),
    ]
    kept, _ = apply_filter(spec(reports=["finance/monthly"]), reports)
    assert [r["rel"] for r in kept] == ["Sales/Monthly.Report"]
    kept, _ = apply_filter(spec(reports=["Monthly.Report"]), reports)
    assert kept == []


def _loaded(path):
    from trailsbi.cli import _load
    from trailsbi.project import resolve

    return _load(resolve(path))[1]


def test_legacy_report_filters_pages_and_visuals(fixtures):
    kept, summary = apply_filter(
        spec(visuals={"Legacy": {"orders": ["Bar chart 1"]}}), _loaded(fixtures / "Legacy")
    )
    assert shape(kept) == {"Legacy": {"Orders": []}}
    kept, summary = apply_filter(spec(pages={"Legacy": ["Orders"]}), _loaded(fixtures / "Legacy"))
    assert kept == [] and summary["out"][0]["whole"]


def test_summary_shape(fixtures):
    kept, summary = apply_filter(spec(pages={"Shop": ["Detail"]}), _loaded(fixtures / "Shop"))
    assert [p["name"] for p in kept[0]["pages"]] == ["Overview"]
    assert summary == {
        "file": "f.json",
        "mode": "exclude",
        "rules": [
            {
                "kind": "page",
                "report": "Shop",
                "page": "Detail",
                "visual": "",
                "reports": 0,
                "pages": 1,
                "visuals": 1,
            }
        ],
        "out": [
            {
                "key": "Shop.Report",
                "name": "Shop",
                "model": "Shop.SemanticModel",
                "external": None,
                "whole": False,
                "pages": [
                    {
                        "id": "detail",
                        "name": "Detail",
                        "width": 1280.0,
                        "height": 720.0,
                        "whole": True,
                        "visuals": [
                            {
                                "label": "Table 1",
                                "type": "Table",
                                "data": True,
                                "x": 20.0,
                                "y": 20.0,
                                "w": 1200.0,
                                "h": 600.0,
                            }
                        ],
                    },
                ],
            }
        ],
    }


# --- --filter on the command line --------------------------------------------------------------


def _file(tmp_path, obj, name="f.json"):
    return str(write(tmp_path, obj, name))


def _unused_columns(data):
    rule = next(r for r in data["health"] if r["id"] == "COLUMNS_NOT_USED_IN_REPORTS")
    return " ".join(i["label"] for i in rule["items"])


def test_filter_leaves_a_page_out_of_the_analysis(fixtures, tmp_path, build):
    f = _file(tmp_path, {"filter": {"exclude": {"pages": {"Shop": ["Detail"]}}}})
    _, before = build(fixtures / "Shop")
    _, after = build(fixtures / "Shop", filter_file=f)
    assert before["meta"]["counts"]["page"] == 2 and after["meta"]["counts"]["page"] == 1
    assert after["meta"]["filter"]["mode"] == "exclude"
    assert not any(n["type"] == "visual" and n["label"] == "Table 1" for n in after["nodes"])
    assert "prod_name" not in _unused_columns(before) and "prod_name" in _unused_columns(after)


def test_no_filter_no_meta_filter(fixtures, build):
    _, data = build(fixtures / "Shop")
    assert "filter" not in data["meta"]


def test_filter_console_lines(fixtures, tmp_path, capsys):
    from trailsbi.cli import run

    f = _file(tmp_path, {"filter": {"exclude": {"pages": {"Shop": ["Detail"]}}}}, "sales.filter.json")
    run(fixtures / "Shop", output=tmp_path / "out", filter_file=f)
    out = capsys.readouterr().out
    assert "Filter: leaving out 1 rule from sales.filter.json" in out
    assert "Left out: 0 reports, 1 page, 1 visual" in out


def test_old_include_file_is_refused(fixtures, tmp_path, capsys):
    from trailsbi.cli import main

    old = _file(tmp_path, {"models": ["Shop"], "reports": []})
    assert main([str(fixtures / "Shop"), "--filter", old, "-o", str(tmp_path / "x.html")]) == 2
    assert 'under "scope"' in capsys.readouterr().err


def test_include_flag_is_gone(fixtures, tmp_path):
    from trailsbi.cli import main

    with pytest.raises(SystemExit) as exc:
        main([str(fixtures / "Shop"), "--include", "x.json"])
    assert exc.value.code == 2


def test_filter_on_one_project_warns_about_scope(fixtures, tmp_path, capsys):
    from trailsbi.cli import run

    f = _file(tmp_path, {"scope": {"models": ["X"]}, "filter": {"exclude": {"pages": {"Shop": ["Detail"]}}}})
    page = run(fixtures / "Shop", output=tmp_path / "out", filter_file=f)
    assert "this is one project" in capsys.readouterr().err
    from conftest import page_data

    assert page_data(page.read_text(encoding="utf-8"))["meta"]["counts"]["page"] == 1


def test_embed_with_filter_embeds_filtered_data(fixtures, tmp_path, capsys):
    import shutil

    from conftest import page_data
    from trailsbi.cli import run

    proj = tmp_path / "Shop"
    shutil.copytree(fixtures / "Shop", proj)
    f = _file(tmp_path, {"filter": {"exclude": {"pages": {"Shop": ["Detail"]}}}})
    page = run(proj, output=tmp_path / "page.html", embed_data=True, filter_file=f)
    capsys.readouterr()
    meta = page_data(page.read_text(encoding="utf-8"))["meta"]
    assert meta["filter"]["mode"] == "exclude" and meta["counts"]["page"] == 1
    table = (proj / "Shop.SemanticModel/definition/tables/TrailsBI.tmdl").read_text(encoding="utf-8")
    assert "filter" in table


def test_graph_keeps_full_page_labels_after_a_visual_is_left_out(fixtures, tmp_path, build):
    import shutil

    proj = tmp_path / "Shop"
    shutil.copytree(fixtures / "Shop", proj)
    vis_dir = proj / "Shop.Report/definition/pages/detail/visuals"
    shutil.copytree(vis_dir / "table1", vis_dir / "table2")
    v2 = json.loads((vis_dir / "table2/visual.json").read_text(encoding="utf-8"))
    v2["name"], v2["position"]["y"] = "table2", 700
    (vis_dir / "table2/visual.json").write_text(json.dumps(v2), encoding="utf-8")
    f = _file(tmp_path, {"filter": {"exclude": {"visuals": {"Shop": {"Detail": ["Table 1"]}}}}})
    _, data = build(proj, filter_file=f)
    labels = [n["label"] for n in data["nodes"] if n["type"] == "visual" and n.get("page") == "Detail"]
    assert labels == ["Table 2"]
    detail = next(p for p in data["pages"] if p["name"] == "Detail")
    assert [b["label"] for b in detail["layout"]] == ["Table 2"]
