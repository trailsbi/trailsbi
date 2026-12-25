# Measures not used in the report

These measures lead to no visual, page or filter in the reports TrailsBI read. If nothing else needs them, you can delete them.

## What it checks

TrailsBI starts from every visual, page and filter, and follows what each one needs back through the model. A measure it never reaches is listed.

These count as a use:

- a field in a visual, also in its filters, colors, title or tooltip. Hidden visuals and hidden pages count too
- a page filter, a report filter, a drillthrough field or page formatting
- a formula of something that is itself used: another measure, a dynamic format string, a KPI, a calculated column or table, a calculation item, a DAX function
- a field parameter that is used in a report
- a row-level security filter
- a calculated column that a relationship uses

Being named in DAX isn't enough. **If measure B uses measure A and no report uses B, both are listed.**

The finding names the measure and its table. The note says **hidden** if the measure itself is hidden, and is empty otherwise.

If you read several reports together, a use in any report on the model counts. The check doesn't run when no visual uses data. It skips a semantic model that none of the reports it read is connected to.

## Why it matters

This is about upkeep, not speed. A measure stores no data, so deleting it doesn't make refresh faster or the model noticeably smaller.

What it costs is attention. Report authors see more names to choose from and may pick an old calculation. Whoever maintains the model has to keep formulas right that nobody looks at. A leftover measure also makes the columns in its formula look needed.

## Example

The team changed how it calculates net sales. The report shows the new `Net Sales`, and the old calculation stayed behind with a measure built on it.

Before:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])

	measure 'Old Net Sales' = SUM(Sales[Amount]) * 0.95

	measure 'Old Net Sales LY' = CALCULATE([Old Net Sales], SAMEPERIODLASTYEAR('Date'[Date]))
		isHidden
```

Both old measures are listed, the second with the note **hidden**.

After:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])
```

Both are gone. Deleting only `Old Net Sales` would have left `Old Net Sales LY` with an error.

## How to fix it

**Deleting a measure breaks everything that still uses it, including reports TrailsBI didn't read.** Keep a copy of the project, or commit it to Git, before you start.

1. Look for other reports on the model. In the Power BI service, open the workspace's lineage view and select the impact analysis button on the semantic model's card. It shows the connected reports and dashboards, but not which measures they use. You need write permission on the model, and items you can't open appear as **Limited access**.
2. Save those reports as Power BI projects, put them in one folder with the model and its own report, and run TrailsBI on that folder. A report that connects to the published model is matched to yours by name, so the two names must be the same. Measures that these reports use drop off the list.
3. Ask the people who use the model in other ways: Excel, paginated reports, saved queries, data agents, or a semantic model built on this one.
4. Open the measure in TrailsBI's Lineage view and see what depends on it. If other measures do, and they're on this list too, delete them together. If something else does, such as a calculated column, a calculation item or a field parameter, remove or change that first, or keep the measure.
5. In Power BI Desktop, right-click the measure in the **Data** pane and select **Delete from model**. For a hidden measure, first turn on **View hidden** in the pane's context menu. Save the project.
6. Compare the earlier copy with the new version using `trailsbi diff`. It should list the measures as removed and nothing as broken by the change. It checks only the reports it reads.
7. Run TrailsBI again. Columns that only these measures used may now be listed in [Columns not used in the report](columns-not-used-in-reports.md).

In a PBIP project you can delete the measure from its table's `.tmdl` file in `definition/tables` instead. Remove the whole block: the `///` description, the `measure` line, its formula and its properties. Also remove its entries in `definition/perspectives` and `definition/cultures`, if there are any. Save your work in Desktop before you edit, then select **Apply external changes** when the banner appears. It discards anything you haven't saved there. Versions before August 2026 need the project closed and opened again.

If you aren't sure, hide the measure instead of deleting it. Reports that use it keep working, and report authors no longer see it in the service. Verified answers for Copilot are the exception: they don't work with hidden fields. The finding stays, now with the note **hidden**.

## When to leave it

- **Something outside the reports TrailsBI read uses it.** This is the usual reason on a shared model.
- **The model is offered for self-service.** People build their own reports and Excel sheets from it, so a measure can be useful without being in your report.
- **You keep it to check numbers**, such as a row count you compare with the source. Say so in its description.
- **It's new**, and the page that will show it isn't built yet.

## Good to know

- **Bookmarks aren't read.** A measure that only a filter saved in a bookmark uses is listed.
- **Verified answers aren't read either.** If Copilot answers with a visual that uses the measure, check that before you delete it.
- **Perspectives and descriptions don't count**, nor do names in comments or in text.
- **A visual that looks in the wrong table counts.** If a measure moved to another table, the visual that still asks for it in the old one shows an error. The measure isn't listed here, but the visual's field is in [Fields missing from the semantic model](missing-fields.md).
- **No findings can mean nothing was checked.** If the folder holds one model and one report, and that report connects to a published model, TrailsBI doesn't check the model's measures, even when the names match. Open the report that belongs to the model instead.
- **A calculation group can work without being in a report.** A measure that its `noSelectionExpression` uses counts as used, because that expression applies when nothing is selected.
- **Report measures are listed too.** They're defined in a report, in `definition/reportExtensions.json`, and only that report can use them. Before you delete one, check that report's bookmarks and its other report measures. You don't need to check other reports.
- **It differs from [Remove unnecessary measures](unnecessary-measures.md).** That rule lists only hidden measures that no DAX refers to, and doesn't look at reports. A measure on both lists has no use in the model's DAX or in the reports TrailsBI read.

## Related rules

- [Remove unnecessary measures](unnecessary-measures.md)
- [Columns not used in the report](columns-not-used-in-reports.md)
- [Fields missing from the semantic model](missing-fields.md)
- [Keep measures in the model](report-measures-in-model.md)

## Links

- [Semantic model impact analysis](https://learn.microsoft.com/power-bi/collaborate-share/service-dataset-impact-analysis)
- [Measures in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-measures)
- [Use quick measures, with how to delete a measure](https://learn.microsoft.com/power-bi/transform-model/desktop-quick-measures)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
