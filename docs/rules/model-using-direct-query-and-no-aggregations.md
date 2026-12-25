# Consider using aggregations if using Direct Query in Power BI

A DirectQuery model with no aggregations sends its visuals' queries to the source. A small imported summary can answer many of them from memory.

## What it checks

The model as a whole. You get one finding, which names the model and has no note, when all of these are true:

- At least one table is all DirectQuery: every partition it has is in that mode.
- No column in any table is mapped as an aggregation of another column or table (`alternateOf` in TMDL).
- The model uses the current Power BI format (`defaultPowerBIDataSourceVersion: powerBI_V3`).

The rule doesn't look at how many rows a table has or how fast your visuals are. Read it as a suggestion to consider, not as a mistake.

## Why it matters

A DirectQuery table holds no data in the model. When someone opens a page or moves a slicer, Power BI translates the visuals' queries into the source's language, sends them and waits. Many users on a page with many visuals means many queries at the source, and some of them wait in line.

Most of those queries ask for totals by month, region or category, not for single rows. An aggregation table stores such totals at a coarser level, such as one row per day and product. Once it's mapped, Power BI uses it by itself when a query fits, and goes to the detail table when it doesn't. Measures and visuals stay as they are.

How much you gain depends on the detail table. With billions of rows it can be the difference between waiting and not waiting. With a small table and a fast source you may notice nothing.

## Example

Before, `Sales` has two billion rows and every total comes from the source:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	column Amount
		dataType: decimal
		summarizeBy: sum
		sourceColumn: Amount

	partition Sales = m
		mode: directQuery
		source =
				let
				    Source = Sql.Database("sql01", "Shop"),
				    Data = Source{[Schema="dbo", Item="Sales"]}[Data]
				in
				    Data
```

After, `Sales` is the same, and there is a new hidden table. It imports a view with one row per date and product:

```tmdl
table 'Sales by Day'
	isHidden

	column 'Date Key'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: Date Key

	column 'Product Key'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: Product Key

	column Amount
		dataType: decimal
		summarizeBy: sum
		sourceColumn: Amount

		alternateOf
			summarization: sum
			baseColumn: Sales.Amount

	column 'Sales Rows'
		dataType: int64
		summarizeBy: sum
		sourceColumn: Sales Rows

		alternateOf
			summarization: count
			baseTable: Sales

	partition 'Sales by Day' = m
		mode: import
		source =
				let
				    Source = Sql.Database("sql01", "Shop"),
				    Data = Source{[Schema="dbo", Item="Sales by Day"]}[Data]
				in
				    Data
