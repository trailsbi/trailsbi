# Filter measure values by columns, not tables

A CALCULATE tests a measure against every row of a whole table. It can be slow, and on a fact table it often tests the wrong thing.

## What it checks

Measures, calculated columns and calculation items where `CALCULATE` or `CALCULATETABLE` has a filter that is `FILTER` over a whole table, and the condition starts with a measure:

```dax
CALCULATE([Total Sales], FILTER(Customer, [Total Sales] > 1000))
```

It can be any of the filters, also inside `KEEPFILTERS` or stored in a variable. Parentheses or `NOT` before the measure make no difference.

The finding names the measure, column or calculation item, and its table. It has no note, and an expression with several such filters gives one finding.

`FILTER` itself is needed here: `CALCULATE([Total Sales], [Total Sales] > 1000)` isn't valid, because a condition without `FILTER` can't use a measure. The finding is about what `FILTER` goes through: a table instead of the values of a column.

## Why it matters

**Speed.** `FILTER` works out the measure once for each row, with a filter on every column of that row. The more rows and columns, the more work. `VALUES(Customer[Customer Key])` has one column, so each step is lighter. The result is lighter too: `CALCULATE` gets a list of keys instead of whole rows. On a small dimension you may not notice. On a fact table with millions of rows, it can make a visual very slow.

**Numbers.** On a dimension such as `Customer`, the formula usually tests what you meant: the sales of each customer. On a fact table it tests each row of the table. `FILTER(Sales, [Total Sales] > 500)` doesn't find orders over 500. It finds single order lines over 500. If two lines are the same in every column, it adds them up and tests the sum.

Start with the findings on fact tables.

## Example

Before:

```tmdl
table Sales

	measure 'Sales to Large Customers' = CALCULATE([Total Sales], FILTER(Customer, [Total Sales] > 1000))

	measure 'Sales on Large Orders' = CALCULATE([Total Sales], FILTER(Sales, [Total Sales] > 500))
```

After:

```tmdl
table Sales

	measure 'Sales to Large Customers' = CALCULATE([Total Sales], FILTER(VALUES(Customer[Customer Key]), [Total Sales] > 1000))

	measure 'Sales on Large Orders' = CALCULATE([Total Sales], FILTER(VALUES(Sales[Order Number]), [Total Sales] > 500))
```

The first measure still tests each customer, using one column. The second now tests each order instead of each order line, so its numbers change. An order with two lines of 300 was left out before and is counted now.

## How to fix it

**The column you choose decides what is tested, so it can change the numbers.** Finish this sentence first: "keep each ... where the measure is over the limit".

