# Provide format string for "Month" columns

A month column holds dates but doesn't show them as a month and year, so readers see a day, such as 4/1/2027, instead of April 2027.

## What it checks

Columns with "month" anywhere in the name, in upper or lower case, whose data type is `dateTime` and whose format string isn't `MMMM yyyy`. Upper or lower case in the format doesn't matter: `mmmm yyyy` passes too. Hidden columns count.

The finding names the column and its table. The note is the format string it has now, such as `General Date`, or "no format string".

Any other format is reported, also one that shows a month, such as `MMM yyyy` (Apr 2027).

Not checked:

- Month columns that hold text ("April") or a number (4).
- Names that also have a word ending in "date" or "dates", such as `Month Start Date`. The rule for date columns checks those, and it accepts `MMMM yyyy` for them. Words such as "update" don't count as a date, so `Month Update` is checked here.

## Why it matters

It's mostly cosmetic. A format string changes how a value is shown, not the value: totals, sorting, filters and relationships stay the same.

It can still confuse people. A column that stands for a whole month has to store one day of it, usually the first or the last. Without a month format, a table shows "4/1/2027" next to the sales of all of April, and a reader can take that for one day. 4/1/2027 is also 4 January to many readers outside the US.

A real date with a month format is a good way to keep months. It sorts in time order without a sort-by column, and a line chart can use a continuous axis. A text column such as "April 2027" gives you neither by itself.

## Example

`Month` holds the first day of each month. Before:

```tmdl
table Date

	column Month
		dataType: dateTime
		formatString: General Date
		summarizeBy: none
		sourceColumn: Month
```

After:

```tmdl
table Date

	column Month
		dataType: dateTime
		formatString: MMMM yyyy
		summarizeBy: none
		sourceColumn: Month
```

Only `formatString` is different. April 1, 2027 now shows as April 2027.

## How to fix it

First check that the column has one date per month. In **Table view**, look at the values: April 2027 should always be the same day, with no time. If you see April 1, April 2 and April 3, go to [The column has a date for every day](#the-column-has-a-date-for-every-day) first.

The change shows in every report that uses the column, except where a visual has its own format. It doesn't break anything, but a longer label can need a wider table column.

1. Open **Model view** and select the column.
2. In the **Properties** pane, open the list under **Format** and select **Custom**.
3. Enter `MMMM yyyy`.
4. Look at a table and a chart that use the column. If a visual still shows the old format, it has its own: select it and check **General** > **Data format** in the **Format** pane. If it shows separate levels for year, quarter and month, it uses the automatic date hierarchy: open the field's menu in the visual and select the column itself instead of **Date Hierarchy**.

In a PBIP project you can edit the file instead. Save your work in Desktop, then set `formatString: MMMM yyyy` under the column in the table's `.tmdl` file, in `definition/tables`. If the column has no `formatString` line, add one below `dataType`. In Desktop, select **Apply external changes** in the banner that appears. It discards anything you haven't saved there. Versions before August 2026 have no banner: close the project before you edit, and open it again after.

TrailsBI's Lineage view shows which visuals use the column. `trailsbi diff` lists the columns whose format changed, so you can see that nothing else did.

### The column has a date for every day

A format doesn't group days into months. If the column holds April 1, April 2 and April 3, they stay three values, and a table can show "April 2027" three times. The column needs the same day for the whole month.

**This changes the stored values.** Before you do it, check in the Lineage view what uses the column: relationships, measures, and filters or slicers with saved dates can stop matching. If something needs the daily date, add a new month column and leave this one as it is.

If nothing needs the daily date, change the column in Power Query. This step turns each date in `Month` into the first day of its month:

```powerquery
Table.TransformColumns(Source, {{"Month", Date.StartOfMonth, type date}})
```

To add a column instead, give it a name the table doesn't have yet. Here `Date` is the column with the daily dates:

```powerquery
Table.AddColumn(Source, "Month Start", each Date.StartOfMonth([Date]), type date)
```

In both, `Source` is the name of the step before. The same new column as a calculated column, in DAX:

```dax
Month Start = EOMONTH('Date'[Date], -1) + 1
```

Then give the column with the months the format above. If you keep a daily column with "month" in its name, its finding stays.

## When to leave it

- **You chose another month format on purpose.** `mmm yyyy` is shorter and often fits a chart axis better. The finding stays.
- **The column isn't a month.** A name such as `Last Month Login` can hold an exact date, and `MMMM yyyy` would hide the day.
- **The column is hidden** and no visual shows it. The format makes no difference.

## Good to know

- A calculated column is only checked if its data type is written in the `.tmdl` file.
- A slicer in **Between** style lets readers pick any day and always shows short dates, whatever the column's format. A list or dropdown suits months better.
- Don't use the `FORMAT` function to get the label. It returns text, which sorts alphabetically: April comes before January.
- A format string can't show quarters. Those need a text column.

## Related rules

- [Provide format string for "Date" columns](datecolumn-formatstring.md)
- [Month (as a string) must be sorted](month-as-a-string-must-be-sorted.md)
- [Provide format string for measures](provide-format-string-for-measures.md)

## Links

- [Use custom format strings in Power BI Desktop](https://learn.microsoft.com/power-bi/create-reports/desktop-custom-format-strings)
- [Create a numeric or date range slicer in Power BI](https://learn.microsoft.com/power-bi/create-reports/desktop-slicer-numeric-range)
- [Date.StartOfMonth](https://learn.microsoft.com/powerquery-m/date-startofmonth)
- [Creating a simpler and chart-friendly Date table in Power BI (SQLBI)](https://www.sqlbi.com/articles/creating-a-simpler-and-chart-friendly-date-table-in-power-bi/)
