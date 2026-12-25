# Measures using time intelligence and model is using Direct Query

Time intelligence functions work day by day. Over DirectQuery, that can mean long SQL queries or thousands of extra rows for one visual.

## What it checks

Two things have to be true:

- At least one table in the model has a partition in DirectQuery mode.
- The formula of a measure or a calculation item calls a time intelligence function, such as `TOTALYTD`, `DATESYTD`, `SAMEPERIODLASTYEAR`, `DATEADD`, `DATESINPERIOD`, `PARALLELPERIOD`, `PREVIOUSMONTH` or `LASTDATE`. `FIRSTNONBLANK`, `LASTNONBLANK` and their `VALUE` versions count too, and so do the week functions, such as `TOTALWTD` and `DATESWTD`. Upper and lower case make no difference. Comments and text in quotes don't count.

There is one finding for each measure or calculation item, with its name and table. It has no note. The check doesn't look at which tables the formula reads, or how slow it is.

## Why it matters

The finding doesn't mean the numbers are wrong. The risk is speed, and load on the source.

These functions work on lists of dates, even when the visual shows months. Power BI has to turn that into SQL, and that tends to go one of two ways:

- **A very long query.** For `SAMEPERIODLASTYEAR` and `DATEADD`, the source can often group by month itself, but the query spells out every date. In an SQLBI test, a DAX query for ten years by month sent a SQL query of 3,679 lines and took about 3.2 seconds. The same calculation by month number took less than 2.
- **Many rows.** For `DATESYTD` and `DATESBETWEEN`, the source often returns one row per day, and Power BI adds them up. In a test by Chris Webb of Microsoft, a matrix with 1,613 result rows brought back 33,756 rows from SQL Server.

This happens again for each visual, each user and each click that isn't answered from a cache. An intermediate result of more than one million rows makes the visual fail, unless a Premium capacity allows more. Days multiplied by products or customers can get there.

On a small or fast source you may never notice, so measure before you rewrite anything.

## Example

`Sales` is in DirectQuery, and the reports show months, quarters and years. Before:

```tmdl
table Sales

	measure 'Sales Last Year' = CALCULATE([Total Sales], SAMEPERIODLASTYEAR('Date'[Date]))

	measure 'Sales YTD' = TOTALYTD([Total Sales], 'Date'[Date])
```

After:

```tmdl
table Sales

	measure 'Sales Last Year' =
			VAR CurrentYear = SELECTEDVALUE('Date'[Year])
			RETURN
			    CALCULATE(
			        [Total Sales],
			        REMOVEFILTERS('Date'),
			        'Date'[Year] = CurrentYear - 1,
			        VALUES('Date'[Month Number])
			    )

	measure 'Sales YTD' =
			VAR CurrentYear = MAX('Date'[Year])
			VAR LastMonth = MAX('Date'[Year Month Number])
			RETURN
			    CALCULATE(
			        [Total Sales],
			        REMOVEFILTERS('Date'),
			        'Date'[Year] = CurrentYear,
			        'Date'[Year Month Number] <= LastMonth
			    )
```

The filters are now on years and months, not on days. `Month Number` is 1 to 12. `Year Month Number` is the year times 12 plus the month number, so it goes up by one each month.

## How to fix it

### Find the slow ones

1. In Desktop, open a report page that uses the measure and select **Optimize** > **Performance Analyzer**.
2. Select **Start recording**, then **Refresh visuals**. Look at **Direct query** in each visual's times: that is the time spent waiting for the source.
3. For a slow visual, select **Copy query** and paste it into a text editor. For DirectQuery tables it includes the SQL. A long list of dates, or grouping by date in a visual that shows months, is the problem described here.

If the visuals are fast enough, stop here.

### Rewrite by month

**This changes results below the month.** In the measures above, a visual by day shows the whole month's value on every day, and a filter on days or weekdays is ignored. `Sales Last Year` is also blank when more than one year is selected, as in a grand total. Before you start, use TrailsBI's Lineage view to see which visuals and measures use the measure. If any of them work by day or week, keep the original for those and add a second measure for the others.

