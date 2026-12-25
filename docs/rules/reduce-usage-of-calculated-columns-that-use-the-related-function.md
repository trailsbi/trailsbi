# Reduce usage of calculated columns that use the RELATED function

A calculated column copies values from a related table onto every row. That adds size and refresh time, and the relationship often makes the copy unnecessary.

## What it checks

Calculated columns whose DAX calls `RELATED`, anywhere in the formula. It makes no difference whether the column only copies a value, as in `RELATED('Product'[Category])`, or calculates with it, as in `Sales[Quantity] * RELATED('Product'[Unit Cost])`.

Comments, text in quotes and names don't count, and `related` in lower case does.

The finding names the column and its table. It has no note. Hidden columns count too, and the size of the table isn't considered. `RELATED` in a measure is fine and never gives a finding.

## Why it matters

In an import model, a calculated column is stored like any other column, one value per row. It costs more than a loaded one in two ways:

- **Size.** Calculated columns usually compress less well than columns that come from Power Query. In one SQLBI test on 12 million rows, the same column took about 2 MB as a calculated column and 0.5 MB from Power Query. The model as a whole still grew a little, because other columns then compressed worse, so don't expect every change to pay off.
- **Refresh.** Calculated columns are built after the Power Query tables have loaded. With incremental refresh, they are worked out for every row of the table, even if only a few rows are new.

The numbers aren't wrong, so this is not urgent. It matters on fact tables with millions of rows, or when a table has many such columns. On a table with a few thousand rows you won't notice.

`RELATED` gets its own rule because these columns are often easy to remove: the value is already in the model, one relationship away.

## Example

Before:

```tmdl
table Sales

	column Category = RELATED('Product'[Category])
		dataType: string

	column 'Line Cost' = Sales[Quantity] * RELATED('Product'[Unit Cost])
		dataType: decimal

	measure 'Total Cost' = SUM(Sales[Line Cost])
```

After:

```tmdl
table Sales

	measure 'Total Cost' = SUMX(Sales, Sales[Quantity] * RELATED('Product'[Unit Cost]))
```

Both calculated columns are gone. Visuals use `'Product'[Category]`, and the measure does the multiplication itself, with the same result.

## How to fix it

**Deleting the column breaks every visual, measure and role that still uses it.** Open the column in TrailsBI's Lineage view first to see what uses it, and keep a copy of the project. Row-level security filters are listed on the table, so check there too. Reports in other files that connect to this model aren't in the project, so ask their owners. Then choose by what the column does:

| The column | Do this |
| --- | --- |
| Copies a value, and the relationship is active | Use the related table's column |
| Is a number that you only add up | Move the calculation into a measure |
| Is needed on the row, for a slicer, a group or a relationship | Load it from the source or Power Query |
| Is on a dimension, such as a category name in `Product` | Load it from the source or Power Query |

### Use the related table's column

1. In each visual, slicer and filter that uses `Sales[Category]`, put `'Product'[Category]` in its place. Set filters, sorting and conditional formatting again where they used the old column, and update bookmarks.
2. Change the measures too, including those with `ALLEXCEPT` or `REMOVEFILTERS` on the old column. In a measure, `CALCULATE([Total Sales], 'Product'[Category] = "Bikes")` works without `RELATED`.
3. Compare the numbers. The new column filters every table related to `Product`, not only `Sales`. A budget table that ignored the old slicer can now respond to it. The slicer also lists categories that have no sales.
4. When nothing uses the old column, right-click it in the **Data** pane and select **Delete from model**.

### Move the calculation into a measure

1. Replace `SUM(Sales[Line Cost])` with `SUMX(Sales, Sales[Quantity] * RELATED('Product'[Unit Cost]))`. `SUMX` goes through the rows of `Sales`, so `RELATED` works there.
2. Compare the old and new totals, and the time the visual takes. The work now happens when a visual loads, not at refresh.
3. Replace the column in visuals with the measure, then delete the column.

