# Minimize Power Query transformations

A table's query joins, groups, sorts, adds columns or runs its own SQL. If the source can't do that work for Power Query, refresh gets slower.

## What it checks

The Power Query code of each table's partitions, and of the queries and functions that code uses, such as a staging query that isn't loaded. A partition gets a finding if any of it contains one of these:

- `Table.Combine`, `Table.Join`, `Table.NestedJoin`, `Table.Group`, `Table.Sort`, `Table.Distinct`, `Table.AddColumn`, `Table.Pivot`, `Table.Unpivot` or `Table.UnpivotOtherColumns`
- SQL written in the query: `Value.NativeQuery`, `OleDb.Query`, `Odbc.Query`, or a `Query` option, with SQL text or the name of a step that has it, as in `Sql.Database("server", "dw", [Query="SELECT ..."])`

The finding names the partition and its table. For a table whose partitions were made by an incremental refresh policy, it names the table and reads the policy's query. A partition is the part of a table that refresh loads, and most tables have one. In the Power Query Editor these steps are called **Append Queries**, **Merge Queries**, **Group By**, **Pivot Column**, **Unpivot Columns**, **Remove Duplicates**, a sort, or an added column such as **Custom Column**.

There is one finding per partition, however many steps match. The note lists the functions it found, each once. If one is in another query, the note says where: `Table.Sort, Table.Group (in Staging)`. SQL in a `Query` option is listed as `a native query`.

The rule sees that a step is there. It can't see whether the step is slow, so treat the finding as a question to check.

## Why it matters

Power Query tries to turn your steps into one query that the source runs. This is called query folding. A database is good at joining and grouping, and then only the result travels. A step that can't fold runs in the Power Query engine instead, on your computer or on the gateway, and so do most of the steps after it.

- **Import tables**: joins, groupings, sorts and removing duplicates need a lot of memory when they don't fold. On a few thousand rows you won't notice. On millions, refresh can become slow or run out of memory. Visuals aren't slower, because they read the loaded table.
- **Incremental refresh**: if the filter on `RangeStart` and `RangeEnd` doesn't reach the source, each partition can read the whole table.
- **DirectQuery tables**: the query has to fold. Here a complex query slows every visual that uses the table.

If all the steps fold, this finding costs you little or nothing.

## Example

Before:

```tmdl
table Orders

	partition Orders = m
		mode: import
		source =
				let
				    Source = Sql.Database("server", "dw"),
				    Orders = Source{[Schema = "dbo", Item = "Orders"]}[Data],
				    Customers = Source{[Schema = "dbo", Item = "Customers"]}[Data],
				    Capitalized = Table.TransformColumns(Orders, {{"Channel", Text.Proper, type text}}),
				    Merged = Table.NestedJoin(Capitalized, {"CustomerID"}, Customers, {"CustomerID"}, "Customer", JoinKind.LeftOuter),
				    Expanded = Table.ExpandTableColumn(Merged, "Customer", {"Region"}),
				    Sorted = Table.Sort(Expanded, {{"OrderDate", Order.Ascending}})
				in
				    Sorted
```

`Text.Proper` (**Capitalize Each Word**) never folds. The join and the sort could have, but they come after it, so Power Query does them itself.

After, with a view in the database that does the same work:

```text
CREATE VIEW dbo.vw_Orders AS
SELECT o.OrderID, o.CustomerID, o.OrderDate, o.Amount,
       UPPER(LEFT(o.Channel, 1)) + LOWER(SUBSTRING(o.Channel, 2, LEN(o.Channel))) AS Channel,
       c.Region
FROM dbo.Orders AS o
LEFT JOIN dbo.Customers AS c ON c.CustomerID = o.CustomerID;
```

```tmdl
table Orders

	partition Orders = m
		mode: import
		source =
				let
				    Source = Sql.Database("server", "dw"),
				    Orders = Source{[Schema = "dbo", Item = "vw_Orders"]}[Data]
				in
				    Orders
```

The source table `Orders` has only the five columns the view takes from it, so the result has the same columns, and the database does the join. The sort is gone because nothing needs it. The `Channel` line in the view works for one-word values such as "online".

## How to fix it

First find out whether there is a problem:

1. In Power BI Desktop, select **Transform data** on the **Home** tab, then select the table's query.
2. Under **Applied Steps**, right-click the last step. If **View Native Query** is available, look at the SQL it shows. If your joins and groupings are in it, the source does the work and you can stop here.
3. If it's grayed out, go up step by step to the last one where it's available. The next step is the one that stops folding. Not every connector has this option. For those, use **Diagnose Step** on the **Tools** tab, which shows what was sent to the source.

