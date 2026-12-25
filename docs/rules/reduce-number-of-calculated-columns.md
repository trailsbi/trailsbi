# Reduce number of calculated columns

The model has more than five calculated columns. They add to refresh time and memory, and many could be a measure or a Power Query column.

## What it checks

The rule counts the calculated columns in the whole model and reports when there are more than five. You get one finding, on the model, with the count as its note: "6 calculated columns". It doesn't list them; "How to fix it" shows how to.

A calculated column is one with its own DAX formula, hidden or visible. These don't count:

- the columns that a calculated table's formula returns (a column you add to that table afterwards does count)
- the date tables Power BI generates for auto date/time

## Why it matters

In an import model, a calculated column costs you in two places:

- **Refresh.** Its values are worked out after the tables have loaded, for every row. That also holds with incremental refresh: SQLBI notes that adding a few rows recalculates the column for the whole table.
- **Memory.** The engine picks the sort order that compresses a table best without looking at calculated columns, so they often compress less well than loaded ones.

How much depends on the table. In a SQLBI test on 12 million rows, one column took 2.0 MB as a calculated column and 0.5 MB from Power Query. The whole model still got bigger, because other columns then compressed worse. So moving one column is no guaranteed saving. Removing a column you don't need is.

Five is a rule of thumb, not a limit. Six columns on a 500-row product table cost next to nothing. One on a large fact table can matter, and the rule won't mention it.

## Example

Before, `Sales` has six calculated columns:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Line Total])

	measure 'Total Margin' = SUM(Sales[Margin])

	column 'Line Total' = Sales[Quantity] * Sales[Unit Price]

	column 'Line Cost' = Sales[Quantity] * Sales[Unit Cost]

	column Margin = Sales[Line Total] - Sales[Line Cost]

	column 'Order Month' = FORMAT(Sales[Order Date], "yyyy-mm")

	column 'Size Band' = IF(Sales[Quantity] >= 10, "Large", "Small")

	column 'First Order' = CALCULATE(MIN(Sales[Order Date]), ALLEXCEPT(Sales, Sales[Customer Key]))
```

After, one is left:

```tmdl
table Sales

	measure 'Total Sales' = SUMX(Sales, Sales[Quantity] * Sales[Unit Price])

	measure 'Total Margin' = SUMX(Sales, Sales[Quantity] * (Sales[Unit Price] - Sales[Unit Cost]))

	column 'Size Band'
		dataType: string
		summarizeBy: none
		sourceColumn: Size Band

	column 'First Order' = CALCULATE(MIN(Sales[Order Date]), ALLEXCEPT(Sales, Sales[Customer Key]))