### Load it from the source or Power Query

If the table comes from a database, a join in its view is the best place. If the value is itself a calculated column in the related table, Power Query can't see it, so load that column first. Otherwise:

1. Select **Transform data**, select the `Sales` query, then **Home** > **Merge Queries**.
2. Choose `Product`, click the key column in both tables, set **Join Kind** to **Left Outer** and select **OK**. The key columns need the same data type.
3. Select the expand icon on the new column, tick only the column you need, and clear **Use original column name as prefix**.
4. Give the new column a temporary name, such as `Category New`, and select **Close & Apply**.
5. Compare the two columns in a table visual. Then delete the calculated column and rename the new one to the old name in Power Query. Set its format, sort order, relationships and place in hierarchies again: deleting a column removes them.

In a PBIP project you can keep those settings. Save your work in Desktop first. Then add the merge to the table's query in its `.tmdl` file under `definition/tables`, and turn the calculated column into a loaded one: remove the formula after its name, remove `isDataTypeInferred` if it's there (only calculated columns have it), and add `sourceColumn`. If there is no `dataType` line, add that too.

```tmdl
	column Category
		dataType: string
		sourceColumn: Category
```

Leave its other lines as they are, such as `lineageTag`, `formatString` and `sortByColumn`. Save the file and select **Apply external changes** in Desktop, which discards anything you didn't save there. In versions before August 2026, close and reopen the project instead. Then refresh.

Whichever way you choose, run `trailsbi diff` on the two versions of the project to see what changed and what it affects. It doesn't calculate numbers, so compare a few totals yourself.

## When to leave it

- **The table is small.** The gain is too small to measure.
- **The merge would make refresh slower.** If the two tables come from different sources, the join can't be sent to a database and Power Query does it itself. On a large table that can cost more than the calculated column.
- **The table uses incremental refresh and the copied value changes.** A loaded value stays as it was in the periods that are no longer refreshed. If a product moves to another category, its old sales keep the old one until you refresh the whole table. A calculated column is worked out again for every row.
- **You can't change the source or the query**, and the value has to be on the row.
- **The measure would be slow.** On a very large table, a stored result can be the better choice for a calculation that every page uses. Measure both.

## Good to know

- Power Query is case sensitive and the model isn't. A relationship matches `ab1` with `AB1`, but a merge doesn't, and those rows get no value. Make the keys the same in both queries first if they are text.
- A merge repeats a row if its key occurs twice in the second table. If you merge a query that isn't the one behind the "one" side of the relationship, check that its keys are unique.
- In DirectQuery tables, calculated columns aren't stored but worked out in each query. The points about size and refresh don't apply there. The better place for the value is still the source.
- `RELATEDTABLE` and `LOOKUPVALUE` don't give a finding, though a column that uses `LOOKUPVALUE` to copy a value has the same costs.
- A column that calls a DAX user-defined function with `RELATED` inside it is reported too. The `RELATED` to replace is then in the function.
- The same column also counts toward [Reduce number of calculated columns](reduce-number-of-calculated-columns.md), which looks at the whole model.

## Related rules

- [Reduce number of calculated columns](reduce-number-of-calculated-columns.md)
- [Remove redundant columns in related tables](remove-redundant-columns-in-related-tables.md)
- [Consider a star-schema instead of a snowflake architecture](snowflake-schema-architecture.md)

## Links

- [Data reduction techniques for Import modeling](https://learn.microsoft.com/power-bi/guidance/import-modeling-data-reduction)
- [RELATED function (DAX)](https://learn.microsoft.com/dax/related-function-dax)
- [Left outer join](https://learn.microsoft.com/power-query/merge-queries-left-outer)
- [Comparing DAX calculated columns with Power Query computed columns (SQLBI)](https://www.sqlbi.com/articles/comparing-dax-calculated-columns-with-power-query-computed-columns/)
