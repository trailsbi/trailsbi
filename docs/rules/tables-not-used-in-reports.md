# Tables not used in the report

No visual, page or filter depends on this table, yet it may still be loaded at every refresh. Check its relationships before you remove it.

## What it checks

TrailsBI starts at the visuals and pages of the reports it read and follows everything they need, back to the source. A table is listed when it's never reached. It counts as used when at least one of these is true:

- A visual, or a filter on a visual, a page or the report, uses one of its columns or measures.
- The DAX of something used names the table, or one of its columns or measures.
- The Power Query of a table that is used reads it.
- It has a row-level security filter, or the filter of another table looks something up in it.
- It holds an aggregation of a table or column that is used (**Manage aggregations**).
- Its incremental refresh policy reads one of its columns to detect data changes.

**A relationship doesn't count as a use of the table.** Its key columns do count as used in [Columns not used in the report](columns-not-used-in-reports.md), so you can find the table here and its key not there. A table that only passes filters between two others is listed, although the numbers depend on it. Check for this first.

The finding names the table. It has no note, and it doesn't tell you whether the table is hidden.

The rule needs a report with at least one visual. If TrailsBI read several, a table is listed only when none of them uses it. The tables of a semantic model that no report there uses aren't listed. That includes a model whose only report beside it connects to a published semantic model instead.

## Why it matters

In an import model, each refresh reads the table from its source and stores a copy in memory. If nobody needs it, that's refresh time, load on the source and model size for nothing. A forgotten fact table can be a large part of a model. A small lookup table costs almost nothing.

A DirectQuery table stores no data, and Direct Lake loads only the data a query needs. There, removing the table is mostly tidying.

In every mode, an extra visible table is one more thing report authors have to look past or pick by mistake. The finding itself doesn't mean that a number is wrong.

## Example

`Store Targets` was added for a page that has since been deleted. It's related to `Product`, but no visual shows it and no measure reads it.

Before, in `tables/Store Targets.tmdl`:

```tmdl
table 'Store Targets'

	column Category
		dataType: string
		sourceColumn: Category

	column Target
		dataType: decimal
		sourceColumn: Target

	partition 'Store Targets' = m
		mode: import
		source =
				let
				    Source = Sql.Database("sql.contoso.com", "Shop"),
				    Targets = Source{[Schema="dbo",Item="StoreTargets"]}[Data]
				in
				    Targets
```

And in `relationships.tmdl`:

```tmdl
relationship 7c1f0a52-3b7e-4c7d-9a51-2f6f0d1f9e10
	toCardinality: many
	fromColumn: 'Store Targets'.Category
	toColumn: Product.Category
```

After: the table's file, its relationship and its `ref table 'Store Targets'` line in `model.tmdl` are gone. `Product` filters `Store Targets` and not the other way round, so no other table loses a filter.

## How to fix it

### 1. Find out what the table does

1. Open the table in TrailsBI's Lineage view and look at its **Relationships**, which list the tables it's connected to.
2. Open **Model view** in Desktop and follow the arrows on those relationships: they show the direction of the filters. The → in TrailsBI's list doesn't. It usually points from the many side to the one side, and filters go the other way. **If filters reach a used table through this one, keep it.** Take a `Customer Account` bridge between `Customer` and `Account`: without it, a slicer on `Customer` no longer filters transactions, and every customer shows the same total. No visual shows an error.
3. If the model has row-level security, check whether a role's filter travels through this table. **If you delete it, people may see rows they shouldn't.**
4. See whether other listed measures, calculated tables or queries read it. Decide about those first, or their formulas break.
5. Check the report's bookmarks. TrailsBI doesn't read the filters saved in them.

### 2. Check what TrailsBI didn't read

Other reports on the same semantic model, Excel workbooks and paginated reports may use the table. **Removing it breaks everything that does.** The impact analysis of the semantic model in the Power BI service shows which reports and dashboards are connected, but not which tables they use. Ask their owners, or read those reports with TrailsBI too.

If you aren't sure, hide the table first. Existing visuals keep working. The finding stays, because a hidden table is still loaded.

### 3. Remove it

Keep a copy of the project, or commit it, first. The table's measures, calculated columns and relationships go with it. If you need one of its measures, move it first.

**If no other query needs its Power Query:** right-click the table in the **Data** pane and select **Delete from model**.

**If another query reads it,** for example in a merge or an append, keep the query and stop loading it:

1. Select **Transform data**.
2. Right-click the query and clear **Enable load**.
3. Select **Close & Apply**.

The query still runs for the queries that need it, but it no longer fills a table in the model.

**In a PBIP project:** if a column of the table has a `variation` block, delete the table in Desktop instead, because an automatic date table is tied to that column. Otherwise, save in Desktop first. Then:

1. Delete the table's file in `definition/tables`.
2. Delete its `ref table` line in `model.tmdl`, and its relationships in `relationships.tmdl`.
3. Search the `definition` folder for the table's name. Perspectives, translations in `cultures`, roles and other tables' DAX or Power Query may still name it.
4. Select **Apply external changes** in Desktop. This needs the August 2026 release or later, and it discards anything you haven't saved there. With an older version, close the project before you edit and open it again afterwards.

### 4. Check the result

1. Refresh, and compare a few totals with the old version, with slicers set. If you use roles, test them with **View as** on the **Modeling** tab.
2. Run `trailsbi diff` on the old and new versions. It shows what was removed and what that breaks. It doesn't run the report, so it can't replace step 1.
3. Run TrailsBI again. Nothing new should appear under [Fields missing from the semantic model](missing-fields.md). A table that only the removed one needed was already listed, so you can look at it next.

## When to leave it

- **It's a bridge table,** or another table that filters pass through. The finding stays, and that's fine.
- **The semantic model is shared.** Other reports, Excel users or people who build their own reports may need the table.
- **It's there for a page you're still building.**
- **You already stopped using it but can't check the other reports yet.** Hide it until you can.

## Good to know

- **Object-level security doesn't count as a use.** A table that a role hides with `metadataPermission: none` is listed if nothing else uses it.
- **Bookmarks aren't read.** A table used only by a filter saved in a bookmark is listed.
- **Field parameters are listed too.** If no visual or slicer uses the parameter, you can delete its table like any other.
- **Chains are listed together.** If a listed calculated table copies `Returns`, and nothing else uses `Returns`, both are listed. Remove the copy first.
- **One used field is enough,** unless it's only used as a relationship key. A table of 40 columns isn't listed if a visual uses a single one, or if the table only holds a measure that is used. [Columns not used in the report](columns-not-used-in-reports.md) lists the others.
- **A refresh policy can hide a finding.** With **Detect data changes** on, the table counts as used even if no report needs it.
- **Left out on purpose:** Power BI's automatic date tables, and calculation groups, which have [their own rule](calc-groups-not-used-in-reports.md).
- **Filter files change the result.** If you leave out reports or pages with one, tables that only they use are listed.

## Related rules

- [Columns not used in the report](columns-not-used-in-reports.md)
- [Measures not used in the report](measures-not-used-in-reports.md)
- [Calculation groups not used in the report](calc-groups-not-used-in-reports.md)
- [Ensure tables have relationships](ensure-tables-have-relationships.md)

## Links

- [Data reduction techniques for Import modeling](https://learn.microsoft.com/power-bi/guidance/import-modeling-data-reduction)
- [Many-to-many relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-many-to-many)
- [Managing query refresh](https://learn.microsoft.com/power-bi/connect-data/refresh-include-in-report-refresh)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
