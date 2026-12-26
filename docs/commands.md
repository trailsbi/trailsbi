# Commands

Every command and every option. `--help` shows them in the terminal too.

```
trailsbi lineage                                     TrailsBI Lineage: the page of a project
trailsbi diff                                        TrailsBI Diff: what changed, and what breaks
trailsbi scan                                        TrailsBI Scan: a security check
trailsbi runs                                        the saved runs
trailsbi mcp                                         TrailsBI for AI agents
```

From Python, `trailsbi.lineage()`, `trailsbi.scan()` and `trailsbi.diff()` run the same commands: see [Python and notebooks](python.md).

## trailsbi lineage

Builds the TrailsBI Lineage page of a project, or of a folder with several.

```text
trailsbi lineage [PROJECT ...] [options]
```

`PROJECT` is a `.pbip` file, the folder that holds it, a `.Report` folder, or a folder with several projects. Give several folders to read [several workspaces](workspaces.md#several-workspaces) together. Without one, it's the folder you're in.

`trailsbi` without `lineage` does the same, with the same options, so this still works:

```
trailsbi "D:\Reports\Sales"
```

A folder named `lineage`, `diff`, `scan`, `runs` or `mcp` in the folder you're in is reached as `trailsbi ./lineage`.

| Option | What it does |
|---|---|
| `-o`, `--output` | Where to write the page: a file, whose name the page shows too, or a folder that exists, for the usual name. With `--split`, the folder to write into. Without it, `TrailsBI Lineage - <project> - <date time>.html` in the folder you're in |
| `--open` | Opens the page when it's ready |
| `--embed` | [Shows it inside Power BI](embed.md). Writes the HTML page only with `-o` or `--open` |
| `--run NAME` | [Names this run](saved-runs.md#name-a-run), so you can find it again and it's kept |
| `--no-save` | Doesn't save this run. Not together with `--run` |
| `--filter FILE` | Builds what a [filter file](filter-file.md) says |
| `--version` | Prints the version |
| `--help` | Prints the options |

In a folder with several reports and models, these choose [what to build](workspaces.md#build-part-of-a-folder). Without them the whole folder is built.

| Option | What it does |
|---|---|
| `--list` | Lists the semantic models and reports, and builds nothing |
| `-m`, `--model` | Builds this semantic model |
| `-r`, `--report` | Builds this report |
| `-w`, `--workspace` | Builds the reports and models of this workspace |
| `--with-reports` | Also builds every report on the chosen models |
| `--split` | Writes [one page per semantic model](workspaces.md#one-page-per-model) |

Repeat `-m`, `-r` and `-w`, or separate names with commas. Wildcards (`*`, `?`) work.

## trailsbi diff

[Compares two versions](impact.md) and writes what changed and what breaks. Old first, then new.

```text
trailsbi diff [OLD] [NEW] [options]
```

`OLD` and `NEW` are each a project or folder, or a saved run: `run:12`, `run:release-12` or `run:last`. With one project, it's the new version, and it's compared with its last saved run that differs. With one run, that is the old version, and the project is the new one. Without any, it's the project in the folder you're in.

| Option | What it does |
|---|---|
| `-o`, `--output` | Where to write the report: a file, whose extension (`.html`, `.md`, `.json`) can say the format, or a folder. Without it, `TrailsBI Diff - <project> - <date time>.html` in the folder you're in |
| `--md`, `--json` | Writes Markdown, JSON or both, instead of the page |
| `--html` | Writes the page too, with `--md` or `--json` |
| `--open` | Opens what is written |
| `--project PATH` | The project that saved runs belong to: the other side when it's a folder, else the one you're in |
| `--fail-on CONDITION` | Ends with exit code 3 when this is met, to [fail a build](build-servers.md#fail-the-build-when-something-breaks): `new-broken`, `new-error`, `new-warning`, `new-info`, `readiness-drop`, `broken`, `error`, `warning`, `info`, `readiness:N` or a rule's ID. A number after a colon is a limit. Repeat it, or separate conditions with commas |

## trailsbi scan

Looks through a project for [secrets, typed rows and picked values](scan.md).

```text
trailsbi scan [PROJECT ...] [options]
```

| Option | What it does |
|---|---|
| `-o`, `--output` | Where to write the report, as for `diff`. Without it, `TrailsBI Scan - <project> - <date time>.html` in the folder you're in |
| `--md`, `--json` | Writes Markdown, JSON or both, instead of the page |
| `--html` | Writes the page too, with `--md` or `--json` |
| `--open` | Opens what is written |
| `-m`, `-r`, `-w` | Scans this semantic model, report or workspace of a folder |

## trailsbi runs

Lists and deletes [saved runs](saved-runs.md).

```text
trailsbi runs [PROJECT ...] [options]
```

| Option | What it does |
|---|---|
| `--all` | Lists every project with saved runs |
| `--delete RUN` | Deletes the run with this number or name, or `all` of the project's runs. With `--all`, the runs of every project |

## trailsbi mcp

Runs TrailsBI as an MCP server on standard input and output, for [AI agents](agents.md) such as Claude Code and GitHub Copilot. The agent's app starts it; you don't run it by hand.

```text
trailsbi mcp [options]
```

| Option | What it does |
|---|---|
| `--install-skill [FOLDER]` | Writes the TrailsBI skill (`SKILL.md`) into the folder instead, then stops. Without a folder, `~/.claude/skills/trailsbi`, where Claude Code finds it |
| `--no-feedback` | Doesn't ask the agent to [rate and review TrailsBI](agents.md#the-agent-reviews-trailsbi) after a task |

## Environment variables

| Variable | What it does |
|---|---|
| `TRAILSBI_HISTORY` | Where [runs are saved](saved-runs.md#turn-them-off-or-put-them-elsewhere): the full path of a folder, or `off` |
| `CI`, `TF_BUILD`, `GITHUB_ACTIONS` | When one is set, it's a [build server](build-servers.md), and no runs are saved unless `TRAILSBI_HISTORY` names a folder |

[Exit codes](build-servers.md#what-is-different) are 0 when it did what was asked, 1 when a file could not be read or written, 2 when the arguments are wrong or there is nothing to work on, and 3 when `diff` did what was asked but a `--fail-on` condition was met.
