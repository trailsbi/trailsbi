# Model should have a date table

No table in the model is marked as a date table. Year to date and last year can come out wrong, and one date slicer can't filter every table.

## What it checks

The whole model, once. It passes when at least one table has both of these:

- the data category `Time`
- a key column of type date/time, or with no data type in the file, which happens with date tables made in DAX

**Mark as date table** in Power BI Desktop sets the category and the key. The model also passes when a table has a calendar for calendar-based time intelligence. If no table passes, you get one finding. It names the model (often just "Model") and has no note.

The hidden tables that **Auto date/time** makes don't count. Neither does a calendar table you built but never marked.

## Why it matters

**Numbers.** The classic time intelligence functions, such as `TOTALYTD` and `SAMEPERIODLASTYEAR`, need a column with every day in it. The dates in a sales table have gaps, and the functions can return an error because of them.

Marking matters too. If your tables are related on a whole number such as `20270131`, and the date table isn't marked, year to date by month shows only that month's value. There is no error. If they are related on a column of type date, the functions work without the mark.

**One calendar for everything.** With one date table, one slicer filters sales, budget and stock together, and everyone uses the same months and fiscal years. Hidden date tables can't do this, because each belongs to one date column.

**Size and refresh.** With **Auto date/time** on, Power BI builds a hidden table for each date column that qualifies. Each one adds to the model's size and refresh time. A few don't matter. Many, or one over a column with a date like 1900 in it, can.

If you compare periods or have more than one table with dates, fix this one early. If you only show a simple trend from one table, it can wait.

## Example

Before, the measure works on the order dates themselves:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	measure 'Sales YTD' = TOTALYTD([Total Sales], Sales[Order Date])

	column 'Order Date'
		dataType: dateTime
		sourceColumn: OrderDate

	column Amount
		dataType: decimal
		sourceColumn: Amount
```

After, there is a marked `Date` table:

```tmdl
table Date
	dataCategory: Time

	column Date
		dataType: dateTime
		isKey
		formatString: Short Date
		summarizeBy: none
		sourceColumn: [Date]

	column Year
		dataType: int64
		summarizeBy: none
		sourceColumn: [Year]

	column 'Month Number'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: [Month Number]

	column Month
		dataType: string
		summarizeBy: none
		sourceColumn: [Month]
		sortByColumn: 'Month Number'

	partition Date = calculated
		mode: import
		source =
				ADDCOLUMNS(
				    CALENDAR(DATE(2026, 1, 1), DATE(2027, 12, 31)),
				    "Year", YEAR([Date]),
				    "Month Number", MONTH([Date]),
				    "Month", FORMAT([Date], "MMMM")
				)
```

`Sales` is related to it, in `relationships.tmdl`:

```tmdl
relationship SalesToDate
	fromColumn: Sales.'Order Date'
	toColumn: Date.Date
