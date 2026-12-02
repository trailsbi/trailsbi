# SPDX-License-Identifier: Apache-2.0
"""What the review of saved runs found."""
# ruff: noqa: F811

from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from test_history import SHA, change, edit, git, go, home, said, shop, stored  # noqa: F401
from test_ids import write_json
from test_snapshot import project, workspace
from trailsbi import cli, history, utils
from trailsbi.cli import main
from trailsbi.record import Recorder

SRC = Path(cli.__file__).parents[1]
DOC = {"generator": {}, "selection": {"leftOut": []}, "objects": [], "unread": [], "readiness": None}
linux = pytest.mark.skipif(os.name == "nt", reason="only where files have an owner and a mode")


def only(home):
    (found,) = history.projects()
    return found


def names(home):
    return {n: r.names for n, r in stored(home).items()}


def ends(capsys, *args, code=2):
    """What a command that fails says."""
    capsys.readouterr()
    assert main([str(a) for a in args]) == code
    got = capsys.readouterr()
    return got.out + got.err


# ---------------------------------------------------------------- C1: where the history is


def without_a_home(monkeypatch):
    for name in ("TRAILSBI_HISTORY", "CI", "TF_BUILD", "GITHUB_ACTIONS", "XDG_DATA_HOME", "LOCALAPPDATA"):
        monkeypatch.delenv(name, raising=False)

    def lost(self):
        if str(self).startswith("~"):
            raise RuntimeError("Could not determine home directory.")
        return self

    monkeypatch.setattr(Path, "expanduser", lost)


def test_without_a_home_folder_the_page_is_built(shop, home, monkeypatch, capsys):
    without_a_home(monkeypatch)
    go(shop, "-o", "page.html")
    assert Path("page.html").is_file()
    assert "This run could not be saved" in said(capsys)
    assert "home folder" in ends(capsys, "runs", shop)
    assert "home folder" in ends(capsys, "diff", shop)


def test_a_home_folder_is_not_needed_when_the_place_is_known(tmp_path, monkeypatch):
    without_a_home(monkeypatch)
    for platform, name in (("win32", "LOCALAPPDATA"), ("linux", "XDG_DATA_HOME")):
        monkeypatch.setattr(sys, "platform", platform)
        monkeypatch.setenv(name, str(tmp_path))
        assert tmp_path in history.folder().parents


def test_a_user_that_is_not_there(shop, home, monkeypatch, capsys):
    without_a_home(monkeypatch)
    monkeypatch.setenv("TRAILSBI_HISTORY", "~nosuchuser/x")
    go(shop, "-o", "page.html")
    assert Path("page.html").is_file() and "could not be saved" in said(capsys)


# ---------------------------------------------------------------- I7: what TRAILSBI_HISTORY can be


@pytest.mark.parametrize("value", ["on", "1", "yes", "runs", "./runs", "../x"])
def test_a_place_that_is_no_full_path_is_refused(shop, home, monkeypatch, capsys, value):
    monkeypatch.setenv("TRAILSBI_HISTORY", value)
    go(shop, "-o", "page.html")
    assert "This run could not be saved" in said(capsys)
    assert [p.name for p in Path.cwd().iterdir()] == ["page.html"]
    assert "full path" in ends(capsys, "runs", shop)


@pytest.mark.parametrize("value", ["none", "n", "Disabled", " off "])
def test_more_ways_to_say_off(monkeypatch, value):
    monkeypatch.setenv("TRAILSBI_HISTORY", value)
    assert history.folder() is None


