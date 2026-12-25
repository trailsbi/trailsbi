# Data columns must have a source column

A data column that doesn't say which source column to load can't be filled, so refreshing its table is expected to fail.

## What it checks

A finding is one data column whose `sourceColumn` property is missing or empty (`sourceColumn: ""` counts as empty). It names the column and its table, and has no note. Hidden columns count too.

A data column is one that is loaded from the source, usually through a query. These are skipped:

- calculated columns, which have an `=` after the name in TMDL
- columns of calculated tables
- columns of calculation groups

The rule doesn't check that the name in `sourceColumn` exists in the query.

## Why it matters

A data column has two names. The one after `column` is what reports and DAX use. `sourceColumn` is the name of the column that the table's query returns. It's the link between the two, and it's how Power BI knows what to load.

Without it, the column has nowhere to get values from. Expect the refresh of that table to fail, and with it any scheduled refresh of the model. Tabular Editor's documentation warns that deploying the model can fail too. A model that already holds data can look fine until the next refresh.

This is an error to fix before you publish. It's rare in models made only in Power BI Desktop. The usual causes are a hand edit, a script or AI tool that wrote the TMDL, or a Git merge that dropped a line.

## Example

**Before:** `Net Amount` has a name and a data type, but nothing says where its values come from.

```tmdl
table Sales

	column 'Order Date'
		dataType: dateTime
		formatString: Short Date
		sourceColumn: OrderDate

	column 'Net Amount'
		dataType: decimal

	partition Sales = m
		mode: import
		source =
				let
					Source = Sql.Database("sql01", "Shop"),
					Sales = Source{[Schema="dbo", Item="Sales"]}[Data]
				in
					Sales
```

**After:** the column points at `NetAmount`, the name the query returns. The rest of the table stays the same.

```tmdl
	column 'Net Amount'
		dataType: decimal
		sourceColumn: NetAmount
```

## How to fix it

First decide what the column should be: loaded from the query, calculated with DAX, or gone.

### The column should be loaded

1. Find the name to use. If an earlier version of the project had the line, for example in Git, take it from there. Otherwise select **Transform data** on the **Home** ribbon, select the table's query and read the column header in its last step. For a Direct Lake table, use the column's name in the Delta table.
2. If the query doesn't return the column, change the query first. Look for a step that removes or renames it.
3. Open **TMDL view**, right-click the table in the **Data** pane and select **Script TMDL** to a new tab.
4. Under the column, add `sourceColumn:` and the name from step 1, spelled exactly the same, capitals included.
5. Select **Preview** to check that only this line changes, then **Apply**.
6. Refresh the table. TMDL view changes the model but doesn't load data.
7. Compare a total or a few rows with the source. If you point the column at the wrong source column, the refresh can still work and the numbers will be wrong.

It's often quicker to edit the file, and it's the way in if Desktop won't open the project. Save your work in Desktop, add the line in `definition/tables/<table>.tmdl`, save, then select **Apply external changes** in Desktop (August 2026 or later) or reopen the project. Then refresh and compare, as in steps 6 and 7.

### The column should be calculated

Put `=` and the DAX after the name, and don't add `sourceColumn`. This formula assumes that the table also has `Gross Amount` and `Discount` columns:

```tmdl
	column 'Net Amount' = Sales[Gross Amount] - Sales[Discount]
		dataType: decimal
```

You can make this change in TMDL view or in the file, as above. Then refresh the table so the values are calculated, and check a few rows.

### The column shouldn't be there

Deleting it breaks every visual, measure, relationship, hierarchy and sort order that uses it. Look it up in TrailsBI's Lineage view first. It only knows the reports in the folder you gave it, so check any others yourself. If nothing uses the column, delete it.

### Check the result

Run TrailsBI again: the finding should be gone. `trailsbi diff` against the earlier version should show the change you made and nothing broken.

## When to leave it

There's no good reason to leave it. Load the column, calculate it or delete it before the next refresh.

## Good to know

- **A wrong name isn't found.** If `sourceColumn` holds a name the query doesn't return, for example after a rename in the source, this rule passes and the refresh can still fail. Only a refresh proves the link.
- **A calculated column can end up here.** If a merge or a script dropped both the `=` and the DAX, what is left looks like a data column. The fix is to put the formula back, not to add a source column. If the `=` is still there with no DAX after it, the finding comes from [Expression-reliant objects must have an expression](expression-reliant-objects-must-have-an-expression.md) instead.
- **Different names are fine.** The model name and the source name don't have to match. If you rename a column in TMDL, leave `sourceColumn` as it is unless the query changes too.

## Related rules

- [Expression-reliant objects must have an expression](expression-reliant-objects-must-have-an-expression.md)
- [Fields missing from the semantic model](missing-fields.md)
- [Columns not used in the report](columns-not-used-in-reports.md)

## Links

- [DataColumn.SourceColumn property](https://learn.microsoft.com/dotnet/api/microsoft.analysisservices.tabular.datacolumn.sourcecolumn)
- [Data Column Must Have Source, Tabular Editor](https://docs.tabulareditor.com/en/kb/bpa-data-column-source.html)
- [Work with TMDL view](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Edit PBIP files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
