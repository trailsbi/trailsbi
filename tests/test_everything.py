# SPDX-License-Identifier: Apache-2.0
"""The snapshot keeps what is in the project as it is, and the diff shows how it changed."""

from __future__ import annotations

import json

import pytest

from test_review_snapshot import L, doc, everything, files_of, filtered, legacy, project, rows
from test_snapshot import take
from trailsbi.cli import main
from trailsbi.impact import impact
from trailsbi.impact_text import markdown, terminal

S = "hunter2x"


def put(root, name, content):
    f = root / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    return f


def details(a, b):
    return {d["property"]: d for c in impact(a, b, L, L)["changes"] for d in c["details"]}


# ---------------------------------------------------------------- nothing is masked


@pytest.mark.parametrize(
    "files",
    [
        {"e.tmdl": f'expression Password = "{S}" meta [IsParameterQuery=true, Type="Text"]\n'},
        {"t.tmdl": f'table T\n\n\tmeasure M = "pwd={S}"\n'},
        {"t.tmdl": f'table T\n\n\tpartition T = m\n\t\tsource = Web.Contents("https://ann:{S}@x.com")\n'},
        rows(f'"{S}"'),
        {"r.tmdl": f"role R\n\tmodelPermission: read\n\n\tmember {S}@example.com\n"},
        {"r.tmdl": f"role R\n\tmodelPermission: read\n\n\tmember ann@x.com = {S}\n"},
        {"d.tmdl": f"dataSource D\n\tpassword: {S}\n"},
        {
            "c.tmdl": f'cultureInfo en-US\n\n\tlinguisticMetadata =\n\t\t\t{{"a": "{S}"}}\n\t\tcontentType: json\n'
        },
        {"t.tmdl": f"bindingInfo B1\n\tconnection: {S}\n\ntable T\n"},
    ],
)
def test_what_is_typed_is_kept(tmp_path, files):
    if "c.tmdl" in files:
        files = {"cultures/en-US.tmdl": files["c.tmdl"]}
    assert S in everything(project(tmp_path / "S", files))


def test_picked_values_are_kept(tmp_path):
    assert "Contoso" in everything(project(tmp_path / "S", pages=filtered("'Contoso'")))


def test_the_page_shows_what_is_typed(build, tmp_path):
    files = {
        "t.tmdl": f'table T\n\n\tcolumn A\n\n\tpartition T = m\n\t\tsource = Odbc.DataSource("pwd={S}")\n'
    }
    assert S in build(project(tmp_path / "S", files))[0].read_text(encoding="utf-8")


def test_a_saved_run_is_what_diff_compares_a_folder_by(tmp_path):
    root = project(tmp_path / "S", rows('"Ann"'), filtered("'Ann'"))
    assert take(root)[0] == doc(root)


# ---------------------------------------------------------------- every file


def test_every_file_of_a_project_is_in_it(tmp_path):
    root = project(tmp_path / "S")
    model = ["definition.pbism", "diagramLayout.json", "Copilot/settings.json", "DAXQueries/q.dax", "notes.txt", "data.csv", ".platform", "definition/database.tmdl", "TMDLScripts/a.tmdl"]  # fmt: skip
    rep = ["definition/report.json", "definition/version.json", "definition/bookmarks/b.bookmark.json", "definition/pages/pages.json", "StaticResources/a.json", "StaticResources/a.png", "CustomVisuals/x/package.json", "scratch/x.py", "definition/pages/p/extra.json"]  # fmt: skip
    for item, names in (("S.SemanticModel", model), ("S.Report", rep)):
        for name in names:
            put(root / item, name, "{}")
    assert set(model) <= set(files_of(root, "semanticModel"))
    assert set(rep) <= set(files_of(root, "report"))


@pytest.mark.parametrize("name", [".pbi/cache.abf", ".pbi/localSettings.json", "x.abf", ".git/config"])
def test_imported_data_and_personal_settings_are_not(tmp_path, name):
    root = project(tmp_path / "S")
    put(root / "S.SemanticModel", name, "Ann")
    assert "Ann" not in everything(root)


def test_what_is_an_object_is_not_there_twice(tmp_path):
    root = project(tmp_path / "S", {"t.tmdl": "table T\n"}, {"p": ({"name": "p1"}, {"v": {"name": "v", "visual": {"visualType": "x"}}})})  # fmt: skip
    assert not any(
        f.endswith((".tmdl", "page.json", "visual.json")) for i in doc(root)["items"] for f in i["files"]
    )


@pytest.mark.parametrize("name", ["page.html", "impact.md", "impact.json", "scan.json"])
def test_trailsbi_s_own_files_are_not(tmp_path, name):
    root = project(tmp_path / "S")
    for args in ([str(root), "-o", "page.html"], ["scan", str(root), "-o", "scan.json"], ["diff", str(root), str(root), "--md", "--json", "-o", "impact"]):  # fmt: skip
        assert main([str(tmp_path / x) if i and args[i - 1] == "-o" else x for i, x in enumerate(args)]) == 0
    put(root / "S.SemanticModel", name, (tmp_path / name).read_bytes())
    assert name not in files_of(root, "semanticModel")


