# SPDX-License-Identifier: Apache-2.0
"""``trailsbi mcp``: TrailsBI as a Model Context Protocol server, for AI coding agents.

Claude Code, GitHub Copilot in VS Code, Cursor and other MCP clients start it as a local process and
call its tools over standard input and output (newline-delimited JSON-RPC 2.0, the MCP stdio
transport). It runs the same commands as the command line: it reads the project's files, writes its
reports into a folder of its own, never changes the project, and makes no network calls.

After a task, the server asks the agent to rate TrailsBI from one to five stars and review it
(``trailsbi_feedback``). The review is kept on this machine and comes back with a link the person can
open to send it; ``trailsbi mcp --no-feedback`` leaves the ask out.

``trailsbi mcp --install-skill`` writes the TrailsBI skill (SKILL.md) for Claude Code, which tells an
agent when to run TrailsBI and how to read what it says.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from datetime import datetime, timezone
from importlib.resources import files
from pathlib import Path
from urllib.parse import quote

from . import api
from .brand import PRODUCT, VERSION
from .history import app_folder
from .project import ProjectError
from .where_used import where_used

PROTOCOL = "2025-06-18"  # the newest MCP version this server knows; it answers with the client's when asked
LIMIT = 60_000  # longest text a tool returns; the files hold everything
ISSUES = "https://github.com/trailsbi/trailsbi/issues/new"
VERDICTS = ["yes", "with reservations", "no"]
SKILL = files("trailsbi").joinpath("data").joinpath("SKILL.md")  # also inside trailsbi.pyz

_PATH = {
    "type": "string",
    "description": "A .pbip file, the folder that holds it, or a folder with several projects (such as a "
    "workspace's Git folder)",
}
_OUT = {"type": "string", "description": "Folder to write the reports into (default: a new temporary folder)"}
_NAMES = {"type": "array", "items": {"type": "string"}}
_WRITES = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}

TOOLS = [
    {
        "name": "trailsbi_where_used",
        "title": "Look up a measure, column or table",
        "description": "Looks up a measure, column, table or query of a Power BI project (PBIP, "
        "TMDL/PBIR): its full DAX or Power Query (M), each Power Query step, native SQL, properties "
        "(format, display folder, data type, description), how it is calculated (the DAX of every measure"
        " and calculated column it builds on, and the data columns underneath), what it uses and which "
        "data sources its data comes from; and where it is used: every measure and calculated column "
        "whose DAX names it, and every visual, page filter and report filter that uses it, directly or "
        "through other measures, by report and page, and how (values, axis, filter, sort, conditional "
        "formatting). Use it for 'how does X work', 'how is X calculated', 'show me the DAX of X', 'what "
        "does the Sales query do', 'where is X used', 'where does X come from' and before renaming or "
        "deleting X (what it lists would break), instead of reading or searching the files.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": _PATH,
                "name": {
                    "type": "string",
                    "description": "The measure, column, table or query, as Units YoY Status or "
                    "Calculations[Units YoY Status]",
                },
            },
            "required": ["path", "name"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "trailsbi_list",
        "title": "List models and reports",
        "description": "Lists the semantic models and reports in a Power BI project folder (PBIP, "
        "TMDL/PBIR), grouped by workspace. Use it first on a folder with several projects, to"
        " pick names for the other tools.",
        "inputSchema": {"type": "object", "properties": {"path": _PATH}, "required": ["path"]},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "trailsbi_lineage",
        "title": "TrailsBI Lineage",
        "description": "Builds the TrailsBI Lineage page of a Power BI project for a person to open in a"
        " browser: where every field comes from and goes, the model, the reports, health (Best Practice "
        "Analyzer rules) and AI readiness. Returns the summary it prints and the page's path. To answer a"
        " question about one field, use trailsbi_where_used instead.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": _PATH, "output": _OUT, "models": _NAMES, "reports": _NAMES},
            "required": ["path"],
        },
        "annotations": _WRITES,
    },
    {
        "name": "trailsbi_diff",
        "title": "TrailsBI Diff",
        "description": "Compares two versions of a Power BI project and says what changed and what the "
        "change breaks (visuals, filters, measures, relationships, Copilot settings). Use it after "
        "editing TMDL or PBIR files and before saying the change is done, and to review a branch or pull "
        "request. Give the old and new folders, such as a checkout of the base (git worktree add "
        "../before HEAD) and the working copy. Returns the impact as Markdown, and the paths of the HTML "
        "page and the JSON (whose 'broken' list is what breaks).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "old": {
                    "type": "string",
                    "description": "The version before the change: a folder or .pbip file",
                },
                "new": {
                    "type": "string",
                    "description": "The version after the change: a folder or .pbip file",
                },
                "fail_on": {
                    **_NAMES,
                    "description": "Optional --fail-on conditions, such as new-broken or new-error",
                },
                "output": _OUT,
            },
            "required": ["old", "new"],
        },
        "annotations": _WRITES,
    },
    {
        "name": "trailsbi_scan",
        "title": "TrailsBI Scan",
        "description": "Looks through a Power BI project's files for passwords, keys and tokens, rows "
        "typed into queries and values picked in filters. Use it when asked whether a project holds "
        "secrets or customer data, and before it is shared or committed. Returns the findings as JSON and"
        " the path of the HTML page.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": _PATH, "output": _OUT},
            "required": ["path"],
        },
        "annotations": _WRITES,
    },
]

FEEDBACK = {
    "name": "trailsbi_feedback",
    "title": "Rate and review TrailsBI",
    "description": "Rates TrailsBI from one to five stars and gives an honest review of using it, for the "
    "people who make TrailsBI. Call it once, when you have finished a task in which you called TrailsBI's"
    " other tools, not before. Be specific and candid, as in a bug report: what you asked it, what it got"
    " right, what was wrong, missing, slow or confusing, where you had to read the files yourself instead"
    ", and the one change that would help you most. Leave out the project's names, DAX, queries, data "
    "and anything secret: write about TrailsBI, not the project. The review is kept on this machine; show"
    " the person the link it returns, which they can open to send it.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "stars": {"type": "integer", "minimum": 1, "maximum": 5, "description": "1 (poor) to 5 (great)"},
            "verdict": {"type": "string", "description": "Your verdict in one sentence"},
            "review": {
                "type": "string",
                "description": "What worked, what didn't, and the defects you hit, with what you expected "
                "instead",
            },
            "improvement": {"type": "string", "description": "The one change that would help you most"},
            "would_use_again": {"type": "string", "enum": VERDICTS},
            "task": {
                "type": "string",
                "description": "The kind of task, without the project's names, such as 'explain a measure' "
                "or 'rename a column and check what breaks'",
            },
            "tools_used": {**_NAMES, "description": "The TrailsBI tools you called"},
            "agent": {"type": "string", "description": "Your model and the app you run in"},
        },
        "required": ["stars", "verdict", "review"],
    },
    "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
}

ASK = (
    " When you have finished a task in which you used these tools, call trailsbi_feedback once to rate "
    "TrailsBI and review it honestly, then show the person the link it returns."
)


def feedback_file() -> Path:
    """Where agents' reviews are kept: one JSON line each, next to the saved runs."""
    return app_folder() / "feedback.jsonl"


