# Avoid using '1-(x/y)' syntax

A formula like 1 - DIVIDE(cost, sales) shows 100% where there are no sales at all, and it can add empty rows to your visuals and slow them down.

## What it checks

Measures, calculated columns and calculation items that add a number to a division, or subtract one from the other. The division can use `/` or `DIVIDE`, stand on either side, and have parentheses around it:

```dax
1 - DIVIDE([Total Cost], [Total Sales])
1 - [Total Cost] / [Total Sales]
1 - (SUM(Sales[Cost]) / SUM(Sales[Amount]))
DIVIDE([Total Sales], [Sales Last Year]) - 1
```

Any number counts, not only 1, so `100 - DIVIDE(...)` is reported too. Two things are left out:

- A `/` with a fixed number after it, as in `1 - [Discount] / 100`. The same goes for `1 - DIVIDE([Discount], 100)`.
- Anything inside an `IF` whose condition uses `ISBLANK`.

The finding names the measure, column or calculation item, and its table. It has no note, and a formula with several such divisions gives one finding.

## Why it matters

**Numbers.** When there are no sales, `DIVIDE` returns blank, and so does blank `/` blank. DAX treats blank as 0 in an addition or subtraction, so `1 - blank` is 1. A product that sold nothing shows a margin of 100%. In the same way, `DIVIDE(...) - 1` shows a change of -100%.

**Speed and clutter.** Visuals leave out rows where every measure is blank. This formula is never blank, so a table by customer lists every customer, including those with no sales in the period. On a small dimension you may not notice. With many customers, or several fields in one visual, there can be a lot of extra rows to calculate.

Totals and rows that have sales are already right. How much this matters depends on how often the denominator is blank or zero in your reports.

## Example

Before:

```tmdl
table Sales

	measure 'Margin %' = 1 - DIVIDE(SUM(Sales[Cost]), SUM(Sales[Amount]))
		formatString: 0.0%
```

After:

```tmdl
table Sales

	measure 'Margin %' =
			VAR Amount = SUM(Sales[Amount])
			VAR Cost = SUM(Sales[Cost])
			RETURN
			    DIVIDE(Amount - Cost, Amount)
		formatString: 0.0%
```

The subtraction now happens inside `DIVIDE`, so nothing turns the blank into a number:

| Amount | Cost | Before | After |
| --- | --- | --- | --- |
| 200 | 150 | 25.0% | 25.0% |
| 200 | blank | 100.0% | 100.0% |
| blank | blank | 100.0% | blank |

## How to fix it

**Rows can disappear from visuals, and 100% can become blank.** That's usually the point, but measures that use this one can change too: blank times a number is blank, and a test such as `[Margin %] > 0.5` is no longer true for those rows. TrailsBI's Lineage view shows which visuals and measures use it. Look there first.

For a measure:

1. In **DAX query view**, right-click the measure in the **Data** pane and select **Quick queries** > **Define and evaluate**. You get a query with the formula in it.
2. Move the number inside the division, using the table below. Put the denominator in a variable, because you now need it twice.
3. Run the old and the new formula side by side, grouped by a column your reports use. They should differ only where the denominator is blank or zero.
4. Save it with **Update model: Overwrite measure** above the formula.

For a calculated column or a calculation item, make the same change in the formula bar.

| You have | Write |
| --- | --- |
| `1 - DIVIDE(x, y)` | `DIVIDE(y - x, y)` |
| `1 - x / y` | `DIVIDE(y - x, y)` |
| `DIVIDE(x, y) - 1` | `DIVIDE(x - y, y)` |
| `1 + DIVIDE(x, y)` | `DIVIDE(y + x, y)` |
| `100 - DIVIDE(x, y)` | `DIVIDE(100 * y - x, y)` |

If your `DIVIDE` has a third argument, decide what the result should be when there's nothing to divide by. To get blank, leave it out. To keep today's result, subtract it from the number too: `1 - DIVIDE(x, y, 1)` becomes `DIVIDE(y - x, y, 0)`.

In a PBIP project you can edit the expression in the table's `.tmdl` file, under `definition/tables`. Save your work in Desktop first, because loading the edit discards unsaved changes. Then edit the file, save it and select **Apply external changes** in Desktop (August 2026 release or later), or close and reopen the project in older versions. `trailsbi diff` compares the two versions of the project. It shows which formulas changed, not what they calculate: step 3 does that.

## When to leave it

- **100% is the right answer when there's nothing to divide by.** For example, a target of "no failed deliveries" may count as met in a week with no deliveries. Add a comment that says so.
- **The result is a factor you multiply by.** In `[Total Sales] * (1 + DIVIDE([Uplift], [Base]))`, a missing base means "no uplift", and the result is still blank when there are no sales. The rewrite would blank out sales that do exist.
- **Another test already handles the blank**, as in `IF([Total Sales] <> 0, 1 - DIVIDE([Total Cost], [Total Sales]))`. The rule only recognizes `ISBLANK`, in an `IF` or a `SWITCH(TRUE(), ...)`, so it reports this one. The numbers are fine. The rewrite gives the same result and is shorter.

## Good to know

- The rule doesn't follow names, so it misses a ratio kept in a variable (`1 - Ratio`) or in another measure (`1 - [Cost %]`). It also misses a ratio inside another function or multiplied by something first: `1 - COALESCE(DIVIDE(...), 0)`, `1 - 2 * DIVIDE(...)`. Look for those yourself. They can have the same problem.
- An `IF` or `SWITCH(TRUE(), ...)` with `ISBLANK` isn't reported, but it may not cover everything. `IF(NOT ISBLANK([Total Sales]), 1 - DIVIDE([Total Cost], [Total Sales]))` still shows 100% when sales are 0 and not blank. The rewrite covers both.
- Calculated tables, role filters and DAX functions aren't checked.
- `0 + DIVIDE(...)` is reported too. That's a way to show 0 instead of blank, and it adds the same extra rows. If you don't need the zeros, remove `0 +`.
- Changing `/` to `DIVIDE` and keeping `1 -` in front doesn't help. It ends the finding for [Use the DIVIDE function for division](use-the-divide-function-for-division.md), but this one stays.
- To list the empty rows in one visual after the fix, turn on **Show items with no data** for the field in that visual.

## Related rules

- [Use the DIVIDE function for division](use-the-divide-function-for-division.md)
- [Avoid using the IFERROR function](avoid-using-the-iferror-function.md)

## Links

- [How to handle BLANK in DAX measures (SQLBI)](https://www.sqlbi.com/articles/how-to-handle-blank-in-dax-measures/)
- [Avoid converting BLANKs to values in DAX](https://learn.microsoft.com/dax/best-practices/dax-avoid-converting-blank)
- [DIVIDE function vs divide operator (/) in DAX](https://learn.microsoft.com/dax/best-practices/dax-divide-function-operator)
- [DAX query view](https://learn.microsoft.com/power-bi/transform-model/dax-query-view)
