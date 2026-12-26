# SPDX-License-Identifier: Apache-2.0
"""trailsbi mcp: the MCP server's messages, its tools, and the skill it installs."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

from test_diff import build, model
from test_diff_command import TOTAL
from trailsbi import mcp_server
from trailsbi.cli import main

SHOP = Path(__file__).parent / "fixtures" / "Shop"


def talk(*messages) -> list:
    out = io.StringIO()
    mcp_server.serve(io.StringIO("".join(json.dumps(m) + "\n" for m in messages)), out)
    return [json.loads(line) for line in out.getvalue().splitlines()]


def call(tool, **arguments) -> dict:
    (answer,) = talk(
        {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
    )
    return answer["result"]


def test_initialize_and_list_tools():
    init, tools = talk(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {}},
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    )
    assert init["result"]["protocolVersion"] == "2025-03-26"
    assert init["result"]["serverInfo"]["name"] == "trailsbi" and "tools" in init["result"]["capabilities"]
    names = [t["name"] for t in tools["result"]["tools"]]
    assert names == [
        "trailsbi_where_used",
        "trailsbi_list",
        "trailsbi_lineage",
        "trailsbi_diff",
        "trailsbi_scan",
        "trailsbi_feedback",
    ]
    assert "call trailsbi_feedback once" in init["result"]["instructions"]
    assert all(t["inputSchema"]["type"] == "object" and t["description"] for t in tools["result"]["tools"])


def test_diff_tool_says_what_breaks(tmp_path):
    broken = build(tmp_path / "Breaks", **model(("tables/Sales.tmdl", TOTAL, "")))
    result = call(
        "trailsbi_diff", old=str(SHOP), new=str(broken), output=str(tmp_path / "out"), fail_on=["new-broken"]
    )
    text = result["content"][0]["text"]
    assert not result["isError"]
    assert text.startswith("## Impact of") and "A --fail-on condition was met." in text
    assert "JSON: " in text and "HTML: " in text


def test_list_lineage_and_scan_tools(tmp_path):
    assert "Shop" in call("trailsbi_list", path=str(SHOP))["content"][0]["text"]
    lineage = call("trailsbi_lineage", path=str(SHOP), output=str(tmp_path))
    assert not lineage["isError"] and "HTML: " in lineage["content"][0]["text"]
    scan = call("trailsbi_scan", path=str(SHOP), output=str(tmp_path))
    assert json.loads(scan["content"][0]["text"].split("\n\n")[0])["project"]


def test_a_failure_is_an_error_result_not_the_end():
    result = call("trailsbi_lineage", path="no such folder")
    assert result["isError"] and "Not found" in result["content"][0]["text"]
    (answer,) = talk({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nope"}})
    assert answer["error"]["code"] == -32602


def test_unknown_methods_and_bad_json():
    out = io.StringIO()
    mcp_server.serve(io.StringIO('{"jsonrpc":"2.0","id":1,"method":"resources/list"}\nnot json\n\n'), out)
    first, second = (json.loads(line) for line in out.getvalue().splitlines())
    assert first["error"]["code"] == -32601 and second["error"]["code"] == -32700


def test_install_skill(tmp_path, capsys):
    assert main(["mcp", "--install-skill", str(tmp_path / "skills" / "trailsbi")]) == 0
    skill = (tmp_path / "skills" / "trailsbi" / "SKILL.md").read_text(encoding="utf-8")
    assert skill.startswith("---\nname: trailsbi\ndescription: ")
    assert "trailsbi diff" in skill and "Wrote" in capsys.readouterr().out


def test_where_used_tool():
    result = call("trailsbi_where_used", path=str(SHOP), name="Sales[Total Sales]")
    text = result["content"][0]["text"]
    assert not result["isError"]
    assert text.startswith('Measure Sales[Total Sales] (semantic model "Shop"): used by 3 visuals on 2 pages')
    assert "through Measure Sales[Sales Growth %]" in text
    missing = call("trailsbi_where_used", path="no such folder", name="x")
    assert missing["isError"]


def test_server_over_a_real_pipe_speaks_utf8():
    message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call"}
    message["params"] = {"name": "trailsbi_where_used", "arguments": {"path": str(SHOP), "name": "Größe → €"}}
    proc = subprocess.run(
        [sys.executable, "-m", "trailsbi", "mcp"],
        input=(json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8"),
        capture_output=True,
        timeout=60,
        check=True,
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},  # as on Windows
    )
    (line,) = proc.stdout.decode("ascii").splitlines()
    assert "Nothing named Größe → € in this project" in json.loads(line)["result"]["content"][0]["text"]


def test_server_over_a_real_pipe():
    proc = subprocess.run(
        [sys.executable, "-m", "trailsbi", "mcp"],
        input='{"jsonrpc":"2.0","id":1,"method":"ping"}\n',
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    assert json.loads(proc.stdout) == {"jsonrpc": "2.0", "id": 1, "result": {}}


def test_registry_entry_matches_this_version():
    root = Path(__file__).parent.parent
    server = json.loads((root / "server.json").read_text(encoding="utf-8"))
    assert server["version"] == server["packages"][0]["version"] == mcp_server.VERSION
    assert len(server["description"]) <= 100
    assert f"<!-- mcp-name: {server['name']} -->" in (root / "README.md").read_text(encoding="utf-8")


def keep_feedback_in(tmp_path, monkeypatch):
    for variable in ("LOCALAPPDATA", "XDG_DATA_HOME", "HOME", "USERPROFILE"):
        monkeypatch.setenv(variable, str(tmp_path))
    return mcp_server.feedback_file()


def test_feedback_is_kept_here_and_returns_a_link_to_send_it(tmp_path, monkeypatch):
    kept = keep_feedback_in(tmp_path, monkeypatch)
    assert str(kept).startswith(str(tmp_path))
    result = call(
        "trailsbi_feedback",
        stars=4,
        verdict="Saved me reading the TMDL by hand.",
        review="where_used found every visual & filter; diff needed two folders.",
        improvement="Let diff compare with git HEAD itself",
        would_use_again="With reservations",
        task="rename a column and check what breaks",
        tools_used=["trailsbi_where_used", "trailsbi_diff"],
        agent="Claude Opus 5.5 in Claude Code",
    )
    text = result["content"][0]["text"]
    assert not result["isError"]
    assert "Nothing was sent." in text and "\u2605\u2605\u2605\u2605\u2606 Saved me" in text
    assert "https://github.com/trailsbi/trailsbi/issues/new?title=Agent%20review%3A%204%2F5" in text
    assert "%26%20filter" in text  # the body is quoted, so & doesn't end it
    (line,) = kept.read_text(encoding="utf-8").splitlines()
    entry = json.loads(line)
    assert entry["stars"] == 4 and entry["would_use_again"] == "with reservations"
    assert entry["version"] == mcp_server.VERSION and entry["tools_used"][1] == "trailsbi_diff"
    call("trailsbi_feedback", stars=2, verdict="Slow.", review="Lineage took a while.")
    assert len(kept.read_text(encoding="utf-8").splitlines()) == 2


def test_feedback_needs_stars_a_verdict_and_a_review(tmp_path, monkeypatch):
    kept = keep_feedback_in(tmp_path, monkeypatch)
    for bad in (
        {"stars": 6, "verdict": "x", "review": "y"},
        {"stars": "four", "verdict": "x", "review": "y"},
        {"stars": 3, "verdict": " ", "review": "y"},
        {"stars": 3, "verdict": "x"},
    ):
        assert call("trailsbi_feedback", **bad)["isError"]
    assert not kept.exists()


def test_no_feedback_leaves_the_ask_out():
    out = io.StringIO()
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "trailsbi_feedback"}},
    ]
    mcp_server.serve(io.StringIO("".join(json.dumps(m) + "\n" for m in messages)), out, feedback=False)
    init, tools, refused = (json.loads(line) for line in out.getvalue().splitlines())
    assert "trailsbi_feedback" not in init["result"]["instructions"]
    assert "trailsbi_feedback" not in [t["name"] for t in tools["result"]["tools"]]
    assert refused["error"]["code"] == -32602
    assert mcp_server.build_parser().parse_args(["--no-feedback"]).no_feedback
