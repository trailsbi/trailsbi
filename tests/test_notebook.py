# SPDX-License-Identifier: Apache-2.0
"""The Fabric notebook in notebooks/: its cells run, with a stand-in for the workspace and the lakehouse."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from trailsbi import fabric

ROOT = Path(__file__).parents[1]
NOTEBOOK = ROOT / "notebooks" / "TrailsBI for Workspaces.ipynb"
SHOP = ROOT / "tests" / "fixtures" / "Shop"


def cells() -> list:
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    return [c for c in nb["cells"] if c["cell_type"] == "code"]


def test_the_parameters_cell_is_tagged():
    tagged = [c for c in cells() if "parameters" in c["metadata"].get("tags", [])]
    assert len(tagged) == 1 and "WORKSPACE = " in "".join(tagged[0]["source"])


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """fabric.download copies a folder that stands in for the workspace."""
    source = tmp_path / "source"
    shutil.copytree(SHOP, source / "Sales")

    def download(workspace="", folder=None, **kw):
        runs = tmp_path / "downloads"
        target = runs / str(len(list(runs.glob("*"))) if runs.exists() else 0) / "Sales"
        shutil.copytree(source / "Sales", target)
        return fabric.Download(target, "Sales", [("SemanticModel", "Shop")])

    monkeypatch.setattr(fabric, "download", download)
    return source / "Sales"


def run_notebook(lake: Path) -> None:
    scope = {}
    for cell in cells():
        code = "".join(cell["source"])
        if code.startswith("%pip"):
            continue
        if "LAKEHOUSE_FOLDER =" in code:
            code = code.replace('"/lakehouse/default/Files/TrailsBI"', repr(str(lake / "Files" / "TrailsBI")))
        exec(compile(code, NOTEBOOK.name, "exec"), scope)


def test_two_runs_keep_the_pages_and_show_what_changed(workspace, tmp_path, monkeypatch, capsys):
    import trailsbi.api

    shown = []
    monkeypatch.setattr(trailsbi.api.Result, "show", lambda self, height=900: shown.append(self.command))
    lake = tmp_path / "lake"
    (lake / "Files").mkdir(parents=True)

    run_notebook(lake)
    out = capsys.readouterr().out
    assert shown == ["lineage", "scan"] and "first run here" in out
    home = lake / "Files" / "TrailsBI" / "Sales"
    assert len(list((home / "definitions").iterdir())) == 1
    assert {p.suffix for p in next((home / "pages").iterdir()).iterdir()} == {".html", ".json"}

    # the measure Total Sales is removed in the workspace: the next run says what that breaks
    sales = workspace / "Shop.SemanticModel" / "definition" / "tables" / "Sales.tmdl"
    text = sales.read_text(encoding="utf-8")
    start = text.index("\tmeasure 'Total Sales'")
    end = text.index("\n\n", start)
    sales.write_text(text[:start] + text[end + 2 :], encoding="utf-8")
    stamp = sorted((home / "definitions").iterdir())[0]
    stamp.rename(stamp.with_name("2000-01-01 00-00"))  # an earlier run

    shown.clear()
    run_notebook(lake)
    out = capsys.readouterr().out
    assert shown == ["lineage", "scan", "diff"]
    assert "things break" in out


def test_without_a_lakehouse(workspace, tmp_path, monkeypatch, capsys):
    import trailsbi.api

    monkeypatch.setattr(trailsbi.api.Result, "show", lambda self, height=900: None)
    run_notebook(tmp_path / "nothing-here")
    assert "No lakehouse attached" in capsys.readouterr().out