1. Make sure the date table has `Year`, `Month Number` and `Year Month Number` as whole numbers. Add missing ones in the source table or view, not as calculated columns, so the source can index them.
2. In **DAX query view**, right-click the measure in the **Data** pane and select **Quick queries** > **Define and evaluate**. Write the new version next to the old one and compare them by month, quarter and year, with your usual slicers set. If your year doesn't start in January, use fiscal year and fiscal month columns.
3. When the numbers match, select **Update model: Overwrite measure** above the new formula in DAX query view, and record the page again in Performance Analyzer.

For a calculation item, write `SELECTEDMEASURE()` where the example has `[Total Sales]`, and change its formula in the formula bar in **Model view**. It changes every measure the item is applied to, so compare more than one.

In a PBIP project you can also edit the measure in its table's `.tmdl` file, under `definition/tables`. Save your work in Desktop first, edit and save the file, then select **Apply external changes** in Desktop, which discards anything you didn't save there. In versions before August 2026, close and reopen the project instead. `trailsbi diff` lists what changed between the two versions, but it doesn't calculate the numbers.

### Or keep the measures and speed up the data

Keep a copy of the project before you change a storage mode: Desktop normally can't change a table back to DirectQuery.

- **Import a summary by day.** Time intelligence functions can use aggregations. A `Sales` summary with one row per date, product and store, imported and mapped with **Manage aggregations**, can answer these measures without a query to the source. A summary by month can't, because the functions ask for dates. Set the date, product and store tables to **Dual**, so they work with both the summary and `Sales`.
- **Import the table.** If the data doesn't have to be live, this removes the problem. In **Model view**, select the table, and change **Storage mode** under **Advanced** in the **Properties** pane.
- **Try calendar-based time intelligence.** It's in preview (**Enhanced DAX Time Intelligence** under **Preview features**). `DATESYTD('Gregorian')` uses a calendar you define on the date table, and can work by month. In Chris Webb's test the matrix went from 1.9 to 0.5 seconds, but sent 11 queries instead of 5. Microsoft says calendars can't be used in composite models, so this doesn't fit a model that mixes DirectQuery and imported tables.

With a summary or a calendar the finding stays, because the measure still calls the function. Importing clears it only when no table in the model is left in DirectQuery.

## When to leave it

- Performance Analyzer shows that the visuals are fast enough.
- The reports need days: the same day last year, or the year up to yesterday. The functions are the clearest way to write that.
- The measure only uses imported tables, or an aggregation already answers it.

## Good to know

- One DirectQuery table is enough to list every such measure and calculation item in the model, including those that never touch it. Tables in **Dual** or Direct Lake mode don't count as DirectQuery here.
- Setting the date table to **Dual** helps slicers and other visuals that only read dates. It doesn't shorten the query on a `Sales` table that stays in DirectQuery.
- A measure that only refers to a listed measure isn't listed, but it's as slow. A measure that calls a DAX user-defined function with time intelligence inside it is listed.

## Related rules

- [Consider using aggregations if using Direct Query in Power BI](model-using-direct-query-and-no-aggregations.md)
- [Model should have a date table](model-should-have-a-date-table.md)
- [Date/calendar tables should be marked as a date table](date-calendar-tables-should-be-marked-as-a-date-table.md)

## Links

- [Optimizing time intelligence in DirectQuery (SQLBI)](https://www.sqlbi.com/articles/optimizing-time-intelligence-in-directquery/)
- [Month-related calculations (DAX Patterns)](https://www.daxpatterns.com/month-related-calculations/)
- [Calendar-based time intelligence and DirectQuery performance (Chris Webb)](https://blog.crossjoin.co.uk/2025/11/30/a-look-at-the-impact-of-calendar-based-time-intelligence-on-power-bi-directquery-performance/)
- [User-defined aggregations](https://learn.microsoft.com/power-bi/transform-model/aggregations-advanced)
