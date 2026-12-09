# SPDX-License-Identifier: Apache-2.0
"""trailsbi diff on the command line: which sides it compares, what it prints and what it writes."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from test_diff import MODEL, PAGES, build, edited, model, swap, visual
from test_ids import write_json
from test_snapshot import check_schema
from trailsbi import history
from trailsbi.cli import main
from trailsbi.impact_text import markdown, terminal

SCHEMA = Path(__file__).parents[1] / "docs" / "schemas" / "impact-1.0.schema.json"
TOTAL = "\tmeasure Total = SUM(Sales[Amount])\n\t\tlineageTag: m1\n\t\tformatString: 0\n"


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The history, and a current folder."""
    monkeypatch.setenv("TRAILSBI_HISTORY", str(tmp_path / "history"))
    here = tmp_path / "here"
    here.mkdir()
    monkeypatch.chdir(here)
    return tmp_path / "history"


@pytest.fixture
def shop(tmp_path):
    return build(tmp_path / "Shop")


def edit(root, *edits):
    for name, old, new in edits:
        f = root / "Shop.SemanticModel" / "definition" / name
        text = f.read_text(encoding="utf-8")
        assert old in text
        f.write_text(text.replace(old, new), encoding="utf-8")


UNUSED = ("tables/Sales.tmdl", "measure Unused = 7", "measure Unused = 8")


def go(*args, code=0):
    assert main([str(a) for a in args]) == code


@pytest.fixture
def said(capsys):
    def _said():
        got = capsys.readouterr()
        return got.out + got.err

    return _said


def check(doc):
    check_schema(doc, SCHEMA)


# ---------------------------------------------------------------- which sides


def test_a_project_is_compared_with_its_last_run(home, shop, said):
    go(shop, "--run", "before")
    edit(shop, ("tables/Sales.tmdl", TOTAL, ""))
    said()
    go("diff", shop)
    out = said()
    assert 'Before: run 1 "before"' in out and "After:  Shop" in out
    assert "4 visuals and 2 measures break" in out


def test_the_current_folder_when_nothing_is_given(home, shop, said, monkeypatch):
    go(shop)
    edit(shop, UNUSED)
    monkeypatch.chdir(shop)
    said()
    go("diff")
    assert "Before: run 1" in said()


def test_after_a_run_of_the_new_version_the_one_before_is_compared(home, shop, said):
    go(shop)
    edit(shop, UNUSED)
    go(shop)
    said()
    go("diff", shop)
    assert "Before: run 1" in said()


def test_nothing_changed_since_the_only_run(home, shop, said):
    go(shop)
    said()
    go("diff", shop)
    assert "Nothing changed since run 1, and there is no earlier run that differs." in said()


def test_no_run_to_compare_with(home, shop, said):
    go("diff", shop, code=2)
    assert "No saved run to compare with" in said()


def test_a_run_that_is_incomplete_is_not_the_last_run(home, shop, said):
    go(shop)
    f = shop / "Shop.Report" / "definition" / "pages" / "one" / "visuals" / "a" / "visual.json"
    text = f.read_text(encoding="utf-8")
    f.write_text("{", encoding="utf-8")
    go(shop)
    f.write_text(text, encoding="utf-8")
    edit(shop, UNUSED)
    said()
    go("diff", shop)
    assert "Before: run 1" in said()


def test_a_run_of_part_of_the_folder_is_not_the_last_run(home, tmp_path, said):
    root = tmp_path / "WS"
    build(root / "A")
    write_json(root / "B" / "Other.Report" / "definition.pbir", {"version": "4.0"})
    (root / "B" / "Other.Report" / "definition" / "pages").mkdir(parents=True)
    go(root)
    go(root, "--report", "Other")
    edit(root / "A", UNUSED)
    said()
    go("diff", root)
    assert "Before: run 1" in said()
    go("diff", "run:2", root)  # reads the folder with that run's selection
    assert "No changes" in said()


@pytest.mark.parametrize("side", ["run:1", "run:before", "run:BEFORE"])
def test_a_run_by_number_or_name(home, shop, said, side):
    go(shop, "--run", "before")
    edit(shop, UNUSED)
    go(shop)
    edit(shop, ("tables/Sales.tmdl", "measure Unused = 8", "measure Unused = 9"))
    said()
    go("diff", side, shop)
    out = said()
    assert "Before: run 1" in out and "1 change" in out


