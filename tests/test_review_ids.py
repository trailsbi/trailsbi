# SPDX-License-Identifier: Apache-2.0
"""What the review of the stable IDs found: one test for each finding."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from test_ids import by_connection, by_path, platform, write_report
from test_objects import write_bim, write_tmdl
from test_snapshot import take
from trailsbi.cli import read
from trailsbi.ids import source_id
from trailsbi.impact import impact
from trailsbi.powerquery import analyze_m

PAGE = {"p": ({"name": "p1", "displayName": "One"}, {})}
L = {"kind": "folder", "label": "x"}


def doc(*roots):
    return read([str(r) for r in roots], None)[0]


def project(root, files, pages=PAGE, ref=None):
    write_tmdl(root / "S.SemanticModel", files)
    write_report(root / "S.Report", ref or by_path("S"), pages)
    return root


def ids(d, kind):
    return [o["id"] for o in d["objects"] if o["kind"] == kind]


def tables(d):
    """{model: its tables' names}"""
    models = [i["id"] for i in d["items"] if i["kind"] == "semanticModel"]
    return {m: [o["name"] for o in d["objects"] if o["item"] == m and o["kind"] == "table"] for m in models}


def query(code, name="T"):
    return {
        f"tables/{name}.tmdl": f"table {name}\n\n\tcolumn A\n\n\tpartition {name} = m\n\t\tsource = {code}\n"
    }


# ---------------------------------------------------------------- what is typed is shown


def test_a_parameter_that_is_no_secret_keeps_its_value(build, tmp_path):
    files = {
        "expressions.tmdl": 'expression Server = "srv" meta [IsParameterQuery=true, Type="Text"]\n',
        **query('Sql.Database(Server, "db")'),
    }
    data = build(project(tmp_path / "S", files))[1]
    (p,) = [n for n in data["nodes"] if n["label"] == "Server"]
    assert p["value"] == "srv"
    assert [n["label"] for n in data["nodes"] if n["type"] == "source"] == ["SQL Server: srv / db"]


def test_rows_typed_into_a_query_are_still_on_the_page(build, tmp_path):
    data = build(project(tmp_path / "S", query('#table({"Name"}, {{"Contoso"}})')))[1]
    assert "Contoso" in json.dumps(data)  # the page is the project's own; only the snapshot leaves them out


# ---------------------------------------------------------------- C4: whose ID it is


def test_models_outside_the_folder_keep_their_ids(tmp_path):
    def build_one(both):
        r = tmp_path / str(both)
        for k in ("X", "Y"):
            write_tmdl(r / k / "M.SemanticModel", {"t.tmdl": f"table {k}\n"})
        if both:
            write_report(r / "ws" / "A.Report", {"byPath": {"path": "../../Y/M.SemanticModel"}}, PAGE)
        write_report(r / "ws" / "B.Report", {"byPath": {"path": "../../X/M.SemanticModel"}}, PAGE)
        return tables(doc(r / "ws"))

    one, two = build_one(False), build_one(True)
    ((mine, _),) = [(m, t) for m, t in one.items() if t == ["X"]]
    assert two[mine] == ["X"] and len(two) == 2 and not any("|" in m for m in two)
    assert mine == "semanticModel:~..%2FX%2FM.SemanticModel"


def clones(tmp_path, *names):
    out = []
    for k in names:
        r = tmp_path / k / "src"
        write_tmdl(r / "Sales.SemanticModel", {"t.tmdl": f"table {k}\n"})
        write_report(r / "Sales.Report", by_path("Sales"), PAGE)
        out.append(r)
    return out


def test_the_order_of_the_folders_changes_no_id(tmp_path):
    a, b = clones(tmp_path, "A", "B")
    assert tables(doc(a, b)) == tables(doc(b, a))
    assert tables(doc(a, b)) == {
        "semanticModel:~A%2Fsrc%2FSales.SemanticModel": ["A"],
        "semanticModel:~B%2Fsrc%2FSales.SemanticModel": ["B"],
    }


def test_a_short_path_that_is_another_s_full_path(tmp_path):
    dev, prod = tmp_path / "Dev", tmp_path / "Prod"
    for r, table in ((dev / "Dev", "A"), (dev, "B"), (prod / "Dev", "C"), (prod, "D")):
        write_tmdl(r / "Sales.SemanticModel", {"t.tmdl": f"table {table}\n"})
        write_report(r / "Sales.Report", by_path("Sales"), PAGE)
    a, b = tables(doc(dev, prod)), tables(doc(prod, dev))
    assert a == b and sorted(t[0] for t in a.values()) == ["A", "B", "C", "D"]
    assert not any("|" in m for m in a)


# ---------------------------------------------------------------- I1: objects TrailsBI doesn't know


@pytest.mark.parametrize(
    "line", ["newThing Foo", "newThing Foo = x", "newThing Foo: x", "newThing", "newThing 'A b' = x y"]
)
def test_an_unknown_object_does_not_take_over_what_it_is_in(tmp_path, line):
    text = f"table Z\n\tlineageTag: z\n\n\tcolumn C\n\t\tlineageTag: c\n\n\t\t{line}\n\t\t\tlineageTag: other\n\n\t{line}\n\t\tlineageTag: other\n\t\tisHidden\n"
    (root,) = [project(tmp_path / "S", {"t.tmdl": text})]
    d = doc(root)
    assert ids(d, "table")[0].endswith("/table:z") and ids(d, "column")[0].endswith("/column:c")
    assert "isHidden" not in next(o for o in d["objects"] if o["kind"] == "table")["props"]


def test_a_tag_given_twice_is_the_first_one(tmp_path):
    d = doc(project(tmp_path / "S", {"t.tmdl": "table Z\n\tlineageTag: z\n\tlineageTag: y\n"}))
    assert ids(d, "table")[0].endswith("/table:z")


# ---------------------------------------------------------------- I2 and M3: which source it is


def source(code, params=None):
    return [source_id(s).id for s in analyze_m(code, "q", {}, params or {})["sources"]]


def composite(ws):
    return f'AnalysisServices.Database("powerbi://api.powerbi.com/v1.0/myorg/{ws}", "Finance")'


def test_one_model_s_name_in_two_workspaces_is_two_sources(tmp_path):
    d = doc(project(tmp_path / "S", {**query(composite("Test"), "A"), **query(composite("Prod"), "B")}))
    assert sorted(ids(d, "source")) == ["source:~dataset|prod|finance", "source:~dataset|test|finance"]
    used = {(e["from"], e["to"].rsplit("~", 1)[1]) for e in d["edges"] if e["kind"] == "data"}
    assert used == {("source:~dataset|test|finance", "A"), ("source:~dataset|prod|finance", "B")}


def test_one_table_on_one_model_s_name_in_two_workspaces(tmp_path):
    d = doc(project(tmp_path / "S", query(f"{{{composite('Test')}, {composite('Prod')}}}")))
    assert sorted(e["from"] for e in d["edges"] if e["kind"] == "data") == [
        "source:~dataset|prod|finance",
        "source:~dataset|test|finance",
    ]


@pytest.mark.parametrize(
    "a, b",
    [
        ('Sql.Database(GetA(), "db")', 'Sql.Database("db")'),
        ('Sql.Database("a|b", "c")', 'Sql.Database("a", "b|c")'),
        ('Web.Contents("https://x.com/Path")', 'Web.Contents("https://x.com/path")'),
    ],
)
def test_two_sources_have_two_ids(tmp_path, a, b):
    assert source(a) != source(b)
    assert len(ids(doc(project(tmp_path / "S", {**query(a, "A"), **query(b, "B")})), "source")) == 2


@pytest.mark.parametrize(
    "a, b",
    [
        ('Sql.Database("SRV", "Db")', 'Sql.Database("srv", "db")'),
        ('Web.Contents("HTTPS://X.com/a")', 'Web.Contents("https://x.com/a")'),
        ("Web.Contents( a )", "Web.Contents(a) // x"),
    ],
)
def test_the_same_source_has_one_id(a, b):
    assert source(a) == source(b)


# ---------------------------------------------------------------- I3: copies


CARD = {"name": "v1", "visual": {"visualType": "card"}}


def test_identical_projects_with_a_copied_visual_have_no_changes(tmp_path):
    d = doc(
        project(tmp_path / "S", {"t.tmdl": "table T\n"}, {"p": ({"name": "p1"}, {"a": CARD, "a copy": CARD})})
    )
    assert impact(d, json.loads(json.dumps(d)), L, L)["changes"] == []


def test_the_original_keeps_its_id_when_it_is_copied(tmp_path):
    """Power BI names a visual's folder after the visual, so the one in that folder is the original."""
    old = doc(project(tmp_path / "a", {"t.tmdl": "table T\n"}, {"p1": ({"name": "p1"}, {"v1": CARD})}))
    copied = {
        "p1": ({"name": "p1"}, {"v1": CARD, "v1 copy": CARD}),
        "p1 copy": ({"name": "p1"}, {"v1": CARD}),
    }
    new = doc(project(tmp_path / "b", {"t.tmdl": "table T\n"}, copied))
    assert {i for i in ids(old, "visual") + ids(old, "page")} <= {*ids(new, "visual"), *ids(new, "page")}  # noqa: C416
    changes = impact(old, new, L, L)["changes"]
    assert [(c["change"], c["kind"]) for c in changes] == [("added", "page"), ("added", "visual")]


# ---------------------------------------------------------------- I4: two tags


TWO = {"tables/a_copy.tmdl": "table Z\n\tlineageTag: z-a\n", "tables/Z.tmdl": "table Z\n\tlineageTag: z-Z\n"}


def test_a_table_with_two_tags_has_one_on_every_system(tmp_path):
    d = doc(project(tmp_path / "S", TWO))
    assert ids(d, "table")[0].endswith("/table:z-Z")  # tables/Z.tmdl sorts before tables/a_copy.tmdl
    assert d["notes"] == ["S: table Z has 2 lineageTags in its files; its ID is made from the first one."]
    (table,) = [o for o in d["objects"] if o["kind"] == "table"]
    assert table["props"]["lineageTags"] == ["z-Z", "z-a"]


def test_a_second_tag_that_goes_is_a_change(tmp_path):
    a = doc(project(tmp_path / "a", TWO))
    b = doc(
        project(tmp_path / "b", {"tables/Z.tmdl": TWO["tables/Z.tmdl"], "tables/a_copy.tmdl": "table Z\n"})
    )
    (change,) = impact(a, b, L, L)["changes"]
    assert [d["property"] for d in change["details"]] == ["lineageTags"]


# ---------------------------------------------------------------- I5: values that aren't text


@pytest.mark.parametrize("bad", [["a"], {"a": 1}, True, None, ""])
def test_an_id_that_is_not_text_counts_as_none(tmp_path, bad):
    root = tmp_path / "S"
    write_bim(root / "S.SemanticModel", {"model": {"tables": [{"name": "T", "lineageTag": bad}]}})
    write_report(root / "S.Report", by_path("S"), PAGE)
    platform(root / "S.SemanticModel", bad)
    d = take(root)[0]
    assert ids(d, "table") == ["semanticModel:~S.SemanticModel/table:~T"]


# ---------------------------------------------------------------- M1: letter case


GUID = "ABCD0000-0000-4000-8000-00000000000F"


def test_a_guid_is_one_id_in_either_case(tmp_path):
    got = []
    for g in (GUID, GUID.lower()):
        root = project(tmp_path / g[:4], {"t.tmdl": f"table T\n\tlineageTag: {g}\n\n\tcolumn C\n"})
        write_tmdl(
            root / "S.SemanticModel",
            {"relationships.tmdl": f"relationship {g}\n\tfromColumn: T.C\n\ttoColumn: T.C\n"},
        )
        platform(root / "S.SemanticModel", g)
        got.append([o["id"] for o in doc(root)["objects"]] + [i["id"] for i in doc(root)["items"]])
    assert got[0] == got[1] and any("abcd0000" in i for i in got[0])


def test_a_published_model_s_guid_is_one_id_in_either_case(tmp_path):
    for k, g in (("A", GUID), ("B", GUID.lower())):
        conn = f"Data Source=powerbi://api.powerbi.com/v1.0/myorg/W;Initial Catalog=M;semanticmodelid={g}"
        write_report(tmp_path / "W" / f"{k}.Report", by_connection(conn), PAGE)
    assert [i["id"] for i in doc(tmp_path / "W")["items"] if i["kind"] == "semanticModel"] == [
        f"published:{GUID.lower()}"
    ]


def test_only_guids_are_lowercased(tmp_path):
    d = doc(project(tmp_path / "S", {"t.tmdl": "table T\n\tlineageTag: Tag-A\n"}))
    assert ids(d, "table")[0].endswith("/table:Tag-A")


# ---------------------------------------------------------------- in released 1.7.1


def test_a_project_under_a_folder_called_cultures(build, tmp_path):
    root = project(tmp_path / "Cultures" / "S", {"t.tmdl": "table T\n\n\tcolumn A\n"})
    assert ids(take(root)[0], "table")
    assert any(n["label"] == "T" for n in build(root)[1]["nodes"])


def test_ids_are_the_same_whatever_python_orders(tmp_path):
    a, b = clones(tmp_path, "A", "B")
    got = set()
    for seed in "0123":
        cmd = [
            sys.executable,
            "-c",
            f"from trailsbi.cli import read; print(sorted(o['id'] for o in read([{str(a)!r}, {str(b)!r}], None)[0]['objects']))",
        ]
        env = {
            "PYTHONHASHSEED": seed,
            "PYTHONPATH": ";".join(sys.path) if sys.platform == "win32" else ":".join(sys.path),
            "SYSTEMROOT": "C:/Windows",
            "TRAILSBI_HISTORY": "off",
        }
        got.add(subprocess.run(cmd, env=env, check=True, capture_output=True).stdout)
    assert len(got) == 1


def test_folders_on_other_drives_are_numbered_the_same_in_any_order(tmp_path, monkeypatch):
    from trailsbi.ids import item_ids
    from trailsbi.project import resolve

    a, b = clones(tmp_path, "A", "B")

    def refuse(*_args):
        raise ValueError("path is on mount 'C:', start on mount 'D:'")

    monkeypatch.setattr("trailsbi.ids.os.path.relpath", refuse)
    got = [
        {f.as_posix(): s.id for f, s in item_ids(resolve([str(x) for x in order])).ids.items()}
        for order in ((a, b), (b, a))
    ]
    assert got[0] == got[1] and len(set(got[0].values())) == 4
