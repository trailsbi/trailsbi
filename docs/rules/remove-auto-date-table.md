# Remove auto-date table

Power BI built hidden date tables for your date columns. They add size and refresh time, and none of them can filter two fact tables at once.

## What it checks

Calculated tables whose name starts with `LocalDateTable_` or `DateTableTemplate_`. Power BI Desktop makes them when **Auto date/time** is on: a `LocalDateTable_` for each date column that qualifies, and a `DateTableTemplate_` for the model.

Each finding names one generated table, so a model with six date columns can give seven findings. They have one cause and one fix. There is no note. To see which column a table belongs to, open its `.tmdl` file and read the `source` of its partition: it names the column, as in `MIN('Sales'[Order Date])`.

A column gets a table when its data type is Date or Date/Time, its table is in Import mode, and it isn't on the "many" side of a relationship. The date columns of your own date table can get one too.

## Why it matters

**Size and refresh.** Each table holds a row for every day of every calendar year between the column's first and last date, and is rebuilt at each refresh. Order dates from 2024 to 2027 need 1,461 rows, which is nothing. Birth dates from 1941 to 2009 need 25,202. One placeholder date of 31 December 9999 in the orders takes that table to about 2.9 million rows.

**Reports.** Each table filters only the column it was made for. A year picked from `Sales[Order Date]` doesn't filter `Budget`, or even the ship dates in `Sales`. You also can't add weeks or a fiscal year, and Analyze in Excel and paginated reports can't use these tables.

With a few date columns and normal dates, the size won't be noticed. The better reason to act is that you need one date table for the whole model. If a column has dates such as 1900 or 9999, act soon.

## Example

Before (the generated table is shortened):

```tmdl
table Sales

	measure 'Sales YTD' = TOTALYTD([Total Sales], Sales[Order Date].[Date])

	column 'Order Date'
		dataType: dateTime
		sourceColumn: Order Date

		variation Variation
			isDefault
			relationship: 8d2e6f10-5c47-4b9a-a3e1-7f0b9c6d2a58
			defaultHierarchy: LocalDateTable_4f1c2a7e-0b3d-4e58-9a6f-2d7c81e5b940.'Date Hierarchy'

table LocalDateTable_4f1c2a7e-0b3d-4e58-9a6f-2d7c81e5b940
	isHidden
	showAsVariationsOnly

	column Date
		dataType: dateTime
		isHidden
		sourceColumn: [Date]

	column Year = YEAR([Date])
		dataType: int64
		isHidden

	hierarchy 'Date Hierarchy'

		level Year
			column: Year

	partition LocalDateTable_4f1c2a7e-0b3d-4e58-9a6f-2d7c81e5b940 = calculated
		mode: import
		source = Calendar(Date(Year(MIN('Sales'[Order Date])), 1, 1), Date(Year(MAX('Sales'[Order Date])), 12, 31))

relationship 8d2e6f10-5c47-4b9a-a3e1-7f0b9c6d2a58
	joinOnDateBehavior: datePartOnly
	fromColumn: Sales.'Order Date'
	toColumn: LocalDateTable_4f1c2a7e-0b3d-4e58-9a6f-2d7c81e5b940.Date
```

After, with a `Date` table of your own in the model:

```tmdl
table Sales

	measure 'Sales YTD' = TOTALYTD([Total Sales], 'Date'[Date])

	column 'Order Date'
		dataType: dateTime
		sourceColumn: Order Date

relationship 2b7d9c34-61f8-4a05-8e2b-c95a1d7f4e63
	fromColumn: Sales.'Order Date'
	toColumn: 'Date'.Date
```

The generated table, its relationship and the `variation` that tied it to the column are gone. The measure uses the model's own date table.

## How to fix it

**This can break visuals, filters and measures.** Anything that uses the built-in **Date Hierarchy**, or DAX such as `Sales[Order Date].[Month]`, stops working when the tables go. A column also loses its table when you relate it to a date table, because it's then on the "many" side. Marking your own table as a date table removes the generated tables of its date columns. So visuals can break at step 3, before you turn the option off. Start with a list of what uses them.

1. Keep a copy of the project as it is now, to compare with. If you work in a `.pbix` file, save it as a Power BI project (`.pbip`) first, and again after the change.
2. Find what uses the generated tables. In the project's folder, search the `.tmdl` files for `].[`, and the report's folder for `PropertyVariationSource`, which marks a field that comes from a built-in hierarchy. Check the reports in other files that connect to this model as well.
3. Add a date table if the model has none, and relate your date columns to it. See [Model should have a date table](model-should-have-a-date-table.md) and [Date/calendar tables should be marked as a date table](date-calendar-tables-should-be-marked-as-a-date-table.md). If a column holds times, relate a date-only column instead: the generated relationship ignores the time of day, and an ordinary one doesn't.
4. In the visuals and filters you found, replace the built-in hierarchy's levels with columns of your date table. In DAX, replace `Sales[Order Date].[Date]` with `'Date'[Date]`, and the other parts with the matching columns.
5. Go to **File** > **Options and settings** > **Options**. Under **Current file**, select **Data Load**, and clear **Auto date/time** in the **Time intelligence** section. Power BI removes the generated tables.
6. Under **Global** > **Data Load**, clear **Auto date/time for new files**, so that new files start without them.
7. Run `trailsbi diff` on the two versions. It lists the measures and visuals that still use a built-in hierarchy that has gone. It doesn't compare numbers, so check a few totals by month and year yourself.
8. Publish the model and the reports you changed.

In a PBIP project, let Desktop remove the tables. Don't delete their `.tmdl` files by hand: the date column's `variation` and a relationship still point to them.

## When to leave it

- A small file for a quick question, with one date column and calendar years. This is what the feature is for.
- A finished report that relies on the built-in hierarchy in many places, has normal dates and has no size or refresh problem. The rework may cost more than it saves.

## Good to know

- The option covers the whole file. You can't turn it off for one column.
- If you can't do the rework yet, look for placeholder dates such as 1900 or 9999 and replace them with blanks in Power Query. That shrinks the tables and keeps the built-in hierarchy. Those rows then show under a blank date, and a measure or filter that looks for the placeholder needs the same change.
- The built-in **Month** and **Quarter** levels don't include the year. A visual that shows months without a year adds up the same month of all years. Check for this when you replace them.
- TrailsBI's Lineage view lists the visuals that use a date column, but doesn't say which of them use its built-in hierarchy. After the change it doesn't report those as broken either. `trailsbi diff` does.
- TrailsBI's other model rules skip these generated tables.

## Related rules

- [Model should have a date table](model-should-have-a-date-table.md)
- [Date/calendar tables should be marked as a date table](date-calendar-tables-should-be-marked-as-a-date-table.md)
- [Split date and time](split-date-and-time.md)

## Links

- [Apply auto date/time in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-auto-date-time)
- [Auto date/time guidance in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/auto-date-time)
- [Automatic time intelligence in Power BI (SQLBI)](https://www.sqlbi.com/articles/automatic-time-intelligence-in-power-bi/)
