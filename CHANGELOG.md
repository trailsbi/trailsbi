# Changelog

All notable changes to TrailsBI.

## 2.0.0 - 2026-12-27

- **New look** Lineage, Scan and Diff pages use the TrailsBI 2.0 design, in every view: Lineage (map and graph), Workspace, Model (details and diagram), Reports, Health, AI Readiness and Summary. The views are in a sidebar on the left, and the Appearance button in the header picks Light or Dark, and Colour or Mono. Cards carry their kind's colour as a stripe, and Mono turns those colours grey.

- **Model diagram** Each semantic model is its own card, with its Export button in the card's header. With nothing selected, the Details pane shows a legend of the lines and marks. Field parameters and calculated tables are named as such in Details.

- **Cleanup** Marks are checkboxes on reports, pages, visuals and the visuals on the page layout. A marked box shows a red cross under Leave out marked and a green tick under Keep only marked, and left-out items are hatched. Switching between the two inverts the marks, so the same items stay left out.

- **Health and AI Readiness** Each rule's How to fix link is a wrench that shows when you hover over the rule, as does the count of what it found. Turn off **Show actions on hover only** in View options to see them all the time.

- **Workspace** A zoom control, as on the Lineage map. Each card shows what it reads from and what uses it, or a report's pages and visuals.

- Diff's Markdown for pull requests, every JSON output and what TrailsBI prints in the terminal are unchanged.

## 1.9.5 - 2026-12-26

- **Rule pages** Every rule in Health and AI Readiness now includes 'how to fix it'.

- **Summary** A new summary view shows the size of the analysis: models, tables, columns, measures, relationships, Power Query steps, reports, pages and visuals, how they are spread, and how far the measures are from the data.

- **MCP feedback** After fulfilling the agent request, MCP asks agent to rate TrailsBI from one to five stars and review it honestly. The review is kept offline which you can send us if you want. `trailsbi mcp --no-feedback` leaves the ask out.

## 1.9.4 - 2026-12-19

- **Notebook** `notebooks/TrailsBI for Workspaces.ipynb` is a notebook to import into a Fabric workspace: it shows the Lineage and Scan pages of its own workspace or of several, keeps each run in the lakehouse and shows a Diff against the last run.

## 1.9.3 - 2026-12-18

- **TrailsBI MCP** `trailsbi mcp` runs TrailsBI as an MCP server (stdio) with five tools: where used, diff, scan, lineage and list. `trailsbi mcp --install-skill` copies a skill for Claude Code that says when to use TrailsBI and how to read what it finds. Listed in the MCP Registry as `io.github.trailsbi/trailsbi`.

- **Python** `import trailsbi` gives `trailsbi.lineage()`, `trailsbi.scan()` and `trailsbi.diff()`, which run the same commands and `.show()`, which shows the page in a notebook (Jupyter, Fabric or Synapse).

- **Fail a build** `trailsbi diff --fail-on CONDITION` ends with exit code 3 when what the diff found crosses a line, so a pull request's check can fail on a risky change.

## 1.9.2 - 2026-12-14

- **Design partners** A Design Partners link in the header and CLI.

## 1.9.1 - 2026-12-13

- **Docs** The docs link to TrailsBI Lineage's view pages at their new addresses on trailsbi.com, under /lineage/.

## 1.9.0 - 2026-12-09

- **Header** Lineage, Scan and Diff pages open with the same header: the TrailsBI logo, a divider and the tool's name at the size of the logo's TrailsBI, the title next to it, and when it was made on the right. The version is in About, which Diff and Scan pages now have too (the ⓘ button). All three write the date the same way (2026-12-08 09:30). On the Lineage page the light/dark switch and About moved to the bottom of the left bar. Folding sections open with a small grey arrow instead of the browser's black triangle.

- **Scan** no longer looks for merge conflicts: it finds secrets, typed rows and picked values. The `conflict` section is gone from its JSON, Markdown, page and terminal.

- **Three tools** TrailsBI is now a suite of three free tools: **TrailsBI Lineage** (the page you know: Lineage, Model, Reports, Health and AI Readiness), **TrailsBI Scan** and **TrailsBI Diff**. `trailsbi --help` lists them.

- **`trailsbi lineage`** is TrailsBI Lineage's command, with the same options. `trailsbi PATH` still works and does the same, so pipelines don't need to change. A folder named `lineage` in the current folder is now reached as `trailsbi ./lineage`.

- **Names** Each page names the tool that made it: the browser tab says "TrailsBI Lineage", "TrailsBI Diff" or "TrailsBI Scan". A Diff or Scan page made by 1.8.0 can still be replaced with `-o`.

- **File name** The default file is now `TrailsBI Lineage - <project> - <date time>.html`. Scripts that look for `TrailsBI Report - *` need to change.

## 1.8.0 - 2026-12-02

- **Diff** `trailsbi diff OLD NEW` compares two versions of a project, as folders or saved runs, and shows what changed, what breaks and why, what may show different numbers, what was already broken, and what it does to Health and readiness.

- **Scan** `trailsbi scan PROJECT` looks through a project or workspace for passwords, keys and tokens, rows typed into queries, values picked in filters, and merge conflicts, and writes a report as a page, Markdown (`--md`) or JSON (`--json`).

- **Runs** Every trailsbi run saves a snapshot on your machine in your user profile, so you can compare with it later. `--run NAME` names a run, and `trailsbi runs` lists them. `--no-save` skips one run and `TRAILSBI_HISTORY=off` turns it off.

## 1.7.1 - 2026-11-29

- `--embed` adds the TrailsBI visual 1.4.0: the **Filter** chip for tables written with `--filter`, the new Health and AI Readiness cards

## 1.7.0 - 2026-11-29

