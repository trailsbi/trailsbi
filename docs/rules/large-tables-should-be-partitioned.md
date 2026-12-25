# Large tables should be partitioned

A table with more than 25 million rows sits in one partition, so every refresh loads all of it again. Incremental refresh loads only the recent rows.

## What it checks

Tables that meet all of these conditions:

- the table's `Vertipaq_RowCount` annotation is above 25,000,000
- the table has exactly one partition
- the table's data is imported (storage mode Import or Dual)
- the table has no incremental refresh policy, and isn't a calculated table

The finding names the table. It has no note, so look at the annotation for the row count.

The row count isn't something Power BI writes in your project. A script puts it there, from VertiPaq Analyzer statistics (see "Good to know"). If the model has no such statistics, the rule doesn't run. A table without the annotation isn't checked.

## Why it matters

A partition is a part of a table that can be refreshed on its own. With one partition, a refresh that needs yesterday's orders loads ten years of them.

- **Time.** A scheduled refresh has to finish within two hours on shared capacity and five hours on Premium capacity. A table that keeps growing gets closer to that limit each month.
- **Memory.** A full refresh can need up to double the model's memory, because the old copy stays available until the new one is ready.
- **The source.** One long query is more exposed to a dropped connection or a timeout than several short ones, and it reads the same old rows again each time.

This is about refresh. The numbers are not wrong, and partitions don't make slow visuals fast. Too many small partitions can even slow queries down. If refresh is short and reliable, this finding can wait.

## Example

Before, `Sales` has 80 million rows in one partition:

```tmdl
table Sales

	column 'Order Date'
		dataType: dateTime
		sourceColumn: Order Date

	partition Sales = m
		mode: import
		source =
				let
					Source = Sql.Database("sql.contoso.com", "Sales"),
					Orders = Source{[Schema = "dbo", Item = "Orders"]}[Data]
				in
					Orders

	annotation Vertipaq_RowCount = 80000000
```

After, `expressions.tmdl` has the two parameters:

```tmdl
expression RangeStart = #datetime(2027, 3, 1, 0, 0, 0) meta [IsParameterQuery=true, Type="DateTime", IsParameterQueryRequired=true]

expression RangeEnd = #datetime(2027, 3, 5, 0, 0, 0) meta [IsParameterQuery=true, Type="DateTime", IsParameterQueryRequired=true]
```

And the table has a refresh policy, and a query filtered by date:

```tmdl
table Sales

	refreshPolicy
		policyType: basic
		rollingWindowGranularity: year
		rollingWindowPeriods: 10
		incrementalGranularity: day
		incrementalPeriods: 10
		sourceExpression =
				let
					Source = Sql.Database("sql.contoso.com", "Sales"),
					Orders = Source{[Schema = "dbo", Item = "Orders"]}[Data],
					#"Filtered Rows" = Table.SelectRows(Orders, each [Order Date] >= RangeStart and [Order Date] < RangeEnd)
				in
					#"Filtered Rows"

	column 'Order Date'
		dataType: dateTime
		sourceColumn: Order Date

	partition Sales = m
		mode: import
		source =
				let
					Source = Sql.Database("sql.contoso.com", "Sales"),
					Orders = Source{[Schema = "dbo", Item = "Orders"]}[Data],
					#"Filtered Rows" = Table.SelectRows(Orders, each [Order Date] >= RangeStart and [Order Date] < RangeEnd)
				in
					#"Filtered Rows"

	annotation Vertipaq_RowCount = 80000000
```

The policy keeps ten past years plus the current one, and refreshes the last ten days. The project still has one partition, which now holds only the few days you load in Desktop. The Power BI service makes the real partitions at the first refresh. The finding goes away because of the policy, even while the annotation holds the old count.

## How to fix it

**Read this before you start.** Incremental refresh changes how you work with the model:

- Rows older than the archive period leave the model. Set it at least as long as the oldest date your reports need.
- Rows older than the refresh period aren't loaded again. If an old order is corrected or deleted in the source, the model keeps the old version. If an order's date changes, the order can end up in the model twice.
- Publishing over the existing model replaces its data with the few days in your Desktop file. Until the first refresh finishes, reports show only those days, without a warning.
- The same happens each time you publish from Desktop later: the partitions and their data are removed, and the next refresh loads everything. To avoid that you need a metadata-only deployment, for example with ALM Toolkit, which takes a Premium, Premium Per User or Fabric workspace with the XMLA endpoint set to read/write.
- You can't download the model from the service as a `.pbix` afterwards. Keep your project.

