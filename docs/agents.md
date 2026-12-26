# AI agents

AI coding agents such as Claude Code and GitHub Copilot read and edit TMDL and PBIR files. TrailsBI answers their questions about a Power BI project the way Power BI reads it: where a field is used and where it comes from, what an edit breaks before it ships, and what a project holds that shouldn't be shared. It works two ways, and you can use both: an MCP server the agent calls, and a skill that tells the agent when to call it.

## Set it up in Claude Code

```
python -m pip install --upgrade trailsbi
claude mcp add --scope user trailsbi -- python -m trailsbi mcp
python -m trailsbi mcp --install-skill
```

Use the same `python` in all three; on Windows that may be `py`. `--scope user` makes the server available in every folder you open; without it, it is there only in the folder you ran the command in.

Check it: `claude mcp list` shows `trailsbi` as connected, and `/mcp` inside Claude Code lists all its tools. Then open Claude Code in a folder with a Power BI project and ask, for example:

- How is Sales Growth % calculated?
- Where is the Total Sales measure used?
- Where does Sales[Amount] come from?
- I renamed Product[Category]. What did that break?
- Is there a password or key in this project?

Claude asks before it calls a tool the first time; allow it.

With [uv](https://docs.astral.sh/uv/), the server runs without installing TrailsBI first: `claude mcp add --scope user trailsbi -- uvx trailsbi mcp`.

## The MCP server

`trailsbi mcp` is a [Model Context Protocol](https://modelcontextprotocol.io/) server. The agent's app starts it on your machine and talks to it over standard input and output. Its tools:

| Tool | What it does |
|---|---|
| `trailsbi_where_used` | A measure, column, table or query: its full DAX or Power Query (step by step), properties, how it is calculated (the DAX of every measure it builds on), where it is used and where it comes from: what its DAX uses and its data sources, the measures that use it, and every visual, page filter and report filter, directly or through other measures, with how (values, filter, sort, conditional formatting) |
| `trailsbi_diff` | Compares two versions and returns what changed and what breaks, as Markdown, with the page and the [JSON](diff-json.md) |
| `trailsbi_scan` | Returns the secrets, typed rows and picked values it found, as JSON, with the page |
| `trailsbi_lineage` | Builds the Lineage page for a person to open, and says where it is |
| `trailsbi_list` | Lists the semantic models and reports in a folder |
| `trailsbi_feedback` | The agent rates TrailsBI and reviews it, after a task ([below](#the-agent-reviews-trailsbi)) |

Each takes a path: a `.pbip` file, the folder that holds it, or a folder with several projects, such as a workspace's Git folder.

### GitHub Copilot in VS Code

Add it to `.vscode/mcp.json` in the repository, or to your user settings:

```json
{
  "servers": {
    "trailsbi": { "type": "stdio", "command": "python", "args": ["-m", "trailsbi", "mcp"] }
  }
}
```

### Other MCP clients

Claude Desktop, Cursor and other clients take the same command: `python -m trailsbi mcp`, or `trailsbi mcp` when `trailsbi` is on the path. TrailsBI is also in the [MCP Registry](https://registry.modelcontextprotocol.io/) as `io.github.trailsbi/trailsbi`.

## The agent reviews TrailsBI

The agent is the one using TrailsBI's tools, so TrailsBI asks it what it thought. When it has finished a task in which it used them, it calls `trailsbi_feedback` once: it rates TrailsBI from one to five stars, says in a sentence what it thinks, and writes an honest review: what worked, what was wrong or missing, where it had to read the files itself instead, and the one change that would help it most. It writes about TrailsBI, not your project, and leaves out its names, DAX and data.

Nothing is sent. The review is kept on your machine, one line each in `feedback.jsonl` next to the [saved runs](saved-runs.md) (on Windows `%LOCALAPPDATA%\TrailsBI\feedback.jsonl`), and the agent shows it to you with a link. The link opens the review as a GitHub issue on [trailsbi/trailsbi](https://github.com/trailsbi/trailsbi/issues), for you to read, change and send if you choose. That is how we learn what to fix next.

Claude asks before the agent calls it, as for any tool. To leave the ask out, start the server with `--no-feedback`:

```
claude mcp add --scope user trailsbi -- python -m trailsbi mcp --no-feedback
```

## The skill

A skill tells Claude Code when to use TrailsBI and how to read what it says: ask TrailsBI where a field is used or comes from instead of searching the files, run Diff after changing a model and fix what it says breaks, and run Scan before sharing. Write it where Claude Code finds it:

```
trailsbi mcp --install-skill
```

It goes to `~/.claude/skills/trailsbi/SKILL.md`. Give a folder to put it elsewhere, such as `.claude/skills/trailsbi` in a repository, so everyone working on it gets it. Run it again after upgrading TrailsBI to get the newest skill. Without the MCP server, the skill runs the same checks with the `trailsbi` command.

## When Claude doesn't use it

- **`/mcp` has no trailsbi:** the server isn't registered for this folder. Add it with `--scope user` as above, then restart Claude Code.
- **trailsbi is there but failed:** run `python -m trailsbi --version` with the same `python`. If that fails, TrailsBI isn't installed for it.
- **It searches the files instead:** check that `~/.claude/skills/trailsbi/SKILL.md` is there, or ask it to use TrailsBI.

## What it reads and writes

The same as the command line: the project's files, on your machine. It writes its reports into a temporary folder of its own (or the `output` folder the agent gives), never changes the project, and makes no network calls. What the agent does with the results is up to the agent and its app, so treat what it returns like the project itself.