def test_a_picture_is_a_fingerprint_and_text_is_text(tmp_path):
    root = project(tmp_path / "S")
    put(root / "S.SemanticModel", "Copilot/Instructions/instructions.md", "Use \N{EURO SIGN}.\r\nAlways.")
    put(root / "S.Report", "StaticResources/a.png", b"\x89PNG\0")
    put(root / "S.Report", "CustomVisuals/x/a.js", "var a = 1")
    put(root / "S.Report", "StaticResources/theme.json", '{"name": "T"}')
    got = files_of(root, "semanticModel") | files_of(root, "report")
    assert got["Copilot/Instructions/instructions.md"] == "Use \N{EURO SIGN}.\nAlways."
    assert got["StaticResources/theme.json"] == {"name": "T"}
    for f in ("StaticResources/a.png", "CustomVisuals/x/a.js"):
        assert set(got[f]) == {"fingerprint"}


@pytest.mark.parametrize(
    "name, content, kept",
    [
        ("Copilot/settings.json", b"{broken", "{broken"),
        ("Copilot/settings.json", b"[" * 100_000, "[" * 100_000),
        ("definition.pbism", '{"a": 1}'.encode("utf-16"), None),
        ("definition/t.tmdl", "table X".encode("utf-16"), None),
    ],
    ids=["broken", "too deep", "utf-16 json", "utf-16 tmdl"],  # Windows limits how long a test's name can be
)
def test_a_file_that_cannot_be_read_is_kept_as_it_is(tmp_path, name, content, kept):
    root = project(tmp_path / "S")
    put(root / "S.SemanticModel", name, content)
    d = doc(root)
    assert name in [u["path"] for u in d["unread"]]
    got = files_of(root, "semanticModel")[name]
    assert got == kept if kept else set(got) == {"fingerprint"}


def test_a_visual_that_cannot_be_read_is_kept_as_text(tmp_path):
    root = project(tmp_path / "S", pages={"p": ({"name": "p1"}, {"v": {"name": "v"}})})
    put(root / "S.Report", "definition/pages/p/visuals/v/visual.json", "{broken")
    assert files_of(root, "report")["definition/pages/p/visuals/v/visual.json"] == "{broken"


def test_a_model_that_cannot_be_read_is_kept_as_text(tmp_path):
    from test_review_snapshot import workspace

    d = take(workspace(tmp_path / "WS", "model"))[0]
    (item,) = [i for i in d["items"] if i.get("unread")]
    assert "model.bim" in item["files"]


def test_a_legacy_setting_that_is_plain_text_stays(tmp_path):
    root = legacy(
        tmp_path / "S", {"config": "hello", "sections": [{"name": "a", "config": '{"objects": {}}'}]}
    )
    d = doc(root)
    assert files_of(root, "report")["report.json"] == {"config": "hello"}
    assert next(o for o in d["objects"] if o["kind"] == "page")["definition"]["config"] == {"objects": {}}


def test_an_unknown_object_is_kept_as_it_is_written(tmp_path):
    files = {"t.tmdl": "bindingInfo B1\n\ttype: x\n\n\tinside\n\ntable T\n\nref table T\n"}
    d = doc(project(tmp_path / "S", files))
    (model,) = [i for i in d["items"] if i["kind"] == "semanticModel"]
    assert model["props"]["otherObjects"] == {"bindingInfo B1": "bindingInfo B1\n\ttype: x\n\n\tinside"}
    assert d["notes"] == []


# ---------------------------------------------------------------- and the diff shows it


def filters(*values):
    column = {"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": "Region"}}
    cells = [[{"Literal": {"Value": v}}] for v in values]
    where = [{"Condition": {"In": {"Expressions": [column], "Values": cells}}}]
    f = {"Version": 2, "From": [{"Name": "s", "Entity": "Sales", "Type": 0}], "Where": where}
    return {"name": "f", "filter": f}


def with_filter(root, *values):
    return project(root, pages={"p": ({"name": "p1", "displayName": "One", "filterConfig": {"filters": [filters(*values)]}}, {})})  # fmt: skip


def test_the_values_of_a_filter(tmp_path):
    a, b = doc(with_filter(tmp_path / "a", "'North'")), doc(with_filter(tmp_path / "b", "'South'", "5L"))
    assert details(a, b)["filters"]["values"] == [
        {"field": "Sales[Region]", "old": ["North"], "new": ["5", "South"]}
    ]
    got = impact(a, b, L, L)
    assert "filters (Sales[Region] North to 5, South)" in terminal(got)
    assert "`Sales[Region]` `North` to `5`, `South`" in markdown(got)


def test_a_filter_that_is_cleared(tmp_path):
    a, b = doc(with_filter(tmp_path / "a", "'North'")), doc(project(tmp_path / "b"))
    b["items"], old = b["items"], b
    assert "(Sales[Region] North to all)" in terminal(impact(a, old, L, L))