Incremental refresh itself also works with Power BI Pro.

1. In Desktop, select **Transform data**. Under **Manage Parameters** > **New Parameter**, create `RangeStart` and `RangeEnd`. The names are case-sensitive and the type has to be **Date/Time**. Give them a few recent days, such as 1 and 5 March 2027.
2. Filter the table's date/time column with both. Put `=` on one side only, or a row on the boundary can be loaded twice:

   ```powerquery
   Table.SelectRows(Orders, each [Order Date] >= RangeStart and [Order Date] < RangeEnd)
   ```

   If the source has a whole-number key such as 20270301, convert the parameters and not the column. Microsoft's configuration article, linked below, has the function.
3. Check that the filter reaches the source (query folding). For a SQL source, right-click the filter step and select **View Native Query**: the query should have a `WHERE` on the date. If it doesn't fold, each partition can read the whole table, and refresh gets slower instead of faster.
4. Select **Close & Apply**. Desktop now holds only those few days, so totals in Desktop are small. That's expected.
5. In **Table view**, right-click the table and select **Incremental refresh**. Turn on **Incrementally refresh this table**, then set **Archive data starting** and **Incrementally refresh data starting**. Select **Apply**.
6. Publish to a test workspace first, and refresh the model there. The first refresh loads the whole archive period, so it can take a long time and has to fit in the same time limit. On Premium or Fabric, if the model may grow beyond 1 GB, turn on the large semantic model storage format before this refresh.
7. Refresh once more and compare the durations in the model's refresh history. The second should be much shorter.
8. Compare the row count and a main total per year with the current model. Then publish to the real workspace at a quiet time, and refresh at once.

You can also write the parameters, the filter and the `refreshPolicy` in the project's files, as in the example. Save your work in Desktop first, then edit the files, select **Apply external changes** in Desktop and refresh the table there. Steps 3 and 6 to 8 still apply.

No table, column or measure changes its name, so visuals don't lose their fields. `trailsbi diff` on the two versions of the project shows what changed in the model, but it can't see missing rows: step 8 does that.

### Without a date to filter on

You can create partitions yourself, by region or by source system for example, through the XMLA endpoint with Tabular Editor or SQL Server Management Studio. This needs a Premium, Premium Per User or Fabric workspace. Each row must fall in exactly one partition. A normal scheduled refresh still loads all of them; to save time you have to refresh chosen partitions with a script or the enhanced refresh REST API.

## When to leave it

- Refresh is well within the limit and nobody waits for it.
- Old rows change often, or the source replaces the whole table each time. Loading only recent rows would leave the model wrong.
- The source can't filter by date. Incremental refresh then has little to gain.

If the table is large because it holds years or detail nobody reports on, remove those rows first. That helps refresh, memory and queries together.

## Good to know

- **A refresh policy clears the finding, but doesn't prove that it works.** The rule doesn't check that the filter folds, that the periods make sense, or that the service has made the partitions.
- **Partitions made only in the service aren't seen.** If you add them through the XMLA endpoint, the project's files still have one partition and the finding stays. Publishing that project from Desktop replaces the model, and your partitions with it.
- **The statistics can be out of date.** The annotation keeps its value until the script runs again, whatever happens to the table.
- **A small Desktop sample hides the problem.** If your project loads a filtered sample, the count is that of the sample, not of the published model.
- **Direct Lake, DirectQuery and calculated tables aren't listed,** whatever their size. Direct Lake tables are partitioned in the Delta table, not in the model.
- To add the statistics, run a VertiPaq annotations script in Tabular Editor while connected to the model open in Desktop. Save in Tabular Editor, then save the project in Desktop. The README of Microsoft's Best Practice Rules, linked below, points to the scripts. They come from the community, so read them before you run them.

## Related rules

- [Minimize Power Query transformations](minimize-power-query-transformations.md)
- [Split date and time](split-date-and-time.md)

## Links

- [Incremental refresh and real-time data for semantic models](https://learn.microsoft.com/power-bi/connect-data/incremental-refresh-overview)
- [Configure incremental refresh and real-time data](https://learn.microsoft.com/power-bi/connect-data/incremental-refresh-configure)
- [Advanced incremental refresh with the XMLA endpoint](https://learn.microsoft.com/power-bi/connect-data/incremental-refresh-xmla)
- [Best Practice Rules for Tabular models (README)](https://github.com/microsoft/Analysis-Services/blob/master/BestPracticeRules/README.md)
