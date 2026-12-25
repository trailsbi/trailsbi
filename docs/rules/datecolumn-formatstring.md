# Provide format string for "Date" columns

A date column has no format, or one other than mm/dd/yyyy. Dates can then look different from one visual to the next. The numbers don't change.

## What it checks

Columns whose data type is `dateTime`, whose name has a word ending in "date" or "dates", and whose format string isn't `mm/dd/yyyy`. `Order Date`, `OrderDate`, `order_date` and `Enddate` all match. The words update, candidate, mandate and validate don't count. Upper or lower case makes no difference, in the name's words or in the format: `MM/dd/yyyy` passes.

If the name also has "month" in it, such as `Month Start Date`, `MMMM yyyy` passes as well.

Hidden columns count too. The date tables that Power BI makes itself don't.

The finding names the column and its table. The note is the format string it has now, such as `Long Date`, or "no format string".

Without "month" in the name, only the US format passes. The rule reports `yyyy-mm-dd`, `dd mmm yyyy` and `Short Date` as well, though they may be the better choice for your readers.

## Why it matters

It's cosmetic. A format string changes how a value is shown, not the value: totals, sorting, filters and relationships stay the same.

What you gain is consistency. The format on the column is the starting point for every visual in every report on the model. If `Order Date` shows as "Monday, April 5, 2027" and `Ship Date` as "04/05/2027", a table with both looks careless, and report authors end up fixing the format visual by visual.

One case can mislead people: the order of day and month. 04/05/2027 is April 5 to an American reader and 4 May to most Europeans. If your readers are in several countries, a format with the month's name is clearer than the one this rule asks for.

## Example

Before:

```tmdl
table Sales

	column 'Order Date'
		dataType: dateTime
		formatString: Long Date
		summarizeBy: none
		sourceColumn: Order Date

		annotation UnderlyingDateTimeDataType = Date
```

After:

```tmdl
table Sales

	column 'Order Date'
		dataType: dateTime
		formatString: mm/dd/yyyy
		summarizeBy: none
		sourceColumn: Order Date

		annotation UnderlyingDateTimeDataType = Date
```

Only `formatString` is different. April 5, 2027 now shows as 04/05/2027 to a reader with US settings.

## How to fix it

First pick one date format for the whole model:

| Your readers | Format string | April 5, 2027 shows as | Finding |
| --- | --- | --- | --- |
| In the US | `mm/dd/yyyy` | 04/05/2027 | goes away |
| In several countries | `dd mmm yyyy` | 05 Apr 2027 | stays |
| Each used to their own format | `Short Date` | the short date of their locale | stays |

If `mm/dd/yyyy` is wrong for your readers, don't use it to clear the finding.

The change shows in every report that uses the column, except where a visual has its own format. It doesn't break anything, but a longer format can need a wider table column.

1. Open **Model view** and select the column.
2. In the **Properties** pane, open the list under **Format** and select **Custom**.
3. Enter `mm/dd/yyyy`, or the format you picked.
4. Do the same for the other date columns.
5. Look at a table and a chart that use the column. If a visual still shows the old format, it has its own: select it and check **General** > **Data format** in the **Format** pane.

In a PBIP project, it's quicker to edit the files when you have many columns. Save your work in Desktop, then set `formatString: mm/dd/yyyy` under each column in the `.tmdl` files in `definition/tables`. If the column has no `formatString` line, add one below `dataType`. In Desktop, select **Apply external changes** in the banner that appears. It discards anything you haven't saved there. Versions before August 2026 have no banner: close the project before you edit, and open it again after.

Then check one of the columns in Desktop. People have reported that a format changed outside Desktop didn't take effect until they picked **Custom** under **Format**. If the old format still shows, do that.

TrailsBI's Lineage view shows which visuals use the column. `trailsbi diff` lists the columns whose format changed, so you can see that nothing else did.

## When to leave it

- **You chose another format on purpose.** `dd/mm/yyyy`, `yyyy-mm-dd` or `Short Date` on every date column is as good as what the rule asks for.
- **The time matters.** In a column such as `Updated Date` with 14:30 in it, `mm/dd/yyyy` hides the time. Use a format that shows it, such as `mm/dd/yyyy hh:nn`.
- **The column holds months, but its name doesn't say so.** For a `Period Start Date` with one date per month, `MMMM yyyy` says more than the first day of the month. The finding stays, because only a name with "month" in it may use that format.
- **The column is hidden** and no visual shows it. The format makes no difference.

## Good to know

- `mm/dd/yyyy` isn't the same for everyone. The `/` stands for the date separator of the reader's locale, so some readers see dots or dashes, still with the month first. To show everyone the same, set **File** > **Options and settings** > **Options** > **Current file** > **Regional settings** > **Default format string locale for dates and numbers**. It's a setting of each report, not of the model.
- A format hides the time but doesn't remove it. Two orders on the same day at different times are still two values, and a table can show the same date twice. See [Split date and time](split-date-and-time.md).
- The rule goes by the name. `Last Update` and `Birthday` aren't checked, even if they hold dates. A new word starts at a space, a symbol or a capital after a small letter, so `LastUpdate` is skipped too.
- A name with both "date" and "month" is checked by this rule only, not by the one for month columns.
- A calculated column is only checked if its data type is written in the `.tmdl` file.
- Don't use the `FORMAT` function to change how a date column looks. It returns text, which sorts alphabetically: April comes before January.

## Related rules

- [Provide format string for "Month" columns](monthcolumn-formatstring.md)
- [Provide format string for measures](provide-format-string-for-measures.md)
- [Split date and time](split-date-and-time.md)

## Links

- [Use custom format strings in Power BI Desktop](https://learn.microsoft.com/power-bi/create-reports/desktop-custom-format-strings)
- [Display format strings overview](https://learn.microsoft.com/power-bi/create-reports/power-bi-format-strings-overview)
- [Set the default format string locale for a Power BI report](https://learn.microsoft.com/power-bi/create-reports/power-bi-default-format-string-locale)
