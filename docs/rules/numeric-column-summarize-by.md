# Do not summarize numeric columns

Power BI adds up a visible number column as soon as someone puts it in a visual, even when a total of it, such as a sum of years, means nothing.

## What it checks

TrailsBI reports a column when all of these are true:

- its data type is whole number, decimal number or fixed decimal number (`int64`, `double` or `decimal` in TMDL)
- its default summarization is anything other than **Don't summarize** (`summarizeBy: none`)
- the column and its table are both visible
- the model doesn't have **Discourage implicit measures** turned on (`discourageImplicitMeasures` in TMDL)

Each finding names the column and its table. The note gives the current setting: "summarizes by sum", "summarizes by average" and so on. "Summarizes by default" means that the model file has no `summarizeBy` for the column.

The rule doesn't know whether a total makes sense, so a sales amount and a year get the same finding.

## Why it matters

Such a column has a ∑ next to it in the **Data** pane. Put it in a visual as a value and Power BI aggregates it, usually as a sum. That is called an implicit measure. How much it matters depends on the column:

- **Years, IDs, line numbers, unit prices, rates:** the total is a wrong number that can look right. Fix these first.
- **Amounts and quantities:** the sum is probably correct. The cost is consistency. Each report author picks the aggregation, the name and the format, and business rules such as "leave out cancelled orders" aren't applied. A measure keeps all of that in one place.

Implicit measures also have limits. Calculation items don't apply to them, and PivotTables made with **Analyze in Excel** need real measures to show totals.

The setting has no effect on model size or refresh. TrailsBI marks this rule as an error, but on a column that is safe to add up it's a matter of tidiness.

## Example

**Before:** all three columns are summed by default. Only the total of `Net Amount` means anything.

```tmdl
table Sales

	column 'Order Year'
		dataType: int64
		summarizeBy: sum
		sourceColumn: OrderYear

	column 'Unit Price'
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: UnitPrice

	column 'Net Amount'
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: NetAmount
```

**After:** no column is summed by default. The two that people calculate with have a measure and are hidden. `Order Year` stays visible for grouping and filtering.

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])
		formatString: #,0.00

	measure 'Average Unit Price' = AVERAGE(Sales[Unit Price])
		formatString: #,0.00

	column 'Order Year'
		dataType: int64
		summarizeBy: none
		sourceColumn: OrderYear

	column 'Unit Price'
		dataType: decimal
		isHidden
		formatString: #,0.00
		summarizeBy: none
		sourceColumn: UnitPrice

	column 'Net Amount'
		dataType: decimal
		isHidden
		formatString: #,0.00
		summarizeBy: none
		sourceColumn: NetAmount
```

## How to fix it

The setting is a default for the next time someone adds the column to a visual. Visuals you already have store their own aggregation, so a visual that shows a sum of the column keeps showing it. That also means a wrong total already in a report stays there until you fix that visual.

1. Decide whether people need a total, average or other calculation of the column. If they do, create the measure first: right-click the table in the **Data** pane, select **New measure**, and write it, for example `Net Sales = SUM(Sales[Net Amount])`. Give it a format.
2. Select the column in the **Data** pane. On the **Column tools** tab, set **Summarization** to **Don't summarize**.
3. If the column is only there to feed measures, hide it too: right-click it and select **Hide**. Visuals and measures that use it keep working. If a verified answer for Copilot uses the column, leave it visible, because verified answers don't work with hidden fields.
4. Find the visuals that use the column directly. TrailsBI's Lineage view lists them. Replace the column with the measure where it's used as a value, and correct any total that makes no sense, such as a sum of years. In a table visual, you can also select the arrow next to the field and choose **Don't summarize**.
5. Run TrailsBI again to see that the finding is gone. `trailsbi diff` against the earlier version should show the new summarization and the measures you added. It says that visuals using the column "may show different numbers", including ones that only reach it through a measure. A measure's result doesn't depend on this setting, so check the visuals that use the column directly.

### Turn implicit measures off for the whole model

If every number in your reports should come from a measure, you can turn on one setting instead. All findings of this rule go away with it.

Do this only when the measures people need exist. Report authors can then no longer add a column as a value, only measures. Visuals that already aggregate a column keep working, so their wrong totals stay until you fix them.

In **Model** view, select **Model** at the top of the **Data** pane, select **Semantic model**, and turn on **Discourage implicit measures** in the **Properties** pane. In TMDL, it's a line under `model Model` in `definition/model.tmdl`:

```tmdl
model Model
	discourageImplicitMeasures
```

### Many columns at once

In **TMDL view**, drag the table into the editor. In each column you want to change, set:

```tmdl
		summarizeBy: none
```

If a column has no `summarizeBy` line, add one. Press **Ctrl+F** to find and replace `summarizeBy: sum` across the script, but check first that every column in it should change. Select **Preview** to see the differences, then **Apply**.

In a PBIP project, you can make the same edit in `definition/tables/<table>.tmdl`. Save your work in Desktop first, edit the file, then select **Apply external changes** in Desktop. It discards anything you haven't saved there. Versions before August 2026 need the project closed and opened again.

## When to leave it

- People explore the model themselves and want to switch between sum, average and maximum of a column that is safe to add up. Implicit measures are convenient for that.
- It's a small model for one report that you look after yourself, and the sums are correct.

Years, IDs and other numbers that nobody should add up are worth fixing even then.

## Good to know

- **It's a default, not a lock.** After you set **Don't summarize**, a report author can still choose **Sum** for the column in a visual. Only **Discourage implicit measures** prevents that.
- **Models with calculation groups are usually not listed.** Desktop requires **Discourage implicit measures** when you add a calculation group, and the rule then has nothing to report. The two related rules about AI readiness don't look at that setting and can still list the columns.
- **Someone may miss the old behavior.** Dragging the column into a table visual now lists its separate values instead of a total. That's why the measure should come first.
- **Average is reported too.** Setting a unit price to **Average** is safer than a sum, but only **Don't summarize** clears the finding.
- **Hiding is enough to clear it.** The rule skips hidden columns and every column of a hidden table, whatever their summarization.
- **Some columns aren't seen.** If the model file doesn't state a column's data type, which can happen with calculated columns, the rule can't tell that it's a number and skips it.
- **Text columns aren't checked**, even if their summarization is set to count.

## Related rules

- [Hide fact table columns](hide-fact-table-columns.md)
- [Numeric columns with no explicit measure](ai-implicit-only-columns.md)
- [Identifier columns that will be summed](ai-summarized-identifiers.md)
- [Provide format string for measures](provide-format-string-for-measures.md)

## Links

- [Work with aggregates (sum, average, and so on) in Power BI](https://learn.microsoft.com/power-bi/create-reports/service-aggregates)
- [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Use Model explorer in Power BI](https://learn.microsoft.com/power-bi/transform-model/model-explorer)
- [Create calculation groups in Power BI](https://learn.microsoft.com/power-bi/transform-model/calculation-groups)
