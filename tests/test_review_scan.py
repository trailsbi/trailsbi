# SPDX-License-Identifier: Apache-2.0
"""What the review of scan found: a test for each finding."""
# ruff: noqa: F811

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

import pytest

from test_everything import filters as filter_of
from test_scan import found, here, picked, scan, shop, tmdl  # noqa: F401
from test_snapshot import project, workspace
from trailsbi import canon
from trailsbi.cli import main
from trailsbi.scan import secrets_in

S = "Zq7rTx9wLm2kk"
Q = '"'


def put(root, name, text):
    f = root / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))


def bim(root, model, indent=2):
    shutil.rmtree(root / "Shop.SemanticModel" / "definition", ignore_errors=True)
    put(root, "Shop.SemanticModel/model.bim", json.dumps({"model": model}, indent=indent))


def legacy(root, config):
    shutil.rmtree(root / "Shop.Report" / "definition")
    page = {"displayName": "One", "visualContainers": [{"config": json.dumps(config)}]}
    put(root, "Shop.Report/report.json", json.dumps({"sections": [page]}))


# ---------------------------------------------------------------- 1: names


@pytest.mark.parametrize(
    "spoil",
    [
        lambda r: tmdl(r, f"table T\n\n\tmeasure 'pwd={S}' = \"pwd={S}\"\n"),
        lambda r: tmdl(r, f"expression 'Password={S}' = \"pwd={S}\"\n"),
        lambda r: tmdl(r, f"table 'pwd={S}'\n\n\tmeasure M = \"pwd={S}\"\n", f"pwd={S}"),
        lambda r: tmdl(r, f"expression 'ghp_{S * 3}' = \"pwd={S}\"\n"),
        lambda r: put(r, "Shop.Report/definition/pages/one/page.json", json.dumps({"name": "p1", "displayName": f"pwd={S}", "filterConfig": {"filters": [{"filter": picked("a")}]}})),
        lambda r: put(r, "Shop.Report/definition/bookmarks/b.bookmark.json", json.dumps({"displayName": f"pwd={S}", "x": f"pwd={S}"})),
        lambda r: put(r, "Shop.Report/definition/report.json", json.dumps({"filterConfig": {"filters": [{**filter_of("'a'"), "filter": {"From": [{"Name": "s", "Entity": f"pwd={S}"}], "Where": picked("a")["Where"]}}]}})),
        lambda r: put(r, f"Shop.SemanticModel/pwd={S}.tmdl", b"a\0b"),
        lambda r: bim(r, {"tables": [{"name": f"pwd={S}", "measures": [{"name": "M", "expression": f'"pwd={S}"'}]}]}),
    ],
)  # fmt: skip
def test_a_secret_in_a_name_is_in_no_report(here, shop, capsys, spoil):
    spoil(shop)
    for name in ("a.html", "a.md", "a.json"):
        assert main(["scan", str(shop), "-o", name]) == 0
        assert S not in Path(name).read_text(encoding="utf-8")
    assert S not in "".join(capsys.readouterr())


def test_a_secret_in_the_project_s_name_is_not_in_the_file_s(here, tmp_path, capsys):
    root = project(tmp_path / f"pwd={S}")
    assert main(["scan", str(root / "Shop.Report")]) == 0
    root = workspace(tmp_path / f"pwd={S}x")
    assert main(["scan", str(root)]) == 0
    assert not any(S in p.name or S in p.read_text(encoding="utf-8") for p in here.iterdir())
    assert S not in capsys.readouterr().out


# ---------------------------------------------------------------- 2: parameters and queries


def parameter(name, expression, indent=2):
    return lambda r: bim(r, {"expressions": [{"name": name, "kind": "m", "expression": expression}]}, indent)


