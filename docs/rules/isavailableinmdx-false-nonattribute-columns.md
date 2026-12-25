# Set IsAvailableInMdx to false on non-attribute columns

Hidden columns still get a structure built for Excel PivotTables. Turning it off can save memory, but can slow down DAX that filters the column.

## What it checks

A column is reported when all of these are true:

- The column is hidden, or its table is.
- The table holds data in the model: at least one of its partitions is in Import or Dual mode. DirectQuery and Direct Lake tables are left out.
- `isAvailableInMdx` isn't set to `false`. It's on by default, and TMDL doesn't write the default, so a column with no such line counts as on.
- The column isn't sorted by another column, and no column is sorted by it.
- It isn't a level in a hierarchy, and no automatic date hierarchy (a `variation` in TMDL) or `calendar` needs it.

Each finding names one column and its table. The note "used in DAX" means that a DAX formula names the column: a measure, a calculated column or table, a role filter, or a measure in a report read with the model. Check how it's used before you change it. The note doesn't say whether the formula only adds the column up or filters by it.

The rule doesn't look at the column's size, so a hidden flag with two values is reported like an amount with ten million. The tables Power BI generates for auto date/time are left out.

## Why it matters

When a column is available in MDX, the engine builds an attribute hierarchy for it during processing. MDX is the query language of Excel PivotTables, and this structure is what lets someone put the column on rows, columns or filters there. Report visuals query the model with DAX, which doesn't require it.

The structure takes memory and time to build, and the cost grows with the number of distinct values. A hidden amount or transaction ID in a large fact table can be worth the change. On a column with a few hundred values you're unlikely to notice a difference.

The structure isn't only for Excel, though. In an import model, DAX can use it to filter and group faster. Phil Seamark describes a large model where turning it off made a measure that filters a text column much slower. So the good candidates are columns that measures only add up, not columns they filter or group by.

This is tuning, not a fault. A DAX measure returns the same numbers either way. In a small model you can leave the whole list.

## Example

Before, a hidden amount that is only added up. The finding says "used in DAX", because of the measure:

```tmdl
table Sales

	measure 'Sales Amount' = SUM ( Sales[Amount] )

	column Amount
		dataType: decimal
		isHidden
		summarizeBy: none
		sourceColumn: Amount
```

After:

```tmdl
table Sales

	measure 'Sales Amount' = SUM ( Sales[Amount] )

	column Amount
		dataType: decimal
		isHidden
		isAvailableInMdx: false
		summarizeBy: none
		sourceColumn: Amount
```

Only the `isAvailableInMdx: false` line is new. The `Sales Amount` measure still works, in reports and in PivotTables.

## How to fix it

Start with the columns that have the most distinct values. To find them, open **View Metrics** on the **Advanced** tab of DAX Studio, a free external tool. It lists the size of each column and of its hierarchy.

**This can break Excel workbooks.** A PivotTable that has the column on rows, columns or filters, or a formula or query that reads it with MDX, stops working. TrailsBI doesn't read Excel files, so ask the people who use **Analyze in Excel** first.

Then check the column in TrailsBI's Lineage view. If nothing uses it, removing it saves more than this setting does. If something does, look at how. A column that measures only sum is a good candidate. If a measure, a slicer or a visual filters or groups by it, leave it on unless a test shows no loss. Time the slow pages first with **Performance analyzer**, so you have something to compare with.

Power BI Desktop has no switch for this property in its panes. In **TMDL view**:

1. Select **TMDL view** on the left side of the window.
2. In the **Data** pane, right-click the column and select **Script TMDL**, then a new tab. You can also drag the column, or the whole table, into the editor.
3. Add `isAvailableInMdx: false` under the column, at the same indentation as `isHidden`.
4. Select **Preview** to see the difference, then **Apply**.
5. Refresh the table. TMDL view changes only the definition, without processing data.

In a project (PBIP), you can edit the file instead:

1. Save in Power BI Desktop.
2. Add the line to the column in `definition/tables/<table>.tmdl` and save the file.
3. Select **Apply external changes** in Desktop's banner. It discards anything you haven't saved in Desktop. Versions before August 2026 need the project closed and opened again.
4. Refresh the table.

To check the result:

1. Run `trailsbi diff` on the old and new versions. This property should be the only thing that changed on each column.
2. Open the report pages that use the columns, and any Excel workbooks connected to the model.
3. Compare the sizes in **View Metrics**, and the times in **Performance analyzer**, after the refresh.

If something fails or gets slower, remove the line and refresh again.

## When to leave it

- The column is small. The saving isn't worth the edit and the review.
- An Excel workbook or another MDX tool reads the column. Hidden columns are missing from field lists, but queries can still name them.
- The model is imported and a measure, slicer or visual filters or groups by the column. Hidden columns often do this work inside `CALCULATE`. Queries can get slower without any error.
- A measure tests the column with `SELECTEDVALUE`, as with a hidden table of scenarios or options. With the property on, the engine can work out the answer for an unfiltered column without a scan. With it off, SQLBI shows the same measure needing an extra query and a plan with more branches. Time the measure before and after.

## Good to know

- **No note doesn't mean no use.** The note covers DAX only. A slicer, a visual or a filter in a report can still use the column, and so can a relationship. The Lineage view shows those.
- **The note can be about another column.** When a formula names a column without its table, such as `[Amount]`, every column with that name gets the note.
- **Keys in relationships.** The rule reports hidden keys. A relationship doesn't need the property to work, but filters pass through its keys, so time your reports before and after.
- **"Cannot query internal supporting structures".** This error has been reported in Power BI visuals after the property was changed. Its text asks for a refresh of the table, so do that first. If the error stays, turn the property back on for that column and refresh.
- **Hiding brings new findings.** When you hide a key or a fact column, it can show up here next. That doesn't mean hiding it was wrong.
- **Visible columns aren't reported.** A visible numeric column that measures only add up builds the same structure. If nobody needs it as a field in a PivotTable, you can turn the property off there too.

## Related rules

- [Set IsAvailableInMdx to true on necessary columns](set-isavailableinmdx-to-true-on-necessary-columns.md)
- [Remove unnecessary columns](unnecessary-columns.md)
- [Hide foreign keys](hide-foreign-keys.md)
- [Hide fact table columns](hide-fact-table-columns.md)

## Links

- [IsAvailableInMDX: not just an Excel setting (Phil Seamark)](https://dax.tips/2026/11/05/isavailableinmdx/)
- [New memory options for Analysis Services](https://learn.microsoft.com/archive/blogs/analysisservices/new-memory-options-for-analysis-services)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [IsAvailableInMDX Property (SQLBI)](https://docs.sqlbi.com/dax-internals/optimization-notes/isavailableinmdx-property)
