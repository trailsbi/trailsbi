# Visible objects nothing uses

No report TrailsBI read uses these visible tables and columns, but Copilot can still pick them when it answers a question.

## What it checks

TrailsBI starts from the visuals, filters and pages of the reports it read and follows everything they need. The rule lists each table and column that is never reached and that Copilot can still see. A finding names the table, or the column and its table. It has no note.

**Visible** means that neither the object nor its table is hidden in the model, and that neither is set to `Hidden` in the AI data schema (`Copilot/schema.json`).

**A column counts as used** when one of these is true:

- A visual, a filter, or a used measure, column or table needs it.
- It sorts a used column, or it's an aggregation of a used table or column (**Manage aggregations**).
- A relationship uses it, or a calculated column in a relationship is made from it.
- A role's row-level security names it, or its object-level security does and the table is used.
- **Detect data changes** of an incremental refresh policy reads it.

**A table counts as used** when something used needs the table, or one of its columns or measures. A row-level security filter on the table counts too. A relationship alone isn't enough.

If a whole table isn't used, you get one finding for the table and one for each of its visible columns, except those that count as used, such as relationship columns. Hiding the table clears them all.

The rule only checks semantic models that a report TrailsBI read uses. Without such a report, nothing shows what people need, so the rule is left out of the results instead of listing everything.

Measures aren't listed here. See [Measures not used in the report](measures-not-used-in-reports.md).

## Why it matters

When someone asks a question about the data, Copilot chooses fields from the model. A forgotten table of targets, or a second amount column, can fit the question as well as the field your reports use. The answer then looks right but comes from data nobody checks anymore.

How much it matters depends on the name. An old `Sales Amount 2` is a real risk. `Import Batch` is mostly clutter, for Copilot and for people looking through the field list.

Your existing reports aren't affected. If nobody uses Copilot or builds reports on this model, this is tidying.

## Example

The report shows `Total Sales` by product category. `Import Batch` was added to trace a loading problem, and `Store Targets` belonged to a page that has since been deleted. Nobody needs to ask about either.

Before:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	column Amount
		dataType: decimal
		sourceColumn: Amount

	column 'Import Batch'
		dataType: string
		sourceColumn: ImportBatch
```

```tmdl
table 'Store Targets'

	column Region
		dataType: string
		sourceColumn: Region

	column Target
		dataType: decimal
		sourceColumn: Target
```

This gives four findings: `Import Batch`, `Store Targets`, and that table's two columns.

After:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	column Amount
		dataType: decimal
		sourceColumn: Amount

	column 'Import Batch'
		dataType: string
		isHidden
		sourceColumn: ImportBatch
```

```tmdl
table 'Store Targets'
	isHidden

	column Region
		dataType: string
		sourceColumn: Region

	column Target
		dataType: decimal
		sourceColumn: Target
```

`isHidden` on the column and on the table clears all four. The data is still loaded, and `Total Sales` returns the same number.

## How to fix it

### 1. Decide what each one is for

| The table or column | What to do |
| --- | --- |
| People may ask about it, though no report shows it | Keep it visible, with a clear name |
| Report authors need it, but Copilot shouldn't answer with it | Leave it out of the AI data schema |
| Only you need it, or you aren't sure | Hide it in the model |
| Nobody needs it | Remove it |

Select **Show in lineage** on the finding to see what depends on it. TrailsBI only knows the reports it read, so ask the owners of other reports on this model too.

### 2. Hide it in the model

**A verified answer stops working if one of its fields is hidden, including a field in its filters.** TrailsBI doesn't count verified answers as a use. Select **Prep data for AI** on the **Home** ribbon, open **Verified answers**, and check them first.

1. Open **Model view**.
2. Select the eye icon next to the column or table, and choose **Hide in report view**.
3. If the model already has an AI data schema, open **Prep data for AI** > **Simplify data schema** and check that the field is cleared there too. Hidden fields are left out automatically only when the schema is first set up.

In a PBIP project, you can edit the files instead. Save in Desktop first. Then add `isHidden` to the column or table in its `.tmdl` file, as in the example, and select **Apply external changes** in Desktop (August 2026 release or later). It discards anything you haven't saved there.

Visuals and measures that use a hidden field keep working.

### 3. Or leave it out of the AI data schema

1. Select **Prep data for AI** on the **Home** ribbon and go to **Simplify data schema**.
2. Clear the table or column. Keep every field that a verified answer or its filters use.
3. Select **Apply**, then save the project.

Report authors still see the field. So does Copilot when it creates a report page, searches for data or writes a DAX query, because those work from the whole model.

### 4. Or remove it

**Removing a field breaks everything that uses it, also in reports TrailsBI didn't read.** In an import model, it's the only option that also saves memory and refresh time. A listed table can also pass filters between two others, so check its relationships first. The steps and the checks are in [Columns not used in the report](columns-not-used-in-reports.md) and [Tables not used in the report](tables-not-used-in-reports.md).

### 5. Check the result

1. Close and reopen the Copilot pane, and ask a few questions people ask often. Try your verified answers too.
2. Run `trailsbi diff` on the old and new versions. It should show only the changes you meant to make.
3. Run TrailsBI again. The findings you handled are gone.
4. Publish, so that people who use Copilot in the Power BI service get the change.

## When to leave it

- **The field answers real questions.** Copilot is useful for what the reports don't show. A `Customer Segment` that no visual uses may be just what someone asks about. Don't hide it to clear the finding.
- **The model is shared.** Other reports, Excel users or people who build their own reports may need the field.
- **You're still building the page that will use it.**

## Good to know

- **No findings can mean "not checked".** If the only report next to the model connects to a published model, or no report in a folder of several projects uses the model, this rule says nothing about it. Run TrailsBI on a folder that also has the model's reports.
- **Reports TrailsBI didn't read don't count.** A field that only they use is listed.
- **Calculation groups can be listed as tables,** together with their column, when nothing used needs them. A group with a `noSelectionExpression` isn't listed, because it changes measures with nothing selected. A `multipleOrEmptySelectionExpression` doesn't protect a group in the same way.
- **Field parameters** that no visual or slicer uses are listed as a table, without their columns.
- **Hierarchies that no visual uses don't count.** Their columns are listed if nothing else uses them. If you leave such a hierarchy in the AI data schema, Copilot still gets its columns, even those you cleared. Clear the hierarchy too.
- **Hiding isn't security.** Use object-level security if people mustn't see a field.
- **Hiding doesn't clear the other rules.** Those on columns and tables not used in the report also list hidden ones, because hidden data is still loaded.

## Related rules

- [Columns not used in the report](columns-not-used-in-reports.md)
- [Tables not used in the report](tables-not-used-in-reports.md)
- [No AI data schema](ai-no-schema.md)
- [Visible key and ID columns](ai-visible-keys.md)

## Links

- [Prepare your data for AI: AI data schemas](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-data-schema)
- [Prepare your data for AI: Verified answers](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-verified-answers)
- [Optimization guide for Power BI](https://learn.microsoft.com/power-bi/guidance/power-bi-optimization)
- [Tutorial: From dimensional model to stunning report](https://learn.microsoft.com/power-bi/create-reports/desktop-dimensional-model-report)