def test_one_run_is_compared_with_the_project_in_the_current_folder(home, shop, said, monkeypatch):
    go(shop)
    edit(shop, UNUSED)
    monkeypatch.chdir(shop)
    said()
    go("diff", "run:1")
    assert "After:  Shop" in said()


def test_two_runs(home, shop, said, monkeypatch):
    go(shop)
    edit(shop, UNUSED)
    go(shop, "--run", "two")
    monkeypatch.chdir(shop)
    said()
    go("diff", "run:1", "run:two")
    out = said()
    assert "Before: run 1" in out and 'After:  run 2 "two"' in out


def test_the_project_runs_belong_to_can_be_given(home, shop, said):
    go(shop)
    edit(shop, UNUSED)
    go(shop)
    said()
    go("diff", "run:1", "run:2", "--project", shop)
    assert "1 change" in said()


@pytest.mark.parametrize("ref", ["run:9", "run:nope", "run:"])
def test_a_run_that_is_not_there(home, shop, said, ref):
    go(shop)
    go("diff", ref, shop, code=2)
    assert "No saved run" in said()


def test_two_folders(home, tmp_path, shop, said):
    other = build(tmp_path / "Copy", **model(UNUSED))
    go("diff", shop, other)
    out = said()
    assert "Before: Shop" in out and "After:  Copy" in out and "1 change" in out


def test_the_order_is_old_then_new(home, tmp_path, shop, said):
    other = build(
        tmp_path / "Copy",
        files=swap(("tables/Sales.tmdl", "\tmeasure Unused = 7\n\t\tlineageTag: m5\n\n", "")),
    )
    go("diff", shop, other)
    assert "removed" in said().lower()
    go("diff", other, shop)
    assert "added" in said().lower()


@pytest.mark.parametrize("text", ["{", '{"format": "trailsbi-snapshot", "schemaVersion": "1.0"}'])
def test_a_json_file_is_no_side(home, shop, said, text):
    Path("x.json").write_text(text, encoding="utf-8")
    for args in (("x.json", shop), (shop, "x.json"), ("x.json",)):
        go("diff", *args, code=2)
        out = said()
        assert "x.json" in out and "snapshot" not in out


def test_no_message_names_a_snapshot_file(home, shop, said):
    go("diff", shop, code=2)
    assert "give two folders" in said()
    with pytest.raises(SystemExit):
        main(["diff", "--help"])
    assert "snapshot" not in said()


def test_a_run_from_a_newer_major_version(home, shop, said, monkeypatch):
    go(shop)
    load = history.load
    for version, code in (("1.9", 0), ("2.0", 2)):
        monkeypatch.setattr(history, "load", lambda run, v=version: {**load(run), "schemaVersion": v})
        said()
        go("diff", "run:1", shop, code=code)
    assert "Update TrailsBI" in said()


def test_a_side_that_does_not_exist(home, shop, said):
    go("diff", "nowhere", shop, code=2)
    assert "nowhere" in said()


def test_more_than_two_sides(home, shop):
    with pytest.raises(SystemExit):
        main(["diff", "a", "b", "c"])


def test_a_folder_called_diff(home, tmp_path, monkeypatch):
    build(tmp_path / "diff")
    monkeypatch.chdir(tmp_path)
    go("./diff", "-o", "page.html")
    assert Path("page.html").is_file()


def test_diff_saves_no_run_and_writes_only_its_report(home, shop, tmp_path):
    go(shop)
    edit(shop, UNUSED)
    before = sorted(p.as_posix() for p in tmp_path.rglob("*"))
    times = {p: p.stat().st_mtime_ns for p in shop.rglob("*")}
    go("diff", shop)
    for p in (home.parent / "here").glob("TrailsBI Diff *"):
        p.unlink()
    assert sorted(p.as_posix() for p in tmp_path.rglob("*")) == before
    assert {p: p.stat().st_mtime_ns for p in shop.rglob("*")} == times


