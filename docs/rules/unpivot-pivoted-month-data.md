# Unpivot pivoted (month) data

A table has a column for each month. With one row per month instead, one measure, one date and time calculations work for every month and year.

## What it checks

Tables whose numeric columns have the months January to June in their names, short (`Jan`) or in full (`January`), in capitals or not. All six have to be there. July to December aren't checked.

The month has to be a word of its own in the name. Spaces, digits, signs and a capital letter separate words, so `Jan 2027`, `FEB2027`, `Mar_Sales` and `AprSales` count. `Margin` and `Mayor` don't.

Numeric means whole number, decimal number or fixed decimal number. Hidden columns count too.

The finding names the table. It has no note, and a table gives one finding however many month columns it has.

## Why it matters

Mostly for the calculations you can and can't write:

- **Totals.** A yearly total has to add up twelve columns, and so does every variation of it.
- **Time.** The month is in a column's name, not in the data. A slicer on your date table can't filter it, and functions such as `SAMEPERIODLASTYEAR` and `TOTALYTD` have no date to work with.
- **Trends.** A line chart needs one field for its axis. Here each month is a separate field.
- **New periods.** If the names include the year (`Jan 2027`), each new year means new columns, and changes to the measures and visuals that use them.

Speed and size are a weaker reason. A table of a few hundred budget rows won't get noticeably faster. A large one may or may not get smaller: it has fewer columns, but up to twelve times the rows. Measure it if that's why you're changing it.

## Example

Before, one row per product and a column per month:

| Product | Jan | Feb | Mar | ... | Dec |
| --- | --- | --- | --- | --- | --- |
| Bikes | 10 | 12 | 9 | ... | 15 |
| Helmets | 4 | 5 | 5 | ... | 8 |

```dax
Total Budget =
    SUM(Budget[Jan]) + SUM(Budget[Feb]) + SUM(Budget[Mar]) + SUM(Budget[Apr])
        + SUM(Budget[May]) + SUM(Budget[Jun]) + SUM(Budget[Jul]) + SUM(Budget[Aug])
        + SUM(Budget[Sep]) + SUM(Budget[Oct]) + SUM(Budget[Nov]) + SUM(Budget[Dec])
```

After, one row per product and month:

| Product | Month | Amount |
| --- | --- | --- |
| Bikes | 2027-01-01 | 10 |
| Bikes | 2027-02-01 | 12 |
| Bikes | 2027-03-01 | 9 |

```tmdl
table Budget

	measure 'Total Budget' = SUM(Budget[Amount])

	column Product
		dataType: string
		sourceColumn: Product

	column Month
		dataType: dateTime
		formatString: MMMM yyyy
		sourceColumn: Month

	column Amount
		dataType: int64
		sourceColumn: Amount

	partition Budget = m
		mode: import
		source =
				let
					Source = Excel.Workbook(File.Contents("C:\Data\Budget 2027.xlsx"), null, true),
					Sheet = Source{[Item = "Budget", Kind = "Sheet"]}[Data],
					Headers = Table.PromoteHeaders(Sheet),
					Unpivoted = Table.UnpivotOtherColumns(Headers, {"Product"}, "Month", "Amount"),
					Dates = Table.TransformColumns(
						Unpivoted,
						{"Month", each Date.FromText("1 " & _ & " 2027", [Format = "d MMM yyyy", Culture = "en-US"]), type date}
					),
					Types = Table.TransformColumnTypes(Dates, {{"Product", type text}, {"Amount", Int64.Type}})
				in
					Types
```

The total is the same. The month is now a date you can filter, group and relate to a date table.

## How to fix it

**This removes the month columns, so visuals and measures that use them break.** Look the table up in TrailsBI's Lineage view first to see what uses each column. Reports that aren't in the project don't show up there.

If anything uses the month columns, build the new table next to the old one: in Power Query Editor, right-click the query and select **Duplicate**, and do the steps on the copy. The copy is a new table with a name of its own, and it starts without the old table's measures, calculated columns, relationships and row-level security filters.

**Deleting the old query deletes its table, with every measure stored in it.** Before you do, move those measures to another table (select one in **Model view** and change its **Home table**), and add the relationships and row-level security filters to the new table. Without the filters, people can see rows they couldn't see before.

Also check the table's relationships. If it's on the "one" side of one, its key now repeats on every month and the refresh fails. That happens when months were added to a dimension, such as `Product`. Keep the dimension as it is without the months, and put the months in a table of their own.