@pytest.mark.parametrize(
    "write",
    [
        parameter("ApiKey", f'"{S}" meta [IsParameterQuery=true, Type="Text"]'),
        parameter("Db Password", [f'"{S}" meta [IsParameterQuery=true, Type="Text"]']),
        parameter("Token", ["let", f'    Source = "{S}"', "in", "    Source"]),
        lambda r: tmdl(r, f'expression Token =\n\t\tlet\n\t\t\tSource = "{S}"\n\t\tin\n\t\t\tSource\n'),
        lambda r: tmdl(
            r, f'expression Token =\n\t\tlet\n\t\t\tSource = "{S}",\n\t\t\tx = 1\n\t\tin\n\t\t\tSource\n'
        ),
        lambda r: tmdl(
            r,
            f'expression ApiKey =\n\t\t\t"{S}" meta [IsParameterQuery=true, Type="Text"]\n\tlineageTag: x\n',
        ),
    ],
)
def test_the_value_of_a_secret_parameter_or_query(here, shop, write):
    write(shop)
    assert [f["shown"] for f in found(scan(shop))] == ["Zq*****"]


@pytest.mark.parametrize(
    "write",
    [
        parameter("Server", '"srv.contoso.com" meta [IsParameterQuery=true]'),
        parameter("ApiKey", '"" meta [IsParameterQuery=true, Type="Text"]'),
        parameter("Token", ["let", "    Source = Json.Document(x)", "in", "    Source"]),
        lambda r: bim(r, {"tables": [{"name": "Token", "description": ["One line", "another"], "columns": [{"name": "Password", "dataType": "string", "sourceColumn": "Password"}]}]}),
    ],
)  # fmt: skip
def test_what_is_no_secret_in_a_model_bim(here, shop, write):
    write(shop)
    assert found(scan(shop)) == []


# ---------------------------------------------------------------- 3, 5, 6, 7, 18 and 20: forms


@pytest.mark.parametrize(
    "text",
    [
        f'Auth = "Basic " & Binary.ToText(Text.ToBinary("ann:{S}"), 0)',
        f'Authorization="Basic " & Binary.ToText(Text.ToBinary("ann:{S}"), BinaryEncoding.Base64)',
        *(f'{n} = "{S}"' for n in ("clientsecret", "accesstoken", "authtoken", "dbpassword", "sqlpwd")),
        *(
            f'{n} = "{S}"'
            for n in ("AppKey", "app_key", '#"X-AppKey"', "ConsumerKey", "PrivateKey", "auth_key")
        ),
        f'EncryptionKey = "{S}"',
        f'"db_password={S}"',
        f"aws_secret_access_key={S}",
        f"Auth_Client_Secret={S};x",
        f"Auth_AccessToken={S};x",
        f"OAuthClientSecret={S};x",
        f'"text": "connect:\\npwd={S}"',
        f'"text": "a\\tpwd={S}"',
        f'"let\\npassword = \\"{S}\\""',
        f"/// password: {S}",
        f"// pwd: {S}",
        f"SET @password = '{S}'",
        f"PASSWORD = '{S}'",
        f'"config": "{{\\"a\\":\\"{{\\\\\\"password\\\\\\":\\\\\\"{S}\\\\\\"}}\\"}}"',
        "github_pat_" + "a1B2" * 8,
        "GOCSPX-" + "a1B2" * 7,
        "ASIAIOSFODNN7EXAMPLE",
        "sk-proj-" + "a1B2" * 8,
        "sk-ant-" + "a1B2" * 8,
        "abc8Q~" + "a1B2" * 8 + "xy",
    ],
)
def test_a_common_form_is_found_once(text):
    assert len(secrets_in(text)) == 1


# ---------------------------------------------------------------- 4: false alarms


