# SPDX-License-Identifier: Apache-2.0
"""trailsbi.lineage, scan and diff from Python: what they write and return."""

from __future__ import annotations

import html
import json
import re
import sys
import types
import warnings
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


def test_split_lists_each_page_once_and_only_its_own(tmp_path):
    (tmp_path / "Other.html").write_text("not ours", encoding="utf-8")
    pages = trailsbi.lineage(FIXTURES / "TwoProjects", split=True, output=tmp_path)
    assert pages.files == [tmp_path / "Alpha.html", tmp_path / "Beta.html"]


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


def test_show_in_jupyter_displays_the_page_without_a_warning(tmp_path, monkeypatch):
    """IPython's HTML() warns about an <iframe>, in a pink box that names a folder of the person's computer."""
    shown = []

    def html(data):
        warnings.warn("Consider using IPython.display.IFrame instead", stacklevel=2)
        return {"text/html": data}

    ipython, display = types.ModuleType("IPython"), types.ModuleType("IPython.display")
    ipython.get_ipython = lambda: types.SimpleNamespace(user_ns={})
    display.HTML, display.display = html, lambda data, raw=False: shown.append((data, raw))
    monkeypatch.setitem(sys.modules, "IPython", ipython)
    monkeypatch.setitem(sys.modules, "IPython.display", display)
    page = trailsbi.lineage(SHOP, output=tmp_path)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        page.show(height=500)
    assert shown == [({"text/html": page.iframe(500)}, True)]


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


@pytest.fixture(scope="module")
def split(tmp_path_factory):
    return trailsbi.lineage(FIXTURES / "TwoProjects", split=True, output=tmp_path_factory.mktemp("split"))


def framed(frame: str) -> str:
    return html.unescape(re.search(r'srcdoc="([^"]*)"', frame).group(1))


def test_a_split_run_shows_every_page_with_a_picker(split):
    page = framed(split.iframe())
    assert re.findall(r"<option>(.*?)</option>", page) == ["Alpha", "Beta"]
    held = json.loads(re.search(r'id="pages">(.*?)</script>', page, re.S).group(1))
    assert held == [f.read_text(encoding="utf-8") for f in split.files]
    assert split._repr_html_() == split.iframe()


def test_one_page_has_no_picker(split, tmp_path):
    page = trailsbi.lineage(SHOP, output=tmp_path)
    assert framed(page.iframe()) == page.html
    assert framed(split.iframe(model="beta")) == split.files[1].read_text(encoding="utf-8")


def test_a_model_without_a_page_names_those_that_have_one(split):
    with pytest.raises(trailsbi.TrailsBIError, match='No page of "Gamma". Pages: Alpha, Beta'):
        split.show("Gamma")


def test_pages_too_large_together_show_the_first_and_name_the_others(split, monkeypatch):
    monkeypatch.setattr("trailsbi.picker.LIMIT", 600_000)
    page = framed(split.iframe())
    assert "<select" not in page and "<li>Beta</li>" in page
    assert framed(page) == split.files[0].read_text(encoding="utf-8")


def test_two_pages_with_one_title_go_by_their_file_names(tmp_path):
    from trailsbi.picker import names

    files = [tmp_path / n for n in ("Sales.html", "Sales (2).html", "R&D.html")]
    for f, title in zip(files, ("Sales", "Sales", "R&amp;D")):
        f.write_text(f"<title>{title} – TrailsBI Lineage</title>", encoding="utf-8")
    assert names(files) == ["Sales", "Sales (2)", "R&D"]


def test_show_takes_a_model_or_a_height(split, monkeypatch):
    calls = []
    monkeypatch.setattr("trailsbi.api.show", lambda result, height, model: calls.append((height, model)))
    split.show()
    split.show("Beta", height=500)
    split.show(600)  # as in 1.9.3 and 1.9.4
    assert calls == [(900, None), (500, "Beta"), (600, None)]
