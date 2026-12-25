# Remove variables that are never used

A formula defines a variable with VAR and then never uses it. It makes the formula longer, and it can hide a mistake.

## What it checks

Measures, calculated columns and calculated tables with a `VAR` that nothing later in the formula uses.

Only a real use counts. The variable's name in a comment, in text in double quotes, or in brackets, such as `[Rate]`, is not a use. Upper and lower case don't matter.

The finding names the measure, column or table. The note lists the variables, for example `SalesTarget, Rate`.

- **Variables that depend on each other.** If `B` uses `A` and nothing uses `B`, the note lists only `B`. Once you remove `B`, `A` is listed.
- **The same name twice.** An inner `VAR`, for example inside `SUMX`, can have the same name as an outer one. Each is checked on its own, but the note gives the name once, so look at every `VAR` with that name.

## Why it matters

**It can hide a mistake.** Someone wrote the variable for a reason. If the result doesn't use it, the formula may be unfinished, or the `RETURN` may name the wrong variable. Then the number in the report is wrong, with no error. This is the reason to read the formula before you delete anything.

**It's harder to read.** Whoever opens the formula next has to work out what the variable is for, only to find that it does nothing.

**It keeps fields in use.** If a report uses this formula, a measure or column that the variable mentions counts as used too. You may keep it in the model for nothing, and TrailsBI doesn't list it as not used.

Don't expect a faster report. SQLBI tested this: a variable that nothing refers to isn't calculated.

## Example

Before:

```tmdl
table Sales

	measure 'Sales Growth' =
			VAR CurrentSales = [Total Sales]
			VAR PreviousSales = CALCULATE([Total Sales], SAMEPERIODLASTYEAR('Date'[Date]))
			VAR SalesTarget = [Sales Target]
			RETURN DIVIDE(CurrentSales - PreviousSales, PreviousSales)
```

After:

```tmdl
table Sales

	measure 'Sales Growth' =
			VAR CurrentSales = [Total Sales]
			VAR PreviousSales = CALCULATE([Total Sales], SAMEPERIODLASTYEAR('Date'[Date]))
			RETURN DIVIDE(CurrentSales - PreviousSales, PreviousSales)
```

`SalesTarget` was never part of the result, so the numbers stay the same.

### When the variable is the right one

Here the note says `NetSales`, but deleting it would be the wrong fix:

```dax
// Before: shows sales without taking off the discount
VAR GrossSales = SUM(Sales[Gross Amount])
VAR NetSales = GrossSales - SUM(Sales[Discount Amount])
RETURN
    GrossSales

// After
VAR GrossSales = SUM(Sales[Gross Amount])
VAR NetSales = GrossSales - SUM(Sales[Discount Amount])
RETURN
    NetSales
```

## How to fix it

Deleting a variable that nothing uses doesn't change the result. Changing the `RETURN` does, in every visual and measure that uses the formula. TrailsBI's Lineage view shows which ones those are.

1. In Power BI Desktop, select the measure, calculated column or calculated table in the **Data** pane. The formula opens in the formula bar.
2. Find the variable that the note names, and read the `RETURN` that belongs to it. Compare it with the measure's name and description: should the variable be part of the result?
3. **If it should**, use it in the `RETURN`, then check the numbers against a source you trust. Tell the people who read the report that the number changes.
4. **If it shouldn't**, delete it, from its `VAR` up to the next `VAR` or `RETURN` of the same block. If that was the block's only `VAR`, delete the `RETURN` keyword too and keep what follows it: `RETURN` doesn't work without a `VAR`.
5. Confirm the formula with Enter. If you deleted a variable that is used after all, Desktop shows an error.
6. Run TrailsBI again. A variable that only the deleted one used is listed now. So are measures and columns that nothing else uses.

To compare a measure's numbers before you save it, right-click it in the **Data** pane of **DAX query view** and select **Quick queries** > **Define and evaluate**. Change the formula in the query, run it, and save it with **Update model: Overwrite measure**.

In a PBIP project you can also edit the formula in the table's `.tmdl` file, under `definition/tables`. If the project is open in Desktop, save it there first. Desktop notices the edited file and asks you to apply the change. `trailsbi diff` against the earlier version shows which formulas changed.

## When to leave it

- **You're still working on it.** To test a step, you change the `RETURN` for a while to show one variable, and the others are listed. Put the `RETURN` back before you publish.
- **You keep it for debugging.** A spare variable costs no speed. If you want to keep it, turn it into a comment that says what it's for. The finding goes away, and the next reader knows why it's there.

## Good to know

- The rule doesn't check calculation items, role filters, DAX user-defined functions, dynamic format strings, detail rows, KPIs, or measures made in a report. The same cleanup applies there.
- A variable that is used only in a branch that never runs, such as `IF(FALSE(), Rate)`, counts as used.

## Related rules

- [Measures not used in the report](measures-not-used-in-reports.md)
- [The EVALUATEANDLOG function should not be used in production models](evaluateandlog-should-not-be-used-in-production-models.md)

## Links

- [Use variables to improve your DAX formulas](https://learn.microsoft.com/dax/best-practices/dax-variables)
- [VAR keyword (DAX)](https://learn.microsoft.com/dax/var-dax)
- [DAX query view](https://learn.microsoft.com/power-bi/transform-model/dax-query-view)
- [When are variables evaluated in DAX (SQLBI)](https://www.sqlbi.com/articles/when-are-variables-evaluated-in-dax/)