```

`Sales by Day` has many-to-one relationships to `Date` and `Product`, like `Sales`. Both dimensions are now in `mode: dual`.

`Total Sales` by month or by product category now comes from memory. `Total Sales` by customer still goes to the source, because the summary has no customer.

## How to fix it

**Read this first:**

- When you edit a local file in Power BI Desktop, you can't set a table back to DirectQuery after changing it to Import or Dual. Work on a copy, or commit the project first.
- Imported totals are as old as the last refresh, while the detail is live. A total and the rows behind it can differ until the next refresh.
- Aggregations imported from a source that uses single sign-on (SSO) are ignored, so every query still goes to the source. Check this before you build one.

### Add an aggregation table

1. Find the slow visuals. Select **Optimize** > **Performance Analyzer** > **Start recording** > **Refresh visuals**, and expand a visual. The **Direct query** line is the time spent at the source.
2. Choose the level of detail those visuals share, such as day and product. Aim for a tenth of the detail table's rows or fewer.
3. Create a view or table at that level in the source, with a sum for each amount and a count of rows. You can also group the rows in Power Query.
4. Add it to the model in **DirectQuery** mode, and create its relationships to the same dimensions as the detail table.
5. In **Model** view, select the new table. In **Properties** > **Advanced**, set **Storage mode** to **Import**. Accept the offer to set the related dimensions to **Dual**. Leave the detail table in **DirectQuery**.
6. In the **Data** pane, right-click the new table and select **Manage aggregations**. For each value column choose the **Summarization**, the **Detail table** and the **Detail column**. For the count of rows choose **Count table rows**. Select **Apply all**. This also hides the table.
7. If the model has row-level security, make sure each role filters both the detail and the aggregation table. A filter on a dimension related to both does that. Test the roles with **Modeling** > **View as**.
8. Publish, and set a scheduled refresh for the model. The imported and Dual tables need one.

In a PBIP project you can write the mappings in the table's `.tmdl` file, under `definition/tables`, as in the example. Save in Desktop first. After the edit, select **Apply external changes** in its banner, which discards anything you haven't saved there, and refresh the new table so that it has data. In versions before August 2026, close the project before you edit and open it again after.

### Check that it works

- Record the same page again in **Performance Analyzer**. A visual answered from memory has no **Direct query** time.
- Compare totals with the old version of the report, right after a refresh.
- Run `trailsbi diff` on the two versions. Under "What changed" it should list the new table, its relationships and the storage modes you meant to change, and nothing else.

### If a visual still goes to the source

- It groups or filters by something the summary doesn't have, such as a customer or an hour.
- The dimension is in **Import** or comes from another source. Relationship-based aggregations need a regular relationship on both sides, which is why the dimensions are **Dual**.
- The mapping is missing. An average needs a sum and a count of the same column. A distinct count needs a **GroupBy** entry for that column.
- The summary has no relationships. Then every column you group by needs a **GroupBy** entry.
- The data types differ. The aggregation column must have the type of the detail column, except for counts, which are whole numbers.

### Let Power BI do it

With Premium, Premium Per User or Embedded, the service can build and maintain aggregations from the queries people run. It works for some sources, including SQL Server 2019 or later, Azure SQL Database, Snowflake, BigQuery and Databricks. In the semantic model's settings, expand **Scheduled refresh and performance optimization**, set **Automatic aggregations training** to **On**, add at least one refresh time and select **Apply**. After that, you can't download the model as a PBIX file, so keep your copy.

## When to leave it

- **The reports are fast enough.** An aggregation is one more table to refresh and keep right.
- **Totals have to be live.** An imported summary can't be more recent than its refresh.
- **The source already does this**, for example with indexed views or columnstore indexes.
- **Reports mostly show single rows**, or group by columns with nearly as many values as the table has rows. A summary would be almost as large as the detail.
- **The DirectQuery tables come from another Power BI semantic model.** Those connections always use SSO, so an imported aggregation over them would be ignored.
- **You can import everything.** If the data fits and doesn't have to be live, an Import model is simpler and usually faster than DirectQuery with aggregations.

## Good to know

- **Don't delete parts of the aggregation table because TrailsBI lists them as not used.** No visual or measure names the table: Power BI uses it behind the scenes. TrailsBI counts a mapped column as used when the report uses the column or table it sums up. The keys in its relationships count as used too. If the report doesn't use the detail either, the whole table can be listed.
- Automatic aggregations are created in the service, so your project files don't show them. You still get this finding with them on.
- A hybrid table, with Import partitions and one DirectQuery partition, doesn't trigger this rule, because hybrid tables don't support aggregations. Another table that is all DirectQuery still does.
- One mapped column anywhere makes the finding go away, even if other large DirectQuery tables have no aggregation. The rule doesn't check that the mapping is ever used.
- Dual and Direct Lake tables don't count as DirectQuery here.
- Aggregations don't work with dynamic M query parameters.

## Related rules

- [Measures using time intelligence and model is using Direct Query](measures-using-time-intelligence-and-model-is-using-direct-query.md)
- [Check if dynamic row level security (RLS) is necessary](check-if-dynamic-row-level-security-rls-is-necessary.md)

## Links

- [User-defined aggregations](https://learn.microsoft.com/power-bi/transform-model/aggregations-advanced)
- [Composite model guidance in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/composite-model-guidance)
- [Table storage mode in Power BI semantic models](https://learn.microsoft.com/power-bi/transform-model/desktop-storage-mode)
- [Automatic aggregations overview](https://learn.microsoft.com/power-bi/enterprise/aggregations-auto)
