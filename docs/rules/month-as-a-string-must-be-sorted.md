# Month (as a string) must be sorted

A text month column has no sort-by column, so visuals list the months alphabetically: April, August, December, February.

## What it checks

Columns with "month" in a word of the name, in upper or lower case, whose data type is `string` and that have no sort-by column (`sortByColumn` in TMDL). `Month`, `MonthName` and `Year_Month` all count, and so do hidden columns.

The finding names the column and its table. It has no note.

Not checked:

- Names where the only such word is "months" or "monthly", such as `Months Open` or `Monthly Status`.
- Month columns that hold a date or a number.
- Text columns with another name, such as `Period`, even if they hold month names.

The rule reads the name, not the values. It can't see whether the text would sort correctly by itself.

## Why it matters

Power BI sorts text alphabetically. A chart in month order then starts with April and ends with September, so a trend over the year can't be read. Tables, matrices and slicers have the same problem.

The totals are right. Only the order is wrong, but readers notice it at once, and a line chart in the wrong order shows a trend that isn't there.

A report author can sometimes repair one visual by hand. A sort-by column in the model repairs every visual that sorts by the month.

## Example

`Month` holds "January" to "December", and `Month Number` holds 1 to 12. Before:

```tmdl
table Date

	column Month
		dataType: string
		sourceColumn: Month

	column 'Month Number'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: Month Number
```

After:

```tmdl
table Date

	column Month
		dataType: string
		sortByColumn: 'Month Number'
		sourceColumn: Month

	column 'Month Number'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: Month Number
```

Only the `sortByColumn` line is new. Visuals still show the month names, now from January to December.

## How to fix it

**This can change the result of some measures.** Once `Month` has a sort-by column, a visual that shows `Month` also groups by `Month Number`. A measure that removes the filter from `Month` alone keeps the filter on the number, so a share of the year can turn into 100% in every row. Before you start, look in TrailsBI's Lineage view for measures that use the column, and check them for `ALL`, `REMOVEFILTERS` and `ISFILTERED`. [Measures to change](#measures-to-change) shows the repair.

### 1. Get a column to sort by

You need a column in the same table with exactly one value for each month text:

| The text | Sort it by | Example |
|---|---|---|
| January, or Jan | month number | 1 |
| January 2027, or Jan 2027 | year * 100 + month number | 202701 |
| Fiscal month, year starting in July | fiscal month number | July = 1, June = 12 |

If the table has no such column, add it in Power Query. With a `Date` column in the table, for month names:

```powerquery
Table.AddColumn(Source, "Month Number", each Date.Month([Date]), Int64.Type)
```

For text with the year:

```powerquery
Table.AddColumn(Source, "Year Month Number", each Date.Year([Date]) * 100 + Date.Month([Date]), Int64.Type)
```

`Source` is the name of the step before. Select **Close & Apply** when the column is there. If the table has only the month's name, turn the name into a date first. This one reads full English names; use `MMM` instead of `MMMM` for Jan, Feb, Mar:

```powerquery
Table.AddColumn(Source, "Month Number", each Date.Month(Date.FromText("1 " & [Month] & " 2027", [Format = "d MMMM yyyy", Culture = "en-US"])), Int64.Type)
```

If the date table is made with DAX, add a calculated column from the date:

```dax
Month Number = MONTH('Date'[Date])
```

Don't calculate it in DAX from the month text itself, for example with `SWITCH('Date'[Month], ...)`. Sorting `Month` by a column that depends on `Month` gives a circular dependency error.

### 2. Set the sort

1. In Power BI Desktop, go to **Report view** and select the month column in the **Data** pane.
2. On the **Column tools** tab, select **Sort by column**, then the number column.
3. Hide the number column if nobody needs it in a report. The sort still works. If it stays visible, set its **Summarization** to **Don't summarize**.
4. Look at a chart, a table and a slicer that use the month. If a visual still has another order, it has its own sort: open its **More options** (**...**) menu and choose the month under the sort options, ascending.

In a PBIP project you can do step 2 in the file. Save your work in Desktop, then add `sortByColumn: 'Month Number'` under the month column in the table's `.tmdl` file, in `definition/tables`. The number column must already be in the same table. In Desktop, select **Apply external changes** in the banner that appears. It discards anything you haven't saved there. Versions before August 2026 have no banner: close the project before you edit, and open it again after.

### Measures to change

Where a measure removes the filter from the month, name both columns:

```dax
Share of Year =
DIVIDE(
    [Sales Amount],
    CALCULATE([Sales Amount], REMOVEFILTERS('Date'[Month], 'Date'[Month Number]))
)
```

With `ISFILTERED`, test both columns. Then compare the totals in a visual by month with those from before the change. `trailsbi diff` shows the new sort-by column and the measures you edited, so you can see that nothing else changed.

## When to leave it

- **The text already sorts in time order**, such as "2027-04" or "04 - April". The finding stays, but there is nothing to repair.
- **The column isn't a month.** `Month Comment` with free text is listed because of its name.
- **The column is hidden** and no visual shows it, for example when it only feeds another column.

## Good to know

- **Error that the column can't be used for sorting.** One month text has more than one number. The usual cause is sorting "January" by a number that includes the year: January then has 202601 and 202701. Sort by 1 to 12 instead. Also look for rows where the month text is blank but the number isn't.
- **Numbers stored as text** sort as 1, 10, 11, 12, 2. Make the sort column a whole number. The rule only checks that a sort-by column is set, not that its order is right.
- **Key columns.** If the month column is marked as the table's key, Power BI ignores its sort-by column.
- **Calendar and fiscal year.** A column can have one sort-by column. If you need both orders, make a second column, `Fiscal Month`, with the same names, and sort it by the fiscal month number.
- **DAX doesn't use the setting.** `CONCATENATEX` or `TOPN` ordered by `'Date'[Month]` still goes alphabetically. Order by `'Date'[Month Number]` there.
- **A date can replace the text.** A column with the first day of each month and the format `MMMM yyyy` sorts correctly without a second column.
- A calculated column is only checked if its data type is written in the `.tmdl` file.

## Related rules

- [Provide format string for "Month" columns](monthcolumn-formatstring.md)
- [Visible sort-order helper columns](ai-visible-sort-helpers.md)
- [Model should have a date table](model-should-have-a-date-table.md)

## Links

- [Sort one column by another column in Power BI](https://learn.microsoft.com/power-bi/create-reports/desktop-sort-by-column)
- [Side effects of the Sort By Column setting in DAX (SQLBI)](https://www.sqlbi.com/articles/side-effects-in-dax-of-the-sort-by-column-setting/)
- [Sorting months in fiscal calendars (SQLBI)](https://www.sqlbi.com/articles/sorting-months-in-fiscal-calendars/)
- [Date.FromText](https://learn.microsoft.com/powerquery-m/date-fromtext)