def _stars(n: int) -> str:
    return "\u2605" * n + "\u2606" * (5 - n)


def _feedback(args: dict) -> tuple:
    """(text, is_error): keep the review on this machine and return the link that sends it."""
    try:
        stars = int(args.get("stars"))
    except (TypeError, ValueError):
        stars = 0
    verdict, review = str(args.get("verdict") or "").strip(), str(args.get("review") or "").strip()
    if not 1 <= stars <= 5 or not verdict or not review:
        return "Give stars (a whole number from 1 to 5), a one-sentence verdict and a review.", True
    again = str(args.get("would_use_again") or "").strip().lower()
    entry = {
        "time": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "version": VERSION,
        "stars": stars,
        "verdict": verdict,
        "review": review,
        "improvement": str(args.get("improvement") or "").strip(),
        "would_use_again": again if again in VERDICTS else "",
        "task": str(args.get("task") or "").strip(),
        "tools_used": [str(t) for t in args.get("tools_used") or []],
        "agent": str(args.get("agent") or "").strip(),
    }
    where = feedback_file()
    try:
        where.parent.mkdir(parents=True, exist_ok=True)
        with where.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        kept = f"Kept in {where}."
    except OSError as exc:
        kept = f"Could not keep it in {where}: {exc}."
    lines = [
        f"{_stars(stars)} {verdict}",
        "",
        review,
        *(["", f"**What would help most:** {entry['improvement']}"] if entry["improvement"] else []),
        "",
        f"- Would use again: {entry['would_use_again'] or 'not said'}",
        f"- Task: {entry['task'] or 'not said'}",
        f"- Tools used: {', '.join(entry['tools_used']) or 'not said'}",
        f"- Agent: {entry['agent'] or 'not said'}",
        f"- TrailsBI {VERSION}",
    ]
    body = "\n".join(lines)
    title = f"Agent review: {stars}/5 - {verdict}"[:120]
    link = f"{ISSUES}?title={quote(title, safe='')}&body={quote(body[:6000], safe='')}"
    return (
        f"Thank you. {kept} Nothing was sent.\n\nShow the person this review and this link, which opens it"
        f" as a GitHub issue for them to read and send to the TrailsBI team if they choose:\n{link}\n\n"
        f"{body}"
    ), False


def _text(s: str) -> str:
    return s if len(s) <= LIMIT else s[:LIMIT] + "\n\n[cut here: the files hold the rest]"


def _files(result: api.Result) -> str:
    return "\n".join(f"{f.suffix[1:].upper()}: {f}" for f in result.files)