@pytest.mark.parametrize(
    "text",
    [
        'Authorization="Bearer " & AccessToken',
        'Authorization = "Basic " & Encoded',
        'Authorization="Basic " & Binary.ToText(Text.ToBinary(User & ":" & Pwd), 0)',
        'Text.ToBinary("grant_type=client_credentials&scope=x")',
        'Text.ToBinary("{""a"":""b""}")',
        'expression ApiKey = "" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        'TokenUrl = "https://login.microsoftonline.com/x/oauth2/token"',
        'TokenEndpoint = "/oauth/token"',
        'TokenType="Bearer"',
        'SecretName="kv-sales"',
        'CredentialType = "OAuth2"',
        'AccessKeyColumn = "Key"',
        "measure 'Token Title' = \"Tokens used by \"",
        "measure 'Authorization Status' = \"Approved\"",
        '"password_label": "Enter your password"',
        'Password = "https://contoso.com/reset"',
        '"abfss://container@account.dfs.core.windows.net/x"',
        '"abfs://c@a.dfs.core.windows.net/x"',
        '"wasbs://c@a.blob.core.windows.net/"',
        '"https://org@dev.azure.com/org/p"',
        '"ssh://git@github.com/x"',
        "Basic read/write access",
        "Basic information. More",
        "Basic year-over-year measure",
        "[Username=User, Password=DbPassword]",
        "[Query=[apikey=ApiKeyParameter]]",
        "access_token=Response[access_token]",
        "WHERE password=@pwd",
        "pwd=%DB_PASSWORD%",
        "pwd=$(DbPassword)",
        "The password: it must have eight characters",
        "FILTER(Users, Password = 'Users'[Password])",
    ],
)
def test_an_ordinary_line_is_no_alarm(text):
    assert secrets_in(text) == []


@pytest.mark.parametrize("n", [1, 5, 13, 20])
def test_empty_texts_on_a_line_report_a_secret_once(n):
    line = "[" + "".join(f'p{i}="", ' for i in range(n)) + f'Password="{S}"]'
    assert [v for _k, v in secrets_in(line)] == [S]
    line = "".join(f'""a{i}"" ' for i in range(n)) + f'""password"": ""{S}""'
    assert [v for _k, v in secrets_in(line)] == [S]


# ---------------------------------------------------------------- 8, 15 and 19: files


def test_changes_that_are_not_applied_yet_are_searched(here, shop):
    put(
        shop,
        "Shop.SemanticModel/.pbi/unappliedChanges.json",
        json.dumps({"q": f'Odbc.DataSource("pwd={S}")'}),
    )
    put(shop, "Shop.SemanticModel/.pbi/cache.abf", f"pwd={S}")
    put(shop, "Shop.SemanticModel/.pbi/localSettings.json", json.dumps({"q": f"pwd={S}"}))
    assert [f["path"] for f in found(scan(shop))] == ["Shop.SemanticModel/.pbi/unappliedChanges.json"]


@pytest.mark.parametrize(
    "name, raw",
    [
        ("DAXQueries/q.dax", f"pwd={S}".encode("utf-16")),
        ("notes.txt", f"pwd={S}".encode("utf-16")),
        ("a.md", f"caf\xe9 pwd={S}".encode("latin-1")),
        ("definition/x.tmdl", f'expression ApiKey = "{S}"\n'.encode("utf-16")),
    ],
)
def test_text_in_other_encodings_is_searched(here, shop, name, raw):
    put(shop, f"Shop.SemanticModel/{name}", raw)
    doc = scan(shop)
    assert [f["path"] for f in found(doc)] == [f"Shop.SemanticModel/{name}"] and doc["unread"] == []


@pytest.mark.parametrize(
    "name", ["q.dax", "a.md", "n.txt", "x.sql", "definition/x.tmdl", "Copilot/x.json", ".platform"]
)
def test_a_text_file_that_cannot_be_read_is_listed(here, shop, name):
    put(shop, f"Shop.SemanticModel/{name}", b"a\0b\xff")
    assert scan(shop)["unread"] == [f"Shop.SemanticModel/{name}"]


def test_a_picture_is_not_listed(here, shop):
    put(shop, "Shop.Report/StaticResources/a.png", b"\x89PNG\0\xff")
    assert scan(shop)["unread"] == []


def test_the_pbip_is_searched(here, shop):
    put(shop, "Shop.pbip", "<<<<<<< HEAD\n{}\n=======\n{}\n>>>>>>> x\n")
    (f,) = found(scan(shop), "conflict")
    assert (f["path"], f["line"]) == ("Shop.pbip", 1)


