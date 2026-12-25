# Reduce usage of calculated tables

A table built with DAX from tables already in the model is stored as extra data and rebuilt after they refresh. Large ones cost memory and refresh time.

## What it checks

Tables made with a DAX expression (in TMDL, a partition of type `calculated`) that reads another table, a column or a measure of the model. Size doesn't count, so a ten-row summary is reported like a copy of your fact table. Hidden tables are included.

Each finding names one table and has no note. These aren't reported:

- Field parameters: `NAMEOF` only names a field, so it doesn't count as reading it.
- Date tables made with `CALENDAR` or `CALENDARAUTO`, also when `CALENDAR` takes its first and last date from your data.
- Tables that read nothing from the model, such as a typed-in list, a numeric range made with `GENERATESERIES`, or an empty table that only holds measures.
- The date tables that Power BI generates for **Auto date/time**. [Remove auto-date table](remove-auto-date-table.md) covers those.
- Calculation groups.

## Why it matters

How much it matters depends on the number of rows. A summary with a few hundred rows costs almost nothing. A calculated table with millions of rows can cost a lot:

- **Size.** The result is stored in the model next to the tables it was made from. A filtered copy of `Sales` holds those rows a second time.
- **Refresh.** The table is recalculated when a table it reads from is refreshed. If `Sales` has incremental refresh and loads only the last few days, a calculated table made from it is still worked out from all of `Sales`.
- **Memory.** A complex expression may need the whole result in memory, uncompressed, before it's stored. SQLBI says this is rarely a problem for tables of tens of thousands of rows or fewer.
- **Reuse.** The logic lives in this one model. A view or table in the source can serve other models too.

Compression isn't the problem: a calculated table compresses like an imported one with the same data. Nor are the numbers wrong because a table is calculated.

## Example

Before, a monthly summary made with DAX:

```tmdl
table 'Monthly Sales'

	column CustomerKey
		dataType: int64
		sourceColumn: Sales[CustomerKey]

	column OrderMonth
		dataType: dateTime
		sourceColumn: Sales[OrderMonth]

	column 'Sales Amount'
		dataType: decimal
		sourceColumn: [Sales Amount]

	partition 'Monthly Sales' = calculated
		mode: import
		source = SUMMARIZECOLUMNS(Sales[CustomerKey], Sales[OrderMonth], "Sales Amount", SUM(Sales[NetAmount]))
```

After, the same table made with Power Query from the source:

```tmdl
table 'Monthly Sales'

	column CustomerKey
		dataType: int64
		sourceColumn: CustomerKey

	column OrderMonth
		dataType: dateTime
		sourceColumn: OrderMonth

	column 'Sales Amount'
		dataType: decimal
		sourceColumn: Sales Amount

	partition 'Monthly Sales' = m
		mode: import
		source =
				let
					Source = Sql.Database("sql01", "Shop"),
					Sales = Source{[Schema = "dbo", Item = "Sales"]}[Data],
					Grouped = Table.Group(
						Sales,
						{"CustomerKey", "OrderMonth"},
						{{"Sales Amount", each List.Sum([NetAmount]), Currency.Type}}
					)
				in
					Grouped
```

The table and column names are the same. The grouping is now a Power Query step, which a source such as SQL Server can do itself, so only the summary rows are loaded. The table is still stored in the model. What you save is the DAX calculation after each refresh, and `Sales` itself if nothing else needs its detail.

## How to fix it

First decide whether you need the table. In TrailsBI's Lineage view, look at what uses it.

| The table is | Do this |
| --- | --- |
| Used by nothing | Delete it |
| A summary of a table that stays in the model | Use a measure such as `SUM(Sales[NetAmount])` and group by the dimensions in the visual |
| A filtered copy | Add a column such as `Is Large Order` to the original in Power Query, and filter by it |
| Two tables put together with `UNION` | Use **Append queries** in Power Query, and turn off **Enable load** for the two originals if nothing else needs them |
| A large table you do need | Build it in the source or in Power Query, as below |