def test_it_works_without_saved_runs(home, tmp_path, shop, said, monkeypatch):
    monkeypatch.setenv("TRAILSBI_HISTORY", "off")
    go("diff", shop, build(tmp_path / "Copy", **model(UNUSED)))
    assert "1 change" in said()
    go("diff", shop, code=2)
    assert "TRAILSBI_HISTORY" in said()


# ---------------------------------------------------------------- what it prints


def report(tmp_path, old=None, new=None):
    from test_diff import Compare

    return Compare(tmp_path, old, new).doc


def test_the_terminal_text(tmp_path):
    doc = report(
        tmp_path,
        None,
        model(
            ("tables/Sales.tmdl", TOTAL, ""), ("tables/Sales.tmdl", "measure Unused = 7", "measure Spare = 7")
        ),
    )
    text = terminal(doc)
    for line in (
        "Before: old",
        "After:  new",
        "  4 visuals and 2 measures break",
        "  2 changes: 1 removed, 1 renamed",
        "  4 visuals touched, on 2 pages in 1 report",
        "Broken by this change",
        "  Removing measure Total in Sales breaks:",
        "    Measure Double in Sales refers to it",
        "    Page Overview: By month, Doubled, Sales by kind",
        "What changed",
        "  Removed   measure Total in Sales: breaks 2 measures and 4 visuals",
        "  Renamed   measure Unused to Spare in Sales",
        "What this report checked",
    ):
        assert line in text, text
    assert "\t" not in text and max(map(len, text.splitlines())) < 200


def test_the_terminal_text_when_nothing_changed(tmp_path):
    text = terminal(report(tmp_path))
    assert "No changes" in text and "What changed" not in text


def test_a_rewritten_measure_shows_its_lines(tmp_path):
    doc = report(tmp_path, None, model(("tables/Sales.tmdl", "[Total] * 2", "[Total] * 3")))
    text = terminal(doc)
    assert "    - [Total] * 2" in text and "    + [Total] * 3" in text
    md = markdown(doc)
    assert "```diff" in md and "- [Total] * 2" in md and "+ [Total] * 3" in md


def test_only_the_changed_lines_and_their_neighbours_are_shown(tmp_path):
    lines = [f"\t\t\t\tVAR v{i} = {i}" for i in range(30)]
    old = "measure Unused =\n" + "\n".join(lines) + "\n\t\t\t\tRETURN v1"
    new = old.replace("VAR v15 = 15", "VAR v15 = 99")
    a, b = (swap(("tables/Sales.tmdl", "measure Unused = 7", t)) for t in (old, new))
    text = terminal(report(tmp_path, {"files": a}, {"files": b}))
    assert "- VAR v15 = 15" in text and "+ VAR v15 = 99" in text
    assert "VAR v3 = 3" not in text and "…" in text


def test_probable_renames_say_so(tmp_path):
    doc = report(tmp_path, None, model(("roles/R.tmdl", "role R", "role Sellers")))
    assert "Renamed   role R to Sellers (probably: it has no ID)" in terminal(doc)
    assert "probably" in markdown(doc)


def test_already_broken_fixed_and_findings(tmp_path):
    pages = json.loads(json.dumps(PAGES).replace('"Property": "Taxed"', '"Property": "Gone"'))
    files = swap(
        (
            "tables/Sales.tmdl",
            "\tmeasure Unused = 7\n\t\tlineageTag: m5\n\n",
            "\tmeasure Spare = 7\n\t\tlineageTag: m55\n\n",
        )
    )
    doc = report(tmp_path, {"pages": pages}, {"pages": pages, "files": files})
    for text in (terminal(doc), markdown(doc)):
        assert "Already broken before" in text and "Gone" in text
        assert "Health" in text and "Measures not used in the report" in text


def test_the_markdown(tmp_path):
    md = markdown(report(tmp_path, None, model(("tables/Sales.tmdl", TOTAL, ""))))
    assert md.startswith("## Impact of `old` → `new`: 4 visuals and 2 measures break\n")
    for text in (
        "### Broken by this change",
        "Removing measure `Total` in `Sales` breaks:",
        "- Measure `Double` in `Sales` refers to it",
        "- Page `Overview`: `By month`, `Doubled`, `Sales by kind`",
        "### What changed",
        "| Removed | measure `Total` in `Sales` | Breaks 2 measures and 4 visuals |",
        "### What this report checked",
    ):
        assert text in md, md
    assert "<" not in md and md.endswith("\n")


