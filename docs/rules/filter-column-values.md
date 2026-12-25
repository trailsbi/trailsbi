# Filter column values with proper syntax

A CALCULATE filters a whole table with FILTER to test a column. It's slower than filtering the column, and it can give wrong totals.

## What it checks

Measures, calculated columns and calculation items where a filter of `CALCULATE` or `CALCULATETABLE` is `FILTER` over a whole table, and the condition starts with a column of the model:

```dax
CALCULATE([Total Sales], FILTER('Product', 'Product'[Color] = "Red"))
```

It can be any of the filters, not only the first. It also counts inside `KEEPFILTERS`, in a variable that is used as the filter, and when the column has no table name in front (`[Color] = "Red"`).

The finding names the measure, column or calculation item, and its table. It has no note, and an expression with several such filters gives one finding, so read the whole formula.

## Why it matters

**Speed.** `'Product'[Color] = "Red"` works on the list of colors. `FILTER('Product', ...)` works on the rows of the table and passes on a filter that covers all its columns. On a small dimension you may never notice. On a fact table with millions of rows it can turn a fast visual into a slow one: in one SQLBI test on 10 million rows, a measure with two such filters took over six seconds, and 53 milliseconds with column filters.

**Numbers.** A table used as a filter brings the tables it points at. A filter on `Sales` also filters the `Product`, `Date` and `Customer` rows related to those sales, through many-to-one relationships. Two table filters in one `CALCULATE`, say on `Sales` and `Receipts`, keep only the products and dates found in both, so the total comes out too small with no error.

Start with the findings on fact tables.

## Example

Before:

```tmdl
table Sales

	measure 'Red Sales' = CALCULATE([Total Sales], FILTER('Product', 'Product'[Color] = "Red"))

	measure 'Large Sales' = CALCULATE([Total Sales], FILTER(Sales, Sales[Quantity] * Sales[Net Price] >= 500))
```

After:

```tmdl
table Sales

	measure 'Red Sales' = CALCULATE([Total Sales], KEEPFILTERS('Product'[Color] = "Red"))

	measure 'Large Sales' = CALCULATE([Total Sales], KEEPFILTERS(Sales[Quantity] * Sales[Net Price] >= 500))
```

Each condition now filters only the columns it names. `KEEPFILTERS` keeps the reader's own selection on those columns, as the old version did.

## How to fix it

**The choice between `KEEPFILTERS` and a plain condition changes numbers.** Say a slicer is set to Blue:

| Filter | Red Sales shows |
| --- | --- |
| `FILTER('Product', 'Product'[Color] = "Red")` | blank |
| `KEEPFILTERS('Product'[Color] = "Red")` | blank |
| `'Product'[Color] = "Red"` | sales of red products |

Use `KEEPFILTERS` to keep today's behavior. Use the plain condition only if the measure should ignore the reader's selection on that column.

1. In **DAX query view**, right-click the measure in the **Data** pane and select **Quick queries** > **Define and evaluate**. You get a query with the formula in it, so you can try a change before saving it.
2. Replace `FILTER('Table', condition)` with `KEEPFILTERS(condition)`. If a column has no table name in front, add it. See below if the `FILTER` is in a variable, or if the condition uses a measure or a second table.
3. Compare the old and new results, grouped by the column you filter and by one or two others your reports use. Look at the totals too.
4. Save it with **Update model: Overwrite measure** above the formula. For a calculated column or a calculation item, edit it in the formula bar instead (calculation items are in **Model view**).

In a PBIP project you can edit the expression in the table's `.tmdl` file, under `definition/tables`. If the project is open in Desktop, save it there first. Desktop notices the edited file and asks you to apply the change.

TrailsBI's Lineage view shows which visuals and measures use the one you changed, so you know what to check. `trailsbi diff` compares the two versions of the project. Neither calculates the numbers: step 3 does that.

### A FILTER in a variable

A variable can't hold a condition with `KEEPFILTERS`. Write the condition in the `CALCULATE` itself:

```dax
// Before
VAR LargeOrders = FILTER(Sales, Sales[Quantity] > 10)
RETURN
    CALCULATE([Total Sales], LargeOrders)

// After
CALCULATE([Total Sales], KEEPFILTERS(Sales[Quantity] > 10))
```