### Replace it with a Power Query table

**Deleting the old table breaks the visuals, measures and roles that use it until the new one has its name.** Its relationships, calculated columns, hierarchies, column formats and descriptions are lost with it. Work on a copy of the project, and note these first.

1. On the **Home** tab, select **Transform data**. Connect to a view that already has the result, or right-click the query of the original table and select **Reference**, then add the steps. For a summary, that's **Group by**.
2. Give the new query a temporary name. Use exactly the old column names, and set the same data types.
3. Select **Close & Apply**. Compare the row count and the totals of the old and new tables.
4. If the old table holds measures, move them: select each one and choose another **Home table** on the **Measure tools** tab.
5. Delete the old table, then give the new one the old name. Visuals and DAX refer to a table and its columns by name, so they find it again.
6. Create the relationships again with **Manage relationships** on the **Modeling** tab, with the same direction and cardinality. Put back calculated columns, sort columns, formats, hierarchies, hidden columns and role filters.
7. Refresh, and open each report page that Lineage listed. Reports in other files that connect to this model need checking too.
8. If the model is already published, publish or deploy to a test workspace first. Users in the Fabric community report the error "Changing the partition type from or to PartitionType.Calculated is not allowed" after a calculated table was replaced by an ordinary one with the same name. If you get it, keep the new table under a different name and point the visuals and DAX to it.

In a PBIP project, `trailsbi diff` compares the copy with the original and shows what changed. It doesn't calculate the numbers: step 3 does that.

Changing only `calculated` to `m` in the `.tmdl` file isn't enough. The expression has to become Power Query, and each `sourceColumn` has to name a column of the query, as in the example. Power BI can also refuse the change on an existing table, with the error in step 8, so follow the steps above.

## When to leave it

- **Small tables.** A list of the distinct values of a column, for a slicer, or a summary with a few hundred rows. Replacing it saves nothing you would notice.
- **A second copy of a small dimension**, such as `Ship Date = 'Date'`, so that each date has its own active relationship. Microsoft recommends a calculated table for this in Import models.
- **Totals that row-level security must not filter.** A small summary table lets a measure compare a region with all regions. See the warning below.
- **Logic that needs DAX**, such as a table built from measures or from calculated columns. Power Query can't see either.

## Good to know

- The "after" table above clears this finding but gets another: [Minimize Power Query transformations](minimize-power-query-transformations.md) reports any query with `Table.Group`, even when the source does the grouping. A view in the source that already has the summary avoids both.
- **What a DAX user-defined function reads counts too.** A table made with `CALENDAR` is still reported if it also copies a table, as in `CROSSJOIN(CALENDARAUTO(), Store)`.
- A calculated table doesn't react to slicers. It's worked out at refresh, and a slicer only filters the stored rows. If the result has to follow the reader's selection, you need a measure.
- Row-level security on `Sales` isn't applied while a calculated table is made from it. The new table has everyone's rows, and a role limits them only through a filter on that table or an active relationship from a filtered one. A Power Query copy is no different. Check any copy of a secured table with **View as** on the **Modeling** tab.
- Power Query compares text by upper and lower case, and DAX normally doesn't. `Table.Group` can give two rows for "North" and "north" where DAX gives one. If the source does the grouping, its own rules apply.
- If a calculated table reads DirectQuery tables, its result is still imported. It shows new data only after the model is refreshed.

## Related rules

- [Reduce number of calculated columns](reduce-number-of-calculated-columns.md)
- [Minimize Power Query transformations](minimize-power-query-transformations.md)
- [Remove auto-date table](remove-auto-date-table.md)
- [Tables not used in the report](tables-not-used-in-reports.md)

## Links

- [Use calculated tables in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-calculated-tables)
- [Active vs inactive relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-active-inactive)
- [Row-level security (RLS) guidance in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/rls-guidance)
- [Storage differences between calculated columns and calculated tables (SQLBI)](https://www.sqlbi.com/articles/storage-differences-between-calculated-columns-and-calculated-tables/)
