# Model has no explicit measures

The model defines no DAX measures, so Copilot and data agents have to work out every total and ratio themselves, and can get the meaning wrong.

## What it checks

Each semantic model is checked once. It gets this finding when none of its tables has a measure. The finding names the model and has no note.

Any measure in the model is enough to pass, even a hidden one or a test. These don't count as measures of the model:

- columns that a visual sums, counts or averages (implicit measures)
- calculated columns
- calculation items in a calculation group
- measures defined only in a report

## Why it matters

A measure is where you write down what a number means: which amount, with or without tax, counting what. Without one, that knowledge lives in people's heads and in the settings of each visual.

Copilot can still answer some questions. It reads the columns and writes its own DAX for the occasion. For "total net amount in March 2027" the result is probably right. For "what is our margin?" or "how many orders did we have?" it has to guess: average the row percentages or divide the totals, count rows or count order numbers. A wrong guess still looks like an answer. Instructions can describe a calculation, but nothing makes Copilot follow them. Microsoft's guidance is to put frequently used and business-critical calculations in the model as reviewed measures, and it gives the same advice for Fabric data agents.

People are affected too:

- Two reports can calculate the same number in different ways.
- PivotTables made with **Analyze in Excel** need explicit measures, because the MDX queries that Excel sends can't summarize columns.
- If the model has a calculation group, its items have no measure to work on.

For a model that people ask questions about, this is one of the first things to fix. It has no effect on refresh, and adding measures barely changes the model's size, because their results aren't stored.

## Example

An order can have several rows in `Sales`. **Before**, the table has only columns:

```tmdl
table Sales

	column 'Net Amount'
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: NetAmount

	column Cost
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: Cost

	column 'Order Number'
		dataType: string
		summarizeBy: none
		sourceColumn: OrderNumber
```

**After**, the same table also has three measures. The columns don't change:

```tmdl
table Sales

	/// Invoiced sales after discounts, without tax.
	measure 'Net Sales' = SUM(Sales[Net Amount])
		formatString: #,0.00

	/// Net sales minus cost, as a share of net sales.
	measure 'Gross Margin %' = DIVIDE([Net Sales] - SUM(Sales[Cost]), [Net Sales])
		formatString: #,0.0%

	/// Number of different orders. An order can have several rows.
	measure Orders = DISTINCTCOUNT(Sales[Order Number])
		formatString: #,0

	column 'Net Amount'
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: NetAmount

	column Cost
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: Cost

	column 'Order Number'
		dataType: string
		summarizeBy: none
		sourceColumn: OrderNumber
```

`Net Sales` gives the same number as summing the column. The other two settle questions the columns leave open: margin is a ratio of totals, and orders are counted once each.

## How to fix it

Adding measures doesn't change existing visuals. They keep summarizing the columns until you change them.

1. List the numbers people ask for. Your reports are a good start: every column a visual sums, counts or averages is a candidate. Agree on what each number includes with the people who own it.
2. In Power BI Desktop, right-click the table the numbers come from in the **Data** pane and select **New measure**.
3. Type the name and formula in the formula bar, for example `Net Sales = SUM(Sales[Net Amount])`. Use the words people use, not the source system's. A measure can't have the same name as a column in its table, so `Net Amount` is taken here.
4. Set the format on the **Measure tools** ribbon, and write what the number includes in **Description** in the **Properties** pane of **Model view**.
5. Repeat for the other numbers. Build ratios from totals with `DIVIDE`, and build on measures you already have, such as `[Net Sales]`.
6. Check each measure. Put it in a table visual next to the column it replaces, by month or product, and compare the rows and the total. For ratios and distinct counts, compare with a result you trust.
7. In existing visuals, replace the summarized column with the measure. Do this one visual at a time, because sorting, filters or conditional formatting set on the old field may need to be set again.
8. Run TrailsBI again. The finding is gone after the first measure, so check your list from step 1, not only the finding. Lineage view shows which visuals still use the column, and `trailsbi diff` against the earlier version should show only what you meant to change.

In a PBIP project, you can add the measures to the table's file in `definition/tables/` instead, as in the example. Save your work in Desktop before you edit the file, then select **Apply external changes** in the banner that Desktop shows. It discards anything you haven't saved in Desktop. Versions before August 2026 need the project closed and opened again.

If you use **Prep data for AI**, open **Simplify data schema** afterwards and check that the new measures are selected.

## When to leave it

- The model holds no numbers to report on, for example a list of contacts or a lookup table that other models read.
- It's a prototype, or a base model whose measures are kept on purpose in another model built on top of it. Run TrailsBI on that other model too.
- Nobody asks AI about this model, every report only shows plain sums, and nobody uses it from Excel.

Don't add a dummy measure to clear the finding. It helps nobody, and Copilot may offer it as an answer.

## Good to know

- **One measure clears it.** The rule doesn't judge whether you have the right ones. The rule on numeric columns with no explicit measure goes further: it lists visible numeric columns that summarize automatically and that no measure uses.
- **Report measures are listed elsewhere.** If your measures are in a report, this finding stays until you add one to the model. Another rule lists them, so you know what to move.
- **Blocking implicit measures isn't the fix.** The model setting that discourages them stops people adding new summarized columns to visuals. It doesn't create any measures.

## Related rules

- [Numeric columns with no explicit measure](ai-implicit-only-columns.md)
- [Measures defined only in reports](ai-report-measures.md)
- [Visible measures with no description](ai-measure-no-description.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Tutorial: Create your own measures in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-tutorial-create-measures)
- [Configure semantic model sources in Fabric data agent](https://learn.microsoft.com/fabric/data-science/data-agent-semantic-model-sources)
