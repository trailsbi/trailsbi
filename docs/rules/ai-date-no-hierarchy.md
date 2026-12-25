# Date table without a hierarchy

The date table has no visible hierarchy to drill through. Nothing calculates wrong, but the order of the periods isn't written in the model for people or AI.

## What it checks

Every table with the data category `Time`, which **Mark as date table** in Power BI Desktop sets. If no table in the model has it, the rule goes by name: `Date`, `Dates` or `Calendar`, also with `Dim` or `Table` added, such as `DimDate`, `Dim Date`, `Date Table` or `Calendar Table`.

A table passes when it has at least one hierarchy with two or more levels that is visible. A hierarchy doesn't count if it is hidden in the model, or if it is set to `Hidden` in the AI data schema. A date table set to `Hidden` there is skipped.

You get one finding for each table that doesn't pass. The finding names the table and has no note. Hidden tables are checked too. The hidden tables that **Auto date/time** makes are left out.

The rule doesn't look at the hierarchy's name, or at which columns its levels use and in what order.

## Why it matters

This is a convenience, not an error. Your numbers, refresh and existing visuals are the same with or without it.

- **For report authors.** A hierarchy puts four fields in a visual in one move, always in the same order. Readers can then drill from year to quarter to month. Without it, each author adds the columns one by one and picks an order. If you marked your date table, the built-in **Date Hierarchy** of its date column is gone as well, so nothing replaces it until you make your own.
- **For Copilot.** Microsoft's guide to preparing a model for Copilot recommends clear hierarchies, and gives Year > Quarter > Month > Day in the date table as its example. It doesn't say how much answers improve. Clear Year and Month columns, and relationships that work, matter more.

Fix it when you're working on the date table anyway. It takes a few minutes.

## Example

Before, the date table has the columns but no hierarchy:

```tmdl
table Date
	dataCategory: Time

	column Date
		dataType: dateTime
		isKey
		formatString: Short Date
		summarizeBy: none
		sourceColumn: Date

	column Year
		dataType: int64
		summarizeBy: none
		sourceColumn: Year

	column Quarter
		dataType: string
		summarizeBy: none
		sourceColumn: Quarter

	column Month
		dataType: string
		summarizeBy: none
		sortByColumn: 'Month Number'
		sourceColumn: Month

	column 'Month Number'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: MonthNumber
```

After, the columns are the same and this is added at the end of the table:

```tmdl
	hierarchy Calendar

		level Year
			column: Year

		level Quarter
			column: Quarter

		level Month
			column: Month

		level Day
			column: Date
```

Each level points at a column of the same table. A level can have its own name: `Day` shows the `Date` column.

In a matrix with `Calendar` on the rows, a reader can now go from 2027 to its first quarter, to March, to a single day.

## How to fix it

First look at the date table in the **Data** pane of **Model view**, where you can also see hidden fields. If it already has a hierarchy, you may not need a new one:

- **It is hidden.** Select it and turn off **Is hidden** in the **Properties** pane. In TMDL, delete `isHidden` under the hierarchy.
- **It has one level.** Add the other levels as in step 5 below.
- **It isn't in the AI data schema.** Do step 6 below.

If there is none, make one. Adding a hierarchy doesn't change existing visuals or measures.

1. Check that the table has a column for each level: year, quarter, month and date. A hierarchy can't use columns from another table. Add the missing ones where the table is made: in the source, in Power Query or in its DAX.
2. If the month is a name, such as "March", select it and use **Sort by column** to sort it by the month number. Otherwise the months show in alphabetical order.
3. In **Model view**, right-click the year column in the **Data** pane and select **Create hierarchy**.
4. In the **Properties** pane, set **Name** to something no other field in the table is called, such as `Calendar`.
5. In the same pane, add the quarter, month and date columns as levels, from the largest period to the smallest. Rename levels there if you want. Then select **Apply Level Changes**. Without this, the levels aren't saved.
6. If the model has an AI data schema, open **Prep data for AI** on the **Home** ribbon, go to **Simplify data schema** and check that the date table and its hierarchy are selected. Select **Apply** if you changed anything.

In a PBIP project, you can add the `hierarchy` block to the date table's `.tmdl` file instead. Use your own column names, with single quotes around names that have a space, and indent with tabs. Save in Desktop first, because loading the change discards unsaved work there. Edit the file, then select **Apply external changes** in Desktop. Before the August 2026 release, close the project and open it again instead.

### Check the result

1. Put the hierarchy on the rows of a matrix with a measure you know. Expand it to the days, and check the order of the quarters and months.
2. Run TrailsBI again to see the finding go away. `trailsbi diff` against the earlier version should list one added hierarchy and no broken visuals.

## When to leave it

- Nobody drills through dates in your reports, and nobody asks Copilot about this model.
- The table holds only one kind of period, for example one row per year. There is nothing to drill into.
- The table is a hidden helper that no report shows.
- You left the hierarchy out of the AI data schema on purpose. The finding stays, even though report authors can use the hierarchy. A date table that is itself set to `Hidden` there isn't listed.

## Good to know

- **The built-in Date Hierarchy doesn't count.** Power BI keeps it in a hidden table, not in yours.
- **A marked table hides the others.** Once any table has the category `Time`, tables that are only named `Date` or `Calendar` aren't checked. So a second date table that nobody marked gets no finding.
- **Other names need the mark.** Without it, tables such as `Fiscal Calendar`, `Calendars`, `tblDate` or `dimdate` (all lower case) aren't checked.
- **A pass isn't a review.** Any visible hierarchy with two levels passes, even one that has nothing to do with periods or has them in the wrong order.
- **Fiscal years need their own hierarchy.** Build it from fiscal year and fiscal quarter columns, and name it so that nobody confuses the two, such as `Fiscal Calendar`. A column can be in more than one hierarchy.
- **Copies lose it.** A date table made in DAX as a copy of another, such as `Ship Date = 'Date'`, doesn't get the hierarchies of the original. Each marked copy gets its own finding.
- **Hierarchies bring their columns to Copilot.** If you keep the hierarchy in the AI data schema, Copilot gets all its columns, even those you cleared in the table.
- **Keep the columns visible if people use them.** Hiding Year or Month because the hierarchy has them can stop verified answers that use those columns.
- **Renaming or deleting it later can break visuals.** Once reports use the hierarchy, check TrailsBI's Lineage view before you change it.

## Related rules

- [No marked date table](ai-no-date-table.md)
- [Month (as a string) must be sorted](month-as-a-string-must-be-sorted.md)
- [Remove auto-date table](remove-auto-date-table.md)
- [No AI data schema](ai-no-schema.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Tutorial: From dimensional model to stunning report in Power BI Desktop](https://learn.microsoft.com/power-bi/create-reports/desktop-dimensional-model-report)
- [Set and use date tables in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-date-tables)
- [Prepare your data for AI: AI data schemas](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-data-schema)
