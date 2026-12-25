# Date/calendar tables should be marked as a date table

A table is named like a calendar but isn't marked as a date table. Year-to-date and prior-year measures can show wrong numbers without an error.

## What it checks

Every table with `date`, `dates`, `calendar` or `calendars` as a word in its name, in upper or lower case. `Date`, `Ship Date`, `DimDate`, `Dim_Date`, `DIMDATE` and `FiscalCalendar` all count. `Candidate` and `Update Log` don't.

The table passes if it has both of these:

- the data category `Time`
- a key column (`isKey`) with the data type `dateTime`, or with no data type in the file, which happens with calendars made in DAX

It also passes if a calendar for calendar-based time intelligence is defined on it.

Marking a table as a date table in Power BI Desktop sets the category and the key. The finding names the table and has no note. Hidden tables are checked too. The hidden tables that Power BI generates for auto date/time are left out.

## Why it matters

Classic time intelligence, such as `TOTALYTD` or `SAMEPERIODLASTYEAR` on a date column, works by putting a new filter on that column. For the result to be right, filters on the calendar's other columns, such as Year and Month, have to be cleared. Whether that happens depends on the relationship:

- **On a whole number or text key**, such as `20270131`: Power BI doesn't know which column holds the dates, so it keeps the month filter. Year to date for March shows March alone, and the same period last year is blank when the visual also filters the year. Nothing reports an error. Fix this one first.
- **On the date column itself**: Power BI already clears the other filters, so your totals are probably right. Marking matters less here, but Microsoft still asks for it with classic time intelligence.

Marking also makes Desktop check the dates for gaps, repeats and blanks, removes the hidden auto date/time table for that date column, and allows the advanced date filters in Excel PivotTables on this model.

If no measure uses time intelligence and nobody uses the model from Excel, the finding has little effect today.

## Example

`Sales` is related to `Date` on a whole number key, and a measure adds up the year. The other columns are left out here:

```tmdl
table Sales

	measure 'Sales YTD' = TOTALYTD(SUM(Sales[Amount]), 'Date'[Date])

relationship Sales_Date
	fromColumn: Sales.OrderDateKey
	toColumn: Date.DateKey
```

Before:

```tmdl
table Date

	column Date
		dataType: dateTime
		formatString: Short Date
		summarizeBy: none
		sourceColumn: Date

	column DateKey
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: DateKey
```

After:

```tmdl
table Date
	dataCategory: Time

	column Date
		dataType: dateTime
		isKey
		formatString: Short Date
		summarizeBy: none
		sourceColumn: Date

	column DateKey
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: DateKey
```

Two lines are new: `dataCategory: Time` on the table and `isKey` on the date column. The relationship stays on `DateKey`. In a table visual with the calendar's year and month columns, the measure changes like this:

| Month | Sales | Sales YTD before | Sales YTD after |
| --- | --- | --- | --- |
| January 2027 | 100 | 100 | 100 |
| February 2027 | 120 | 120 | 220 |
| March 2027 | 90 | 90 | 310 |

## How to fix it

**Marking can break visuals and change numbers.** Check two things first:

- **The automatic date hierarchy.** If auto date/time made a hidden table for the calendar's date column, marking removes it. Visuals that use that column's **Date Hierarchy**, and formulas such as `'Date'[Date].[Year]`, stop working properly. Move them to the calendar's own columns first, such as `'Date'[Year]`.
- **Measures that filter the date column.** With a whole number or text key, any filter on that column now clears the filters on the calendar's other columns. That corrects time intelligence, but it also changes a measure such as `CALCULATE([Total Sales], 'Date'[Date] >= DATE(2027, 1, 1))`, which used to respect the month on the visual.

TrailsBI's Lineage view shows which measures and visuals use the date column.

1. Save a copy of the project, so you can compare afterwards.
2. In Power BI Desktop, select the date column. On the **Column tools** tab, check that **Data type** is **Date** or **Date/time**.
3. In the **Data** pane, right-click the table and select **Mark as date table** > **Mark as date table**. The same button is on the **Table tools** ribbon. If you see **Calendar options** instead, select it and choose **Mark as date table** on the screen that opens.
4. Choose the column with one row per day, not the whole number key, and save.
5. If Desktop refuses the column, fix the data. The dates must be unique, with no blanks and no missing days, and any time part must be the same in every row. The table should also cover full years, from the first day to the last.
6. Check a year-to-date measure by month: each month should add to the one before.
7. Run TrailsBI again, and compare the two versions with `trailsbi diff`. The model change should be the date table and its key column, plus the hidden date table if one was removed.

In TMDL, add `dataCategory: Time` under the table and `isKey` under the date column, as in the example. Take `isKey` off any other column of that table. You can do this in **TMDL view** and select **Apply**, or edit the table's `.tmdl` file. Save in Desktop first, because loading the change discards unsaved work there. Then edit the file and select **Apply external changes** in the banner that Desktop shows. Before the August 2026 release, close the project and open it again instead. This way skips the check in Desktop's dialog, so make sure yourself that the dates are unique and complete.

## When to leave it

- **The table isn't a calendar.** `Last Refresh Date` has the word in its name, but it only holds the time of the last refresh. Don't mark it.
- **The table isn't one row per day**, such as a table of months or fiscal periods. It can't be marked.

A second calendar, such as `Ship Date`, isn't an exception. A model can have several marked date tables. If you made it with DAX as a copy of `Date`, the copy didn't bring the mark with it.

## Good to know

- **A table with a defined calendar passes without the mark.** With calendar-based time intelligence, a preview feature, measures name a calendar instead of a date column: `TOTALYTD([Total Sales], 'Fiscal Calendar')`. Microsoft doesn't ask you to mark the table then. Mark it anyway if you need Excel's date filters or still have classic measures: this rule won't remind you.
- **It goes by name.** A calendar called `Time`, `Period` or `Fiscal` isn't reported here, and neither is a name in lower case without a separator, such as `fiscalcalendar`. If the model has no date table that passes, [Model should have a date table](model-should-have-a-date-table.md) tells you.
- **It reads the model, not the data.** A marked table with missing days passes this rule.

## Related rules

- [Model should have a date table](model-should-have-a-date-table.md)
- [Remove auto-date table](remove-auto-date-table.md)
- [No marked date table](ai-no-date-table.md)

## Links

- [Set and use date tables in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-date-tables)
- [Design guidance for date tables in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/model-date-tables)
- [Implement time-based calculations in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-time-intelligence)
- [Mark as date table (SQLBI)](https://www.sqlbi.com/articles/mark-as-date-table/)
