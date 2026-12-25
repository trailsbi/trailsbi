# Remove data sources not referenced by any partitions

The model still defines a connection that no table or query uses. It loads nothing, but it leaves an old server name in the model and confuses people.

## What it checks

Every data source object in the model: a `dataSource` in TMDL (normally in `definition/dataSources.tmdl`), or an entry under `dataSources` in `model.bim`. You get a finding when neither of these is true:

- A partition has it as its source (`dataSource: 'Old DW'`, as SQL partitions do).
- Power Query code names it, as a whole name such as `#"SQL/dw-2027;SalesDW"` or as a whole text such as `"SQL/dw-2027;SalesDW"`. The rule reads the partitions, the shared expressions (parameters, functions and queries that aren't loaded), and the source and polling expressions of incremental refresh policies.

A name in a comment doesn't count, and neither does a name that is only part of a longer one.

The finding names the data source and has no note. Each one gives its own finding.

This is not the list in **Data source settings** in Power BI Desktop. Desktop writes the connection inside each query, as in `Sql.Database("dw-2027", "SalesDW")`, and creates no data source object. You mostly see this finding in models that began in Visual Studio or Tabular Editor for Analysis Services.

## Why it matters

This is tidying up. Numbers, report speed and model size don't change. The reasons to do it are about people:

- Someone who reads the model to find out where the data comes from sees a server that supplies nothing.
- The definition can hold server names, database names and account names. They travel with every copy of the project.
- On Analysis Services, each data source also has credentials that somebody may keep renewing for no purpose.

It often means that a migration moved the tables to a new source and left the old one behind.

## Example

`Sales` was moved from `old-server` to `dw-2027`. The table's partition now reads:

```tmdl
table Sales

	column Amount
		dataType: decimal
		sourceColumn: Amount

	partition Sales = m
		mode: import
		source =
				let
					Source = #"SQL/dw-2027;SalesDW",
					Sales = Source{[Schema = "dbo", Item = "Sales"]}[Data]
				in
					Sales
```

Before, `dataSources.tmdl` has both sources:

```tmdl
dataSource 'SQL/old-server;SalesDW' = structured
	connectionDetails =
			{
			  "protocol": "tds",
			  "address": {
			    "server": "old-server",
			    "database": "SalesDW"
			  }
			}

dataSource 'SQL/dw-2027;SalesDW' = structured
	connectionDetails =
			{
			  "protocol": "tds",
			  "address": {
			    "server": "dw-2027",
			    "database": "SalesDW"
			  }
			}
```

After, only the one that `Sales` reads is left:

```tmdl
dataSource 'SQL/dw-2027;SalesDW' = structured
	connectionDetails =
			{
			  "protocol": "tds",
			  "address": {
			    "server": "dw-2027",
			    "database": "SalesDW"
			  }
			}
```

The table is the same in both.

## How to fix it

**If something does use the data source, its table stops refreshing once you remove it.** Do step 1 first.

1. Search the whole model definition for the data source's name, ignoring letter case. The other matches should only be comments, or longer names that contain this one. If a partition or query names it in another letter case, keep it.
2. Keep a copy of the project, or commit it.
3. Remove the data source. Power BI Desktop has no command for this, so use one of these:
   - **TMDL:** save your work in Desktop, then delete the `dataSource` block from `definition/dataSources.tmdl`, with everything indented under it. If the project is open, select **Apply external changes** in Desktop.
   - **`model.bim`:** delete the object from the `dataSources` list, and check that the commas still make valid JSON.
   - **Tabular Editor:** delete it under **Data Sources** and save. Tabular Editor doesn't let you delete a data source that a partition still uses.
4. Compare the two versions with `trailsbi diff`. It should show one removed data source and no other change.
5. Refresh the model in a test workspace or on a test server. This is the real check that no table needed it.
6. Deploy, and check that the source is gone from the target too. A deployment can leave the target's own data sources as they are: in Tabular Editor, that happens when **Deploy Data Sources** is cleared. There are two ways to remove it:
   - Delete only that source on the server, with the TMSL `delete` command in SQL Server Management Studio. This leaves the other sources alone.
   - Deploy with **Deploy Data Sources** selected. **This also replaces the target's connection strings with the ones in your model**, so a production model can end up reading a development server. You may have to enter credentials again.

Removing the object doesn't close access to the database. If nothing else uses the account behind it, ask its owner to disable it.

## When to leave it

- A script or another process adds partitions later, for example one per month, and those use this data source.
- You are halfway through a migration and may need to switch back. Remove it when the move is final.

## Good to know

- **It can miss some.** Any whole name or text in Power Query counts, whatever it stands for. A data source called `Sales` counts as used if a query has a step named `Sales` or contains `Item = "Sales"`.
- **Letter case doesn't matter.** A partition that says `dataSource: 'old dw'` uses the source called `Old DW`.
- **A query that nothing loads still counts as a use.** If only an old shared expression names the data source, there's no finding here. [Queries and parameters not referenced](queries-not-referenced.md) can find that query. Once you remove it, this finding may appear.

## Related rules

- [Avoid structured data sources with provider partitions](avoid-structured-data-sources-with-provider-partitions.md)
- [Queries and parameters not referenced](queries-not-referenced.md)

## Links

- [Data source and expression properties (Tabular Editor)](https://docs.tabulareditor.com/en/references/object-properties/data-sources.html)
- [Deploy the loaded model (Tabular Editor)](https://docs.tabulareditor.com/en/how-tos/deploy-current-model.html)
- [Delete command (TMSL)](https://learn.microsoft.com/analysis-services/tmsl/delete-command-tmsl)
- [Power BI Desktop project semantic model folder](https://learn.microsoft.com/power-bi/developer/projects/projects-dataset)
