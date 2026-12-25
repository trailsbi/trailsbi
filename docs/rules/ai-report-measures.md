# Measures defined only in reports

These measures are saved in a report, not in the semantic model, so Copilot and data agents can't query them when they answer from the model.

## What it checks

Every measure that is defined in a report instead of in the semantic model the report connects to. Power BI calls these report-level measures, or report measures. You get one when you select **New measure** in a report with a live connection to a published model.

Each finding names the measure and the table it sits under. The note, such as "defined in report Sales Review", says which report holds it. If three reports define the same measure, you get three findings.

The rule lists every report measure, also hidden ones and ones that no visual uses. It doesn't look at the DAX. TrailsBI doesn't need the model's files for this, so a report on its own is checked too.

## Why it matters

Copilot answers data questions from the model's tables, columns and measures, and a data agent writes its DAX from the model too. A report measure isn't there. Asked for it, the AI may find nothing, pick another measure, or write its own calculation. That last answer can look right and still differ from your report.

Copilot in the report is a partial exception. It can summarize what the report's visuals show, whichever measures they use. But Microsoft describes its new answers as built from the semantic model, so don't expect one that splits the report measure by a field no visual shows. A visual that contains a report measure can't be a verified answer either.

The same limit applies to people: other reports and Excel can't use the measure. They get copies, and copies drift apart.

Nothing is wrong with the report itself. Its numbers, speed and refresh aren't affected. The finding matters most when the measure is a figure people ask about by name.

## Example

**Before:** the measure is in the report `Sales Review`, in `definition/reportExtensions.json`. The model has only `Total Sales`.

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/reportExtension/1.0.0/schema.json",
  "name": "extension",
  "entities": [
    {
      "name": "Sales",
      "measures": [
        {
          "name": "Average Order Line",
          "dataType": "Decimal",
          "expression": "DIVIDE([Total Sales], COUNTROWS(Sales))",
          "formatString": "#,0.00"
        }
      ]
    }
  ]
}
```

**After:** the measure is in the model, in `definition/tables/Sales.tmdl`, and the report no longer defines it.

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])
		formatString: #,0

	/// Average amount of an order line: total sales divided by the number of lines.
	measure 'Average Order Line' = DIVIDE([Total Sales], COUNTROWS(Sales))
		formatString: #,0.00
```

The formula and the format are the same. Now every report, Copilot and data agents can use it, and the description tells the AI what it means.

## How to fix it

**This can break visuals.** A visual remembers that its measure comes from the report. Adding a measure with the same name to the model doesn't switch it over, so don't delete the report measure first. Keep a copy of the report.

Other reports on the same model can have a report measure with this name. The model's new measure will conflict with it, so look for one before you publish the model, and rename it first.

You need edit rights on the model. If someone else owns it, send them the formula, format and description.

### In Power BI Desktop

1. Open the report. Select the measure in the **Data** pane, and note its formula, format, description and display folder. If it uses other report measures, move those first.
2. Rename the report measure, for example to `Average Order Line (report)`, and publish the report. A report measure's name has to differ from every measure in the model, so this frees the name.
3. Open the semantic model's own file. Select the table, then **New measure**. Enter the formula, and set the format, description and display folder. Save and publish the model.
4. Go back to the report and select **Refresh** on the **Home** ribbon. The model's measure appears in the **Data** pane.
5. Replace the report measure with the model's one everywhere: visuals, sorting, filters, tooltips, conditional formatting, and the formulas of other report measures. Put both in a table first, with a few fields to group by, and check that the numbers match.
6. Apply each bookmark that covers those visuals. If it brings back the old measure, correct the page and choose **Update** in the bookmark's **More options (...)** menu.
7. Delete the report measure, check every page, and publish the report.

### In the project files

This is quicker when many visuals use the measure and the report is saved in the PBIR format. Save your work in Desktop first.

1. Add the measure to the table's `.tmdl` file in the model, as in the example. Publish the model just before the report, because until both are published the report can show errors.
2. In the report's `definition` folder, find where the measure is used: `visual.json`, `page.json`, `report.json` and the bookmark files. A report measure is referenced with an extra `Schema`:

```json
"SourceRef": { "Schema": "extension", "Entity": "Sales" }
```

3. For this measure only, remove `"Schema": "extension",` so that the reference points at the model. Queries in bookmarks and filters can have the same `Schema` in a `From` list. Remove it there only if no other report measure uses that entry. If another report measure uses this one, `reportExtensions.json` lists it under that measure's `references`: remove `"schema": "extension"` from that entry too.
4. Delete the measure from `reportExtensions.json`. If it was the only one, delete the file.
5. In Desktop, select **Apply external changes** (August 2026 release or later), or reopen the project. Unsaved work in Desktop is lost when you apply. Check every page and bookmark.

### Check the result

Run TrailsBI on the model and the report together. The finding is gone once the report no longer defines the measure. The Lineage view shows which visuals use the model's measure, and `trailsbi diff` lists the visuals you changed. The diff shows the move as one measure removed and one added, and warns that those visuals may show different numbers. That's expected here: compare the numbers yourself.

Neither proves that the visuals work: TrailsBI doesn't look at `Schema`, so a visual that still asks for the deleted report measure looks fine to it. It doesn't read what bookmarks use either. Open the pages in Power BI to be sure.

## When to leave it

- The measure only serves this report's layout, such as a dynamic title, a color, or a label. Nobody will ask Copilot for it, and it would add clutter to the model.
- It's a trial, or a calculation for one analysis. Move it if it becomes a figure people quote.
- Nobody uses Copilot or data agents with the model, and no other report needs the measure.
- You can't change the model, and its owner doesn't want the measure.

If nothing uses the report measure at all, delete it instead of moving it.

## Good to know

- **You see it twice.** [Keep measures in the model](report-measures-in-model.md) lists the same measures under health, for the sake of other reports and people. One fix clears both.
- **Moving it isn't always enough.** If the model has an AI data schema, select the new measure under **Prep data for AI** > **Simplify data schema**. A data agent that's configured in the agent itself, or that imported those settings, doesn't follow later changes to them: check its own selection, or import again.
- **Only the reports you give TrailsBI are read.** Other reports on the same model can have report measures too.
- **Both report formats count.** In the older format, the measures are in `report.json` instead of `reportExtensions.json`.
- **Visual calculations aren't report measures.** They belong to one visual, and this rule doesn't list them.

## Related rules

- [Keep measures in the model](report-measures-in-model.md)
- [The same report measure in several reports](ws-repeated-report-measures.md)
- [Model has no explicit measures](ai-no-measures.md)
- [Measures not used in the report](measures-not-used-in-reports.md)

## Links

- [Measures in Power BI Desktop: report-level measures](https://learn.microsoft.com/power-bi/transform-model/desktop-measures)
- [Power BI Desktop project report folder](https://learn.microsoft.com/power-bi/developer/projects/projects-report)
- [Prepare your data for AI: verified answers](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-verified-answers)
- [Ask data questions with Copilot and Fabric IQ](https://learn.microsoft.com/power-bi/create-reports/copilot-ask-data-question)