```

And the measure uses its dates:

```dax
Sales YTD = TOTALYTD([Total Sales], 'Date'[Date])
```

`dataCategory: Time` and `isKey` are what clear the finding. The relationship and the changed measure are what make the numbers right.

## How to fix it

**This can break visuals.** Relating a date column to your date table, marking a table as a date table, and turning off **Auto date/time** all remove hidden date tables. Visuals, filters and measures that use a **Date Hierarchy** from one, or `Sales[Order Date].[Year]` in DAX, then stop working. Look up each date column in TrailsBI's Lineage view first to see what uses it, and keep a copy of the project.

If you already have a date table, start at step 3.

1. Use the date table from your data warehouse if there is one. If not, select **New table** on the **Modeling** ribbon and enter a formula:

   ```dax
   Date =
   ADDCOLUMNS(
       CALENDAR(DATE(2026, 1, 1), DATE(2027, 12, 31)),
       "Year", YEAR([Date]),
       "Month Number", MONTH([Date]),
       "Month", FORMAT([Date], "MMMM")
   )
   ```

   Change the two dates to cover full years, from the first year in your data to the last. In a DirectQuery model, add the table to the data source instead and connect to it.
2. Sort `Month` by `Month Number`: select `Month`, then **Sort by column** on the **Column tools** ribbon. Otherwise the months are in alphabetical order.
3. Check that the date column has the data type **Date** or **Date/time**, one row for each day, no blanks and no missing days.
4. In **Model view**, relate the date column in each fact table to the date table, with the date table on the "one" side. If your tables share a whole number date key, relate them on that.
5. In the **Data** pane, right-click the date table and select **Mark as date table**, then choose the date column. If you see **Calendar options** instead, select it: **Mark as date table** is on that screen. Desktop refuses a column with blanks, repeated dates or gaps.
6. Change your time intelligence measures to use `'Date'[Date]`, and move visuals and slicers to the date table's columns. Use `Year` together with `Month`, or the same month of different years is added up.
7. When nothing uses the hidden date tables, go to **File** > **Options and settings** > **Options** > **Current File** > **Data Load** and clear **Auto date/time**.

In a PBIP project, if the table exists and only the mark is missing, you can edit its `.tmdl` file under `definition/tables` instead. Add `dataCategory: Time` to the table and `isKey` to the date column, as in the example. If another column in the table has `isKey`, remove it there. Save in Desktop first, because loading the change discards unsaved work there. Edit the files, then select **Apply external changes** in Desktop's banner. Before the August 2026 release, close the project and open it again instead. You skip Desktop's check of the dates this way, so do it yourself.

### Check the result

Run this in **DAX query view**, with your own table and column names:

```dax
EVALUATE
ROW(
    "Rows", COUNTROWS('Date'),
    "Different dates", DISTINCTCOUNT('Date'[Date]),
    "Days from first to last", DATEDIFF(MIN('Date'[Date]), MAX('Date'[Date]), DAY) + 1,
    "Sales without a date", COUNTROWS(FILTER(Sales, ISBLANK(RELATED('Date'[Date]))))
)
```

The first three numbers should be equal, and the last should be blank. If it isn't, those rows have no order date, a date outside the table's range, or a time of day in the value, such as 14:30. `RELATED` needs the relationship to be active.

Then compare year to date and last year with figures you trust, by month and in the total. Run TrailsBI again to see the finding go away. `trailsbi diff` against your copy lists what changed and the visuals that broke, including those that used a hidden **Date Hierarchy**.

## When to leave it

- The model has no dates, or nobody filters or compares by period.
- It's a small or temporary model, and calendar years from **Auto date/time** are all you need.

## Good to know

- **The rule reads settings, not data.** It can't see gaps, missing years or a missing relationship. A marked table that nothing is related to passes.
- **One marked table is enough here.** Other tables with "date" or "calendar" as a word in the name are checked one by one by the rule on marking them.
- **The key has to be the date.** If the table has the category `Time` but its key is a whole number column, the finding stays.
- **A defined calendar is enough here, with or without the mark.** Calendar-based time intelligence, a preview feature, doesn't need the mark in most cases. You still need it if you have classic measures and tables related to the date table on something other than a date/time column, or if people use advanced date filters in Excel PivotTables on this model. This rule won't tell you.
- **AI Readiness has the same check.** [No marked date table](ai-no-date-table.md) uses the same condition, so one fix clears both.
- **`CALENDARAUTO()` can replace the fixed dates.** It covers full years and grows with your data. It looks at every date column in the model that isn't calculated, so one birth date from 1950 gives you a table that starts in 1950.
- **Several dates in one table**, such as order date and ship date: only one relationship to `Date` can be active. Use `USERELATIONSHIP` in the measures for the other, or add a second date table.

## Related rules

- [Date/calendar tables should be marked as a date table](date-calendar-tables-should-be-marked-as-a-date-table.md)
- [Remove auto-date table](remove-auto-date-table.md)
- [No marked date table](ai-no-date-table.md)
- [Split date and time](split-date-and-time.md)

## Links

- [Set and use date tables in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-date-tables)
- [Design guidance for date tables in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/model-date-tables)
- [Implement time-based calculations in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-time-intelligence)
- [Mark as Date table (SQLBI)](https://www.sqlbi.com/articles/mark-as-date-table/)
