# SPDX-License-Identifier: Apache-2.0
"""trailsbi.lineage, scan and diff from Python: what they write and return."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

import trailsbi
from test_diff import build, model
from test_diff_command import TOTAL

FIXTURES = Path(__file__).parent / "fixtures"
SHOP = FIXTURES / "Shop"


def test_the_functions_are_the_package_s():
    # trailsbi.scan is the function, although a module of that name is loaded too
    import trailsbi.cli  # noqa: F401

    assert callable(trailsbi.scan) and callable(trailsbi.lineage) and callable(trailsbi.diff)


def test_lineage_writes_one_page(tmp_path):
    page = trailsbi.lineage(SHOP, output=tmp_path)
    assert page.ok and page.exit_code == 0
    assert page.files == [page.html_path] and page.html_path.parent == tmp_path
    assert page.html.startswith("<!DOCTYPE html>") and page.json is None
    assert "Wrote" in page.output


def test_lineage_keeps_its_files_without_an_output(tmp_path):
    page = trailsbi.lineage(str(SHOP))
    assert page.html_path.is_file()


def test_a_page_in_a_notebook_is_an_iframe(tmp_path):
    page = trailsbi.lineage(SHOP, output=tmp_path)
    frame = page.iframe(500)
    assert frame.startswith('<iframe srcdoc="&lt;!DOCTYPE html&gt;') and "height:500px" in frame
    assert '"' not in frame[len('<iframe srcdoc="') : frame.index('" style=')]
    assert page._repr_html_() == page.iframe()


def test_show_outside_a_notebook_says_where_the_page_is(tmp_path, capsys, monkeypatch):
    monkeypatch.setitem(sys.modules, "IPython", None)
    page = trailsbi.lineage(SHOP, output=tmp_path)
    page.show()
    assert str(page.html_path) in capsys.readouterr().out


def test_scan_writes_the_page_and_json(tmp_path):
    found = trailsbi.scan(SHOP, output=tmp_path)
    assert sorted(f.suffix for f in found.files) == [".html", ".json"]
    assert found.json["format"] == "trailsbi-scan"


def test_diff_writes_page_markdown_and_json(tmp_path):
    broken = build(tmp_path / "Breaks", **model(("tables/Sales.tmdl", TOTAL, "")))
    impact = trailsbi.diff(SHOP, broken, output=tmp_path / "out")
    assert sorted(f.suffix for f in impact.files) == [".html", ".json", ".md"]
    assert impact.json["broken"] and impact.markdown.startswith("## Impact of")
    assert not impact.failed_on


def test_diff_fail_on_is_reported_not_raised(tmp_path):
    broken = build(tmp_path / "Breaks", **model(("tables/Sales.tmdl", TOTAL, "")))
    impact = trailsbi.diff(SHOP, broken, output=tmp_path / "out", fail_on=["new-broken"])
    assert impact.ok and impact.failed_on and impact.exit_code == 3
    assert "--fail-on new-broken" in impact.output


def test_errors_raise_with_the_result():
    with pytest.raises(trailsbi.TrailsBIError, match="exit code 2") as err:
        trailsbi.lineage("no such folder")
    assert err.value.result.exit_code == 2 and not err.value.result.files


def test_check_false_returns_the_failure():
    result = trailsbi.diff("no such folder", "nor this", check=False)
    assert not result.ok and result.exit_code == 2


def test_bad_arguments_do_not_exit_python():
    with pytest.raises(trailsbi.TrailsBIError):
        trailsbi.diff(SHOP, SHOP, fail_on="no-such-condition")


def test_html_flag_on_the_command_line(tmp_path):
    from trailsbi.cli import main

    assert main(["scan", str(SHOP), "--html", "--md", "-o", str(tmp_path) + "/"]) == 0
    assert sorted(p.suffix for p in tmp_path.iterdir()) == [".html", ".md"]