def test_the_pbips_of_a_workspace_are_searched(here, tmp_path):
    root = workspace(tmp_path / "WS")
    put(root, "North/North.pbip", json.dumps({"x": f"pwd={S}"}))
    assert [f["path"] for f in found(scan(root))] == ["North/North.pbip"]


# ---------------------------------------------------------------- 9 and 22: typed rows


def typed(shop, code):
    tmdl(shop, f"expression Q =\n\t\tlet\n\t\t\tx = {code}\n\t\tin\n\t\t\tx\n")
    return len(found(scan(shop), "data"))


@pytest.mark.parametrize(
    "code",
    [
        'Table.FromColumns({Lines.FromBinary(File.Contents("x"), null, null, 1252)})',
        "Table.FromColumns({Source[A], Source[B]})",
        "Table.FromList({1..12}, Splitter.SplitByNothing())",
        'Table.FromRows(Json.Document(Binary.Decompress(Binary.FromText("i44FAA==", BinaryEncoding.Base64))))',
        "#table(type table [A = text], {})",
    ],
)
def test_code_without_rows_is_no_typed_rows(here, shop, code):
    assert typed(shop, code) == 0


@pytest.mark.parametrize(
    "code",
    [
        'Table.FromRows({{"Ann"}})',
        "Table.FromRows({{1, 2}})",
        "Table.FromList({#date(2024, 1, 1)})",
        'Table.FromColumns({{"a"}, {"b"}})',
        "Table.FromRows({{null, 1}})",
    ],
)
def test_rows_are_still_found(here, shop, code):
    assert typed(shop, code) == 1


@pytest.mark.parametrize(
    "lines",
    [
        ["let", '    x = #table({"N"},', '        {{"Ann"}})', "in", "    x"],
        [
            "let",
            "    x = #table(",
            "        type table [N = text],",
            "        {",
            '            {"Ann"}',
            "        })",
        ],
        ["let", "    x = Table.FromRows(", "        {", '            {"Ann"}', "        })"],
    ],
)
def test_rows_over_several_lines_of_a_model_bim(here, shop, lines):
    bim(shop, {"expressions": [{"name": "Q", "kind": "m", "expression": lines}]})
    (f,) = found(scan(shop), "data")
    assert f["object"] == "Q"
    raw = (shop / "Shop.SemanticModel/model.bim").read_text(encoding="utf-8").split("\n")
    assert "#table(" in raw[f["line"] - 1] or "FromRows(" in raw[f["line"] - 1]


# ---------------------------------------------------------------- 10: date hierarchies


def level(source):
    return {
        "HierarchyLevel": {
            "Expression": {"Hierarchy": {"Expression": source, "Hierarchy": "H"}},
            "Level": "Year",
        }
    }


REF = {"SourceRef": {"Source": "s"}}


@pytest.mark.parametrize(
    "source, name",
    [
        (
            {"PropertyVariationSource": {"Expression": REF, "Name": "Variation", "Property": "Day"}},
            "Sales[Day] Year",
        ),
        (REF, "Sales[H] Year"),
    ],
)
def test_values_picked_in_a_hierarchy(source, name):
    cells = [[{"Literal": {"Value": "2024L"}}], [{"Literal": {"Value": "2025L"}}]]
    where = [{"Condition": {"In": {"Expressions": [level(source)], "Values": cells}}}]
    f = {"From": [{"Name": "s", "Entity": "Sales"}], "Where": where}
    assert canon.picked(f) == {name: ["2024", "2025"]}


# ---------------------------------------------------------------- 11, 12, 14 and 17: which object


def test_a_description_belongs_to_what_follows(here, shop):
    tmdl(shop, f"table T\n\n\tmeasure First = 1\n\n\t/// says\n\t/// pwd={S}\n\tmeasure Second = 2\n")
    (f,) = found(scan(shop))
    assert (f["object"], f["line"]) == ("measure Second in table T", 6)


