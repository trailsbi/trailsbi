# Remove unnecessary columns

A hidden column that nothing in the model refers to still takes memory and refresh time. Check your reports before you remove it.

## What it checks

A column is listed when it's hidden, or its table is hidden, and nothing in the semantic model refers to it:

- no DAX: measures, calculated columns and tables, calculation items, functions, detail rows, KPIs
- no relationship, active or inactive
- no hierarchy, and no other column uses it for **Sort by column**
- no row-level or object-level security
- no field parameter, dynamic M query parameter, calendar or aggregation needs it

The finding names the column and its table. It has no note.

**The rule doesn't look at visuals or pages.** A hidden column that a visual, a filter or a drillthrough page uses is listed too. The one thing it reads from the reports in your project is the DAX of their own measures: a column named there isn't listed. So the finding means "the model doesn't need it", not "you can delete it".

## Why it matters

In an import model, each column is read from the source at refresh and stored in memory, hidden or not. Hiding only takes it out of the field list.

What you gain depends on the column:

- **Many distinct values:** IDs, GUIDs, timestamps and free text on a large fact table can take a real share of the model. Start here.
- **Few distinct values:** a flag or a status compresses well. Removing it saves little.
- **Small tables:** the gain is mostly a tidier model.

This is about size and refresh, not wrong numbers. In a DirectQuery table the data isn't stored, so there it's only tidying.

## Example

`Row GUID` came along with the source table. It's hidden, and nothing uses it.

Before:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	column Amount
		dataType: decimal
		isHidden
		sourceColumn: Amount

	column 'Row GUID'
		dataType: string
		isHidden
		sourceColumn: Row GUID

	partition Sales = m
		mode: import
		source =
				let
				    Source = Sql.Database("sql.contoso.com", "Shop"),
				    Orders = Source{[Schema="dbo",Item="Sales"]}[Data]
				in
				    Orders
```

After:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	column Amount
		dataType: decimal
		isHidden
		sourceColumn: Amount

	partition Sales = m
		mode: import
		source =
				let
				    Source = Sql.Database("sql.contoso.com", "Shop"),
				    Orders = Source{[Schema="dbo",Item="Sales"]}[Data],
				    #"Removed Columns" = Table.RemoveColumns(Orders, {"Row GUID"})
				in
				    #"Removed Columns"
```

The column is gone from the table, and the query no longer loads it. `Amount` is hidden too, but a measure uses it, so it was never listed.

## How to fix it

### 1. Check that no report uses it

**Removing a column breaks every visual and filter that uses it.**

1. Open the column in TrailsBI's Lineage view. If a visual, filter or page uses it, keep it, or change the report first.
2. See whether it's also listed under [Columns not used in the report](columns-not-used-in-reports.md). That rule does read the reports in your project. A column on both lists is the safest to remove.
3. Think of what isn't in the project: other reports on the same semantic model, Excel workbooks, paginated reports, saved DAX queries. Ask their owners.

### 2. Start with the large ones

If the list is long, run this in **DAX query view**:

```dax
EVALUATE
COLUMNSTATISTICS()
ORDER BY [Cardinality] DESC
```

It shows the number of distinct values in each column, and the longest text. Listed columns near the top are usually worth the most.

### 3. Remove it

Keep a copy of the file, or commit the project, first.

**A column that comes from Power Query:**

1. Select **Transform data** and open the table's query.
2. Go to the last step. On the **Home** tab, select **Choose columns**, clear the columns you don't need and select **OK**. Removing them earlier can break a later step that names them.
3. If other queries reference this one, check that they don't need the column. They lose it too.
4. Select **Close & Apply**.

If the source is a database view you control, you can leave the column out there instead. First take it out of any query step that names it.

**A calculated column:** right-click it in the **Data** pane and select **Delete from model**.

**A column of a calculated table:** take it out of the table's formula.

**In a PBIP project:** save in Desktop, then open the table's `.tmdl` file under `definition/tables`. Delete the `column` block, and add the step to the query in `partition`, as in the example. Without that step the query still returns the column. Search the project for other places that name it, such as `perspectives` and `cultures`, and take it out there too. If the column has a `variation` block, Desktop made an automatic date table for it: delete that column in Desktop instead, so the table and its relationship go with it. Save, select **Apply external changes** in Desktop, and refresh the table.

### 4. Check the result

1. Refresh, and open the pages that use the table.
2. Run `trailsbi diff` on the old and new versions. It lists the removed columns and what the change affects.
3. Run TrailsBI again. If the removed column was calculated, hidden columns its formula used may be listed now.

## When to leave it

- **A report uses it.** Hiding a column that only a drillthrough, a tooltip or a filter needs is normal.
- **You'll need it soon.** Adding a column later is easy, though. "Maybe one day" isn't a strong reason on a large table.
- **It's the placeholder in a table that only holds measures**, such as `Column1`. It costs next to nothing.
- **The table uses incremental refresh.** Publishing from Desktop again removes the partitions and history in the service, so the next refresh loads everything. Wait until you publish other changes, or, on a Premium capacity, deploy only the model definition with a tool such as ALM Toolkit.
- **Incremental refresh uses it for Detect data changes.** That setting needs its date column kept in the model, and the rule doesn't see it. Open the table's **Incremental refresh** settings and check before you remove a column such as `LastUpdated`.

## Good to know

- **Power Query doesn't count as a use.** A date column that only your `RangeStart` and `RangeEnd` filter needs is listed. You can remove it in a step after the filter. The column for **Detect data changes** is different: keep it.
- **Whole-table references don't count either.** With `Copy = Sales`, or `UNION(Sales, Returns)`, no column is named, but removing one changes the result. `UNION` fails if the tables no longer have the same number of columns. Search your DAX for the table's name on its own.
- **Visible columns are never listed**, even if nothing uses them, unless the whole table is hidden. Unhiding a column clears the finding but fixes nothing.
- **Some columns are missed.** A column counts as used when only a measure nobody needs refers to it. It also does when DAX has the same name without a table, such as `[Code]`, even if a column of another table is meant.
- **Auto date/time doesn't count as a use.** A hidden date column is listed even when Power BI's automatic date table is related to it. The columns of those automatic tables are never listed.
- **Perspectives and translations don't count either.** They only show or rename the column.

## Related rules

- [Columns not used in the report](columns-not-used-in-reports.md)
- [Remove unnecessary measures](unnecessary-measures.md)
- [Remove redundant columns in related tables](remove-redundant-columns-in-related-tables.md)

## Links

- [Data reduction techniques for Import modeling](https://learn.microsoft.com/power-bi/guidance/import-modeling-data-reduction)
- [Choose or remove columns](https://learn.microsoft.com/power-query/choose-remove-columns)
- [COLUMNSTATISTICS function (DAX)](https://learn.microsoft.com/dax/columnstatistics-function-dax)
- [Incremental refresh and real-time data for semantic models](https://learn.microsoft.com/power-bi/connect-data/incremental-refresh-overview)