| Keep each | Go through |
| --- | --- |
| customer | `VALUES(Customer[Customer Key])` |
| order | `VALUES(Sales[Order Number])` |
| country | `VALUES(Customer[Country])` |
| customer and product together | `SUMMARIZE(Sales, Customer[Customer Key], 'Product'[Product Key])` |
| row of the fact table | no measure: see [below](#conditions-on-one-row) |

To keep a dimension's numbers as they are, use its key. A name isn't safe: two customers called Maria Garcia would be tested as one.

1. In **DAX query view**, right-click the measure in the **Data** pane and select **Quick queries** > **Define and evaluate**. You get a query with the formula in it, so you can try a change before saving it.
2. Replace the table in `FILTER` with `VALUES` of the column you chose. Leave the condition as it is.
3. Compare the old and new results, grouped by one or two columns your reports use. Look at the totals too.
4. Save it with **Update model: Overwrite measure** above the formula. For a calculated column or a calculation item, edit it in the formula bar instead (calculation items are in **Model view**).

In a PBIP project you can edit the expression in the table's `.tmdl` file, under `definition/tables`. If the project is open in Desktop, save it there first, then edit the file and select **Apply external changes** in Desktop (August 2026 release or later; in older ones, close and reopen the project). Applying discards anything you haven't saved in Desktop.

TrailsBI's Lineage view shows which visuals and measures use the one you changed, so you know what to check. `trailsbi diff` compares the two versions of the project. Neither calculates the numbers: step 3 does that.

### If the total changes on a dimension

Look for sales whose customer isn't in `Customer`. Power BI groups them under a blank customer. `FILTER(Customer, ...)` never includes it, but `VALUES` does, so it's counted when it passes the test. Use `DISTINCT(Customer[Customer Key])` to leave it out as before, or better, add the missing customers.

### Conditions on one row

If you did mean each row of the fact table, write the condition with columns. It then needs no `FILTER`:

```dax
CALCULATE([Total Sales], KEEPFILTERS(Sales[Quantity] * Sales[Net Price] > 500))
```

`KEEPFILTERS` keeps the reader's own selection on those columns. [Filter column values with proper syntax](filter-column-values.md) explains when you need it.

### Conditions with a measure and a column

If the parts are joined with `&&`, and the column has one value for each thing you test (a customer has one country), give the column its own filter:

```dax
CALCULATE(
    [Total Sales],
    FILTER(VALUES(Customer[Customer Key]), [Total Sales] > 1000),
    KEEPFILTERS(Customer[Country] = "France")
)
```

Don't split parts joined with `||`: two filters mean "and", so the result would change. Go through both columns instead, with `SUMMARIZE(Customer, Customer[Customer Key], Customer[Country])` in place of `VALUES`.

## When to leave it

- **The table is a small dimension and the numbers are right.** The gain may be too small to measure.
- **The table has one column, or no single column identifies what you test.** There is little to gain, or no simple column to use.
- **The filter has to reach other tables.** A filter made of `Sales` rows also limits the `Customer` and `Product` rows those sales belong to. A filter on `Sales[Order Number]` doesn't do that across a single-direction relationship. If the measure relies on it, keep the table and add a comment that says so.
- **The formula runs row by row on the same table**, as in a calculated column on `Customer`, or a `CALCULATE` written directly inside `SUMX(Customer, ...)`. `FILTER(Customer, ...)` there replaces the filter from the current row. A filter on the key alone leaves the row's other columns filtered, so the result can change.

## Good to know

- A condition that starts with a column belongs to [Filter column values with proper syntax](filter-column-values.md), even if a measure comes later: `FILTER(Customer, Customer[Country] = "France" && [Total Sales] > 1000)`. The steps on this page still fit that formula.
- The rule only looks at how the condition starts, so it misses `1000 < [Total Sales]` and `ISBLANK([Total Sales])`. In a calculation item, `SELECTEDMEASURE() > 1000` counts like a measure.
- It doesn't report `FILTER(ALL(Customer), ...)`, `FILTER(VALUES(Customer), ...)` or `FILTER` over a variable, though these can go through a whole table too. `ALL` also ignores the reader's selection, so replacing it with `VALUES` of a column changes the result.
- `FILTER` outside a filter of `CALCULATE`, as in `COUNTROWS(FILTER(Customer, [Total Sales] > 1000))`, isn't reported. Calculated tables, role filters and DAX functions aren't checked.
- The measure is tested inside the reader's selection. In a visual by month, "customers over 1000" means over 1000 in that month, so the months don't add up to the total. This fix doesn't change that.

## Related rules

- [Filter column values with proper syntax](filter-column-values.md)
- [Measure references should be unqualified](dax-measures-unqualified.md)

## Links

- [Avoid using FILTER as a filter argument in DAX](https://learn.microsoft.com/dax/best-practices/dax-avoid-avoid-filter-as-filter-argument)
- [Understanding context transition in DAX (SQLBI)](https://www.sqlbi.com/articles/understanding-context-transition-in-dax/)
- [Blank row in DAX (SQLBI)](https://www.sqlbi.com/articles/blank-row-in-dax/)
- [DAX query view](https://learn.microsoft.com/power-bi/transform-model/dax-query-view)
