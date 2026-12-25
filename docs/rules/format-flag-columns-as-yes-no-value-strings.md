# Format flag columns as Yes/No value strings

A flag column shows readers 1 and 0. Yes and No are easier to read in slicers, tables and charts.

## What it checks

Visible number columns with a name that looks like a flag. A column is listed when its data type is whole number, decimal number or fixed decimal number (`int64`, `double` or `decimal`), and its name fits one of these patterns:

- The first word is `Is`: `IsReturned`, `Is Active`, `Is_Late`. `Issue Number` and `Island ID` don't count.
- The name ends with a space and `Flag`: `Gift Flag`.

Capital letters matter: `isReturned`, `ISRETURNED` and `Gift flag` aren't checked. Columns that are hidden, or in a hidden table, are skipped. So are text and true/false columns.

The finding names the column and its table. It has no note. The rule reads only the name, the type and whether the column is hidden, not the values, so check first that the column really is a flag.

## Why it matters

This is about reading, not about correct numbers or speed. A slicer that offers "0" and "1" makes people guess which one means returned. A chart legend or a table column with 0 and 1 has the same problem, and so does an exported file.

It matters most for flags that readers see in a report, or use to build their own. If the flag is only there for measures, hide it and you're done.

## Example

Before:

```tmdl
table Orders

	measure 'Returned Orders' = SUM(Orders[IsReturned])

	column IsReturned
		dataType: int64
		summarizeBy: none
		sourceColumn: IsReturned

	partition Orders = m
		mode: import
		source =
				let
					Source = Sql.Database("server", "shop"),
					Orders = Source{[Schema = "dbo", Item = "Orders"]}[Data]
				in
					Orders
```

After:

```tmdl
table Orders

	measure 'Returned Orders' = SUM(Orders[IsReturned])

	column IsReturned
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: IsReturned

	column Returned
		dataType: string
		summarizeBy: none
		sourceColumn: Returned

	partition Orders = m
		mode: import
		source =
				let
					Source = Sql.Database("server", "shop"),
					Orders = Source{[Schema = "dbo", Item = "Orders"]}[Data],
					AddReturned = Table.AddColumn(Orders, "Returned", each if [IsReturned] = 1 then "Yes" else if [IsReturned] = 0 then "No" else null, type text)
				in
					AddReturned
```

Readers get a text column, `Returned`, with Yes and No. The number stays in the model, hidden, and the measure still adds it up.

## How to fix it

**Don't change the type or the values of the existing column.** Formulas such as `SUM(Orders[IsReturned])` or `Orders[IsReturned] = 1` stop working on text, and filters saved in reports still look for 1. Add a second column instead:

1. In TrailsBI's Lineage view, look up the flag to see which measures, visuals and filters use it.
2. On the **Home** ribbon, select **Transform data**, and select the table's query.
3. On the **Add column** tab, select **Custom column**. Name it the way readers would say it, such as `Returned`, and enter the formula:

   ```powerquery
   if [IsReturned] = 1 then "Yes" else if [IsReturned] = 0 then "No" else null
   ```

   The last `else null` keeps an unknown value empty instead of turning it into "No".
4. On the **Home** tab, set the new column's **Data Type** to **Text**, then select **Close & Apply**.
5. In the reports, replace the old flag with the new column in slicers, visuals and filters, and set the filters again: 1 becomes Yes. Do this in every report that uses the model, and check bookmarks too.
6. In **Model** view, select the eye icon next to the old column and choose **Hide in report view**. Measures and visuals that use a hidden column keep working. A verified answer for Copilot that uses it doesn't, so check those first.
7. Compare a few totals, filtered by the new column, with the old ones. `trailsbi diff` between the two versions should show the changed query, the new column, the hidden one, and only the visuals you changed.

If nothing uses the old column any more, remove it from the query's result instead of hiding it.

**In a PBIP project** you can make the same edit in the table's `.tmdl` file, under `definition/tables`: the step in the partition's query, the new column, and `isHidden` on the old one, as in the example. Save your work in Desktop first, then select **Apply external changes** in Desktop (August 2026 release or later; it discards unsaved work). In older versions, close the project before you edit. Refresh the table afterwards to fill the column.

**If you can't change the query**, add a calculated column. `==` matters here: with a single `=`, a blank counts as 0 and becomes "No".

```dax
Returned =
IF(
    Orders[IsReturned] == 1, "Yes",
    IF(Orders[IsReturned] == 0, "No")
)
```

**For a Direct Lake table**, add the text column where the Delta table is written, then add it to the model.

## When to leave it

- **The column isn't a flag.** A count such as `Is Order Count`, or a ` Flag` column with codes from 1 to 5, is listed too. Don't rename a good column to clear the finding.
- **Readers know the codes**, or an export or another system needs 0 and 1.
- **The reports are in another language.** Use the words your readers use. The rule accepts any text.

## Good to know

- **A format string doesn't clear the finding.** The rule looks at the data type, so a whole number formatted as `"Yes";"Yes";"No"` is still listed. Power BI doesn't allow custom format strings on true/false or text columns at all.
- **True/false columns aren't listed**, though readers see True and False. If you want Yes and No there too, the same steps work: compare with `true` and `false` in Power Query, or `TRUE()` and `FALSE()` in DAX.
- **Calculated columns can be missed.** If the file has no `dataType` for a calculated column, the rule can't tell that it's a number and doesn't list it.
- **Many flags are missed.** `ActiveFlag`, `Has Discount` and `Returned` with 0 and 1 don't match the name patterns.

## Related rules

- [Do not summarize numeric columns](numeric-column-summarize-by.md)
- [Remove unnecessary columns](unnecessary-columns.md)

## Links

- [Add a custom column](https://learn.microsoft.com/power-query/add-custom-column)
- [Use custom format strings in Power BI Desktop](https://learn.microsoft.com/power-bi/create-reports/desktop-custom-format-strings)
- [Tutorial: From dimensional model to report, with hiding columns](https://learn.microsoft.com/power-bi/create-reports/desktop-dimensional-model-report)
- [DAX operators](https://learn.microsoft.com/dax/dax-operator-reference)