If the formula also uses the variable for something else, such as `COUNTROWS(LargeOrders)`, keep it for that.

### Conditions on two tables

A condition can use several columns of one table, but not of two tables. If the parts are joined with `&&`, give each table its own filter:

```dax
CALCULATE(
    [Total Sales],
    KEEPFILTERS(Sales[Quantity] > 1),
    KEEPFILTERS('Product'[Color] = "Red")
)
```

Don't split parts joined with `||`: two filters mean "and", so the result would change. Keep the `FILTER` there.

### Conditions with a measure

A condition without `FILTER` can't refer to a measure. If you want one fixed value to compare with, work it out first:

```dax
VAR Threshold = [Average Quantity]
RETURN
    CALCULATE([Total Sales], KEEPFILTERS(Sales[Quantity] > Threshold))
```

This can change the result. Inside `FILTER(Sales, Sales[Quantity] > [Average Quantity])` the measure is worked out again for each row of `Sales`, not once for the whole selection. Check which one was meant. If it was the row-by-row one, keep the `FILTER`.

## When to leave it

- **Calculated columns, and `CALCULATE` inside an iterator such as `SUMX`.** `FILTER(Sales, ...)` there can reach rows other than the current one, as in `FILTER(Sales, Sales[Customer Key] = ThisCustomer)`, where `ThisCustomer` is a variable with the current row's customer. The older way to write that, with `EARLIER`, isn't reported. `KEEPFILTERS` would keep the calculation on the current row and change the result. A calculated column runs at refresh, not when a visual loads, so leave it unless refresh is slow.
- **The filter has to reach other tables.** If the measure counts customers with a large order, the filter on `Sales` is what limits `Customer`. A filter on a `Sales` column doesn't do that across a single-direction relationship. Add a comment that says so.
- **The table is small and the numbers are right.** The gain may be too small to measure.

## Good to know

- The numbers can change for the better when the measure inside shifts dates. With `CALCULATE([Sales Last Year], FILTER(Sales, ...))`, the filter holds this year's rows of `Sales`, so last year has nothing left to show. `KEEPFILTERS` on the columns doesn't have that problem.
- Another argument that removes filters, such as `REMOVEFILTERS('Product')`, changes the comparison. `FILTER('Product', ...)` reads the table before those filters are removed, so it still respects a slicer. `KEEPFILTERS` on a column then doesn't. Test these measures with a slicer set.
- Microsoft's article on this subject says the `FILTER` version replaces the filters on `Product`. It doesn't: `FILTER('Product', ...)` only sees the rows the current filters leave. `FILTER(ALL('Product'), ...)` is the one that ignores them.
- The rule doesn't report conditions that start with a function or a fixed value, such as `YEAR(Sales[Order Date]) = 2027` or `10 < Sales[Quantity]`, though they filter the whole table too. The same fix applies.
- It only looks at the filters of `CALCULATE` and `CALCULATETABLE`. It doesn't report a `FILTER` in `TOTALYTD` or `SUMX`, `FILTER(ALL('Product'), ...)`, or `FILTER` over a variable. It doesn't check calculated tables, role filters, user-defined functions or dynamic format strings.
- `KEEPFILTERS(FILTER('Product', ...))` still filters the whole table, so the finding stays.
- A condition that starts with a measure, such as `FILTER(Sales, [Total Sales] > 500)`, belongs to [Filter measure values by columns, not tables](filter-measure-values-by-columns.md). Follow that page: `KEEPFILTERS([Total Sales] > 500)` isn't valid.

## Related rules

- [Filter measure values by columns, not tables](filter-measure-values-by-columns.md)
- [Use the TREATAS function instead of INTERSECT for virtual relationships](use-the-treatas-function-instead-of-intersect.md)
- [Column references should be fully qualified](dax-columns-fully-qualified.md)

## Links

- [Avoid using FILTER as a filter argument in DAX](https://learn.microsoft.com/dax/best-practices/dax-avoid-avoid-filter-as-filter-argument)
- [KEEPFILTERS function (DAX)](https://learn.microsoft.com/dax/keepfilters-function-dax)
- [DAX query view](https://learn.microsoft.com/power-bi/transform-model/dax-query-view)
- [Filter columns, not tables, in DAX (SQLBI)](https://www.sqlbi.com/articles/filter-columns-not-tables-in-dax/)
