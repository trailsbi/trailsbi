# SPDX-License-Identifier: Apache-2.0
"""After the files it wrote, each command prints one line that asks for design partners, and only once."""

from __future__ import annotations

from trailsbi.brand import PARTNER_LINE
from trailsbi.cli import main


def test_the_line_points_at_the_design_partners_page():
    assert PARTNER_LINE.endswith("https://trailsbi.com/design-partners/")


def test_lineage_prints_it_once_after_the_page(fixtures, tmp_path, capsys):
    assert main(["lineage", str(fixtures / "Shop"), "-o", str(tmp_path / "shop.html")]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out.count(PARTNER_LINE) == 1
    assert out[out.index(PARTNER_LINE) - 1].startswith("Wrote ")


def test_scan_prints_it_once_after_all_its_files(fixtures, tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["scan", str(fixtures / "Shop"), "-o", "a.html", "--md", "--json"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out.count(PARTNER_LINE) == 1
    assert out[-1] == PARTNER_LINE