@pytest.mark.parametrize(
    "name", ["a`b", "a|b", "@someone", "#12", "<b>x</b>", "**bold**", "a\nb", "``", "[x](y)", " "]
)
def test_no_name_turns_into_formatting(tmp_path, name):
    pages = [edited(lambda p, n=n: p["one"][0].update(displayName=n)) for n in ("Overview", name)]
    md = markdown(report(tmp_path, {"pages": pages[0]}, {"pages": pages[1]}))
    (row,) = [ln for ln in md.splitlines() if ln.startswith("| Renamed")]
    assert len(re.split(r"(?<!\\)\|", row)) == 5, row
    spans = re.sub(r"(`+)(?!`).*?(?<!`)\1(?!`)", "", row)  # what is left outside code spans
    assert all(c not in spans for c in "@#<*["), row


def many(n):
    body = "".join(f"\tmeasure M{i:03} = {i}\n\t\tlineageTag: x{i}\n\n" for i in range(n))
    return {**MODEL, "tables/Many.tmdl": "table Many\n\tlineageTag: tt\n\n" + body}


def test_long_lists_stop_at_fifty(tmp_path):
    old = many(120)
    new = {**old, "tables/Many.tmdl": old["tables/Many.tmdl"].replace(" = ", " = 1 + ")}
    doc = report(tmp_path, {"files": old}, {"files": new})
    for text in (terminal(doc), markdown(doc)):
        assert "70 more" in text
    assert len(doc["changes"]) == 120


def test_the_markdown_fits_a_comment(tmp_path):
    long = "x" * 3000
    old = many(120)
    new = {**old, "tables/Many.tmdl": old["tables/Many.tmdl"].replace(" = ", f' = "{long}" & ')}
    md = markdown(report(tmp_path, {"files": old}, {"files": new}))
    assert len(md) < 60_000 and "What this report checked" in md


def test_incomplete_is_said_first(tmp_path):
    def spoil(root):
        (root / "Shop.Report/definition/pages/one/visuals/a/visual.json").write_text("{")

    doc = report(tmp_path, None, {"_after": spoil})
    for text in (terminal(doc), markdown(doc)):
        assert "Incomplete" in text and "definition/pages/one/visuals/a/visual.json" in text


# ---------------------------------------------------------------- what it writes


@pytest.fixture
def two(tmp_path, shop):
    return shop, build(tmp_path / "Copy", **model(("tables/Sales.tmdl", TOTAL, "")))


@pytest.mark.parametrize(
    "flags, files",
    [
        (["-o", "impact.md"], {"impact.md"}),
        (["-o", "impact.json"], {"impact.json"}),
        (["-o", "IMPACT.JSON"], {"IMPACT.JSON"}),
        (["-o", "impact", "--md", "--json"], {"impact.md", "impact.json"}),
        (["-o", "release-1.2", "--md"], {"release-1.2.md"}),
        (["-o", "impact.md", "--json"], {"impact.json"}),
        (["-o", "out/impact.md"], {"out"}),
    ],
)
def test_where_it_is_written(home, two, said, flags, files):
    go("diff", *two, *flags)
    assert {p.name for p in Path().iterdir()} == files
    out = said()
    assert "Wrote" in out and "4 visuals and 2 measures break" in out


def test_without_a_name_it_is_named_after_the_project(home, two):
    go("diff", *two, "--md")
    (f,) = Path().iterdir()
    assert re.fullmatch(r"TrailsBI Diff - Shop - \d{4}-\d\d-\d\d \d\d-\d\d\.md", f.name)


def test_a_folder_gets_the_default_name(home, two):
    Path("out").mkdir()
    go("diff", *two, "--json", "-o", "out")
    (f,) = Path("out").iterdir()
    assert f.name.startswith("TrailsBI Diff - Shop") and f.suffix == ".json"