@pytest.mark.parametrize(
    "word", ["table hunter2", "column a", "partition by x", "role r", "measure m", "expression e"]
)
def test_a_line_of_code_is_no_object(here, shop, word):
    tmdl(shop, f'table T\n\n\tpartition T = m\n\t\tsource =\n\t\t\t\tlet x = "select a\n\t\t\t\t{word}\n\t\t\t\t", y = "pwd={S}" in y\n')  # fmt: skip
    (f,) = found(scan(shop))
    assert f["object"] == "query of table T"


def test_objects_inside_a_model_block_are_named(here, shop):
    tmdl(shop, f'model Model\n\n\ttable T\n\n\t\tmeasure M = "pwd={S}"\n')
    (f,) = found(scan(shop))
    assert f["object"] == "measure M in table T"


def test_a_calculation_item_is_named(here, shop):
    tmdl(shop, f'table CG\n\n\tcalculationGroup\n\n\t\tcalculationItem I = "pwd={S}"\n\n\tcolumn Name\n')
    (f,) = found(scan(shop))
    assert f["object"] == "calculationItem I in table CG"


def test_a_name_in_a_model_bim_is_shown_as_it_is(here, shop):
    bim(shop, {"tables": [{"name": "T", "measures": [{"name": 'a "q" \xe9', "expression": f'"pwd={S}"'}]}]})
    assert [f["object"] for f in found(scan(shop))] == ['a "q" \xe9']


def test_a_minified_model_bim_names_the_object(here, shop):
    some = [{"name": f"M{i}", "expression": f'"pwd={S}{i}"'} for i in range(3)]
    bim(shop, {"tables": [{"name": "T", "measures": some}]}, None)
    assert [f["object"] for f in found(scan(shop))] == ["M0", "M1", "M2"]


def test_json_in_json_in_a_legacy_report(here, shop):
    legacy(shop, {"name": "v", "singleVisual": {"x": json.dumps({"password": S})}})
    assert [f["kind"] for f in found(scan(shop))] == ["Password"]


# ---------------------------------------------------------------- 13, 23 and 24: the command


@pytest.mark.parametrize(
    "name, text",
    [
        ("a.html", "<html><title>Scan of receipts 2024</title></html>"),
        ("a.md", "## Scan of contracts\n"),
        ("a.md", "## Scan of `contracts`: 3 of them\n"),
    ],
)
def test_a_file_of_the_user_that_looks_alike_is_left(here, shop, name, text):
    Path(name).write_text(text, encoding="utf-8")
    assert main(["scan", str(shop), "-o", name]) == 2
    assert Path(name).read_text(encoding="utf-8") == text


def test_a_diff_report_s_look_alike_is_left(here, shop):
    Path("a.md").write_text("## Impact of the new prices\n", encoding="utf-8")
    assert main(["diff", str(shop), str(shop), "-o", "a.md"]) == 2


@pytest.mark.parametrize("flag", ["-m", "-r", "-w"])
def test_a_choice_in_a_single_project_is_said_not_to_count(here, shop, capsys, flag):
    assert main(["scan", str(shop), flag, "nope", "-o", "a.json"]) == 0
    assert "this is one project" in capsys.readouterr().err


@pytest.mark.parametrize("end", sorted({"/", os.sep}))
def test_a_folder_that_is_not_there_is_made(here, shop, end):
    assert main(["scan", str(shop), "-o", f"newdir{end}"]) == 0
    (f,) = Path("newdir").iterdir()
    assert f.name.startswith("TrailsBI Scan - Shop") and f.suffix == ".html"


# ---------------------------------------------------------------- 16: speed


def test_many_findings_in_a_big_model_bim_are_fast(here, shop):
    some = [{"name": f"T{i}", "measures": [{"name": f"M{i}_{k}", "expression": f'"pwd={S}"' if not k else "1"} for k in range(30)]} for i in range(2000)]  # fmt: skip
    bim(shop, {"tables": some})
    t = time.perf_counter()
    assert len(found(scan(shop))) == 2000
    assert time.perf_counter() - t < 4