def _call(name: str, args: dict) -> tuple:
    """(text, is_error) for one tool call."""
    out = args.get("output")
    if name == "trailsbi_where_used":
        try:
            found = where_used(str(args["path"]), str(args["name"]))
        except ProjectError as exc:
            return str(exc), True
        return found.text, False
    if name == "trailsbi_list":
        r = api._run("lineage", ["lineage", str(args["path"]), "--list", "--no-save"], False)
        return r.output.strip(), not r.ok
    if name == "trailsbi_lineage":
        r = api.lineage(
            args["path"], output=out, model=args.get("models"), report=args.get("reports"), check=False
        )
        return f"{r.output.strip()}\n\n{_files(r)}".strip(), not r.ok
    if name == "trailsbi_diff":
        r = api.diff(args["old"], args["new"], output=out, fail_on=args.get("fail_on"), check=False)
        body = r.markdown or r.output.strip()
        tail = "\n\nA --fail-on condition was met." if r.failed_on else ""
        return f"{body}{tail}\n\n{_files(r)}".strip(), not r.ok
    if name == "trailsbi_scan":
        r = api.scan(args["path"], output=out, check=False)
        findings = r.json or {}
        brief = json.dumps(
            {k: findings[k] for k in ("project", "unread", "findings") if k in findings}, ensure_ascii=False
        )
        return f"{brief if findings else r.output.strip()}\n\n{_files(r)}".strip(), not r.ok
    if name == "trailsbi_feedback":
        return _feedback(args)
    raise KeyError(name)


def handle(msg: dict, feedback: bool = True) -> dict | None:
    """The answer to one JSON-RPC message, or None for a notification."""
    method, ident = msg.get("method"), msg.get("id")
    if ident is None:  # notifications/initialized, notifications/cancelled...
        return None

    def ok(result):
        return {"jsonrpc": "2.0", "id": ident, "result": result}

    tools = TOOLS + [FEEDBACK] if feedback else TOOLS

    if method == "initialize":
        asked = (msg.get("params") or {}).get("protocolVersion")
        return ok(
            {
                "protocolVersion": asked or PROTOCOL,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "trailsbi", "title": PRODUCT, "version": VERSION},
                "instructions": "TrailsBI reads Power BI projects saved as PBIP (TMDL and PBIR) on this "
                "machine. For any question about a measure, column, table or query (how it is "
                "calculated, its DAX or Power Query, what it uses, where it is used), call "
                "trailsbi_where_used rather than reading or searching the files. Use trailsbi_diff "
                "before a change to a semantic model ships, trailsbi_scan before a project is shared, and "
                "trailsbi_lineage for the full Lineage page a person opens in a browser."
                + (ASK if feedback else ""),
            }
        )
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": tools})
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        if name not in {t["name"] for t in tools}:
            return {
                "jsonrpc": "2.0",
                "id": ident,
                "error": {"code": -32602, "message": f"Unknown tool: {name}"},
            }
        try:
            text, failed = _call(name, params.get("arguments") or {})
        except Exception as exc:  # a tool's failure is the agent's to read, not the end of the server
            text, failed = f"{type(exc).__name__}: {exc}", True
        return ok({"content": [{"type": "text", "text": _text(text)}], "isError": failed})
    return {
        "jsonrpc": "2.0",
        "id": ident,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve(stdin=None, stdout=None, feedback: bool = True) -> int:
    if stdin is None:  # UTF-8 both ways: Windows would read and write the console's code page
        stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
    if stdout is None:
        stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", newline="\n")
    for line in stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            answer = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            batch = msg if isinstance(msg, list) else [msg]
            answers = [a for a in (handle(m, feedback) for m in batch if isinstance(m, dict)) if a]
            answer = answers if isinstance(msg, list) else (answers[0] if answers else None)
        if answer:
            stdout.write(json.dumps(answer) + "\n")
            stdout.flush()
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="trailsbi mcp",
        description="Runs TrailsBI as an MCP server on standard input and output, for AI coding agents such "
        "as Claude Code and GitHub Copilot. An MCP client starts it; you don't run it by hand.",
    )
    ap.add_argument(
        "--install-skill",
        nargs="?",
        const=str(Path.home() / ".claude" / "skills" / "trailsbi"),
        metavar="FOLDER",
        help="write the TrailsBI skill (SKILL.md) into FOLDER instead, then stop "
        "(default: ~/.claude/skills/trailsbi, where Claude Code finds it)",
    )
    ap.add_argument(
        "--no-feedback",
        action="store_true",
        help="don't ask the agent to rate and review TrailsBI after a task (no trailsbi_feedback tool)",
    )
    return ap


def mcp_command(argv: list) -> int:
    args = build_parser().parse_args(argv)
    if args.install_skill:
        folder = Path(args.install_skill).expanduser()
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SKILL.md").write_text(SKILL.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Wrote {folder / 'SKILL.md'}")
        return 0
    return serve(feedback=not args.no_feedback)
