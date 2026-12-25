# Use the TREATAS function instead of INTERSECT for virtual relationships

INTERSECT can pass a filter between tables that have no relationship, but TREATAS does the same with less work for the engine.

## What it checks

Measures and calculation items that use `INTERSECT` as a filter of `CALCULATE` or `CALCULATETABLE`: directly, inside `KEEPFILTERS`, or in a variable that is used as the filter. An `INTERSECT` anywhere else, such as in `COUNTROWS(INTERSECT(...))`, isn't reported.

The finding names the measure or calculation item, and its table. It has no note, and an expression with several such filters gives one finding.

That place is where `INTERSECT` makes a **virtual relationship**: it copies the selection from a column in one table to a column in another. The rule doesn't check that the two columns are different. If yours compares two lists of the same column, see "When to leave it" below.

## Why it matters

This is about speed. Both functions can give the same numbers.

To copy a filter with `INTERSECT`, you list every value of the target column, list the selected values of the source column, and compare the two. `TREATAS` takes the selected values and applies them to the target column directly.

SQLBI measured this on a key with 3.4 million values:

| Method | Time |
| --- | --- |
| `INTERSECT` | 12,920 ms |
| `TREATAS` | 7,464 ms |
| A relationship in the model | 108 ms |

That's an extreme case, and the last row matters most: a real relationship beats both by far. The one in the test was one-to-many, so don't expect the same gain from a many-to-many relationship. If the column has a few dozen or a few hundred values, such as categories or months, you may not notice any difference. Start with measures that match on keys with many values, or that are in slow visuals.

## Example

`Target` holds one amount per product category and has no relationship with `Product`.

Before:

```tmdl
table Target

	measure 'Target Amount' =
			CALCULATE(
				SUM(Target[Amount]),
				INTERSECT(ALL(Target[Category]), VALUES('Product'[Category]))
			)
```

After:

```tmdl
table Target

	measure 'Target Amount' =
			CALCULATE(
				SUM(Target[Amount]),
				TREATAS(VALUES('Product'[Category]), Target[Category])
			)
```

The order is reversed. `INTERSECT` has the column to filter first. `TREATAS` has the values to apply first, then the column to filter, written as a plain column without `ALL` or `VALUES`.

## How to fix it

### First, see if a relationship can do it

If the two tables can have a relationship, you don't need either function. When the column repeats in both tables, as `Category` does here, the relationship is many-to-many, and Microsoft recommends that for targets and other facts stored at a higher level than the dimension.

**A new relationship affects every measure and visual that uses the two tables**, not only this one. Totals can change too: with no category selected, a relationship filters nothing, so the total includes targets for categories that `Product` doesn't have. `INTERSECT` and `TREATAS` leave those out.

1. On the **Modeling** ribbon, select **Manage relationships** > **New**.
2. Pick the two tables and columns. For the example, set **Cardinality** to **Many to many** and **Cross filter direction** to single, so that `Product` filters `Target`.
3. Reduce the measure to `SUM(Target[Amount])` and compare the results with the old ones, including the total.

If an inactive relationship already joins the two columns, use `USERELATIONSHIP` in the measure instead.

### Otherwise, change to TREATAS

**Check what is around the target column before you start.** It decides whether you need `KEEPFILTERS`:

| Before | After |
| --- | --- |
| `INTERSECT(ALL(Target[Category]), VALUES('Product'[Category]))` | `TREATAS(VALUES('Product'[Category]), Target[Category])` |
| `INTERSECT(VALUES(Target[Category]), VALUES('Product'[Category]))` | `KEEPFILTERS(TREATAS(VALUES('Product'[Category]), Target[Category]))` |

With `ALL`, the measure ignores a selection made on `Target[Category]` itself. With `VALUES`, it respects it. A plain `TREATAS` replaces that selection, so in the second case it would change the numbers.

