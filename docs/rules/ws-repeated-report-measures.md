# The same report measure in several reports

Several reports each define their own copy of this measure. A change to one copy doesn't reach the others, so the same name can show different numbers.

## What it checks

A report that connects live to a semantic model can have measures of its own, called report measures or report-level measures. This rule looks for the same one in two or more reports: the same measure name under the same table name, in any letter case.

It needs several reports, so it only runs when TrailsBI reads a folder, or several folders, with more than one report. It compares only the reports it read.

There is one finding per measure, with its name and table. The note counts the reports and names them: `in 2 reports: Board Pack, Regional Sales`. If two reports have the same name, the note adds the folder.

The formulas aren't compared. The copies may be identical, or already different.

## Why it matters

**Numbers.** If the formulas differ, two reports show different values under one name, and nobody gets an error. Check this first.

**Upkeep.** If the formulas are the same, nothing is wrong today. But a new definition has to be entered in every copy, and a missed one keeps showing the old number.

A measure that several reports needed is also a good candidate for the semantic model: there, every report on the model can use it, and so can Excel.

## Example

Two reports use the same semantic model. Each has a report measure `Large Sales` in the `Sales` table.

Before:

```dax
// Regional Sales, in its reportExtensions.json
CALCULATE([Total Sales], KEEPFILTERS(Sales[Amount] >= 500))

// Board Pack, in its reportExtensions.json
CALCULATE([Total Sales], KEEPFILTERS(Sales[Amount] > 500))
```

A sale of exactly 500 counts in Regional Sales and not in Board Pack.

After, in the model's `Sales.tmdl`:

```tmdl
table Sales

	/// Sales from order lines of 500 or more.
	measure 'Large Sales Amount' = CALCULATE([Total Sales], KEEPFILTERS(Sales[Amount] >= 500))
		formatString: #,0
```

Both reports show the model's measure, and their own copies are gone. There is one definition, so there is one number.

## How to fix it

**Don't start by adding a model measure with the same name.** A report measure's name has to be unique across the model and the report. Once you publish a model measure called `Large Sales`, every report that still has its own `Large Sales` can break, all at the same time. With a new name, you can move the reports one by one.

### Agree on one definition

1. In TrailsBI's Lineage view, select the measure in each report the note names. It shows the DAX and the visuals that use it. [Keep measures in the model](report-measures-in-model.md) lists every copy as its own finding.
2. Compare the formulas, and the formats too. If a formula uses other report measures, compare those as well.
3. If they differ, ask the people who use the reports which one is right. If both are right, they are two measures: give each a name that says what it counts.
4. Check whether the model already has a measure that gives this number. If so, use that one and skip the next section.

### Add it to the model

You need permission to change the semantic model. If it isn't yours, send its owner the formula, format and description.

1. Open the model in Power BI Desktop. Select the table, then **New measure**, and paste the formula under a new name. If it uses other report measures, add those first: the model can't see them.
2. Set the format and add a description.
3. Publish the model. The reports keep working with their own copies.

In a PBIP project you can add the measure to the table's `.tmdl` file instead. If the project is open in Desktop, save it before you edit the file, then select **Apply external changes** (August 2026 release or later). Applying discards unsaved work in Desktop. Then publish the model.

### Move each report

1. Open the report and replace its own measure with the model's in every visual. Check filters, sorting, tooltips and conditional formatting too. If other report measures use the old one in their formulas, change those as well. Visuals now show the new name, so change the label where readers should see the old one.
2. Compare the numbers with the old version. In a report whose formula was different, they will change. Tell its readers before you publish.
3. Delete the report measure, look at every page and bookmark, and publish.
4. Do the same in the next report.

If there are many visuals, or the name has to stay the same, edit the report files. [Keep measures in the model](report-measures-in-model.md) has those steps. To keep the name, prepare all the reports in the note before you publish the model, then publish them right after it.

### Check the result

Run TrailsBI on the same folder. The finding goes away when at most one report still has the measure, so check that [Keep measures in the model](report-measures-in-model.md) no longer lists it either. There should be no new [Fields missing from the semantic model](missing-fields.md).

`trailsbi diff` on the old and new versions of the folder lists the measures that were removed and the visuals that changed. It doesn't calculate numbers.

## When to leave it

- **The copies are one report in several stages.** If the folder holds a development and a production version of a report, both have its measures. That's expected.
- **The reports use different semantic models.** One model can't serve both. Still check that the formulas agree if people compare the reports.
- **The measure is about the report, not the business**, such as a chart title or a color, and each report needs its own.
- **You can't change the model.** Then keep the formulas the same, or give the measures different names if they mean different things.

## Good to know

- **The rule doesn't look at which model a report uses.** Two reports on two unrelated models are listed together if the table and measure names match.
- **It misses copies with another name or table.** `Large Sales` in one report and `Big Sales` in another aren't matched, even with the same formula. Neither is `Large Sales` under `Sales` in one report and under `Product` in the other. To find those, go through the list in [Keep measures in the model](report-measures-in-model.md).
- **Each copy also has its own finding** in that rule, so a measure in three reports appears once here and three times there.
- **Renaming a copy hides the finding, not the problem.** It helps only when the two measures really are different.

## Related rules

- [Keep measures in the model](report-measures-in-model.md)
- [Measures defined only in reports](ai-report-measures.md)
- [No two measures should have the same definition](avoid-duplicate-measures.md)
- [Fields missing from the semantic model](missing-fields.md)

## Links

- [Measures in Power BI Desktop: report-level measures](https://learn.microsoft.com/power-bi/transform-model/desktop-measures)
- [Connect to semantic models in Power BI](https://learn.microsoft.com/power-bi/connect-data/desktop-report-lifecycle-datasets)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
- [Report extension schema: names of report measures (Microsoft)](https://github.com/microsoft/json-schemas/blob/main/fabric/item/report/definition/reportExtension/1.0.0/schema.json)