def test_what_is_written_can_be_opened(home, two, monkeypatch):
    opened = []
    monkeypatch.setattr("webbrowser.open", opened.append)
    go("diff", *two, "--md", "--open", "-o", "a")
    assert opened == [Path("a.md").resolve().as_uri()]


def test_what_is_written(home, two):
    go("diff", *two, "--md", "--json", "-o", "impact")
    doc = json.loads(Path("impact.json").read_text(encoding="utf-8"))
    check(doc)
    assert doc["old"] == {"kind": "folder", "label": "Shop"}
    assert Path("impact.md").read_bytes().decode("utf-8") == markdown(doc)
    assert b"\r" not in Path("impact.md").read_bytes() + Path("impact.json").read_bytes()


def test_a_run_is_described(home, shop):
    go(shop, "--run", "before")
    edit(shop, UNUSED)
    go("diff", shop, "-o", "impact.json")
    old = json.loads(Path("impact.json").read_text(encoding="utf-8"))["old"]
    assert (old["kind"], old["number"], old["names"]) == ("run", 1, ["before"]) and old["when"]


def test_an_older_impact_report_is_replaced_and_no_other_file(home, two, said):
    for _ in range(2):
        go("diff", *two, "--md", "--json", "-o", "impact")
    for name, text in (("impact.md", "# Mine\n"), ("impact.json", '{"format": "trailsbi-snapshot"}')):
        for p in Path().iterdir():
            p.unlink()
        Path(name).write_text(text, encoding="utf-8")
        go("diff", *two, "--md", "--json", "-o", "impact", code=2)
        assert f"{name} is not a report of trailsbi diff" in said()
        assert [p.name for p in Path().iterdir()] == [name] and Path(name).read_text(encoding="utf-8") == text


def test_a_folder_is_no_file_name(home, two, said):
    Path("out.md").mkdir()
    go("diff", *two, "-o", "out", "--md", code=2)
    assert "is a folder" in said()


def test_no_local_path_is_written(home, tmp_path):
    a, b = (
        build(tmp_path / "Secret place" / "Shop"),
        build(tmp_path / "Secret place" / "Copy", **model(UNUSED)),
    )
    go("diff", a, b, "--md", "--json", "-o", "impact")
    for f in ("impact.md", "impact.json"):
        text = Path(f).read_text(encoding="utf-8")
        assert "Secret place" not in text and tmp_path.name not in text


def test_every_run_writes_the_same_bytes(home, two):
    got = set()
    for seed in range(6):
        env = {**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONPATH": os.pathsep.join(sys.path)}
        cmd = [sys.executable, "-m", "trailsbi", "diff", *map(str, two), "--md", "--json", "-o", f"i{seed}"]
        subprocess.run(cmd, env=env, check=True, capture_output=True)
        got.add((Path(f"i{seed}.md").read_bytes(), Path(f"i{seed}.json").read_bytes()))
    assert len(got) == 1


def test_every_kind_of_document_fits_the_schema(tmp_path):
    spoilt = lambda root: (root / "Shop.Report/definition/pages/one/page.json").write_text("{")  # noqa: E731
    for i, new in enumerate(
        (
            {},
            model(("tables/Sales.tmdl", TOTAL, "")),
            model(("roles/R.tmdl", "West", "East")),
            {"pages": edited(lambda p: visual(p, "one", "a")["position"].update(x=5))},
            {"pages": {}},
            {"_after": spoilt},
        )
    ):
        check(report(tmp_path / str(i), None, new))
        check(report(tmp_path / f"{i}b", new, None))


def test_history_keeps_the_runs_it_had(home, shop):
    go(shop)
    edit(shop, UNUSED)
    go("diff", shop)
    (p,) = history.projects()
    assert [r.number for r in history.runs(p)] == [1]


def test_a_page_of_trailsbi_1_8_is_replaced(home, two, said):
    old = "<!DOCTYPE html>\n<html><head><title>Impact of A \N{RIGHTWARDS ARROW} B \N{EN DASH} Trails for Power BI</title></head></html>\n"
    Path("impact.html").write_text(old, encoding="utf-8")
    go("diff", *two, "-o", "impact.html")
    assert "TrailsBI Diff</title>" in Path("impact.html").read_text(encoding="utf-8")
