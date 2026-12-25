# Numeric columns with no explicit measure

No measure uses these visible number columns, so Copilot has to choose the calculation itself. It may add up something your team averages.

## What it checks

TrailsBI reports a column when all of these are true:

- its data type is whole number, decimal number or fixed decimal number (`int64`, `double` or `decimal` in TMDL)
- its default summarization is anything other than **Don't summarize** (`summarizeBy: none`)
- the column and its table are visible in the model, and neither is set to `Hidden` in the AI data schema (`Copilot/schema.json`)
- no measure in the model names the column in its DAX
- the last word of its name isn't "id", "key", "code", "year" or "number": `CustomerID` and `Order Number` are skipped, `Amount Paid` isn't

Each finding names the column and its table. The note gives the current setting, such as "summarizes by sum" or "summarizes by average". "Summarizes by default" means that the model file has no `summarizeBy` for the column.

The rule can't tell whether people need a calculation of the column. That is your decision.

## Why it matters

When someone asks "what was the delivery time in March 2027?", Copilot looks for a measure or column that fits. If there is only a `Delivery Days` column, it can write its own calculation. That may be the sum of all days, an average per order line, or an average that counts cancelled orders. Each gives a number that looks fine, and the same question may be calculated another way next time.

A measure settles it once: the aggregation, the exclusions, the format and the name. Microsoft advises adding frequent and business-critical calculations as measures, for Copilot and for Fabric data agents.

How much it matters depends on the column:

- **Durations, rates, prices, balances, stock levels:** a sum is often wrong. Do these first.
- **Amounts and quantities:** a plain sum is probably right, unless your business leaves some rows out.
- **Positions, sort orders, columns such as `Month No`:** no calculation makes sense. They need a different setting, not a measure.

Report authors gain too, because they stop choosing an aggregation in each visual. Model size and refresh don't change.

## Example

**Before:** only `Net Amount` has a measure. The other three columns are reported.

```tmdl
table Orders

	measure 'Net Sales' = SUM(Orders[Net Amount])
		formatString: #,0.00

	column 'Net Amount'
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: NetAmount

	column 'Shipping Cost'
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: ShippingCost

	column 'Delivery Days'
		dataType: int64
		formatString: 0
		summarizeBy: sum
		sourceColumn: DeliveryDays

	column 'Line Position'
		dataType: int64
		formatString: 0
		summarizeBy: sum
		sourceColumn: LinePosition
```

**After:** shipping cost has a total, delivery days have an average, and `Line Position` is no longer summed. No finding is left.

```tmdl
table Orders

	measure 'Net Sales' = SUM(Orders[Net Amount])
		formatString: #,0.00

	/// Shipping cost charged by the carrier, in euros.
	measure 'Total Shipping Cost' = SUM(Orders[Shipping Cost])
		formatString: #,0.00

	/// Average days from order to delivery. Orders with no delivery days yet are left out.
	measure 'Average Delivery Days' = AVERAGE(Orders[Delivery Days])
		formatString: 0.0

	column 'Net Amount'
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: NetAmount

	column 'Shipping Cost'
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: ShippingCost

	column 'Delivery Days'
		dataType: int64
		formatString: 0
		summarizeBy: sum
		sourceColumn: DeliveryDays

	column 'Line Position'
		dataType: int64
		formatString: 0
		summarizeBy: none
		sourceColumn: LinePosition
```

## How to fix it

Adding a measure doesn't change any visual you already have. For each column in the list, decide first: do people ask for a total, an average or another calculation of it?

### If they do, add a measure

1. Agree with the people who use the number on how it's calculated: sum, average or last value, and which rows to leave out.
2. In Power BI Desktop, right-click the table in the **Data** pane and select **New measure**.
3. Write the formula, for example `Average Delivery Days = AVERAGE(Orders[Delivery Days])`. Use a name people would use in a question. It can't be the same as the name of a column in that table.
4. Set the format on the **Measure tools** tab. In **Model** view, add a **Description** in the **Properties** pane.
5. Put the measure in a table visual and compare it with a number you trust.
6. If the model has an AI data schema, open **Prep data for AI** on the **Home** ribbon, go to **Simplify data schema**, and check that the new measure is selected.
7. Consider hiding the column, so that the measure is the one people pick: right-click it and select **Hide**. Existing visuals and measures keep working. Don't hide it if a verified answer uses it, because verified answers don't work with hidden fields. TrailsBI's Lineage view shows which visuals use the column directly.

### If they don't, turn the summing off or hide it

- **People group or filter by it**, such as `Month No` or a rating: select the column and, on the **Column tools** tab, set **Summarization** to **Don't summarize**. Visuals that already sum it keep doing so until you change them.
- **Nobody needs to see it**, such as a sort order: hide it, unless a verified answer uses it.

Don't write a measure that nobody needs to clear the finding. It gives Copilot one more wrong choice.

### In the files

In a PBIP project, you can add the measures and change `summarizeBy` in `definition/tables/<table>.tmdl`, as in the example. Save your work in Desktop first, edit the file, then select **Apply external changes** in Desktop. It discards anything you haven't saved there. Versions before August 2026 need the project closed and opened again.

### Check the result

Run TrailsBI again to see that the finding is gone. `trailsbi diff` against the earlier version should show only the measures, settings and hidden columns you meant to change. Then ask Copilot a question about the number. Expand **How Copilot arrived at this**, or look at the DAX query if you turned on Fabric IQ, to see whether it used your measure.

## When to leave it

- Nobody asks Copilot or a data agent about this model, and report authors aggregate the column correctly themselves.
- The model is for exploring data, and people want to switch between sum, average and maximum of a column where all of them make sense.

## Good to know

- **Any mention in a measure is enough.** A measure that only filters on `Orders[Delivery Days]`, or a hidden one, clears the finding, even if no measure gives people the number itself.
- **Only the model's measures count.** A column in a measure's dynamic format string counts as used, but it is still reported when it's used only in a calculated column, a calculation item or a measure that exists only in a report.
- **A name without its table counts for every table.** If a measure contains `[Quantity]`, all columns named `Quantity` pass. If the model has a measure called `Quantity`, `[Quantity]` means that measure and clears no column.
- **Skipped names can still need a look.** [Identifier columns that will be summed](ai-summarized-identifiers.md) lists IDs, keys, codes and years that still summarize. A name that ends in "Number", such as `Order Number`, is usually in neither list. Digits don't count as words, so `Year 2` is skipped too. All-lower-case names such as `customerid` are one word, so they are listed here.
- **Don't summarize isn't a lock.** It clears the finding, but in a test published in July 2025, Copilot still summed a month number with that setting when asked to. **Discourage implicit measures** didn't stop Copilot in the same test, and this rule doesn't read it.
- **Some columns aren't seen.** If the model file doesn't state a column's data type, which can happen with calculated columns, the rule skips it.

## Related rules

- [Do not summarize numeric columns](numeric-column-summarize-by.md)
- [Identifier columns that will be summed](ai-summarized-identifiers.md)
- [Model has no explicit measures](ai-no-measures.md)
- [Measures defined only in reports](ai-report-measures.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Configure semantic model sources in Fabric data agent](https://learn.microsoft.com/fabric/data-science/data-agent-semantic-model-sources)
- [Ask data questions with Copilot and Fabric IQ](https://learn.microsoft.com/power-bi/create-reports/copilot-ask-data-question)
- [Power BI Copilot, AI instructions and preventing the use of implicit measures](https://blog.crossjoin.co.uk/2025/07/06/power-bi-copilot-ai-instructions-and-preventing-the-use-of-implicit-measures/)
