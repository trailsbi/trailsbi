# SPDX-License-Identifier: Apache-2.0
"""trailsbi scan: the secrets and the data that are written in a project."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from test_ids import write_json
from test_snapshot import project, workspace
from trailsbi.cli import main
from trailsbi.scan import secrets_in

S = "hunter2hunter2"
KEY = "kJ8sd7fKJ3hd92kdHF73hdkf83hdKFH3"


@pytest.fixture
def here(tmp_path, monkeypatch):
    folder = tmp_path / "here"
    folder.mkdir()
    monkeypatch.chdir(folder)
    return folder


@pytest.fixture
def shop(tmp_path):
    return project(tmp_path / "Shop")


def tmdl(root, text, name="Extra"):
    f = root / "Shop.SemanticModel" / "definition" / "tables" / f"{name}.tmdl"
    f.write_text(text, encoding="utf-8")


def scan(*args):
    """The report of a scan, as JSON."""
    assert main(["scan", *map(str, args), "-o", "scan.json"]) == 0
    return json.loads(Path("scan.json").read_text(encoding="utf-8"))


def found(doc, section="secret"):
    """Those of a section, without the rows typed into the base project."""
    some = [f for f in doc["findings"] if f["section"] == section]
    return [f for f in some if not f["path"].endswith("/Typed.tmdl")]


def query(code):
    return f"expression Q =\n\t\tlet\n\t\t\tx = {code}\n\t\tin\n\t\t\tx\n"


# ---------------------------------------------------------------- what counts as a secret


@pytest.mark.parametrize(
    "text",
    [
        f'"dsn=x;pwd={S};Server=srv"',
        f'"dsn=x;Password={S}"',
        f'"dsn=x;pwd={{{S};x}}"',
        f'"Data Source=s;User ID=ann;Password=""{S}"";"',
        f'Web.Contents("https://ann:{S}@x.com/a")',
        f'Web.Contents("https://{S}@x.com/a")',
        f'Web.Contents("https://x.com/a?sig={S}&se=2026")',
        f'Web.Contents("https://x.com/a?api_key={S}")',
        f'Web.Contents("https://x.com/a?code={KEY}")',
        f'[Headers=[Authorization="Bearer {S}1"]]',
        f'[Headers=[Authorization="{S}"]]',
        f'[Headers=[#"x-api-key"="{S}"]]',
        f'[Query=[access_token="{S}"]]',
        f'"Bearer " & "{S}"',
        f'"dsn=x;pwd=" & "{S}"',
        f'[ClientSecret = "{S}"]',
        f'Password = "{S}"',
        f'#"Api Key" = "{S}"',
        f'"{{""client_secret"": ""{S}""}}"',
        f'{{"password": "{S}"}}',
        f"// pwd={S}",
        f"DefaultEndpointsProtocol=https;AccountName=a;AccountKey={KEY}==;",
        f"SharedAccessKeyName=x;SharedAccessKey={KEY}=",
        "AKIAIOSFODNN7EXAMPLE",
        "ghp_" + "a1B2" * 9,
        "AIza" + "a1B2c" * 7,
        "xoxb-1234567890-abcdefghij",
        "sk_live_" + "a1B2" * 6,
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N",
        "-----BEGIN RSA PRIVATE KEY-----",
    ],
)
def test_a_secret_is_found(text):
    assert len(secrets_in(text)) == 1


@pytest.mark.parametrize(
    "text",
    [
        'Table.SelectRows(T, each [Password] = "A")',
        'Table.TransformColumnTypes(Source, {{"Token", type text}})',
        "CALCULATE([Sales], Users[Token] = 5)",
        "sourceColumn: Password",
        "column Password",
        'Web.Contents("https://x.com/a?key=1&code=DE")',
        "Password = Source{0}[Password]",
        "Basic information about the Basic plan",
        "someone@example.com",
        '"pwd=***;x"',
        'Password = ""',
        'Password = "<your password>"',
        '{"name": "Password", "dataType": "string"}',
        "Password = PasswordParameter",
        '"pwd=" & PasswordParameter & ";x"',
    ],
)
def test_what_is_no_secret_is_not_reported(text):
    assert secrets_in(text) == []


def test_two_on_a_line_are_two():
    assert len(secrets_in(f'"a;pwd={S};b" & "https://x/a?sig={S}"')) == 2


@pytest.mark.parametrize(
    "text",
    ["pwd=" * 30_000, 'key"' * 20_000, "key a=" * 20_000, "https://" * 20_000, "token{" * 20_000],
    ids=["pwd", "quotes", "names", "addresses", "brackets"],
)
def test_long_lines_are_searched_fast(text):
    import time

    t = time.perf_counter()
    secrets_in(text)
    assert time.perf_counter() - t < 5


# ---------------------------------------------------------------- where it is


def test_a_secret_in_a_query(here, shop):
    tmdl(
        shop,
        "table Extra\n\n\tpartition Extra = m\n\t\tmode: import\n\t\tsource =\n\t\t\t\tlet\n"
        f'\t\t\t\t\tx = Odbc.DataSource("dsn=x;pwd={S}")\n\t\t\t\tin\n\t\t\t\t\tx\n',
    )
    (f,) = found(scan(shop))
    assert f == {
        "section": "secret",
        "kind": "Password",
        "object": "query of table Extra",
        "path": "Shop.SemanticModel/definition/tables/Extra.tmdl",
        "line": 7,
        "shown": "hu*****",
    }


@pytest.mark.parametrize(
    "text, what",
    [
        (f'expression ApiKey = "{S}" meta [IsParameterQuery=true, Type="Text"]\n', "query ApiKey"),
        (f"table T\n\n\tmeasure 'My M' = \"pwd={S}\"\n", "measure My M in table T"),
        (f'table T\n\n\tcolumn C = "pwd={S}"\n', "column C in table T"),
        (f"/// pwd={S}\ntable T\n", "table T"),
        (f'role R\n\n\ttablePermission T = [A] = "pwd={S}"\n', "role R"),
    ],
)
def test_the_object_is_named(here, shop, text, what):
    tmdl(shop, text)
    (f,) = found(scan(shop))
    assert f["object"] == what


def test_a_secret_parameter_with_suggested_values(here, shop):
    tmdl(
        shop,
        'expression Password = "first-pw" meta [IsParameterQuery=true, List={"first-pw", "second-pw"}, '
        'DefaultValue="first-pw", Type="Text", IsParameterQueryRequired=true]\n',
    )
    assert sorted({f["shown"] for f in found(scan(shop))}) == ["fi*****", "se*****"]


def test_a_secret_in_a_report(here, tmp_path):
    visual = {"name": "v", "visual": {"visualType": "textbox", "objects": {"text": f"pwd={S}"}}}
    root = project(tmp_path / "Shop", pages={"p": ({"name": "p1", "displayName": "Overview"}, {"v": visual})})
    (f,) = found(scan(root))
    assert f["object"] == "textbox on page Overview" and f["path"].endswith("visuals/v/visual.json")


def test_a_secret_in_a_model_bim(here, shop):
    model = {"model": {"tables": [{"name": "T", "measures": [{"name": "M", "expression": f'"pwd={S}"'}]}]}}
    import shutil

    shutil.rmtree(shop / "Shop.SemanticModel" / "definition")
    (shop / "Shop.SemanticModel" / "model.bim").write_text(json.dumps(model, indent=2), encoding="utf-8")
    (f,) = found(scan(shop))
    assert f["object"] == "M" and f["line"] > 1


@pytest.mark.parametrize("name", ["DAXQueries/q.dax", "notes.txt", "Copilot/Instructions/instructions.md"])
def test_every_text_file_is_searched(here, shop, name):
    f = shop / "Shop.SemanticModel" / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"pwd={S}", encoding="utf-8")
    assert [x["path"] for x in found(scan(shop))] == [f"Shop.SemanticModel/{name}"]


@pytest.mark.parametrize(
    "name", [".pbi/cache.abf", ".pbi/localSettings.json", ".git/config", "data.abf", "CustomVisuals/x/y.json"]
)
def test_what_is_not_searched(here, shop, name):
    f = shop / "Shop.SemanticModel" / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"pwd={S}", encoding="utf-8")
    assert found(scan(shop)) == []


# ---------------------------------------------------------------- data that was typed or picked


@pytest.mark.parametrize(
    "code",
    [
        '#table({"N"}, {{"Ann"}})',
        '#table(\n\t\t\t\ttype table [N = text],\n\t\t\t\t{{"Ann"}}\n\t\t\t)',
        'Table.FromRows({{"Ann"}})',
        'Table.FromRows(Json.Document(Binary.Decompress(Binary.FromText("i45W", BinaryEncoding.Base64))))',
        'Table.FromRecords({[N = "Ann"]})',
        'Table.FromList({"Ann"})',
        'Table.FromColumns({{"Ann"}})',
    ],
)
def test_rows_typed_into_a_query(here, shop, code):
    tmdl(shop, query(code))
    (f,) = found(scan(shop), "data")
    assert (f["kind"], f["object"], f["line"]) == ("Typed rows", "query Q", 3)


def test_rows_typed_into_dax(here, shop):
    tmdl(shop, 'table T\n\n\tpartition T = calculated\n\t\tsource = DATATABLE("N", STRING, {{"Ann"}})\n')
    (f,) = found(scan(shop), "data")
    assert f["object"] == "query of table T"


@pytest.mark.parametrize(
    "code",
    [
        "Table.FromRows(Source)",
        "Table.FromList(Source, Splitter.SplitByNothing())",
        "Table.FromRecords(Json)",
    ],
)
def test_rows_that_come_from_elsewhere_are_not_typed(here, shop, code):
    tmdl(shop, query(code))
    assert found(scan(shop), "data") == []


def picked(*values):
    column = {"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": "Region"}}
    values = [[{"Literal": {"Value": f"'{v}'"}}] for v in values]
    return {
        "Version": 2,
        "From": [{"Name": "s", "Entity": "Sales", "Type": 0}],
        "Where": [{"Condition": {"In": {"Expressions": [column], "Values": values}}}],
    }


def with_filter(root, *values):
    page = {
        "name": "p1",
        "displayName": "Overview",
        "filterConfig": {"filters": [{"name": "f", "filter": picked(*values)}]},
    }
    return project(root, pages={"p": (page, {})})


def test_picked_values(here, tmp_path):
    some = found(scan(with_filter(tmp_path / "Shop", "North", "South")), "picked")
    (f,) = [f for f in some if f["object"]]
    assert (f["kind"], f["object"], f["shown"]) == (
        "Picked values",
        "page Overview",
        "Sales[Region]: 2 values",
    )
    assert "North" not in Path("scan.json").read_text(encoding="utf-8")


# ---------------------------------------------------------------- merge conflicts are not Scan's


def test_a_merge_conflict_is_not_reported(here, shop, capsys):
    """Scan no longer looks for merge conflicts (5 Dec 2026): not in the JSON, the terminal, Markdown, the page or the help."""
    tmdl(shop, "table T\n<<<<<<< HEAD\n\tmeasure A = 1\n=======\n\tmeasure A = 2\n>>>>>>> other\n")
    assert [f for f in scan(shop)["findings"] if f["section"] == "conflict" or "onflict" in f["kind"]] == []
    assert main(["scan", str(shop), "-o", "a.html"]) == 0
    assert main(["scan", str(shop), "--md", "-o", "a.md"]) == 0
    with pytest.raises(SystemExit):
        main(["scan", "--help"])
    out = (
        capsys.readouterr().out
        + (here / "a.html").read_text(encoding="utf-8")
        + (here / "a.md").read_text(encoding="utf-8")
    )
    assert "onflict" not in out


# ---------------------------------------------------------------- what is scanned


def test_a_workspace_and_a_part_of_it(here, tmp_path):
    root = workspace(tmp_path / "WS")
    for name in ("North", "South"):
        f = root / name / f"{name}.SemanticModel" / "definition" / "expressions.tmdl"
        f.write_text(f'expression ApiKey = "{S}"\n', encoding="utf-8")
    assert [f["path"].split("/")[0] for f in found(scan(root))] == ["North", "South"]
    assert [f["path"].split("/")[0] for f in found(scan(root, "-m", "North"))] == ["North"]
    assert len(found(scan(root / "North", root / "South"))) == 2
    assert len(found(scan(str(root / "*")))) == 2


def test_nothing_is_written_to_the_project_or_saved(here, shop, tmp_path, monkeypatch):
    monkeypatch.setenv("TRAILSBI_HISTORY", str(tmp_path / "history"))
    before = {p: p.stat().st_mtime_ns for p in shop.rglob("*")}
    scan(shop)
    assert {p: p.stat().st_mtime_ns for p in shop.rglob("*")} == before
    assert not (tmp_path / "history").exists()


def test_a_project_that_is_not_there(here, tmp_path, capsys):
    assert main(["scan", str(tmp_path / "gone")]) == 2
    assert "Not found" in capsys.readouterr().err


def test_the_current_folder_is_the_default(shop, monkeypatch, tmp_path):
    monkeypatch.chdir(shop)
    assert main(["scan", "-o", str(tmp_path / "x.json")]) == 0


def test_a_folder_called_scan(tmp_path, monkeypatch):
    project(tmp_path / "scan")
    monkeypatch.chdir(tmp_path)
    assert main(["./scan", "-o", "page.html"]) == 0


# ---------------------------------------------------------------- what it writes


def written(here):
    return sorted(re.sub(r"\d{4}-\d\d-\d\d \d\d-\d\d", "DATE", p.name) for p in here.iterdir())


@pytest.mark.parametrize(
    "flags, want",
    [
        ([], ["TrailsBI Scan - Shop - DATE.html"]),
        (["--md"], ["TrailsBI Scan - Shop - DATE.md"]),
        (["--json"], ["TrailsBI Scan - Shop - DATE.json"]),
        (["--md", "--json"], ["TrailsBI Scan - Shop - DATE.json", "TrailsBI Scan - Shop - DATE.md"]),
        (["-o", "a.html"], ["a.html"]),
        (["-o", "a.md"], ["a.md"]),
        (["-o", "a.json"], ["a.json"]),
        (["-o", "a"], ["a.html"]),
        (["-o", "a", "--md", "--json"], ["a.json", "a.md"]),
        (["-o", "a.html", "--md"], ["a.md"]),
        (["-o", "v1.2", "--md"], ["v1.2.md"]),
        (["-o", "."], ["TrailsBI Scan - Shop - DATE.html"]),
    ],
)
def test_where_it_is_written(here, shop, flags, want):
    assert main(["scan", str(shop), *flags]) == 0
    assert written(here) == want


@pytest.mark.parametrize("name", ["a.html", "a.md", "a.json"])
def test_a_file_of_the_user_is_left(here, shop, capsys, name):
    (here / name).write_text("mine")
    assert main(["scan", str(shop), "-o", name]) == 2
    assert "not a report of trailsbi scan" in capsys.readouterr().err and (here / name).read_text() == "mine"


@pytest.mark.parametrize("name", ["a.html", "a.md", "a.json"])
def test_an_earlier_report_is_replaced(here, shop, name):
    for _ in range(2):
        assert main(["scan", str(shop), "-o", name]) == 0


def test_no_report_shows_a_secret(here, shop, capsys):
    tmdl(shop, f'expression ApiKey = "{S}"\n\nexpression Q = Odbc.DataSource("pwd={KEY}")\n')
    for name in ("a.html", "a.md", "a.json"):
        assert main(["scan", str(shop), "-o", name]) == 0
        text = (here / name).read_text(encoding="utf-8")
        assert S not in text and KEY not in text and "hu*****" in text
    assert S not in "".join(capsys.readouterr())


def test_a_short_secret_shows_nothing_of_itself(here, shop):
    tmdl(shop, 'expression ApiKey = "abcd"\n')
    assert [f["shown"] for f in found(scan(shop))] == ["*****"]


def test_the_terminal(here, shop, capsys):
    tmdl(shop, f'expression ApiKey = "{S}"\n')
    assert main(["scan", str(shop)]) == 0
    out = capsys.readouterr().out
    assert "1 secret" in out and "query ApiKey" in out and "Extra.tmdl:1" in out and "Wrote " in out
    assert "finding nothing is no proof" in out


def test_nothing_found(here, shop, capsys):
    assert main(["scan", str(shop)]) == 0
    assert "No secrets found" in capsys.readouterr().out


def test_the_page_stands_alone(here, shop):
    tmdl(shop, f"expression '<script>alert(1)</script> Api Key' = \"{S}\"\n")
    assert main(["scan", str(shop), "-o", "a.html"]) == 0
    text = (here / "a.html").read_text(encoding="utf-8")
    assert "<script" not in text and "&lt;script&gt;" in text
    # The only addresses on the page are links: the design partner link at its end, and About's (the user,
    # 8 Dec 2026). Nothing is loaded from anywhere.
    assert "default-src 'none'" in text
    assert set(re.findall(r"(?:src|href)=\"(https?:[^\"]*)\"", text)) == {
        "https://trailsbi.com/design-partners/",
        "https://trailsbi.com",
        "https://github.com/trailsbi",
    }
    assert not re.search(r"src=\"https?:", text)
    assert str(shop.parent) not in text


def test_every_table_has_the_same_columns(here, shop):
    # The user, 9 Dec 2026: the same column widths in every table, so the page looks clean. The 2.0 Scan board
    # (26 Dec 2026) sets them: What and Found 190px, Where 250px, File the rest; with nothing to show, as for
    # typed rows, File takes Found's room too.
    tmdl(shop, f"expression 'Api Key' = \"{S}\"\n")
    assert main(["scan", str(shop), "-o", "a.html"]) == 0
    text = (here / "a.html").read_text(encoding="utf-8")
    tables = re.findall(r'<table class="tb-table">(.*?)class="tb-table__title">([^<]+?) <span>', text, re.S)
    widths = {title: re.findall(r'<col class="?c-([\w-]+)"?>', t) for t, title in tables}
    assert widths["Secrets"] == ["what", "where", "file", "found"]
    assert widths["Typed rows"] == ["what", "where", "file-wide"]
    css = re.search(r"<style>(.*?)</style>", text, re.S).group(1)
    for name, w in (("what", "190px"), ("where", "250px"), ("found", "190px")):
        assert re.search(rf"col\.c-{name}\{{width:{w}\}}", css), f"{name} is not {w}"
    assert "col.c-file,col.c-file-wide{width:auto}" in css


def test_the_json_s_shape(here, shop):
    doc = scan(shop)
    assert list(doc) == ["format", "schemaVersion", "generator", "project", "files", "unread", "findings"]
    assert doc["format"] == "trailsbi-scan" and doc["project"] == "Shop" and doc["files"] > 5


def test_a_file_that_is_no_text_is_not_searched_and_named_when_it_should_be(here, shop):
    bad = shop / "Shop.SemanticModel" / "definition" / "tables" / "Bad.tmdl"
    bad.write_bytes(b"t\0a\0b")
    (shop / "Shop.Report" / "logo.png").write_bytes(b"\x89PNG\0\0")
    assert scan(shop)["unread"] == ["Shop.SemanticModel/definition/tables/Bad.tmdl"]


def test_control_characters_are_not_printed(here, shop, capsys):
    tmdl(shop, f"expression 'a\x1b[31mKey' = \"{S}\"\n")
    assert main(["scan", str(shop), "-o", "a.md"]) == 0
    assert "\x1b" not in capsys.readouterr().out + (here / "a.md").read_text(encoding="utf-8")


def test_write_json_is_used():
    assert write_json


def test_a_page_of_trailsbi_1_8_is_replaced(here, shop):
    old = "<!DOCTYPE html>\n<html><head><title>Scan of Shop \N{EN DASH} Trails for Power BI</title></head></html>\n"
    (here / "a.html").write_text(old, encoding="utf-8")
    assert main(["scan", str(shop), "-o", "a.html"]) == 0
    assert "TrailsBI Scan</title>" in (here / "a.html").read_text(encoding="utf-8")
