# Your first report

You need a Power BI report saved as a project, and TrailsBI [installed](https://trailsbi.com/setup/). It takes about a minute.

## 1. Save the report as a project

In Power BI Desktop: **File > Save as > Power BI project (.pbip)**. This makes a folder with the report and the semantic model as text files, which is what TrailsBI reads. A report that is connected live to a published model works too: the model is then shown as a source.

If you only have a `.pbix` file, open it in Power BI Desktop and save it this way.

## 2. Run TrailsBI

Point it at the `.pbip` file, or at the folder that holds it:

```
trailsbi lineage "D:\Reports\Sales\Sales.pbip" --open
```

In the project's folder, `trailsbi lineage` alone is enough. It writes one page, such as `TrailsBI Lineage - Sales - 2026-12-01 10-30.html`, to the folder you're in, and `--open` opens it. To choose the place or the name:

```
trailsbi lineage "D:\Reports\Sales" -o sales.html    this file, whose name the page shows too
trailsbi lineage "D:\Reports\Sales" -o "D:\Lineage"  the usual name, in this folder (it has to exist)
```

## 3. Read the page

| View | What it answers |
|---|---|
| [Lineage](https://trailsbi.com/lineage/graph/) | Where a number comes from, and everything that is built on it |
| [Model](https://trailsbi.com/lineage/model/) | Every table, column, measure and relationship, with its code |
| [Reports](https://trailsbi.com/lineage/reports/) | What each page and visual uses |
| [Health](https://trailsbi.com/lineage/health/) | What to fix: Best Practice Analyzer rules, unused and missing fields |
| [AI readiness](https://trailsbi.com/lineage/ai-readiness/) | Whether the model is set up the way Copilot needs |
| Summary | How big the analysis is: models, tables, columns, measures, reports, pages and visuals |

A folder with several reports gets a [Workspace](workspaces.md) view as well.

Select an item in one view to see it in the others. Press `/` to search every name in the project.

The Lineage, Workspace and Model diagram canvases have a toolbar on their right edge with the zoom and the view's own options. It stays see-through until you point at it or tap it. **Dock**, at its end, moves it to the top, the middle or the bottom of the edge. In the Lineage graph on a wider screen, **Local** shows only what is around the selected item, **1**, **2** or **3** steps out.

**Settings**, at the foot of the sidebar, holds Appearance and each view's options, and each view's **View options** button opens its page there.

## What the run says

```
Scanning: Store Sales
  Semantic model: Store Sales.SemanticModel
  Report:         Store Sales.Report

  1 semantic model, 1 report, 1 data source, 0 queries/parameters, 7 tables, 69 columns, 32 measures, 13 visuals, 3 pages
  260 dependencies
  Health: 23 of 79 rules have findings · 12 errors, 141 warnings, 6 info

Wrote TrailsBI Lineage - Store Sales - 2026-12-01 10-30.html

Saved run 1
```

A line that starts with `!` is a note: a file that couldn't be read, for example, or a report that points to a model that isn't there.

`Saved run 1` means that TrailsBI kept a snapshot of the project on your machine, to [compare with later](impact.md). [Saved runs](saved-runs.md) says where, and how to turn it off.

## Before you share the page

The page shows the project as it is: names, code, data source addresses, and what someone typed into the project, such as a password. Imported data is never read. Run the [security check](scan.md) first, and share the page only where the project may go.