def test_the_values_of_a_slicer(tmp_path):
    def slicer(root, value):
        v = {"name": "v", "visual": {"visualType": "slicer", "objects": {"general": [{"properties": {"filter": filters(value)}}]}}}  # fmt: skip
        return doc(project(root, pages={"p": ({"name": "p1"}, {"v": v})}))

    d = details(slicer(tmp_path / "a", "'North'"), slicer(tmp_path / "b", "'South'"))
    assert d["selection"]["values"] == [{"field": "Sales[Region]", "old": ["North"], "new": ["South"]}]


def test_the_values_of_a_legacy_filter(tmp_path):
    def page(root, value):
        return doc(
            legacy(
                root, {"sections": [{"name": "a", "config": "{}", "filters": json.dumps([filters(value)])}]}
            )
        )

    d = details(page(tmp_path / "a", "'North'"), page(tmp_path / "b", "'South'"))
    assert d["filters"]["values"] == [{"field": "Sales[Region]", "old": ["North"], "new": ["South"]}]


def test_the_values_of_a_report_s_filters(tmp_path):
    def report(root, value):
        project(root)
        put(
            root / "S.Report",
            "definition/report.json",
            json.dumps({"filterConfig": {"filters": [filters(value)]}}),
        )
        return doc(root)

    d = details(report(tmp_path / "a", "'North'"), report(tmp_path / "b", "'South'"))
    assert d["filters"]["values"] == [{"field": "Sales[Region]", "old": ["North"], "new": ["South"]}]


def test_the_rows_of_a_query(tmp_path):
    a, b = (doc(project(tmp_path / v, rows(f'"{v}"'))) for v in ("Ann", "Bob"))
    text = terminal(impact(a, b, L, L))
    assert '- #table({"N"}, {{"Ann"}})' in text and '+ #table({"N"}, {{"Bob"}})' in text


def test_a_copy_of_the_values_power_bi_keeps_is_no_change(tmp_path):
    def page(root, name):
        f = {**filters("'North'"), "cachedDisplayNames": [name]}
        return doc(project(root, pages={"p": ({"name": "p1", "filterConfig": {"filters": [f]}}, {})}))

    assert details(page(tmp_path / "a", "x"), page(tmp_path / "b", "y")) == {}


def test_the_change_marks_power_bi_keeps_are_no_change(tmp_path):
    text = "table T\n\n\tcolumn A\n"
    a = doc(project(tmp_path / "a", {"t.tmdl": text}))
    b = doc(project(tmp_path / "b", {"t.tmdl": text + "\t\tchangedProperty = IsHidden\n"}))
    assert a != b and details(a, b) == {}


@pytest.mark.parametrize(
    "item, name, prop",
    [
        ("S.SemanticModel", "DAXQueries/q.dax", "otherFiles"),
        ("S.SemanticModel", "diagramLayout.json", "layout"),
        ("S.SemanticModel", "Copilot/settings.json", "copilot"),
        ("S.SemanticModel", "definition/database.tmdl", "settings"),
        ("S.Report", "StaticResources/a.png", "resources"),
        ("S.Report", "CustomVisuals/x/a.js", "resources"),
        ("S.Report", "notes.md", "otherFiles"),
        ("S.Report", ".platform", "settings"),
    ],
)
def test_a_change_in_any_file_is_seen(tmp_path, item, name, prop):
    got = []
    for k, text in (("a", '{"metadata": {"description": "a"}}'), ("b", '{"metadata": {"description": "b"}}')):
        root = project(tmp_path / k)
        put(root / item, name, text)
        got.append(doc(root))
    assert details(*got)[prop]["files"] == [name]
    if prop == "otherFiles":
        assert f"other files ({name})" in terminal(impact(*got, L, L))


def test_a_change_in_an_unknown_object_is_seen(tmp_path):
    a, b = (doc(project(tmp_path / v, {"t.tmdl": f"bindingInfo B1\n\ttype: {v}\n"})) for v in "xy")
    assert "otherObjects" in details(a, b)


def test_role_members_that_change_are_seen(tmp_path):
    a, b = (doc(project(tmp_path / v, {"r.tmdl": f"role R\n\tmodelPermission: read\n\n\tmember {v}@x.com\n"})) for v in "ab")  # fmt: skip
    got = impact(a, b, L, L)
    assert got["changes"][0]["effect"] == "security" and "members" in details(a, b)


def test_linguistic_metadata_that_changes_is_seen_and_not_shown(tmp_path):
    def culture(root, v):
        text = f'cultureInfo en-US\n\n\tlinguisticMetadata =\n\t\t\t{{"a": "{v}"}}\n\t\tcontentType: json\n'
        return doc(project(root, {"cultures/en-US.tmdl": text}))

    d = details(culture(tmp_path / "a", "x"), culture(tmp_path / "b", "y"))
    assert d == {"linguisticMetadata": {"property": "linguisticMetadata"}}
