# No marked date table

The model has no marked date table. When someone asks Copilot about year to date or last year, the answer can be blank, wrong or based on the wrong date.

## What it checks

The whole model, once. It passes when at least one table has both of these:

- the data category `Time`
- a key column (`isKey`) of type date/time, or with no data type in the file, which happens with date tables made in DAX

**Mark as date table** in Power BI Desktop sets both. The model also passes when a table has a calendar for calendar-based time intelligence.

If no table passes, you get one finding. It names the model (often just "Model") and has no note. You get it when there is no date table, and also when there is one that nobody marked. The hidden tables that **Auto date/time** makes don't count.

## Why it matters

People ask about time a lot: "sales this year", "March against last March". Copilot answers from your model's measures, columns and relationships, or writes DAX over them. Two things go wrong without a marked date table:

- **The calculation.** Classic time intelligence, such as `TOTALYTD` and `SAMEPERIODLASTYEAR` on a date column, needs a table with every day in it. If your tables are related to it on a whole number key such as `20270131`, it also needs the mark. Without it, last year can be blank, and year to date can show one month only. There is no error, so the person who asked has no sign that the answer is off.
- **The choice of date.** With no shared date table, each question can land on a different column: order date, ship date, a customer's birthday. One date table with clear Year and Month columns gives Copilot an obvious place to filter.

The mark isn't a promise. Microsoft's own documentation shows Copilot filtering a customer's birthday column in a model that has a marked date table. You still have to test.

How much it matters depends on the model. Fix it first if tables are related on a whole number key and measures compare periods. If they are related on the date column itself, Power BI already treats that column as the date, and your totals are probably right without the mark. Microsoft still asks for it with classic time intelligence.

## Example

`Sales` is related to `Date` on a whole number key, and a measure looks up last year. This part is the same before and after:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	measure 'Sales Last Year' = CALCULATE([Total Sales], SAMEPERIODLASTYEAR('Date'[Date]))

	column Amount
		dataType: decimal
		sourceColumn: Amount

	column OrderDateKey
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: OrderDateKey

relationship Sales_Date
	fromColumn: Sales.OrderDateKey
	toColumn: Date.DateKey
```

Before, the date table is there but not marked. Its Year and Month columns are left out here:

```tmdl
table Date

	column Date
		dataType: dateTime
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
		summarizeBy: none
		sourceColumn: Date

	column DateKey
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: DateKey
```

Two lines are new: `dataCategory: Time` and `isKey`. Someone asks "How did March 2027 compare with March 2026?", and Copilot uses the two measures, filtered to the year 2027 and the month March:

| | Total Sales | Sales Last Year |
| --- | --- | --- |
| Before | 90 | (blank) |
| After | 90 | 75 |

Before, the filter on the year 2027 stays in place while the measure looks for days in 2026, so nothing is left.

## How to fix it

**This can break visuals and change numbers.** Look at three things first:

- **Date hierarchies.** Marking a table removes the hidden date table behind its date column. Relating a date column to your date table removes the one behind that column. Visuals that use such a **Date Hierarchy**, and DAX such as `Sales[Order Date].[Year]`, stop working. Move them to the date table's own columns.
- **Measures that filter the date column.** With a whole number key, a filter on `'Date'[Date]` clears the filters on Year and Month once the table is marked. That is what corrects time intelligence, but it can change other measures too.
- **Verified answers.** If the visual behind one uses a **Date Hierarchy**, it needs the same repair.

TrailsBI's Lineage view shows what uses each date column. Keep a copy of the project to compare with.

If you already have a date table, start at step 2.

1. Load the date table from your data warehouse if it has one. If not, select **New table** on the **Modeling** ribbon and enter this, with full years that cover your data:

   ```dax
   Date =
   ADDCOLUMNS(
       CALENDAR(DATE(2026, 1, 1), DATE(2027, 12, 31)),
       "Year", YEAR([Date]),
       "Month Number", MONTH([Date]),
       "Month", FORMAT([Date], "MMMM")
   )
   ```

   Then select `Month` and use **Sort by column** to sort it by `Month Number`. In a DirectQuery model, add the table to the data source instead.
2. In **Model view**, relate the date column of each fact table to the date table, with the date table on the "one" side. If they are already related on a whole number key, keep that relationship. A date column that also holds times finds no match, except at midnight: change its type to **Date** in Power Query first.
3. Select the date column. On the **Column tools** tab, check that **Data type** is **Date** or **Date/time**.
4. In the **Data** pane, right-click the table and select **Mark as date table** > **Mark as date table**. If you see **Calendar options** instead, select it: **Mark as date table** is on the screen that opens.
5. Choose the column with one row per day, not the whole number key, and save. Desktop refuses a column with blanks, repeated dates, missing days or different times of day.
6. Point your time intelligence measures at `'Date'[Date]`, not at a date in the fact table.
7. Make sure Copilot can use the table. In **Prep data for AI** > **Simplify data schema**, keep the date, Year and Month columns, and clear dates nobody asks about.

In a PBIP project, if only the mark is missing, you can add the two lines from the example to the table's `.tmdl` file. Take `isKey` off any other column of that table. Save in Desktop first, because loading the change discards unsaved work there. Edit the file, then select **Apply external changes** in Desktop's banner. Before the August 2026 release, close the project and open it again instead. This way skips Desktop's check of the dates, so check them yourself.

### Check the result

1. Put Year, Month and your year to date and last year measures in a table visual, and compare them with figures you trust.
2. Close and reopen the **Copilot** pane, and ask the same thing in words, such as "sales in March 2027 against March 2026".
3. Select **Add to page** on the answer. The visual shows which date column Copilot filtered.
4. Run TrailsBI again to see the finding go away. `trailsbi diff` against your copy lists what changed in the model and the visuals that broke.

## When to leave it

- The model has no dates, or nobody asks about periods.
- Nobody uses Copilot or a data agent with this model, and no measure compares periods.

## Good to know

- **It reads settings, not data or relationships.** A marked table with missing years, or one that nothing is related to, passes.
- **A date table that Copilot can't use passes too.** The rule doesn't look at whether the table is hidden or left out of the AI data schema. Fields hidden in the model start out excluded from that schema.
- **The key has to be the date.** If the table has the category `Time` but its key is a whole number column, the finding stays.
- **Several dates in one table need words as well.** If sales have an order date and a ship date, say in the AI instructions which one to use by default, for example "Use the order date unless the user asks about shipping". If your year isn't the calendar year, give fiscal periods their own columns.
- **A calendar passes without the mark.** With calendar-based time intelligence, a preview feature, Microsoft doesn't ask for the mark in most cases. It still does if you also use classic functions, if tables are related to the date table on something other than a date/time column, or if people use advanced date filters in Excel PivotTables. This rule won't tell you.
- **Same check, two views.** [Model should have a date table](model-should-have-a-date-table.md) uses the same condition, so one fix clears both.

## Related rules

- [Model should have a date table](model-should-have-a-date-table.md)
- [Date/calendar tables should be marked as a date table](date-calendar-tables-should-be-marked-as-a-date-table.md)
- [Date table without a hierarchy](ai-date-no-hierarchy.md)
- [No AI data schema](ai-no-schema.md)

## Links

- [Set and use date tables in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-date-tables)
- [Design guidance for date tables in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/model-date-tables)
- [Use Copilot with semantic models in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-semantic-models)
- [Implement time-based calculations in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-time-intelligence)