Then change what you found. **A column that is renamed, missing or of another type afterwards can break the relationships, measures and visuals that use it.** Keep the names and types the same. TrailsBI's Lineage view shows what uses each column.

1. **Delete sorts nothing needs.** The model stores rows in its own order, so a sort isn't kept. Set the order in the visual, or with **Sort by column**. Keep a sort that a later step depends on, such as **Keep Top Rows**, **Remove Duplicates** or an index column.
2. **Move the step that stops folding.** Put it after the joins, groupings and filters, if the result stays the same. In the example, capitalizing last lets the join fold. The refresh gets faster, but the finding stays, because the join is still in the query.
3. **Move the work to the source.** Create a view with the joins, groupings and added columns, as in the example. Then point the navigation step at the view and delete the steps it replaces. The account that refreshes the model needs permission to read the view. If you can't create views, ask whoever runs the database.
4. **Move handwritten SQL into a view too.** Steps added after a SQL statement usually don't fold.
5. Select **Close & Apply** and refresh. Compare the number of rows and a few totals with the old version, and time the refresh.
6. Publish. **If the table uses incremental refresh, publishing the model again from Desktop removes the partitions and data already in the service.** The next refresh loads the whole history again. On Premium capacity, a tool such as ALM Toolkit can deploy the change without that.

In a PBIP project, the query is under `partition` in the table's `.tmdl` file, in `definition/tables`. Save the project in Desktop before you edit the file. Then select **Apply external changes** in Desktop's banner, which discards anything you didn't save there. Before the August 2026 release, close the project first and reopen it after. `trailsbi diff` compares the two versions of the project, but it doesn't load data, so step 5 is still needed.

### If you have to keep the SQL

For some sources, including SQL Server, PostgreSQL, Snowflake, Google BigQuery, Amazon Redshift and SAP HANA, later steps can fold on top of your SQL if you turn it on:

```powerquery
let
    Source = Sql.Database("server", "dw"),
    Orders = Value.NativeQuery(
        Source,
        "SELECT OrderID, OrderDate, Amount FROM dbo.Orders",
        null,
        [EnableFolding = true]
    ),
    Filtered = Table.SelectRows(Orders, each [OrderDate] >= #datetime(2027, 1, 1, 0, 0, 0))
in
    Filtered
```

In this example `OrderDate` is a date/time column. Power Query wraps your SQL in another `SELECT`, so SQL that can't be a subquery, such as one that starts with `WITH` in SQL Server, gives an error.

The finding stays, since the rule looks for `Value.NativeQuery`.

## When to leave it

- All the steps fold.
- The table is small, or refresh is comfortably fast.
- The source can't do the work: Excel and CSV files have no query engine, and a join between two different sources can't run in either one alone.
- The SQL does all the work and no steps follow it. A view is easier to reuse and maintain, but it won't be faster by itself.
- A sort on a very large import table was added on purpose, to make the table compress better. Compare the model's size with and without it.
- You can't change the source. DAX calculated columns are not a better place for the same work.

## Good to know

- Some steps that stop folding give no finding. `Table.TransformColumns` with `Text.Proper`, the real cause in the example, isn't on the list. Neither are `Table.AddIndexColumn`, `Table.Buffer` and `Table.FuzzyNestedJoin`. No finding doesn't mean the query folds.
- Moving steps to a staging query doesn't clear the finding, and doesn't make the refresh faster. Several tables that use the same staging query each get the finding.
- If the query refers to another table that is loaded, that table's steps aren't added to this finding. The other table gets its own.
- Steps you commented out don't count.
- Text comparison can change when a step moves. Power Query treats "ABC" and "abc" as different, and many databases don't. Check joins, groupings and removed duplicates on text columns.
- Incremental refresh can work with your own SQL if `RangeStart` and `RangeEnd` are part of the SQL text. For the real-time DirectQuery option, the query has to fold.

## Related rules

- [Large tables should be partitioned](large-tables-should-be-partitioned.md)
- [Reduce number of calculated columns](reduce-number-of-calculated-columns.md)
- [Unpivot pivoted (month) data](unpivot-pivoted-month-data.md)

## Links

- [Query folding guidance in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/power-query-folding)
- [Query folding examples in Power Query](https://learn.microsoft.com/power-query/query-folding-examples)
- [Query folding on native queries](https://learn.microsoft.com/power-query/native-query-folding)
- [Configure incremental refresh and real-time data for Power BI semantic models](https://learn.microsoft.com/power-bi/connect-data/incremental-refresh-overview)
