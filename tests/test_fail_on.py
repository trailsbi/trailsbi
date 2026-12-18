# SPDX-License-Identifier: Apache-2.0
"""trailsbi diff --fail-on: which conditions there are, when each is met, and the exit code."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from test_diff import Compare, build, model, swap, whole
from test_diff_command import TOTAL, UNUSED, edit
from trailsbi import fail_on
from trailsbi.cli import main
from trailsbi.impact import impact

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("TRAILSBI_HISTORY", str(tmp_path / "history"))
    here = tmp_path / "here"
    here.mkdir()
    monkeypatch.chdir(here)
    return here


@pytest.fixture
def shop(tmp_path):
    return build(tmp_path / "Shop")


@pytest.fixture
def breaks(tmp_path):
    """A copy of the shop in which removing a measure breaks 4 visuals and 2 measures."""
    return build(tmp_path / "Breaks", **model(("tables/Sales.tmdl", TOTAL, "")))


@pytest.fixture
def harmless(tmp_path):
    """A copy of the shop in which a measure no one uses changed."""
    return build(tmp_path / "Harmless", **model(UNUSED))


def diff(*args, code):
    assert main(["diff", *(str(a) for a in args)]) == code


def failing(*conditions):
    return [x for c in conditions for x in ("--fail-on", c)]


# ---------------------------------------------------------------- the conditions


def test_conditions_are_repeated_or_separated_by_commas():
    got = fail_on.parse(["error, new-warning:3", "readiness:75", "measures_not_used_in_reports:2"])
    assert [(c.word, c.limit) for c in got] == [
        ("error", None),
        ("new-warning", 3),
        ("readiness", 75),
        ("MEASURES_NOT_USED_IN_REPORTS", 2),
    ]


@pytest.mark.parametrize(
    "condition, says",
    [
        ("errors", "is no condition"),
        ("warning>10", "is no condition"),
        ("NO_SUCH_RULE", "is no condition"),
        ("broken:3", "takes no number"),
        ("new-broken:1", "takes no number"),
        ("readiness", "readiness:75"),
        ("readiness:101", "out of 100"),
        ("warning:ten", "whole number"),
        ("warning:-1", "whole number"),
    ],
)
def test_a_wrong_condition_stops_before_anything_is_read(home, condition, says, capsys):
    with pytest.raises(SystemExit) as stop:
        main(["diff", "nowhere", "elsewhere", "--fail-on", condition])
    assert stop.value.code == 2
    err = capsys.readouterr().err
    assert says in err and "nowhere" not in err


def test_every_rule_a_build_makes_is_known(tmp_path):
    known = fail_on.rules()
    for root in (build(tmp_path / "Shop"), *(FIXTURES / f for f in ("Shop", "CalcGroups", "Legacy"))):
        assert {r["id"] for r in whole(root)["rules"]} <= known, root


# ---------------------------------------------------------------- on the command line


def test_without_fail_on_it_ends_with_0_whatever_it_found(home, shop, breaks):
    diff(shop, breaks, code=0)


def test_a_condition_met_ends_with_3_after_everything_is_written(home, shop, breaks, capsys):
    diff(shop, breaks, "-o", "impact", "--md", "--json", *failing("new-broken"), code=3)
    assert Path("impact.md").is_file() and Path("impact.json").is_file()
    got = capsys.readouterr()
    assert "--fail-on new-broken: 4 visuals and 2 measures break." in got.err
    assert "fail-on" not in got.out


def test_a_condition_not_met_ends_with_0(home, shop, harmless, capsys):
    diff(shop, harmless, "-o", "impact.json", *failing("new-broken", "new-error", "readiness-drop"), code=0)
    assert "fail-on" not in capsys.readouterr().err


def test_each_condition_met_is_printed(home, shop, breaks, capsys):
    diff(shop, breaks, "-o", "x.json", *failing("new-broken,broken", "readiness:90", "new-info"), code=3)
    err = capsys.readouterr().err
    assert "--fail-on new-broken: " in err
    assert "--fail-on broken: 3 references are broken." in err
    assert "--fail-on readiness:90: structural readiness is " in err
    assert "--fail-on new-info: this change brings 2 new Health findings at info or worse." in err


@pytest.mark.parametrize("severity", ["error", "warning", "info"])
def test_a_limit_is_the_most_that_passes(home, tmp_path, shop, severity, capsys):
    snap = whole(shop)
    rules = {r["id"]: r["severity"] for r in snap["rules"]}
    worse = ["info", "warning", "error"][["info", "warning", "error"].index(severity) :]
    n = sum(f["area"] == "health" and rules[f["rule"]] in worse for f in snap["findings"])
    assert n > 1
    diff(shop, shop, *failing(f"{severity}:{n}"), code=0)
    diff(shop, shop, *failing(f"{severity}:{n - 1}"), code=3)
    assert (
        f"--fail-on {severity}:{n - 1}: {n} Health findings at {severity} or worse, more than {n - 1}."
        in (capsys.readouterr().err)
    )


def test_a_rule_by_its_id(home, shop, capsys):
    diff(shop, shop, *failing("MEASURES_NOT_USED_IN_REPORTS"), code=3)
    assert "1 finding of MEASURES_NOT_USED_IN_REPORTS" in capsys.readouterr().err
    diff(shop, shop, *failing("measures_not_used_in_reports:1"), code=0)


def test_conditions_on_the_change_are_not_met_when_nothing_changed(home, shop):
    main([str(shop)])  # a saved run
    diff(shop, *failing("new-broken", "new-info", "readiness-drop"), code=0)


def test_conditions_on_the_new_version_are_checked_when_nothing_changed(home, breaks, capsys):
    main([str(breaks)])
    capsys.readouterr()
    diff(breaks, *failing("broken"), code=3)
    got = capsys.readouterr()
    assert "Nothing changed" in got.out and "--fail-on broken: 3 references are broken." in got.err


def test_with_a_saved_run(home, shop, capsys):
    main([str(shop)])
    edit(shop, ("tables/Sales.tmdl", TOTAL, ""))
    diff(shop, *failing("new-broken"), code=3)


def test_a_file_that_could_not_be_read_meets_the_conditions_on_the_change(home, shop, harmless, capsys):
    (harmless / "Shop.Report/definition/pages/one/visuals/a/visual.json").write_text("{")
    diff(shop, harmless, "-o", "x.json", *failing("new-broken,new-error,readiness-drop"), code=3)
    err = capsys.readouterr().err
    for word in ("new-broken", "new-error", "readiness-drop"):
        assert f"--fail-on {word}: 1 file couldn't be read, so it counts as met." in err
    diff(shop, harmless, "-o", "x.json", *failing("broken"), code=3)
    assert "--fail-on broken: 1 file couldn't be read." in capsys.readouterr().err


# ---------------------------------------------------------------- readiness and selections


@pytest.fixture
def sides(tmp_path):
    c = Compare(tmp_path, None, {"files": swap(UNUSED)})
    return c.old, c.new


def check(conditions, old, new):
    doc = impact(old, new, {"kind": "folder", "label": "old"}, {"kind": "folder", "label": "new"})
    return fail_on.check(fail_on.parse(conditions), old, new, doc)


def scored(doc, score):
    doc = copy.deepcopy(doc)
    doc["readiness"] = None if score is None else {**(doc["readiness"] or {}), "score": score}
    return doc


def test_readiness_drop(sides):
    old, new = sides
    assert check(["readiness-drop"], scored(old, 80), scored(new, 80)) == ([], [])
    met, _ = check(["readiness-drop"], scored(old, 80), scored(new, 79))
    assert met == ["--fail-on readiness-drop: structural readiness fell from 80 to 79."]
    assert check(["readiness-drop:5"], scored(old, 80), scored(new, 75)) == ([], [])
    assert check(["readiness-drop:5"], scored(old, 80), scored(new, 74))[0]


def test_readiness_without_a_score_does_not_fail(sides):
    old, new = sides
    met, notes = check(["readiness:75", "readiness-drop"], scored(old, None), scored(new, None))
    assert met == [] and "no structural readiness score" in notes[0] and "doesn't fail" in notes[0]
    assert check(["readiness:75"], old, scored(new, 75)) == ([], [])
    assert check(["readiness:75"], old, scored(new, 74))[0] == [
        "--fail-on readiness:75: structural readiness is 74."
    ]


def test_different_selections_meet_the_conditions_on_findings_and_readiness(sides):
    old, new = sides
    new = copy.deepcopy(new)
    new["selection"]["models"] = ["Shop"]
    met, _ = check(["new-info", "readiness-drop", "new-broken"], old, new)
    assert [m.split(":")[0] for m in met] == ["--fail-on new-info", "--fail-on readiness-drop"]
    assert all("different selections" in m for m in met)


def test_ai_readiness_findings_are_not_health_findings(sides):
    old, new = sides
    new = copy.deepcopy(new)
    new["findings"] = [f for f in new["findings"] if f["area"] == "ai"]
    assert new["findings"]
    assert check(["info"], old, new)[0] == []
    rule = new["findings"][0]["rule"]
    assert check([rule], old, new)[0][0].startswith(f"--fail-on {rule}: ")
