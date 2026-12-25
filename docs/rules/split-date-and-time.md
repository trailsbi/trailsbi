# Split date and time

A column with date and time in one can take far more memory than a date column and a time column, and it doesn't match the days in a date table.

## What it checks

Columns whose `DateTimeWithHourMinSec` annotation is `Yes`, `True` or a number of 1 or more. That means some values have a time other than midnight.

The annotation isn't something Power BI writes. A script or tool has to add it to the model, because the project files hold no data to look at. The finding names the column and its table. It has no note.

## Why it matters

**Size.** An import model stores a list of the distinct values in each column, so a column costs more the more distinct values it has. One year of data to the second can have:

| Column | Distinct values, at most |
| --- | --- |
| Date and time together | 31,536,000 |
| Date | 365 |
| Time, to the second | 86,400 |
| Time, to the minute | 1,440 |

A column never has more distinct values than the table has rows. On a table with millions of rows, this can be one of the largest columns in the model. On a few thousand rows, you won't notice.

**Numbers.** This part matters at any size. A date table has one row per day, at midnight. If the column is related to it, an order from 14 March 2027 at 09:30 doesn't match 14 March 2027. Its amount lands under a blank date and is missing from that day, month and year. In a many-to-many relationship, or one between two sources, there isn't even a blank date: the row drops out of any visual that groups by date. Formatting the column as a date doesn't help: the time is still stored, and the relationship still uses it.

If the column is related to a date table, fix it first.

## Example

Before:

```tmdl
table Orders

	column 'Ordered At'
		dataType: dateTime
		formatString: General Date
		summarizeBy: none
		sourceColumn: Ordered At

		annotation DateTimeWithHourMinSec = Yes
```

After:

```tmdl
table Orders

	column 'Order Date'
		dataType: dateTime
		formatString: Short Date
		summarizeBy: none
		sourceColumn: Order Date

	column 'Order Time'
		dataType: dateTime
		formatString: Long Time
		summarizeBy: none
		sourceColumn: Order Time
```

The Power Query that feeds it, with the time cut to the minute:

```powerquery
let
    Source = Sql.Database("server", "shop"),
    Orders = Source{[Schema = "dbo", Item = "Orders"]}[Data],
    AddDate = Table.AddColumn(Orders, "Order Date", each DateTime.Date([Ordered At]), type date),
    AddTime = Table.AddColumn(
        AddDate,
        "Order Time",
        each if [Ordered At] = null then null
            else #time(Time.Hour([Ordered At]), Time.Minute([Ordered At]), 0),
        type time
    ),
    Result = Table.RemoveColumns(AddTime, {"Ordered At"})
in
    Result
```

Two columns with few distinct values replace one with many. Both are still `dateTime` in TMDL: the model has no separate type for a date or a time.

## How to fix it

**Removing the original column breaks every visual, measure and relationship that uses it.** So add the new columns first, move everything over, and remove the old one last. TrailsBI's Lineage view shows what uses it.

1. On the **Home** tab, select **Transform data** to open Power Query Editor, and select the table.
2. Select the column. On the **Add Column** tab, choose **Date** > **Date Only**.
3. If anyone needs the time, select the original column again and choose **Time** > **Time Only**. If hours are enough, select the new time column and, on the **Transform** tab, choose **Time** > **Hour** > **Start of Hour**. The same command on the **Add Column** tab adds a third column instead of changing this one. For minutes, use the formula in the example. If nobody needs the time, skip this step.
4. Rename the new columns and select **Close & Apply**.
5. If the original column is related to the date table, go to **Model view**, double-click the relationship line, and choose the new date column instead.
6. Change everything else that uses the original column: visuals, filters, measures, calculated columns, hierarchies and row-level security roles. For formulas that need the exact moment, see below.
7. Back in Power Query Editor, right-click the original column, select **Remove**, then **Close & Apply**.

Totals by day will change if the old relationship missed rows. That's the correction: compare the total under the blank date before and after.

In a PBIP project you can make the same change in the table's file under `definition/tables` (the columns and the query in the partition) and in `definition/relationships.tmdl`. Save in Desktop before you edit, then select **Apply external changes** in its banner, which discards anything you haven't saved there, and refresh. In versions before August 2026, close the project before you edit and open it again after. `trailsbi diff` compares the two versions and shows what changed.

### In the source

For a large table, do the split in a database view if you can. In SQL Server:

```text
CAST(OrderedAt AS date) AS [Order Date],
TIMEFROMPARTS(DATEPART(HOUR, OrderedAt), DATEPART(MINUTE, OrderedAt), 0, 0, 0) AS [Order Time]
```

This cuts the time to the minute, like the Power Query above. To keep seconds, replace the first `0` with `DATEPART(SECOND, OrderedAt)`. Don't use `CAST(OrderedAt AS time(0))`: it rounds, so a moment just before midnight can become 00:00:00 on the same date, almost a day too early.

A DAX calculated column is not a fix. The original column has to stay in the model to feed it, so you pay for both.

### Measures that need the exact moment

Add the two parts back together, row by row:

```dax
Last Order = MAXX(Orders, Orders[Order Date] + Orders[Order Time])
```

The result is only as exact as the time you kept. For the time between two events, work it out in Power Query before you remove the columns, and load the result as a number of minutes or hours.

## When to leave it

- **You need the exact moment on every row**, for example in a log that people read line by line. Keep the column, and add a date column beside it for the relationship with the date table.
- **The table is small and the column isn't related to a date table.** The saving is too small to matter.
- **The column holds only a time.** See below.

## Good to know

- **The usual script looks at a sample.** [The script for this rule](https://github.com/m-kovalsky/Tabular/blob/master/BestPracticeRule_SplitDateAndTime.cs) runs in Tabular Editor and writes `Yes` or `No`. It reads at most five different values of each column, so `No`, and no finding here, doesn't prove that a column is fine. It also looks for text ending in `12:00:00 AM`. If Windows shows times in another format, or one of the five values is blank, a column with only dates gets `Yes` too. Look at the data before you split.
- **Without statistics, the rule doesn't run.** The Health view lists it only when the model holds at least one of the statistics annotations, such as `Vertipaq_Cardinality`. The rule can then be listed with nothing found because `DateTimeWithHourMinSec` itself is missing.
- **A time column can be reported too.** Its values aren't midnight either. If you run the script again, it marks your new time column `Yes`, and the finding comes back on that column. Leave it: the split is done.
- **The annotation can be out of date.** It says what was true when it was written. If you cut the time off and keep the same column, the finding stays until the statistics are written again or you delete the annotation.
- **Storage mode isn't checked.** A DirectQuery table keeps its data in the source, so there is no memory to save. The relationship problem can still apply.
- **Incremental refresh:** `RangeStart` and `RangeEnd` are date/time values. Keep the filter on the original column, in a step before the one that removes it.

## Related rules

- [Model should have a date table](model-should-have-a-date-table.md)
- [Relationship columns should be of the same data type](relationship-columns-same-data-type.md)
- [Reduce number of calculated columns](reduce-number-of-calculated-columns.md)
- [Large tables should be partitioned](large-tables-should-be-partitioned.md)

## Links

- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Data types in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-data-types)
- [Optimizing High Cardinality Columns in VertiPaq (SQLBI)](https://www.sqlbi.com/articles/optimizing-high-cardinality-columns-in-vertipaq/)
- [Best Practice Rules for Tabular models (Microsoft on GitHub)](https://github.com/microsoft/Analysis-Services/tree/master/BestPracticeRules)