- **Cleanup mode and `--filter`** In the Reports view, **Cleanup** marks reports, pages and visuals to leave out (or the only ones to keep) and saves them as a filter file. `trailsbi ... --filter FILE` then leaves those items out of Lineage, Model, Reports, Health and AI Readiness, so columns and measures that only not-required pages used show as unused.

- **Structural readiness** The score is now called structural readiness. A note on the page explains that it checks how the model and its Prep data for AI files are set up, not whether Copilot answers correctly, and that Approved for Copilot is set in the service.

## 1.6.0 - 2026-11-13

- `--split` writes one page per semantic model, with every report that uses it, into one folder, so each model's owner gets a page of their own. Reports on models the folders don't hold get a page per published model. It works with several workspaces and with `--model`, `--report`, `--workspace` and `--include`.

## 1.5.2 - 2026-11-12

- updated detail panel for workspace view

## 1.5.1 - 2026-11-12

- **Multiple workspaces** Give TrailsBI more than one workspaces folders, and it builds one report covering everything from all workspaces.
- Cards, the details pane and `--list` show each item's workspace. 
- **Scope** groups models and reports by workspace, with an option to pick a whole workspace.
- `-w/--workspace NAME` builds the reports and models of one workspace.

## 1.5.0 - 2026-11-11

- **Workspace lineage** Point TrailsBI at a folder with several reports and semantic models, such as the Git folder a Power BI or Fabric workspace syncs to, and it builds one report for all of them.
- **Scope** in the toolbar picks the semantic models and reports that the lineage, the model, the report pages and the findings show.
- Build part of a folder with `--model`, `--report`, `--with-reports` or `--include`; names may be display names or paths and may use wildcards. `--list` shows what the folder holds.

## 1.4.0 - 2026-11-09

- **Graph view** Lineage has a new **Map | Graph** switch. Graph shows the same items and links as a circular graph.
  - Uses the map's type filters, view options, search and selection, and the details pane; an item selected in one view stays selected in the other.
- **Report measures** A report connected live to a semantic model can add measures of its own. TrailsBI now shows them in the lineage as **report measures**, apart from the model's measures.


## 1.3.0 - 2026-11-07

- **Function help in code** Point at a DAX or Power Query function in any code block to see its syntax and what it does, with a link to its page on Microsoft Learn. 
- **Dark theme.** The page follows the system's light or dark setting. The new button in the header switches between them, and the page remembers your choice.


## 1.2.2 - 2026-11-04

- `--embed` writes the TrailsBI table with just one column, **Chunk**. A TrailsBI table or page from an earlier `--embed` is switched over when you run it again.
- `--embed` adds the TrailsBI visual 1.0.1: one field, Power BI's right-click menu, and a copy button on code.
- The HTML report: every DAX and M code block has a copy button at its top right when the pointer is over it.

## 1.2.1 - 2026-10-25

- `--embed` adds the TrailsBI visual 1.0.0

## 1.2.0 - 2026-10-24

- `--embed` now also adds a **TrailsBI** page to the report, hidden in view mode, with the TrailsBI visual on it and its fields already set.

## 1.1.2 - 2026-10-23

- Recognises the TrailsBI visual's new, shorter ID (from visual 0.9.1) as well as the old one, and leaves both out of the analysis. Without it, the visual's Part and Chunk fields show in Health as fields missing from the model.

## 1.1.1 - 2026-10-23

- `--embed`: the TrailsBI visual could fail with "Cannot read properties of undefined (reading 'push')" on larger models. Power BI trims trailing spaces when it loads text, and a part that ended with a space inside a name lost it. Parts now never start or end with whitespace. Run `--embed` again and refresh.

## 1.1.0 - 2026-10-22

- `--embed` writes the page data into the project's semantic model as a hidden `TrailsBI` table (TMDL or model.bim), for the [TrailsBI visual](https://github.com/trailsbi/trailsbi-visual) to show the report inside Power BI. Running it again replaces the table. Without `-o` or `--open`, no HTML page is written.
- The `TrailsBI` table and the TrailsBI visual are left out of the analysis.

## 1.0.1 - 2026-10-06

- Install with uv as well as pip: `uv tool install trailsbi`
- Help for Windows when pip installs the `trailsbi` command outside PATH (Microsoft Store or install manager Python): add the Scripts folder to your user PATH once.
  Guide at https://trailsbi.com/setup/

## 1.0.0 - 2026-10-04

First public release.

- One offline HTML page per Power BI project (PBIP), with five views:
  - **Lineage**: column- and measure-level lineage from data sources through tables, columns and measures to visuals and pages. Upstream draws in navy, downstream in teal; compact and detailed cards; fit to screen
  - **Model**: every table, column, measure and relationship with DAX and Power Query, and a relationship diagram with automatic layout. Export as PNG or SVG, with names hidden if you like
  - **Reports**: each page drawn as a canvas preview, with filters at page, report and visual level, and the fields every visual uses by role. Show in lineage and Show in Model from any field
  - **Health**: Microsoft's Best Practice Analyzer rules evaluated from the model files, plus lineage checks such as unused columns and measures and report fields missing from the model
  - **AI Readiness**: how well Copilot and data agents will understand the model, as a score with the findings behind it
- Reads TMDL and model.bim models, PBIR and legacy report.json reports, and reports live-connected to a published semantic model
- `trailsbi` with no argument builds the project in the current folder; `-o` takes a file or a folder; `--open` opens the page when it is ready
- The page is saved as "TrailsBI Report - <project> - <date time>.html"
- The same project gives the same page on every run
- Python 3.9 or later, no dependencies. `pip install trailsbi`, or the single-file `trailsbi.pyz` from the release page
- Runs entirely on your machine: reads metadata files only, makes no network calls, sends no telemetry and never writes to your project