```

- `Line Total`, `Line Cost` and `Margin` were only summed, so the measures do the arithmetic.
- `Order Month` is gone. Visuals use the month in the related `Date` table.
- `Size Band` is used in a slicer, so it stays a column, now made by a step in the table's query:

```powerquery
#"Added Size Band" = Table.AddColumn(Typed, "Size Band", each if [Quantity] >= 10 then "Large" else "Small", type text)
```

- `First Order` looks at the customer's other rows. That is a fair use of DAX, so it stays.

## How to fix it

You don't have to get to five. Start with the largest tables.

### List the columns

Run this in **DAX query view**:

```dax
EVALUATE
SELECTCOLUMNS(
    FILTER(INFO.VIEW.COLUMNS(), [Expression] <> ""),
    "Table", [Table],
    "Column", [Name],
    "Formula", [Expression]
)
ORDER BY [Table], [Column]
```

With auto date/time on, the list also has the columns of Power BI's own date tables. Ignore those. In a project (PBIP), look for `column ... =` in the files under `definition/tables`.

### Decide for each one

Look the column up in TrailsBI's Lineage view to see which visuals, measures and relationships use it.

| How it's used | What to do |
| --- | --- |
| Nothing uses it | Delete it |
| Only summed or averaged | Make it a measure |
| Copies a column of a related table | Use the related table's column |
| In a slicer, filter, axis or relationship, and worked out from its own row | Make it in the source or in Power Query |
| Needs other rows, other tables or a measure | Usually leave it |

**Deleting a calculated column breaks the visuals and formulas that still use it, and takes its relationships with it.** Move everything off it first, and keep a copy of the file. Reports in other files that connect to this model aren't in the project, so ask their owners.

### Turn it into a measure

1. Select the table, then **New measure**. Use `SUMX` for a sum and `AVERAGEX` for an average, with the column's formula inside.
2. Put the old and new values side by side in a table visual, and compare the rows and the total.
3. Replace the column with the measure in your visuals and other formulas. A measure can show a value, but it can't be a slicer's field or what a visual groups by.
4. Right-click the column and select **Delete from model**.

### Move it to Power Query

1. Select **Transform data**, then the table's query.
2. On the **Add Column** tab, select **Custom Column**. Write the formula in M under a temporary name, such as `Size Band new`, and set its data type.
3. If the source is a database, check that the query still folds: right-click the last step and see if **View Native Query** is available. If it was available on the step before and isn't on the new one, the new step has probably stopped folding, and refresh can get slower than it was. Some connectors never offer it, so there it tells you nothing.
4. Select **Close & Apply**. The table loads again.
5. Compare the two columns in a table visual, with a row count next to them.
6. Note the old column's settings: format, default summarization, data category, description, display folder, hidden or not, **Sort by column** (its own, and other columns sorted by it), relationships and hierarchies. They go when you delete it.
7. Delete the old column, then rename the new one to exactly the old name in the **Data** pane, in the same sitting. In between, visuals and formulas that use the column show errors. They look for the name, so they work again after the rename.
8. Set everything you noted again, and check the visuals before you save.

In a project (PBIP), you can replace steps 4 to 8 and keep the column's settings. Save in Desktop and commit first: applying outside changes throws away what you haven't saved there. In `definition/tables/<table>.tmdl`, add the step to the partition's query, remove the `= formula` from the column, and give it a `dataType` and a `sourceColumn`, as in the example. Save, select **Apply external changes** in Desktop's banner (before August 2026, reopen the project), and refresh the table.

M isn't DAX. `null >= 10` gives an error inside an `if` in M, where DAX treats a blank as 0. M also tells "Red" from "red", and DAX normally doesn't. Handle both in the formula.

### Check the result

1. Run `trailsbi diff` on the old and new versions to see what changed and what it affects.
2. Open the pages that used the columns and compare the totals with the old file.
3. Compare the refresh time before and after.

## When to leave it

- The tables are small and refresh is quick.
- The formula needs what only DAX has: a measure, other rows of the loaded table, or a parent-child path (`PATH`). Doing the same in Power Query can be slower.
- A measure would be too slow. A heavy calculation stored per row can make visuals faster, at the cost of refresh.
- The column depends on who is looking, with **Expression Context** set to **User Context**. Power Query can't do that.

## Good to know

- **It doesn't know the size of your tables.** It counts columns and nothing else, so read the finding as a prompt to look, not as a measured problem.
- **DirectQuery and Direct Lake columns count too.** They normally aren't stored: they're worked out when a visual asks, so the cost is slower visuals, not refresh or memory. Creating the column in the source is the better move there.
- **Large models with incremental refresh.** Adding a Power Query column means loading the whole table again, history included. Plan it for a quiet time.

## Related rules

- [Reduce usage of calculated columns that use the RELATED function](reduce-usage-of-calculated-columns-that-use-the-related-function.md)
- [Reduce usage of calculated tables](reduce-usage-of-calculated-tables.md)
- [Minimize Power Query transformations](minimize-power-query-transformations.md)

## Links

- [Data reduction techniques for Import modeling](https://learn.microsoft.com/power-bi/guidance/import-modeling-data-reduction)
- [Using calculated columns in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-calculated-columns)
- [Comparing DAX calculated columns with Power Query computed columns (SQLBI)](https://www.sqlbi.com/articles/comparing-dax-calculated-columns-with-power-query-computed-columns/)
- [INFO.VIEW.COLUMNS function (DAX)](https://learn.microsoft.com/dax/info-view-columns-function-dax)
