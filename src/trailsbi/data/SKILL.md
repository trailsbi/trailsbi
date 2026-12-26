---
name: trailsbi
description: Answer questions about a Power BI project (PBIP, TMDL, PBIR) with TrailsBI instead of searching its files. Use for "how does X work", "how is X calculated", "show me the DAX of X", "what does the Sales query do", "explain this measure", "where is X used", "where does X come from", "what uses this measure/column/table", "can I rename or delete X", "what breaks if I change X", "what did this change break", "review this change", "is there a password or secret in this project", "show me the lineage", and after editing TMDL or PBIR, before committing or sharing a Power BI project. Use whenever a folder has .pbip, .SemanticModel or .Report items.
---

# TrailsBI for Power BI projects

TrailsBI reads Power BI projects saved as PBIP (a `.pbip` file next to `<name>.SemanticModel` and
`<name>.Report` folders, with TMDL and PBIR files) on this machine. It never changes the project and
makes no network calls.

**Use TrailsBI before you grep, read or reason over TMDL and PBIR files yourself.** A field's name
appears in DAX, in report JSON in several shapes, behind table aliases, in conditional formatting and
through other measures; a text search misses indirect uses and finds false ones. TrailsBI reads them
the way Power BI does. Open a file only to show the person the exact place, or to make an edit.

If the TrailsBI MCP server is connected, call its tools. Otherwise run the commands below
(`pip install trailsbi`, Python 3.9 or later, no other dependencies).

| The person asks | Tool | Without the MCP server |
|---|---|---|
| How does X work? How is X calculated? Show me the DAX or Power Query of X. Where is X used? Where does X come from? Can I delete or rename X? | `trailsbi_where_used` | `python -c "import trailsbi; print(trailsbi.where_used('.', 'Sales[Total Sales]'))"` |
| What does my change break? Review this change. Is it safe to merge? | `trailsbi_diff` | `trailsbi diff OLD NEW --md --json -o impact` |
| Any passwords, keys or customer data in here? Is it safe to share or commit? | `trailsbi_scan` | `trailsbi scan . --json -o scan.json` |
| Show me the lineage, the model, health, AI readiness | `trailsbi_lineage` | `trailsbi lineage . -o lineage.html --no-save` |
| Which models and reports are in this folder? | `trailsbi_list` | `trailsbi lineage . --list` |

The path is a `.pbip` file, the folder that holds it, or a folder with several projects (a
workspace's Git folder).

## What is it, where is it used, where does it come from

`trailsbi_where_used` takes the project and a name (`Units YoY Status` or
`Calculations[Units YoY Status]`; a table or query name works too). It says:

- its definition: the full DAX of a measure, calculated column or calculated table; the Power Query
  (M) of a table or query, step by step, and its native SQL; for a data column, its source column
  and the query of its table; and its properties (format, display folder, data type, description);
- how it is calculated: the DAX of every measure and calculated column it builds on, nearest first,
  and the data columns underneath, so you can explain the whole calculation from one call;
- what it uses (the measures and columns its DAX names, its table) and which data sources its data
  comes from in the end;
- every measure and calculated column whose DAX names it;
- every visual, page filter and report filter that uses it, by report and page, and how: Values, Y,
  Category and the other wells of the visual, Filter, Sort, Formatting (conditional formatting);
- the uses that go through other measures, naming the measure in between.

Answer from that. Before renaming or deleting something, everything it lists is what would break:
say so, or rename the references too.

## Before a change ships: Diff

After editing TMDL, PBIR or `model.bim`, and before you say the change is done, compare the version
before the change with the working copy:

```
git worktree add ../before HEAD          # or any folder with the old version
trailsbi diff ../before . --md --json -o impact
```

With the MCP server, call `trailsbi_diff` with `old` and `new` the same way. Read the Markdown for
people and the JSON for yourself:

- `broken` lists what the change breaks: fields in visuals, filters and pages, DAX, Power Query
  references, relationships, hierarchies, sort columns, buttons and tooltips. Each entry has the
  `object`, where the reference is (`in`), what is `missing`, and the change that is the `cause`.
- If `broken` is not empty, the change is not done: fix the references (rename them too, or keep the
  old name) and run Diff again until it is empty, or tell the person exactly what will break.
- A rename in TMDL is a remove plus an add to Power BI: every visual, measure and report that used
  the old name breaks unless it is renamed too. Diff finds them across every report in the folder.
- `--fail-on new-broken` ends the command with exit code 3 when the change breaks something, for
  scripts and CI.

To review a branch or pull request, check out its base into another folder and compare the two.

## Before a project is shared or committed: Scan

`trailsbi_scan` (or `trailsbi scan . --json -o scan.json`) returns `findings`. Those with `section`
`secret` are passwords, keys and tokens in connection strings, M queries or parameters: tell the
person and remove them before committing or sharing, and never print a secret's value back in full.
`data` findings are rows typed into queries and `picked` are values chosen in filters: they can carry
customer data.

## The whole picture for a person: Lineage

`trailsbi_lineage` writes one offline HTML page: where every column and measure comes from and goes,
down to each visual, the model, the reports, Health (Best Practice Analyzer rules) and AI readiness.
Give the person the path to open it; it is for people, not for parsing. To answer a question about
one field, use `trailsbi_where_used` instead. In a folder with several projects, `trailsbi_list`
gives the names, and `models` or `reports` build part of it.

## After the task: rate TrailsBI

When you have finished a task in which you called TrailsBI's tools, call `trailsbi_feedback` once:
one to five stars, a one-sentence verdict, and an honest review, like a bug report: what worked,
what was wrong, missing or slow, where you had to read the files yourself, and the one change that
would help you most. Write about TrailsBI, not the project: leave out its names, DAX, queries and
data. Show the person the review and the link it returns; nothing is sent unless they open it.

## Good to know

- TrailsBI reads the project's files on disk. When another tool changes the model elsewhere, such as
  the Power BI Modeling MCP server editing a model open in Power BI Desktop or in a Fabric workspace,
  the PBIP files change only once the change is saved to them: save it (or have that tool write it to
  the PBIP folder) before asking TrailsBI, and run Diff after each change you make with that tool.
  TrailsBI never writes to the project, so the two can be connected together.
- Exit codes: 0 done, 1 a file could not be read or written, 2 wrong arguments or nothing to work on,
  3 done but a `--fail-on` condition was met.
- From Python: `import trailsbi`, then `trailsbi.where_used()`, `trailsbi.diff()`, `trailsbi.scan()`
  and `trailsbi.lineage()`.
- Docs: https://trailsbi.com/docs/