If the first argument is something else, such as `ALLSELECTED(Target[Category])` or a filtered list, neither row fits. A plain `TREATAS` would drop that limit. Keep the `INTERSECT` unless you can show that the results stay the same.

`KEEPFILTERS` belongs in the `CALCULATE`. If the `INTERSECT` is already inside `KEEPFILTERS`, keep that and replace only the `INTERSECT`. If it's in a variable, put `TREATAS` in the variable and, where you need it, `KEEPFILTERS` around the variable's name in the `CALCULATE`.

1. In **DAX query view**, right-click the measure in the **Data** pane and select **Quick queries** > **Define and evaluate**. You get a query with the formula in it.
2. Replace the `INTERSECT` as in the table. Keep the other filter arguments as they are.
3. Compare the old and new results, grouped by the source column. Look at the total, and try a filter on the target column if reports use it.
4. Save it with **Update model: Overwrite measure** above the formula. Edit a calculation item in **Model view** instead.

In a PBIP project you can edit the expression in the table's `.tmdl` file, under `definition/tables`. If the project is open in Desktop, save it there first.

TrailsBI's Lineage view shows which visuals and measures use the one you changed. `trailsbi diff` compares the two versions of the project. Neither calculates the numbers: step 3 does that.

### Matching on several columns

Give `TREATAS` a table with the combinations, then the target columns in the same order and number:

```dax
CALCULATE(
    SUM(Target[Amount]),
    TREATAS(
        SUMMARIZE('Date', 'Date'[Year], 'Date'[Month Number]),
        Target[Year],
        Target[Month Number]
    )
)
```

## When to leave it

- **The column has few values and the visual is fast.** The gain may be too small to measure.
- **`INTERSECT` compares two lists of the same column.** That's what the function is for. Here it finds the customers who bought both bikes and helmets, to show everything they bought:

```dax
VAR BikeBuyers =
    CALCULATETABLE(VALUES(Sales[Customer Key]), 'Product'[Category] = "Bikes")
VAR HelmetBuyers =
    CALCULATETABLE(VALUES(Sales[Customer Key]), 'Product'[Category] = "Helmets")
RETURN
    CALCULATE([Total Sales], INTERSECT(BikeBuyers, HelmetBuyers))
```

It's reported because the result is a filter, but there's no virtual relationship. `TREATAS` can't replace `INTERSECT` here: it checks that a value exists in the column, not that it's in the other list.

## Good to know

- The rule doesn't look at the filters of other functions, such as `TOTALYTD`.
- It doesn't check calculated columns, calculated tables, role filters, user-defined functions or dynamic format strings.
- The older pattern with `FILTER` and `CONTAINS` also makes a virtual relationship, and it was the slowest in SQLBI's test. The rule doesn't report it, but the same fix applies.
- `TREATAS` ignores values that the target column doesn't have. A category with no target gives a blank, not an error.
- Another argument that removes filters from the target, such as `REMOVEFILTERS(Target)`, changes the comparison. `INTERSECT(VALUES(Target[Category]), ...)` reads the selection before it's removed, so it still respects it. `KEEPFILTERS(TREATAS(...))` then doesn't. Test these measures with a filter on the target column.
- Neither function, nor a many-to-many relationship, splits a target below its own level. Filter `Product` by color, and you get the full target of every category that has that color. Microsoft's guidance is to return blank there, with `ISFILTERED`.

## Related rules

- [Filter column values with proper syntax](filter-column-values.md)
- [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md)
- [Many-to-many relationships should be single-direction](many-to-many-relationships-should-be-single-direction.md)

## Links

- [TREATAS function](https://learn.microsoft.com/dax/treatas-function)
- [INTERSECT function (DAX)](https://learn.microsoft.com/dax/intersect-function-dax)
- [Many-to-many relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-many-to-many)
- [Propagate filters using TREATAS in DAX (SQLBI)](https://www.sqlbi.com/articles/propagate-filters-using-treatas-in-dax/)
