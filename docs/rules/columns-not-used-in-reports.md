# Columns not used in the report

Nothing in the reports TrailsBI read depends on this column. It may only add size and refresh time, but check other reports first.

## What it checks

Every column of the semantic model, hidden or visible, starting from the reports in your project. A column counts as used when:

- a visual, a slicer or a filter uses it (on a visual, a page or the whole report, hidden pages included), or a page uses it for drillthrough or as a tooltip field
- a measure, calculated column, calculated table or hierarchy that is itself used needs it
- it sorts a used column (**Sort by column**), or is an aggregation of one
- a role's row-level security names it, or its object-level security does and the table is used
- a relationship uses it, active or not, or a calculated column in a relationship is made from it
- **Detect data changes** of an incremental refresh policy reads it

Everything else is listed, with its table. The note **calculated** marks a calculated column, written in DAX.

A relationship with one of Power BI's automatic date tables doesn't count: every date column has one when **Auto date/time** is on.

The rule needs a report with at least one visual. In a folder with several projects, it only checks semantic models that a report in that folder uses. If the only report beside the model connects to a published semantic model instead, nothing is listed.

## Why it matters

In an import model, every column is read from the source at refresh and kept in memory. A column nobody looks at costs the same as one on every page.

How much you gain depends on the column. IDs, GUIDs, timestamps and free text on a large fact table have many distinct values and can take a real share of the model. A status with five values, or any column of a small table, saves little. In a DirectQuery table the data isn't stored, so removing a column only tidies the model.

A shorter field list also makes the right field easier to find. Your numbers aren't affected.

## Example

The report shows `Total Sales` by product category. Nobody uses `Order Comment`.

Before:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	column Amount
		dataType: decimal
		sourceColumn: Amount

	column ProductKey
		dataType: int64
		isHidden
		sourceColumn: ProductKey

	column 'Order Comment'
		dataType: string
		sourceColumn: Order Comment

	partition Sales = m
		mode: import
		source =
				let
				    Source = Sql.Database("sql.contoso.com", "Shop"),
				    Orders = Source{[Schema="dbo",Item="Sales"]}[Data]
				in
				    Orders
```

After:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	column Amount
		dataType: decimal
		sourceColumn: Amount

	column ProductKey
		dataType: int64
		isHidden
		sourceColumn: ProductKey

	partition Sales = m
		mode: import
		source =
				let
				    Source = Sql.Database("sql.contoso.com", "Shop"),
				    Orders = Source{[Schema="dbo",Item="Sales"]}[Data],
				    #"Removed Columns" = Table.RemoveColumns(Orders, {"Order Comment"})
				in
				    #"Removed Columns"
```

`Order Comment` is gone from the table and from the query, so it's no longer loaded. `ProductKey` was never listed, because a relationship uses it: without it, sales can't be split by category.

## How to fix it

### 1. Check what the rule can't see

**Removing a column breaks everything that uses it, also outside your project.**

1. Select **Show in lineage** on the finding. If the column feeds a measure or another column, that one isn't used either: decide on it first. Otherwise its formula breaks.
2. Find the other reports on this semantic model. In the Power BI service, open the workspace's lineage view and select the impact analysis button on the model's card. It counts the reports and dashboards that depend on the model, not the columns they use.
3. Ask the owners of those reports, and anyone who uses the model from Excel, paginated reports or their own DAX queries.
4. Read "Good to know" below: some uses inside the project aren't counted.

If you aren't sure, hide the column first. Existing visuals keep working and new ones are less likely to use it. The finding stays, because hiding saves no memory.

### 2. Remove it

Keep a copy of the project, or commit it, first. Start with the columns that have many distinct values: `EVALUATE COLUMNSTATISTICS()` in **DAX query view** shows the cardinality of each column.

**A column from Power Query:**

1. Select **Transform data** and open the table's query.
2. Go to the last step. On the **Home** tab, select **Choose columns**, clear the columns you don't need and select **OK**.
3. If other queries reference this one, check that they don't need the column.
4. Select **Close & Apply**.

**A calculated column:** right-click it in the **Data** pane and select **Delete from model**.

**In a PBIP project:** save in Desktop, then open the table's `.tmdl` file under `definition/tables`. Delete the `column` block and add the step to the query, as in the example. Look for the column's name in the rest of the model's folder too: hierarchies, `sortByColumn`, perspectives and translations can still refer to it. Then select **Apply external changes** in Desktop (August 2026 release or later) and refresh the table. It discards anything you haven't saved in Desktop. If the column has a `variation` block, delete it in Desktop instead, because an automatic date table is tied to it.

### 3. Check the result

1. Open the report pages that use the table and compare a few totals.
2. Run `trailsbi diff` on the old and new versions. It lists the removed columns and what the change affects.
3. Run TrailsBI again. Nothing new should appear under [Fields missing from the semantic model](missing-fields.md). Columns that only the removed one needed may be listed now.

## When to leave it

- **The semantic model is shared.** If other reports or Excel users need the column, it's used. TrailsBI just hasn't read those files.
- **People explore the data themselves.** Columns offered for their own reports, or for questions to Copilot and data agents, are there on purpose.
- **It belongs to a calculation group.** When no report uses the group, its name column and `Ordinal` are listed too. Don't delete them on their own: decide about the whole group. See [Calculation groups not used in the report](calc-groups-not-used-in-reports.md).

## Good to know

These uses aren't counted, so a column can be listed although something needs it:

- **Hierarchies and sorting that no visual uses.** A level of such a hierarchy, or a column that only sorts another listed column, is listed too. Remove the hierarchy or the sorting first.
- **Whole tables in DAX.** `UNION(Sales, Returns)` uses all columns but names none. `UNION` fails if the tables no longer have the same number of columns.
- **Column names without a table.** If a measure says `[Code]`, its own table has no such column, and two other tables do, TrailsBI can't tell which one is meant and lists both. Write `Sales[Code]`. See [Column references should be fully qualified](dax-columns-fully-qualified.md).
- **Bookmarks.** A filter saved only in a bookmark isn't read.
- **Verified answers.** The visuals saved with Copilot's verified answers aren't read. Check them in **Prep data for AI** first.
- **Power Query.** If a step uses the column, such as a filter, remove the column after that step.

If you leave out pages or reports with a filter file, columns that only they use are listed.

[Remove unnecessary columns](unnecessary-columns.md) asks a different question: does the model itself need this hidden column? It counts relationships and all the model's DAX, but not visuals. A column on both lists is the safest to remove.

The columns of Power BI's automatic date tables, and the columns of field parameters, are never listed. Nor is the key of a relationship whose tables no report uses: see [Tables not used in the report](tables-not-used-in-reports.md) for those.

## Related rules

- [Remove unnecessary columns](unnecessary-columns.md)
- [Measures not used in the report](measures-not-used-in-reports.md)
- [Tables not used in the report](tables-not-used-in-reports.md)
- [Visible objects nothing uses](ai-unused-visible.md)

## Links

- [Data reduction techniques for Import modeling](https://learn.microsoft.com/power-bi/guidance/import-modeling-data-reduction)
- [Semantic model impact analysis](https://learn.microsoft.com/power-bi/collaborate-share/service-dataset-impact-analysis)
- [Choose or remove columns](https://learn.microsoft.com/power-query/choose-remove-columns)
- [Incremental refresh and real-time data for semantic models](https://learn.microsoft.com/power-bi/connect-data/incremental-refresh-overview)
