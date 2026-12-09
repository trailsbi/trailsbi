# SPDX-License-Identifier: Apache-2.0
"""`trailsbi lineage` is TrailsBI Lineage's command; `trailsbi PATH` stays a shortcut for it."""

from __future__ import annotations

import re

import pytest

from conftest import page_data
from trailsbi.cli import main


def _data(path):
    data = page_data(path.read_text(encoding="utf-8"))
    data["meta"].pop("generated", None)
    return data


def test_lineage_gives_the_same_page_as_the_shortcut(fixtures, tmp_path, capsys):
    a, b = tmp_path / "a" / "Shop.html", tmp_path / "b" / "Shop.html"
    a.parent.mkdir()
    b.parent.mkdir()
    assert main(["lineage", str(fixtures / "Shop"), "-o", str(a)]) == 0
    assert main([str(fixtures / "Shop"), "-o", str(b)]) == 0
    assert _data(a) == _data(b)


def test_lineage_defaults_to_the_current_folder(fixtures, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(fixtures / "Shop")
    assert main(["lineage", "-o", str(tmp_path)]) == 0
    assert len(list(tmp_path.glob("*.html"))) == 1


@pytest.mark.parametrize("args", [["MISSING"], ["TwoProjects", "--embed"]])
def test_lineage_exit_codes_match(fixtures, tmp_path, capsys, args):
    args = [
        str(tmp_path / "missing") if a == "MISSING" else str(fixtures / a) if a[0].isupper() else a
        for a in args
    ]
    assert main(["lineage", *args]) == main(args) == 2


def test_options_after_lineage(fixtures, tmp_path, capsys):
    f = tmp_path / "f.json"
    f.write_text('{"filter": {"exclude": {"pages": {"Shop": ["Detail"]}}}}', encoding="utf-8")
    out = tmp_path / "out" / "Shop.html"
    out.parent.mkdir()
    assert main(["lineage", str(fixtures / "Shop"), "--filter", str(f), "-o", str(out), "--no-save"]) == 0
    assert (
        page_data(out.read_text(encoding="utf-8"))["meta"]["filter"]["out"][0]["pages"][0]["name"] == "Detail"
    )


def test_help_lists_the_components(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    text = capsys.readouterr().out
    starts = [re.search(rf"^  {c}\b", text, re.M) for c in ("lineage", "scan", "diff", "runs")]
    assert all(starts), text
    assert [m.start() for m in starts] == sorted(m.start() for m in starts)
    assert "trailsbi ./lineage" in text
    with pytest.raises(SystemExit):
        main(["lineage", "--help"])
    assert capsys.readouterr().out.startswith("usage: trailsbi lineage")
