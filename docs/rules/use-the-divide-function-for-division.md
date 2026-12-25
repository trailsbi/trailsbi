# Use the DIVIDE function for division

A formula divides with the / operator. If the denominator is ever zero or blank, the result is Infinity or NaN instead of an empty cell.

## What it checks

Measures, calculated columns and calculation items that divide with `/` by anything but a fixed number. What comes before the `/` doesn't matter: `[Margin] / [Sales]`, `Margin / Sales` with two variables and `1 / [Rate]` all count.

Dividing by a fixed number isn't reported: `[Total Sales] / 1000`, `[Total Sales] / (24 * 60)`, or a variable defined as one, such as `VAR Unit = 1000`. A `/` in a comment or in quoted text doesn't count.

The finding names the measure, column or calculation item, and its table. It has no note. A formula with several divisions gives one finding, so read the whole formula.

The rule can't tell whether the denominator could be zero. It also reports a division that you already protect, as in `IF([Units] <> 0, [Sales] / [Units])`.

## Why it matters

DAX doesn't stop with an error when you divide by zero or blank. It returns a special value:

| Division | With `/` | With `DIVIDE` |
| --- | --- | --- |
| 5 by zero or blank | Infinity | blank |
| 0 by zero or blank | NaN | blank |
| Blank by blank | blank | blank |

Readers see these values wherever the denominator is empty and the numerator isn't: a product with costs but no sales, or a month with sales but no target. If both are blank, the result is blank either way. The values also spread: one row that gives Infinity inside a `SUMX` spoils the whole total.

How much it matters depends on the denominator. If it can be zero or blank for some selection, this is a real fault. If it can't, the finding is harmless.

Speed is a smaller reason. `DIVIDE` is usually faster than testing the denominator with `IF`, but not faster than a plain `/` that needs no test.

## Example

Before:

```tmdl
table Sales

	measure 'Margin %' = [Total Margin] / [Total Sales]
		formatString: 0.0%

	measure 'Average Price' = SUM(Sales[Amount]) / SUM(Sales[Quantity])
```

After:

```tmdl
table Sales

	measure 'Margin %' = DIVIDE([Total Margin], [Total Sales])
		formatString: 0.0%

	measure 'Average Price' = DIVIDE(SUM(Sales[Amount]), SUM(Sales[Quantity]))
```

Where there are no sales, both measures now return blank. Everywhere else the results are the same.

## How to fix it

**Rows can disappear from visuals.** A visual leaves out a group when all its measures are blank, so a product that showed Infinity may no longer be listed. That is usually what you want. If not, turn on **Show items with no data** for the field in the visual.

1. Decide whether the denominator can be zero or blank. If it can't, see "When to leave it".
2. In **DAX query view**, right-click the measure in the **Data** pane and select **Quick queries** > **Define and evaluate**. You get a query with the formula in it, so you can try a change before saving it.
3. Replace `numerator / denominator` with `DIVIDE(numerator, denominator)`. Take care with what belongs to each side: see the table below.
4. Run the query, grouped by a column where some denominators are zero or blank. Those groups should be blank or gone, and the others unchanged.
5. Save it with **Update model: Overwrite measure** above the formula. For a calculated column or a calculation item, edit it in the formula bar instead (calculation items are in **Model view**).

In a PBIP project you can edit the expression in the table's `.tmdl` file, under `definition/tables`. If the project is open in Desktop, save it there first, then select **Apply external changes** in Desktop after you edit the file.

TrailsBI's Lineage view shows which visuals and measures use the one you changed. `trailsbi diff` compares the two versions of the project. Neither calculates the numbers: step 4 does that.

### What goes inside DIVIDE

`*` and `/` are worked out from left to right, before `+` and `-`.

| Before | After |
| --- | --- |
| `([Sales] - [Cost]) / [Sales]` | `DIVIDE([Sales] - [Cost], [Sales])` |
| `[Sales] - [Cost] / [Units]` | `[Sales] - DIVIDE([Cost], [Units])` |
| `[Sales] / [Target] * 100` | `DIVIDE([Sales], [Target]) * 100` |
| `[Sales] / [Units] / [Days]` | `DIVIDE(DIVIDE([Sales], [Units]), [Days])` |
| `IF([Units] <> 0, [Sales] / [Units])` | `DIVIDE([Sales], [Units])` |

Check formulas that add to or subtract from the result. Blank counts as zero there, so `1 - DIVIDE([Cost], [Sales])` shows 100% where there are no sales. Write `DIVIDE([Sales] - [Cost], [Sales])` instead. The `1 - DIVIDE(...)` form also gets a finding from another rule, [Avoid using '1-(x/y)' syntax](avoid-using-1-x-y-syntax.md).

### The third argument

`DIVIDE([Total Margin], [Total Sales], 0)` returns 0 instead of blank when the denominator is zero or blank. If the numerator is blank, the result is still blank. The value has to be a constant.

In a measure, leave it out unless zero is the right answer. With it, a product that has costs but no sales shows "0% margin" where the truth is "no sales", and it stays in the visual.

## When to leave it

- **The denominator can't be zero or blank.** For example, `COUNTROWS('Date')` in a measure that is only shown by month, or a fixed number written with a function, such as `CONVERT(100, DOUBLE)`. `DIVIDE` would add a test you don't need.
- **Rows with a zero denominator are already filtered out.** In an iterator over a large table, this can be faster than `DIVIDE`, because the storage engine can do the plain division itself:

```dax
SUMX(
    FILTER(Sales, Sales[Quantity] <> 0),
    Sales[Amount] / Sales[Quantity]
)
```

In an SQLBI test on 4 billion rows, this pattern took 2.5 seconds and `DIVIDE` took 4.6. Measure your own case before choosing it for speed.

Both keep their finding, because the rule doesn't work out the denominator's value.

## Good to know

- Plain `/` is right for fixed numbers. Microsoft recommends it there, so don't change `[Total Sales] / 1000` to `DIVIDE`.
- The rule doesn't check calculated tables, row-level security filters, user-defined functions, dynamic format strings, or measures that exist only in a report.
- If the division is wrapped in `IFERROR`, replace the whole wrapper with `DIVIDE`, not only the division.

## Related rules

- [Avoid using '1-(x/y)' syntax](avoid-using-1-x-y-syntax.md)
- [Avoid using the IFERROR function](avoid-using-the-iferror-function.md)

## Links

- [DIVIDE function vs. divide operator (/)](https://learn.microsoft.com/dax/best-practices/dax-divide-function-operator)
- [DIVIDE (DAX Guide)](https://dax.guide/divide/)
- [Data types in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-data-types)
- [DIVIDE Performance (SQLBI)](https://www.sqlbi.com/articles/divide-performance/)
