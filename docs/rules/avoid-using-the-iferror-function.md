# Avoid using the IFERROR function

IFERROR can slow a visual down, and it hides errors you'd want to know about. Most formulas have a function that avoids the error instead.

## What it checks

Measures, calculated columns and calculation items that call `IFERROR` or `ISERROR` anywhere in the formula, whatever it wraps. Comments and text in quotes don't count.

The finding names the measure, column or calculation item and its table. The note says which of the two functions it calls: `IFERROR`, `ISERROR` or both. A formula with several calls gives one finding.

## Why it matters

**Speed.** `IFERROR` can make the engine read the data more times than the calculation needs. On a small model you may not notice. In a measure used across a large table or matrix, you can.

**Hidden problems.** `IFERROR` replaces every error it catches, not only the one you had in mind. If you wrote it for a division by zero and a text value later fails to convert, readers see your fallback value and nobody learns that the data is wrong.

**It doesn't catch everything.** Whether an error is caught depends on how the engine chooses to run the query. A visual can still fail with an error that you thought was covered.

The finding doesn't mean that your numbers are wrong today. Start with slow measures, and with formulas where you can't say which error the `IFERROR` is for.

## Example

Before:

```tmdl
table Sales

	measure 'Profit Margin' = IFERROR([Total Profit] / [Total Sales], 0)

	column 'Gift Position' = IFERROR(SEARCH("gift", Sales[Order Note]), 0)
```

After:

```tmdl
table Sales

	measure 'Profit Margin' = DIVIDE([Total Profit], [Total Sales], 0)

	column 'Gift Position' = SEARCH("gift", Sales[Order Note], 1, 0)
```

The results are the same: 0 when there is a profit but no sales to divide it by, and 0 when the note doesn't contain "gift". Where profit and sales are both blank, both versions of the measure give blank. Now each function handles its own special case, and any other error shows up.

## How to fix it

First find out which error the `IFERROR` is there for. The same goes for `IF(ISERROR(x), y, x)`, which does the same job in a longer way. Then pick the replacement:

| Inside `IFERROR` | Use instead |
| --- | --- |
| `[A] / [B]` | `DIVIDE([A], [B])`, with a third argument if you want something other than blank |
| `SEARCH` or `FIND` | their fourth argument, the value for "not found" |
| `LOOKUPVALUE` | its last argument, the alternate result |
| `VALUES('Product'[Color])` used as a single value | `SELECTEDVALUE('Product'[Color], "Several")` |
| `VALUE` or another conversion of text | a clean column from Power Query, see below |
| Nothing that can fail | remove the `IFERROR` |

**Two of these can change results.** `IFERROR` only steps in when `LOOKUPVALUE` or `VALUES` finds several different values. If nothing is found, the result is blank. The alternate result of `LOOKUPVALUE` and `SELECTEDVALUE` is used in both cases, so rows that were blank can now show it.

1. For a measure, open **DAX query view**, right-click the measure in the **Data** pane and select **Quick queries** > **Define and evaluate**. You get a query with the formula in it, so you can try a change before saving it. If you're connected live to a published model, you can't edit its measures here: make the change in the model's own file.
2. Group the query by the columns your reports use, and include the cases that fail, such as a month with no sales. Run it and copy the results. Then replace the `IFERROR` and run it again.
3. If an error appears that you didn't expect, the `IFERROR` was hiding it. Fix its cause.
4. Compare the results with the ones you copied, then select **Update model: Overwrite measure** above the formula. For a calculated column or a calculation item, edit it in the formula bar instead.

In a PBIP project you can also edit the expression in the table's `.tmdl` file, under `definition/tables`.

TrailsBI's Lineage view shows which visuals and measures use the one you changed, so you know what to check. `trailsbi diff` compares the two versions of the project. Neither calculates the numbers: step 4 does that.

### When the fallback is another measure

The third argument of `DIVIDE` has to be a constant. For `IFERROR([Total Sales] / [Target], [Default Rate])`, test the denominator:

```dax
IF([Target] = 0, [Default Rate], [Total Sales] / [Target])
```

A blank `[Target]` counts as 0 here. One case differs: if `[Total Sales]` is blank too, the old formula gave blank and this one gives the default rate.

### When the data doesn't convert

If the error comes from text such as "N/A" in a column of numbers, fix it before it reaches the model. Select **Transform data**, then add a column that turns what can't be converted into null:

```powerquery
Table.AddColumn(Source, "Size Number", each try Number.From([Size]) otherwise null, type nullable number)
```

If the column is already converted and shows errors, select it, then **Transform** > **Replace values** > **Replace errors**, and enter `null`.

**Deleting the old calculated column breaks whatever uses it.** Check it in the Lineage view first, and point those visuals and measures at the new column before you delete it.

## When to leave it

- **You can't prevent the error.** Some formulas have no safer form and work on data you can't change in Power Query. Keep the `IFERROR` around the smallest part that can fail, and add a comment that says which error it's for.
- **It's in a calculated column and refresh is quick.** The column is calculated at refresh, not when a visual loads, so the speed argument is weak. The one about hidden errors still holds.

## Good to know

- `IFERROR` doesn't replace blanks. `IFERROR(DIVIDE([A], [B]), 0)` still gives blank when `[B]` is zero, because `DIVIDE` raises no error there. Write `DIVIDE([A], [B], 0)`. Even then, a blank `[A]` gives blank: `DIVIDE` uses its third argument only when there is something to divide.
- Replacing `IFERROR(x, y)` with `IF(ISERROR(x), y, x)` doesn't clear the finding and makes the formula worse: Microsoft describes `IFERROR` as the faster of the two. If you have to keep one, keep `IFERROR`.
- The rule doesn't check calculated tables, row-level security filters, DAX user-defined functions, or measures and visual calculations made in a report. A measure that calls a function with `IFERROR` inside it isn't reported.
- In DirectQuery mode, `IFERROR` isn't supported in calculated columns or row-level security filters.

## Related rules

- [Use the DIVIDE function for division](use-the-divide-function-for-division.md)
- [Reduce number of calculated columns](reduce-number-of-calculated-columns.md)

## Links

- [Appropriate use of error functions](https://learn.microsoft.com/dax/best-practices/dax-error-functions)
- [IFERROR (DAX Guide)](https://dax.guide/iferror/)
- [LOOKUPVALUE function (DAX)](https://learn.microsoft.com/dax/lookupvalue-function-dax)
- [Dealing with errors in Power Query](https://learn.microsoft.com/power-query/dealing-with-errors)
