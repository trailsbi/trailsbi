# SPDX-License-Identifier: Apache-2.0
"""Saved runs: every run leaves a snapshot on the machine, to compare with later."""

from __future__ import annotations

import datetime as dt
import gzip
import json
import os
import stat
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from conftest import page_data
from test_ids import write_json
from test_snapshot import MODEL, R, project, take, workspace
from trailsbi import history
from trailsbi.cli import main
from trailsbi.cli import run as build_page

TOP = "C:/" if os.name == "nt" else "/"


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The history folder, and a current folder pages can be written to."""
    folder = tmp_path / "history"
    monkeypatch.setenv("TRAILSBI_HISTORY", str(folder))
    here = tmp_path / "here"
    here.mkdir()
    monkeypatch.chdir(here)
    return folder


@pytest.fixture
def shop(tmp_path):
    return project(tmp_path / "Shop")


def edit(root, old="measure Goal = 5", new="measure Goal = 6"):
    f = root / "Shop.SemanticModel" / "definition" / "tables" / "Sales.tmdl"
    text = f.read_text(encoding="utf-8")
    assert old in text
    f.write_text(text.replace(old, new), encoding="utf-8")


def change(root, n):
    f = root / "Shop.SemanticModel" / "definition" / "tables" / "N.tmdl"
    f.write_text(f"table N\n\n\tmeasure N = {n}\n", encoding="utf-8")


def go(*args):
    assert main([str(a) for a in args]) == 0


def stored(home):
    """Every run in the history, by number (of the one project there is)."""
    (found,) = history.projects()
    return {r.number: r for r in history.runs(found)}


def said(capsys):
    return capsys.readouterr().out


# ---------------------------------------------------------------- where


@pytest.mark.parametrize("value", ["off", "OFF", "0", "false", "no"])
def test_it_can_be_turned_off_for_a_machine(monkeypatch, value):
    monkeypatch.setenv("TRAILSBI_HISTORY", value)
    assert history.folder() is None


def test_it_can_be_moved(monkeypatch, tmp_path):
    monkeypatch.setenv("TRAILSBI_HISTORY", str(tmp_path / "runs"))
    assert history.folder() == tmp_path / "runs"


@pytest.mark.parametrize("name", ["CI", "TF_BUILD", "GITHUB_ACTIONS"])
def test_a_build_server_saves_nothing_unless_it_has_a_folder(monkeypatch, tmp_path, name):
    monkeypatch.delenv("TRAILSBI_HISTORY")
    monkeypatch.setenv(name, "true")
    assert history.folder() is None
    monkeypatch.setenv("TRAILSBI_HISTORY", str(tmp_path))
    assert history.folder() == tmp_path


@pytest.mark.parametrize(
    "platform, env, want",
    [
        ("win32", {"LOCALAPPDATA": f"{TOP}local"}, f"{TOP}local/TrailsBI/runs"),
        ("darwin", {}, "~/Library/Application Support/TrailsBI/runs"),
        ("linux", {"XDG_DATA_HOME": f"{TOP}data"}, f"{TOP}data/trailsbi/runs"),
        ("linux", {}, "~/.local/share/trailsbi/runs"),
    ],
)
def test_the_standard_place(monkeypatch, platform, env, want):
    for name in ("TRAILSBI_HISTORY", "CI", "TF_BUILD", "GITHUB_ACTIONS", "LOCALAPPDATA", "XDG_DATA_HOME"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(sys, "platform", platform)
    assert history.folder() == Path(want).expanduser()


# ---------------------------------------------------------------- saving


def test_every_run_is_saved(home, shop, capsys):
    go(shop)
    assert "Saved run 1\n" in said(capsys)
    edit(shop)
    go(shop)
    assert "Saved run 2\n" in said(capsys)
    got = stored(home)
    assert sorted(got) == [1, 2]
    assert history.load(got[2]) == take(shop)[0]
    assert history.load(got[1]) != history.load(got[2])


def test_the_first_run_says_where_and_how_to_turn_it_off(home, shop, capsys):
    go(shop)
    out = said(capsys)
    for text in (
        str(home),
        "--no-save",
        "TRAILSBI_HISTORY=off",
        "never reads imported data",
        "Nothing leaves this machine",
    ):
        assert text in out
    edit(shop)
    go(shop)
    out = said(capsys)
    assert "--no-save" not in out and str(home) not in out


def test_a_run_says_what_it_was(home, shop):
    before = dt.datetime.now(dt.timezone.utc)
    go(shop, "--run", "release-12")
    r = stored(home)[1]
    assert before <= r.when <= dt.datetime.now(dt.timezone.utc)
    doc = history.load(r)
    assert (r.names, r.complete, r.objects) == (["release-12"], True, len(doc["objects"]))
    assert r.readiness == doc["readiness"]["score"]
    assert r.selection == {
        "models": [],
        "reports": [],
        "workspaces": [],
        "withReports": False,
        "filter": None,
    }


def test_the_project_is_not_changed(home, shop):
    before = {p: p.stat().st_mtime_ns for p in shop.rglob("*")}
    go(shop)
    assert {p: p.stat().st_mtime_ns for p in shop.rglob("*")} == before


def test_where_the_project_is_stays_in_the_history(home, tmp_path):
    root = project(tmp_path / "Secret place")
    go(root, "-o", "page.html")
    assert "Secret place" not in Path("page.html").read_text(encoding="utf-8")
    (found,) = history.projects()
    assert found.paths and "Secret place" in found.folder
    assert "Secret place" not in json.dumps(history.load(history.runs(found)[0]))


def test_the_page_is_the_same_with_and_without(home, shop):
    go(shop, "-o", "a.html")
    go(shop, "-o", "b.html", "--no-save")
    a, b = (page_data(Path(f).read_text(encoding="utf-8")) for f in ("a.html", "b.html"))
    for d in (a, b):
        d["meta"].pop("generated")
        d["meta"].pop("name")
    assert a == b


def test_no_save_saves_nothing(home, shop, capsys):
    go(shop, "--no-save")
    assert not home.exists() and "Saved" not in said(capsys)


def test_turned_off_saves_nothing(home, shop, capsys, monkeypatch):
    monkeypatch.setenv("TRAILSBI_HISTORY", "off")
    go(shop)
    assert not home.exists() and "aved run" not in said(capsys)


def test_a_name_when_turned_off_says_so(home, shop, capsys, monkeypatch):
    monkeypatch.setenv("TRAILSBI_HISTORY", "off")
    go(shop, "--run", "release-12")
    assert "not saved" in said(capsys)


def test_the_python_function_saves_only_when_told_to(home, shop):
    build_page(shop)
    assert not home.exists()
    build_page(shop, save=True)
    assert sorted(stored(home)) == [1]


def test_listing_saves_nothing(home, shop):
    go(shop, "--list")
    assert not home.exists()


def test_embed_saves_a_run(home, fixtures, tmp_path):
    import shutil

    shutil.copytree(fixtures / "Shop", tmp_path / "Other")
    go(tmp_path / "Other", "--embed")
    assert len(history.projects()) == 1


def test_split_saves_one_run_of_everything(home, tmp_path, capsys):
    root = workspace(tmp_path / "WS")
    go(root, "--split", "-o", "pages")
    out = said(capsys)
    assert out.count("Saved run") == 1
    assert history.load(stored(home)[1]) == take(root)[0]
    go(root)
    assert "Nothing changed since run 1" in said(capsys)


def test_a_failed_build_saves_nothing(home, tmp_path):
    assert main([str(tmp_path / "nowhere")]) == 2
    assert not home.exists()


# ---------------------------------------------------------------- nothing changed


def test_a_run_that_changes_nothing_is_not_saved_again(home, shop, capsys):
    go(shop)
    go(shop)
    assert "Nothing changed since run 1, so no new run was saved" in said(capsys)
    assert sorted(stored(home)) == [1]


def test_a_newer_trailsbi_alone_is_no_change(home, shop, monkeypatch):
    go(shop)
    monkeypatch.setattr("trailsbi.snapshot.VERSION", "9.9.9")
    go(shop)
    assert sorted(stored(home)) == [1]


def test_going_back_is_a_change(home, shop):
    go(shop)
    edit(shop)
    go(shop)
    edit(shop, "measure Goal = 6", "measure Goal = 5")
    go(shop)
    assert sorted(stored(home)) == [1, 2, 3]


def test_a_name_for_a_run_that_changes_nothing_goes_to_the_saved_one(home, shop, capsys):
    go(shop, "--run", "one")
    go(shop, "--run", "two")
    assert "Nothing changed since run 1, so it is now also called two" in said(capsys)
    assert stored(home)[1].names == ["one", "two"]


# ---------------------------------------------------------------- names


@pytest.mark.parametrize("name", ["release-12", "v1.2_final", "14a", "RC"])
def test_a_good_name(name):
    history.check_name(name)


@pytest.mark.parametrize("name", ["14", "last", "LAST", "all", "a b", "a/b", "", "-x", "é", "a:b"])
def test_a_bad_name(name):
    with pytest.raises(history.HistoryError):
        history.check_name(name)


def test_a_number_as_a_name_stops_before_anything_is_built(home, shop, capsys):
    assert main([str(shop), "--run", "14"]) == 2
    err = capsys.readouterr().err
    assert "14 is a run number" in err and "--run release-14" in err
    assert list(Path.cwd().iterdir()) == []


def test_a_name_that_is_taken_gets_a_number(home, shop, capsys):
    go(shop, "--run", "Live")
    for i, name in enumerate(("live-1", "live-2"), 1):
        change(shop, i)
        said(capsys)
        go(shop, "--run", "live")
        out = said(capsys)
        assert f"Saved run {i + 1} ({name})" in out
        assert f"Run 1 is called live already, so this one is called {name}." in out
    assert {n: r.names for n, r in stored(home).items()} == {1: ["Live"], 2: ["live-1"], 3: ["live-2"]}


def test_the_same_name_for_the_same_run_changes_nothing(home, shop, capsys):
    go(shop, "--run", "live")
    said(capsys)
    go(shop, "--run", "live")
    assert "already" not in said(capsys) and stored(home)[1].names == ["live"]


def test_a_taken_name_for_a_run_that_changes_nothing(home, shop, capsys):
    go(shop, "--run", "live")
    edit(shop)
    for _ in range(3):
        go(shop, "--run", "live")
    assert {n: r.names for n, r in stored(home).items()} == {1: ["live"], 2: ["live-1"]}


def test_a_name_with_a_number_that_is_taken_too(home, shop):
    for i, name in enumerate(("live", "live-1", "live")):
        change(shop, i)
        go(shop, "--run", name)
    assert [r.names for r in stored(home).values()] == [["live"], ["live-1"], ["live-2"]]


def test_run_and_no_save_do_not_go_together(home, shop, capsys):
    assert main([str(shop), "--run", "x", "--no-save"]) == 2
    assert "--no-save" in capsys.readouterr().err


# ---------------------------------------------------------------- which project, which selection


def test_the_same_project_however_it_is_named(home, shop, monkeypatch):
    write_json(shop / "Other name.pbip", {"artifacts": [{"report": {"path": "Shop.Report"}}]})
    for i, target in enumerate((shop, shop / "Other name.pbip", shop / "Shop.Report")):
        change(shop, i)
        go(target)
    monkeypatch.chdir(shop)
    change(shop, 9)
    go("-o", "../here/p.html")
    assert sorted(stored(home)) == [1, 2, 3, 4]


def test_two_projects_have_runs_of_their_own(home, tmp_path):
    for name in ("A", "B"):
        go(project(tmp_path / name))
    assert [[r.number for r in history.runs(p)] for p in history.projects()] == [[1], [1]]


def test_a_selection_is_compared_with_its_own_runs(home, tmp_path, capsys):
    root = workspace(tmp_path / "WS")
    go(root)
    go(root, "--model", "North")
    go(root)
    assert "Nothing changed since run 1" in said(capsys)
    go(root, "--model", "North")
    assert "Nothing changed since run 2" in said(capsys)
    assert stored(home)[2].selection["models"] == ["North"]


def test_a_filter_is_a_selection(home, shop, tmp_path):
    go(shop)
    write_json(tmp_path / "f.json", {"filter": {"exclude": {"pages": {"*": ["Detail"]}}}})
    go(shop, "--filter", tmp_path / "f.json")
    assert sorted(stored(home)) == [1, 2]


def test_two_folders_are_one_project_in_any_order(home, tmp_path):
    a, b = (project(tmp_path / n) for n in ("A", "B"))
    go(a, b)
    change(a, 1)
    go(b, a)
    assert sorted(stored(home)) == [1, 2]


# ---------------------------------------------------------------- how many are kept


def test_the_latest_twenty_unnamed_runs_are_kept(home, shop):
    go(shop, "--run", "keep")
    for i in range(22):
        change(shop, i)
        go(shop)
    assert sorted(stored(home)) == [1, *range(4, 24)]


def test_a_number_is_not_used_again(home, shop):
    go(shop)
    edit(shop)
    go(shop)
    go("runs", shop, "--delete", "2")
    edit(shop, "measure Goal = 6", "measure Goal = 7")
    go(shop)
    assert sorted(stored(home)) == [1, 3]


# ---------------------------------------------------------------- what can go wrong


def test_a_folder_that_cannot_be_written_does_not_stop_the_build(home, shop, capsys):
    home.write_text("a file, not a folder")
    go(shop, "-o", "page.html")
    got = capsys.readouterr()
    assert Path("page.html").is_file()
    assert "This run could not be saved" in got.out + got.err


def test_a_fault_while_saving_does_not_stop_the_build(home, shop, capsys, monkeypatch):
    def broken(*_args, **_kw):
        raise ValueError("boom")

    for name in ("item_ids", "identify", "snapshot"):
        with monkeypatch.context() as m:
            m.setattr(f"trailsbi.record.{name}", broken)
            go(shop, "-o", "page.html")
        assert "This run could not be saved: boom" in "".join(capsys.readouterr())
        assert Path("page.html").is_file()
        Path("page.html").unlink()


def test_a_run_with_a_file_that_cannot_be_read_is_marked(home, shop, capsys):
    file = shop / "Shop.Report" / "definition" / "pages" / "one" / "visuals" / "a" / "visual.json"
    file.write_text("{", encoding="utf-8")
    go(shop)
    assert "Saved run 1, marked incomplete" in said(capsys)
    assert stored(home)[1].complete is False
    assert history.load(stored(home)[1])["unread"][0]["item"] == R


def test_a_broken_file_in_the_history_hides_only_itself(home, shop):
    go(shop)
    edit(shop)
    go(shop)
    (found,) = history.projects()
    next(found.dir.glob("*1.json")).write_text("{", encoding="utf-8")
    assert sorted(stored(home)) == [2]
    edit(shop, "measure Goal = 6", "measure Goal = 7")
    go(shop)
    assert sorted(stored(home)) == [2, 3]


def test_two_builds_at_once_get_numbers_of_their_own(home):
    found = history.Project([str(home / "x")], "x", str(home))
    doc = {"generator": {}, "selection": {"leftOut": []}, "objects": [], "unread": [], "readiness": None}

    def one(i):
        return history.save(home, found, {**doc, "notes": [str(i)]}).number

    with ThreadPoolExecutor(8) as pool:
        numbers = list(pool.map(one, range(16)))
    assert sorted(numbers) == list(range(1, 17))


@pytest.mark.skipif(os.name == "nt", reason="Windows folders in the profile are the user's own already")
def test_only_the_user_can_read_it(home, shop):
    go(shop)
    for p in (home, *home.rglob("*")):
        assert not stat.S_IMODE(p.stat().st_mode) & 0o077, p


def test_runs_are_small_files(home, shop):
    go(shop)
    (found,) = history.projects()
    (file,) = found.dir.glob("*.json.gz")
    assert json.loads(gzip.decompress(file.read_bytes()))["format"] == "trailsbi-snapshot"


# ---------------------------------------------------------------- Git


SHA = "0123456789abcdef0123456789abcdef01234567"


def git(root, head, files):
    for name, text in {"HEAD": head, **files}.items():
        f = root / ".git" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text + "\n", encoding="utf-8")


@pytest.mark.parametrize(
    "head, files, want",
    [
        ("ref: refs/heads/feature/x", {"refs/heads/feature/x": SHA}, (SHA, "feature/x")),
        ("ref: refs/heads/main", {"packed-refs": f"# pack-refs\n{SHA} refs/heads/main"}, (SHA, "main")),
        (SHA, {}, (SHA, "")),
        ("ref: refs/heads/new", {}, ("", "new")),
        ("nonsense", {}, ("", "")),
    ],
)
def test_the_commit_and_branch_are_read_without_git(tmp_path, head, files, want):
    git(tmp_path, head, files)
    (tmp_path / "a" / "b").mkdir(parents=True)
    assert history.git_head(tmp_path / "a" / "b") == want


def test_a_worktree(tmp_path):
    git(tmp_path / "repo", "ref: refs/heads/main", {"refs/heads/side": SHA})
    inside = tmp_path / "repo" / ".git" / "worktrees" / "w"
    inside.mkdir(parents=True)
    (inside / "HEAD").write_text("ref: refs/heads/side\n")
    (inside / "commondir").write_text("../..\n")
    (tmp_path / "w").mkdir()
    (tmp_path / "w" / ".git").write_text(f"gitdir: {inside}\n")
    assert history.git_head(tmp_path / "w") == (SHA, "side")


def test_a_run_has_its_commit(home, shop):
    git(shop, "ref: refs/heads/main", {"refs/heads/main": SHA})
    go(shop)
    assert (stored(home)[1].commit, stored(home)[1].branch) == (SHA, "main")


# ---------------------------------------------------------------- trailsbi runs


def test_runs_lists_them_latest_first(home, shop, capsys):
    go(shop, "--run", "release-12")
    edit(shop)
    go(shop)
    said(capsys)
    go("runs", shop)
    lines = said(capsys).splitlines()
    assert lines[0].split() == ["#", "When", "Name", "Objects", "Readiness"]
    first, second = lines[1].split(), lines[2].split()
    assert first[0] == "2" and second[0] == "1" and "release-12" in second
    r = stored(home)[1]
    assert f"{r.when.astimezone():%d %b %Y %H:%M}" in lines[2]
    assert str(r.objects) in second and f"{r.readiness}%" in second


def test_runs_uses_the_current_folder(home, shop, capsys, monkeypatch):
    go(shop, "--run", "here")
    monkeypatch.chdir(shop)
    said(capsys)
    go("runs")
    assert "here" in said(capsys)


def test_runs_says_what_was_selected_and_what_is_incomplete(home, tmp_path, capsys):
    root = workspace(tmp_path / "WS")
    (root / "South" / "South.Report" / "definition" / "pages" / "one" / "page.json").write_text("{")
    go(root, "--model", "North", "--with-reports")
    go(root)
    said(capsys)
    go("runs", root)
    lines = said(capsys).splitlines()
    assert "incomplete" in lines[1]
    assert "--model North --with-reports" in lines[2]


def test_runs_without_any(home, shop, capsys):
    go("runs", shop)
    assert "No saved runs" in said(capsys)


def test_runs_all_lists_every_project(home, tmp_path, capsys):
    for name in ("A", "B"):
        go(project(tmp_path / name))
    said(capsys)
    go("runs", "--all")
    out = said(capsys)
    assert str(tmp_path / "A") in out and str(tmp_path / "B") in out and out.count("1 run") == 2


@pytest.mark.parametrize("ref", ["1", "release-12", "RELEASE-12"])
def test_runs_deletes_one(home, shop, capsys, ref):
    go(shop, "--run", "release-12")
    edit(shop)
    go(shop)
    go("runs", shop, "--delete", ref)
    assert "Deleted run 1 (release-12)" in said(capsys)
    assert sorted(stored(home)) == [2]
    (found,) = history.projects()
    assert len(list(found.dir.glob("*.gz"))) == 1


@pytest.mark.parametrize("ref", ["2", "release", "release-1*", "", "0", "01"])
def test_runs_deletes_nothing_for_a_name_that_is_not_there(home, shop, capsys, ref):
    go(shop, "--run", "release-12")
    assert main(["runs", str(shop), "--delete", ref]) == 2
    assert "No saved run" in capsys.readouterr().err
    assert sorted(stored(home)) == [1]


def test_runs_deletes_all_of_a_project(home, tmp_path, capsys):
    a, b = (project(tmp_path / n) for n in ("A", "B"))
    go(a, "--run", "x")
    go(b)
    go("runs", a, "--delete", "all")
    assert "Deleted 1 run" in said(capsys)
    assert [p.folder for p in history.projects()] == [str(b)]


def test_runs_deletes_everything(home, tmp_path):
    for name in ("A", "B"):
        go(project(tmp_path / name))
    go("runs", "--all", "--delete", "all")
    assert history.projects() == []


def test_runs_all_deletes_only_all(home, shop, capsys):
    go(shop)
    assert main(["runs", "--all", "--delete", "1"]) == 2
    assert sorted(stored(home)) == [1]


def test_the_runs_of_a_project_that_is_gone_can_be_seen_and_deleted(home, tmp_path, capsys):
    import shutil

    root = project(tmp_path / "Shop")
    go(root, "--run", "x")
    shutil.rmtree(root)
    said(capsys)
    go("runs", root)
    assert "x" in said(capsys).split()
    go("runs", root, "--delete", "all")
    assert history.projects() == []


def test_runs_when_turned_off_says_so(home, shop, capsys, monkeypatch):
    monkeypatch.setenv("TRAILSBI_HISTORY", "off")
    assert main(["runs", str(shop)]) == 2
    assert "TRAILSBI_HISTORY" in capsys.readouterr().err


def test_a_folder_called_runs(home, tmp_path, monkeypatch):
    project(tmp_path / "runs")
    monkeypatch.chdir(tmp_path)
    go("./runs", "-o", "page.html")
    assert (tmp_path / "page.html").is_file()


def test_the_tests_never_use_the_real_history():
    assert os.environ["TRAILSBI_HISTORY"] == "off" and MODEL