@pytest.mark.parametrize("platform, name", [("linux", "XDG_DATA_HOME"), ("win32", "LOCALAPPDATA")])
def test_a_system_place_that_is_no_full_path_is_not_used(monkeypatch, platform, name):
    for v in ("TRAILSBI_HISTORY", "CI", "TF_BUILD", "GITHUB_ACTIONS"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setenv(name, "here")
    assert Path("~").expanduser() in history.folder().parents


@pytest.mark.parametrize("inside", ["Shop.SemanticModel/Copilot/h", "Shop.Report/StaticResources"])
def test_a_place_inside_a_report_or_model_is_refused(shop, home, monkeypatch, capsys, inside):
    before = sorted(shop.rglob("*"))
    monkeypatch.setenv("TRAILSBI_HISTORY", str(shop / inside))
    go(shop)
    assert "This run could not be saved" in said(capsys)
    assert sorted(shop.rglob("*")) == before


# ---------------------------------------------------------------- C2, I9: one at a time


def test_nobody_else_gets_in_while_a_run_is_saved(home, tmp_path):
    found = history.Project([str(tmp_path / "x")], "x", "x")
    inside, let = threading.Event(), threading.Event()
    real = history._write

    def slow(path, data):
        if not inside.is_set():
            inside.set()
            for f in home.rglob("lock"):  # as if it had been asleep for long
                os.utime(f, (0, 0))
            assert let.wait(20)
        real(path, data)

    with pytest.MonkeyPatch.context() as m, ThreadPoolExecutor(2) as pool:
        m.setattr(history, "_write", slow)
        one = pool.submit(history.save, home, found, {**DOC, "notes": ["1"]}, "mine")
        assert inside.wait(20)
        two = pool.submit(history.save, home, found, {**DOC, "notes": ["2"]}, "theirs")
        time.sleep(0.3)
        assert not two.done()
        let.set()
        assert sorted([one.result(20).number, two.result(20).number]) == [1, 2]
    assert names(home) == {1: ["mine"], 2: ["theirs"]}
    assert [history.load(r)["notes"] for r in stored(home).values()] == [["1"], ["2"]]


def test_a_lock_of_a_stopped_run_does_not_matter(home, shop, capsys):
    go(shop)
    for when in (0, time.time() + 1e6):  # also one made by a clock that was ahead
        for f in home.rglob("lock"):
            os.utime(f, (when, when))
        change(shop, when)
        t = time.monotonic()
        go(shop)
        assert "Saved run" in said(capsys) and time.monotonic() - t < 5


def test_waiting_too_long_says_why(home, shop, capsys, monkeypatch):
    go(shop)
    monkeypatch.setattr(history, "_LOCK_WAIT", 0.1)
    change(shop, 1)
    with history._locked(home):
        go(shop)
    assert "another TrailsBI is saving" in said(capsys)


def test_a_lock_that_cannot_be_made_is_said_at_once(home, shop, capsys):
    (home / "lock").mkdir(parents=True)
    t = time.monotonic()
    go(shop)
    assert "could not be saved" in said(capsys) and time.monotonic() - t < 5


def test_several_processes_at_once(home, tmp_path):
    script = (
        "import sys; from pathlib import Path; from trailsbi import history\n"
        f"doc = {DOC!r}\n"
        "p = history.Project(['x'], 'x', 'x')\n"
        "for i in range(8): history.save(Path(sys.argv[1]), p, {**doc, 'notes': [sys.argv[2], i]}, "
        "f'r{sys.argv[2]}-{i}')\n"
    )
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    runs = [subprocess.Popen([sys.executable, "-c", script, str(home), str(n)], env=env) for n in range(4)]
    assert [r.wait(60) for r in runs] == [0] * 4
    got = stored(home)
    assert sorted(got) == list(range(1, 33))
    for r in got.values():
        who, i = history.load(r)["notes"]
        assert r.names == [f"r{who}-{i}"]


# ---------------------------------------------------------------- C3: several drives


def test_folders_on_different_drives(home, tmp_path, monkeypatch, capsys):
    a, b = project(tmp_path / "A"), project(tmp_path / "B")
    git(a, "ref: refs/heads/main", {"refs/heads/main": SHA})
    monkeypatch.setattr("trailsbi.project._common_root", lambda folders: None)
    go(a, b)
    assert "Saved run 1" in said(capsys)
    assert stored(home)[1].commit == SHA


def test_split_does_not_ask_the_output_folder_for_its_commit(home, tmp_path, monkeypatch):
    a, b = project(tmp_path / "A"), project(tmp_path / "B")
    git(tmp_path / "out", "ref: refs/heads/other", {"refs/heads/other": SHA})
    monkeypatch.setattr("trailsbi.project._common_root", lambda folders: None)
    go(a, b, "--split", "-o", tmp_path / "out")
    assert stored(home)[1].commit == ""


def test_a_fault_in_git_does_not_lose_the_run(home, shop, monkeypatch, capsys):
    def broken(start):
        raise RuntimeError("boom")

    monkeypatch.setattr(history, "git_head", broken)
    go(shop)
    assert "Saved run 1" in said(capsys)


# ---------------------------------------------------------------- C4: deleting everything


@pytest.mark.parametrize("broken", ["000001.json", "000001.json.gz"])
@pytest.mark.parametrize("command", [["--all"], ["SHOP"]])
def test_deleting_everything_takes_what_cannot_be_read(home, shop, capsys, broken, command):
    go(shop)
    d = only(home).dir
    (d / broken).write_text("")
    said(capsys)
    go("runs", *[shop if x == "SHOP" else x for x in command], "--delete", "all")
    assert "Deleted 1 run" in said(capsys)
    assert not d.exists()


def test_a_run_that_cannot_be_deleted_is_still_listed(home, shop, capsys, monkeypatch):
    go(shop)

    def unlink(self, *a, **k):
        raise PermissionError("in use")

    with monkeypatch.context() as m:
        m.setattr(Path, "unlink", unlink)
        ends(capsys, "runs", shop, "--delete", "1", code=1)
    assert sorted(stored(home)) == [1]


# ---------------------------------------------------------------- C5: deleting the right runs


def test_all_and_a_project_do_not_go_together(home, tmp_path, capsys):
    a, b = project(tmp_path / "A"), project(tmp_path / "B")
    go(a)
    go(b)
    assert "--all" in ends(capsys, "runs", a, "--all", "--delete", "all")
    assert len(history.projects()) == 2


def test_a_project_that_is_gone_is_not_a_workspace_it_was_in(home, tmp_path, capsys):
    a, b = project(tmp_path / "A"), project(tmp_path / "B")
    go(a, b, "--run", "release")
    shutil.move(a, tmp_path / "Moved")
    assert "Not found" in ends(capsys, "runs", a, "--delete", "all")
    assert names(home) == {1: ["release"]}
    go("runs", b, a)  # both, in any order
    assert "release" in said(capsys)


def two_reports(tmp_path):
    root = project(tmp_path / "Shop")
    shutil.copytree(root / "Shop.Report", root / "Two.Report")
    go(root / "Shop.Report", "--run", "one")
    go(root / "Two.Report", "--run", "two")
    return root


def test_two_reports_of_a_folder_that_is_gone(home, tmp_path, capsys):
    root = two_reports(tmp_path)
    said(capsys)
    go("runs", "--all")
    out = said(capsys)
    assert "(Shop)" in out and "(Two)" in out
    shutil.move(root, tmp_path / "Moved")
    out = ends(capsys, "runs", root, "--delete", "all")
    assert str(root / "Shop.Report") in out and str(root / "Two.Report") in out
    assert len(history.projects()) == 2
    for target, name in ((root / "Two.Report", "two"), (root / "Shop.pbip", "one")):
        go("runs", target)
        assert name in said(capsys)


def test_the_workspace_itself_comes_before_what_was_in_it(home, tmp_path, capsys):
    root = two_reports(tmp_path)
    go(root, "--run", "both")
    shutil.move(root, tmp_path / "Moved")
    said(capsys)
    go("runs", root)
    assert "both" in said(capsys)


# ---------------------------------------------------------------- I1: runs that were changed afterwards


@pytest.mark.parametrize("how", ["empty", "cut", "another"])
def test_a_run_that_was_changed_cannot_be_used(home, shop, capsys, how):
    go(shop, "--run", "release")
    f = stored(home)[1].file
    good = f.read_bytes()
    other = gzip.compress(gzip.decompress(good).replace(b"measure", b"measurf", 1))
    f.write_bytes({"empty": b"", "cut": good[: len(good) // 2], "another": other}[how])
    edit(shop)
    for args in (["run:release", shop], ["run:1", shop], ["run:last", shop], [shop], [shop, "run:release"]):
        out = ends(capsys, "diff", *args)
        assert "Run 1 was changed after it was saved" in out and "--delete 1" in out


def test_another_run_can_still_be_used(home, shop, capsys):
    go(shop)
    edit(shop)
    go(shop)
    stored(home)[1].file.write_bytes(b"")
    change(shop, 1)
    said(capsys)
    go("diff", shop)
    assert "Before: run 2" in said(capsys)


def test_every_run_has_its_hash(home, shop):
    go(shop)
    r = stored(home)[1]
    assert r.hash == hashlib.sha256(r.file.read_bytes()).hexdigest()


# ---------------------------------------------------------------- I2: one report, given in two ways


def test_the_same_report_under_another_name_is_no_change(home, shop, capsys):
    write_json(shop / "Sales 2026.pbip", {"artifacts": [{"report": {"path": "Shop.Report"}}]})
    for target in (shop / "Sales 2026.pbip", shop / "Shop.Report", shop / "Sales 2026.pbip"):
        go(target)
    assert sorted(stored(home)) == [1]
    edit(shop)
    go(shop / "Shop.Report")
    said(capsys)
    go("diff", shop / "Sales 2026.pbip")
    assert "Before: run 1" in said(capsys)


# ---------------------------------------------------------------- I4: what a failed save leaves


def test_an_old_run_that_cannot_be_removed(home, shop, capsys, monkeypatch):
    for i in range(20):
        change(shop, i)
        go(shop)
    real = Path.unlink

    def unlink(self, *a, **k):
        if self.name == "000001.json.gz":
            raise PermissionError("in use")
        real(self, *a, **k)

    said(capsys)
    change(shop, 20)
    with monkeypatch.context() as m:
        m.setattr(Path, "unlink", unlink)
        go(shop)
    out = said(capsys)
    assert "Saved run 21" in out and "could not" not in out
    assert 1 in stored(home)
    change(shop, 21)
    go(shop)
    assert sorted(stored(home)) == list(range(3, 23))


# ---------------------------------------------------------------- I5: no other machine is asked


def watch(monkeypatch):
    """Every path on another machine that something looks at; nothing is really looked at."""
    seen = []
    for name in ("is_file", "is_dir", "exists", "resolve", "read_text", "read_bytes", "stat", "lstat"):
        real = getattr(Path, name)

        def look(self, *a, real=real, name=name, **k):
            if str(self).replace("\\", "/").startswith("//"):
                seen.append((name, str(self)))
                raise OSError("stopped")
            return real(self, *a, **k)

        monkeypatch.setattr(Path, name, look)
    for name in ("stat", "lstat", "open"):
        real = getattr(os, name)

        def low(path, *a, real=real, name=name, **k):
            if str(path).replace("\\", "/").startswith("//"):
                seen.append((name, str(path)))
                raise OSError("stopped")
            return real(path, *a, **k)

        monkeypatch.setattr(os, name, low)
    return seen


AWAY = ["//attacker/share/x", "\\\\attacker\\share\\x", "/\\attacker/share/x", "//?/UNC/attacker/share/x"]


@pytest.mark.parametrize("path", AWAY)
def test_git_asks_no_other_machine(tmp_path, monkeypatch, path):
    git(tmp_path / "a", f"ref: {path}", {})
    git(tmp_path / "b", "ref: refs/heads/main", {"commondir": path})
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / ".git").write_text(f"gitdir: {path}\n")
    seen = watch(monkeypatch)
    assert [history.git_head(tmp_path / x) for x in "abc"] == [("", ""), ("", "main"), ("", "")]
    assert seen == []


@pytest.mark.parametrize("path", AWAY)
def test_a_project_asks_no_other_machine(home, tmp_path, monkeypatch, capsys, path):
    root = project(tmp_path / "Shop")
    write_json(
        root / "Shop.Report" / "definition.pbir",
        {"version": "4.0", "datasetReference": {"byPath": {"path": path}}},
    )
    shutil.copytree(root, tmp_path / "WS" / "A")
    shutil.copytree(root, tmp_path / "WS" / "B")
    other = project(tmp_path / "Other")
    write_json(other / "Other.pbip", {"artifacts": [{"report": {"path": path}}]})
    seen = watch(monkeypatch)
    for target in (root, root / "Shop.Report", tmp_path / "WS"):
        capsys.readouterr()
        go(target, "-o", "page.html")
        assert "another machine" in capsys.readouterr().err
    main([str(other / "Other.pbip"), "-o", "page.html"])
    assert seen == []


def test_paths_in_a_project():
    base = Path("C:/a/b") if os.name == "nt" else Path("/a/b")
    assert utils.joined(base, "../M") == base / "../M"
    for bad in (*AWAY, 5, None, "a\0b", ""):
        assert utils.joined(base, bad) is None


@pytest.mark.skipif(os.name != "nt", reason="shares are Windows's")
def test_a_project_on_a_share_may_name_that_share():
    base = Path("//server/share/Shop.Report")
    assert utils.joined(base, "//SERVER/share/M") == Path("//SERVER/share/M")
    for other in ("//server/other/M", "//?/UNC/server/share/M", "//./pipe/x"):
        assert utils.joined(base, other) is None


@pytest.mark.parametrize(
    "ref", ["refs/../../x", "/etc/passwd", "refs/heads/a b", "refs/heads/\x1b[31m", "HEAD", "refs/heads/a:b"]
)
def test_a_branch_with_an_impossible_name(tmp_path, ref):
    git(tmp_path, f"ref: {ref}", {"x": SHA, "HEAD2": SHA})
    assert history.git_head(tmp_path) == ("", "")


@linux
@pytest.mark.parametrize("name", ["HEAD", "refs/heads/main", "packed-refs", "commondir"])
def test_a_pipe_in_git_does_not_hang(tmp_path, name):
    git(tmp_path, "ref: refs/heads/main", {})
    f = tmp_path / ".git" / name
    f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists():
        f.unlink()
    os.mkfifo(f)
    with ThreadPoolExecutor(1) as pool:
        assert pool.submit(history.git_head, tmp_path).result(20)[0] == ""


# ---------------------------------------------------------------- I6: *


def test_a_star_works_for_every_command(home, tmp_path, capsys):
    a = project(tmp_path / "ws" / "A")
    project(tmp_path / "ws" / "B")
    star = str(tmp_path / "ws" / "*")
    go(star, "--run", "release")
    edit(a)
    said(capsys)
    go("runs", star)
    assert "release" in said(capsys)
    go("diff", star)
    assert "Before: run 1" in said(capsys)
    go("diff", "run:release", star)
    assert "Before: run 1" in said(capsys)


# ---------------------------------------------------------------- I8: incomplete runs


def spoil(root):
    (root / "Shop.Report" / "definition" / "version.json").write_text("{", encoding="utf-8")


def test_incomplete_runs_do_not_push_out_complete_ones(home, shop):
    go(shop)
    spoil(shop)
    for i in range(22):
        change(shop, i)
        go(shop)
    assert sorted(stored(home)) == [1, *range(4, 24)]


def test_only_incomplete_runs_says_so(home, shop, capsys):
    spoil(shop)
    go(shop)
    change(shop, 1)
    assert "incomplete" in ends(capsys, "diff", shop)
    assert "incomplete" in ends(capsys, "diff", "run:last", shop)


# ---------------------------------------------------------------- I10: --split


def test_a_fault_while_reading_again_for_the_saved_run(home, tmp_path, monkeypatch, capsys):
    root = workspace(tmp_path / "WS")
    real = cli._analyse

    def broken(project, several, spec, rec=None, *more, **kw):
        if rec is not None and rec.root:
            raise PermissionError("file locked")
        return real(project, several, spec, rec, *more, **kw)

    monkeypatch.setattr(cli, "_analyse", broken)
    go(root, "--split", "-o", "pages")
    assert "This run could not be saved: file locked" in said(capsys)
    assert len(list(Path("pages").glob("*.html"))) > 1


# ---------------------------------------------------------------- I11: a second report


def test_a_second_report_in_the_folder(home, shop, capsys):
    go(shop, "--run", "release")
    shutil.copytree(shop / "Shop.Report", shop / "New.Report")
    said(capsys)
    go("runs", shop)
    assert "give the path of the report" in said(capsys)
    for args in (["diff", shop], ["diff", "run:release", shop], ["diff", "run:last", shop]):
        assert "give the path of the report" in ends(capsys, *args)
    go("diff", "run:release", shop, "--project", shop / "Shop.Report")
    assert "Before: run 1" in said(capsys)


# ---------------------------------------------------------------- small ones


def test_the_first_message_comes_with_the_first_run_that_is_saved(home, shop, capsys, monkeypatch):
    home.mkdir()
    with monkeypatch.context() as m:
        m.setattr(history, "_write", lambda *a: 1 / 0)
        go(shop)
    assert "--no-save" not in said(capsys)
    go(shop)
    assert "--no-save skips one run" in said(capsys)


@pytest.mark.parametrize(
    "a, b",
    [
        (["-m", "North", "-m", "South"], ["-m", "south,NORTH"]),
        (["-m", "North"], ["-m", "North", "-m", "north"]),
    ],
)
def test_a_choice_spelled_in_another_way(home, tmp_path, capsys, a, b):
    root = workspace(tmp_path / "WS")
    go(root, *a)
    go(root, *b)
    assert "Nothing changed since run 1" in said(capsys)


def test_a_filter_spelled_in_another_way(home, shop, tmp_path, capsys):
    for pages in (["Detail", "Det*"], ["det*", "DETAIL", "detail"]):
        write_json(tmp_path / "f.json", {"filter": {"exclude": {"pages": {"*": pages}}}})
        go(shop, "--filter", tmp_path / "f.json")
    assert "Nothing changed since run 1" in said(capsys)
    write_json(tmp_path / "f.json", {"filter": {"include": {"pages": {"*": ["Detail", "Det*"]}}}})
    go(shop, "--filter", tmp_path / "f.json")
    assert sorted(stored(home)) == [1, 2]


def test_what_was_left_out_still_counts(home, tmp_path):
    a, b = history.Project(["x"], "x", "x"), {**DOC, "selection": {"leftOut": [{"id": "1"}]}}
    assert history.digest_of(DOC) != history.digest_of(b) and a


def test_control_characters_are_not_printed(home, shop, capsys):
    go(shop)
    r = stored(home)[1]
    about = json.loads(r.about.read_text())
    about["selection"]["models"] = ["\x1b[31mred\nrow"]
    r.about.write_text(json.dumps(about))
    d = only(home).dir / "project.json"
    d.write_text(json.dumps({**json.loads(d.read_text()), "folder": "a\x1b[31m\nb"}))
    said(capsys)
    go("runs", shop)
    go("runs", "--all")
    out = said(capsys)
    assert "\x1b" not in out and "red" in out and "\nrow" not in out and "\nb" not in out


def test_deleting_while_saving(home):
    p = history.Project(["x"], "x", "x")

    def saves(i):
        for n in range(20):
            history.save(home, p, {**DOC, "notes": [i, n]})

    def deletes(_):
        for _n in range(20):
            history.delete_all(history.stored(home, p))

    with ThreadPoolExecutor(4) as pool:
        for f in [pool.submit(saves, 1), pool.submit(saves, 2), pool.submit(deletes, 0)]:
            f.result(60)


def test_a_bad_name_from_python(home, shop):
    with pytest.raises(history.HistoryError):
        cli.run(shop, save=True, run_name="7")
    with pytest.raises(history.HistoryError):
        history.save(home, history.Project(["x"], "x", "x"), DOC, "7")


def test_the_runs_of_a_project_that_was_moved(home, shop, tmp_path, capsys):
    go(shop, "--run", "release")
    new = tmp_path / "Moved"
    shutil.move(shop, new)
    edit(new)
    said(capsys)
    for old in ("run:release", "run:1", "run:last"):
        go("diff", old, new, "--project", shop)
        assert "Before: run 1" in said(capsys)
    go("diff", new, "--project", shop)
    assert "Before: run 1" in said(capsys)


def test_many_projects_are_listed_fast(home, shop, monkeypatch):
    for i in range(20):
        change(shop, i)
        go(shop)
    d = only(home).dir
    for i in range(30):
        shutil.copytree(d, home / f"{i:016x}")
    read = []
    real = history._read_json
    monkeypatch.setattr(history, "_read_json", lambda p: read.append(p) or real(p))
    go("runs", "--all")
    assert len(read) <= 31 * 2


def test_on_a_build_server_the_reason_is_right(home, shop, capsys, monkeypatch):
    monkeypatch.delenv("TRAILSBI_HISTORY")
    for v in ("CI", "GITHUB_ACTIONS"):  # set where these tests run on GitHub
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("TF_BUILD", "True")
    go(shop, "--run", "x")
    assert "TF_BUILD" in said(capsys)
    for command in ("runs", "diff"):
        assert "TF_BUILD" in ends(capsys, command, shop)


@pytest.mark.parametrize("command", [["runs", "--all"], ["runs", "SHOP"], ["diff", "SHOP"]])
def test_a_history_that_is_a_file(home, shop, capsys, command):
    home.write_text("a file")
    assert "not a folder" in ends(capsys, *[shop if x == "SHOP" else x for x in command])


def test_a_recorder_that_is_not_to_save_never_looks_for_the_place(monkeypatch):
    without_a_home(monkeypatch)
    rec = Recorder(None, False)
    assert rec.root is None and not rec.off