1. On the **Home** tab, select **Transform data**, then select the query.
2. Under **Applied Steps**, look for a **Changed Type** step that Power Query added by itself. It lists the month columns by name and fails if one of them is renamed. Delete it. You set the types again in step 7.
3. Remove total columns, such as `Total` or `Q1`. If they stay, they're unpivoted too: their amounts are counted twice, and the date formula in step 6 gives an error for them.
4. Select the columns that aren't months, here `Product`. Right-click one of them and select **Unpivot other columns**. Months added to the source later are picked up at the next refresh. So is any other new column. If that's a risk, select the months and use **Unpivot only selected columns** instead.
5. You get the columns **Attribute** and **Value**. Rename **Value** to `Amount`.
6. Make a real date from the month's name. On the **Add column** tab, select **Custom column**, name it `Month`, and enter the formula below. Then remove **Attribute**.
7. Set the type of `Month` to **Date** and of `Amount` to a number. Set the types of the columns you kept too, to what they were before step 2. A key that turns into text no longer matches its relationship.
8. Select **Close & Apply**.
9. Relate `Month` to the date column of your date table, many to one.
10. Replace the measure that adds up the months with `SUM(Budget[Amount])`, with your table's name. Move the visuals to it, with the month from your date table on the axis.

```powerquery
Date.FromText("1 " & [Attribute] & " 2027", [Format = "d MMM yyyy", Culture = "en-US"])
```

Use `MMMM` for full names such as `January`. If the table has a `Year` column, select it together with `Product` in step 4, and start the formula with `"1 " & [Attribute] & " " & Text.From([Year])`. If the name already holds the year, as in `Jan 2027`, use `"1 " & [Attribute]`. If the columns are a fiscal year, some months belong to another calendar year: give those the right year.

In a PBIP project you can also edit the query, columns and measure in the table's `.tmdl` file under `definition/tables`. Save the project in Desktop first. After the edit, select **Apply external changes** in Desktop's banner, which discards anything you didn't save there, and refresh. Before the August 2026 release, close the project first and reopen it after. If a database is the source, a view that returns one row per month does the same work there. Prefer that for a DirectQuery table, where Power Query steps are limited to what can be turned into a query to the source.

To check the result, compare the yearly total and one month for one product with the old table. `trailsbi diff` shows what changed between the two versions of the project. It doesn't calculate the numbers.

## When to leave it

- The table is only shown as it is, and nobody needs a trend, a date filter or a comparison between years.
- The columns aren't one value per month. See the false alarms below.
- Many reports outside the project use the columns, and the cost of changing them is higher than the gain. Then build the new table next to the old one, and use it for new reports.

## Good to know

- False alarms are rare, but the rule only reads names. One column can match several months: `Jan Feb Mar` and `Apr May Jun` together are enough for a finding, though they hold quarters.
- It doesn't see months called `M01` or `2027-01`, months joined to another word without a capital letter between them (`jansales`, `JANSALES`), names in languages that spell them differently, tables with fewer than the first six months (a fiscal year split over two tables, say), or month columns stored as text or without a data type in the model's files. Quarters and years as columns are the same problem, and it doesn't check those either.
- Empty cells disappear: Power Query makes no row for a null. A `SUM` stays the same, but a count of rows doesn't. If you need a row for each month, replace null with 0 before the unpivot. That changes averages.
- A monthly amount sits on the first day of its month. A visual by day shows the whole month's budget on that day, so compare budget and sales by month or longer.
- With several values per month, such as `Jan Sales` and `Jan Cost`, unpivot first, then split **Attribute** at the space into a month and a kind of value.
- Unpivoting in Power Query gives the table a [Minimize Power Query transformations](minimize-power-query-transformations.md) finding, because that rule looks for unpivot steps. For a small table, accept it: the better shape is worth more. Unpivoting in the source avoids it.

## Related rules

- [Model should have a date table](model-should-have-a-date-table.md)
- [Minimize Power Query transformations](minimize-power-query-transformations.md)
- [Date/calendar tables should be marked as a date table](date-calendar-tables-should-be-marked-as-a-date-table.md)

## Links

- [Unpivot columns](https://learn.microsoft.com/power-query/unpivot-column)
- [Table.Unpivot](https://learn.microsoft.com/powerquery-m/table-unpivot)
- [Date.FromText](https://learn.microsoft.com/powerquery-m/date-fromtext)
- [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
