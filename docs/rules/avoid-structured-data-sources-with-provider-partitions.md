# Avoid structured data sources with provider partitions

A table's partition runs a plain SQL query on a structured data source. Analysis Services accepts that mix, but Power BI doesn't support it.

## What it checks

Every partition whose source type is `query` and whose `dataSource` is a data source of type `structured` in the same model. It reads both `model.bim` and TMDL. The finding names the partition and its table, and has no note. A table with several such partitions gives one finding for each.

The two halves come from two generations of Analysis Services:

| | Older | Newer |
| --- | --- | --- |
| Data source | `provider`: a connection string | `structured`: a Power Query definition of the server and database |
| Partition | `query`: a SQL statement | `m`: a Power Query expression |

## Why it matters

Power BI requires the halves to match: `query` with `provider`, or `m` with `structured`. Microsoft lists the other two combinations as not supported through the XMLA endpoint, which is how these models usually reach a workspace. Tabular Editor's documentation says to expect a failed deployment or failed refreshes.

It doesn't make numbers wrong or reports slow. If the model is going to Power BI or Fabric, fix it before you deploy.

You mostly see this in models that began in Visual Studio for Analysis Services. Power BI Desktop writes the connection inside each table's Power Query expression, so a model made there doesn't normally have it.

## Example

The data source is the same before and after, in `model.bim`:

```json
"dataSources": [
  {
    "type": "structured",
    "name": "SQL/sql01;Contoso",
    "connectionDetails": {
      "protocol": "tds",
      "address": { "server": "sql01", "database": "Contoso" }
    }
  }
]
```

Before, in the `Sales` table:

```json
"partitions": [
  {
    "name": "Sales 2027",
    "mode": "import",
    "source": {
      "type": "query",
      "query": "SELECT OrderKey, Quantity FROM dbo.Sales WHERE OrderDate >= '20270101'",
      "dataSource": "SQL/sql01;Contoso"
    }
  }
]
```

After:

```json
"partitions": [
  {
    "name": "Sales 2027",
    "mode": "import",
    "source": {
      "type": "m",
      "expression": [
        "let",
        "    Source = #\"SQL/sql01;Contoso\",",
        "    Result = Value.NativeQuery(Source, \"SELECT OrderKey, Quantity FROM dbo.Sales WHERE OrderDate >= '20270101'\")",
        "in",
        "    Result"
      ]
    }
  }
]
```

The partition is now Power Query. It names the data source inside the expression and sends it the same SQL, so it loads the same rows and columns.

## How to fix it

Power BI Desktop has no button for this. Change the partition in the model's files or in Tabular Editor.

1. Keep a copy of the model, and copy the partition's SQL.
2. Write the Power Query expression. Without the JSON escaping, the one above is:

   ```powerquery
   let
       Source = #"SQL/sql01;Contoso",
       Result = Value.NativeQuery(Source, "SELECT OrderKey, Quantity FROM dbo.Sales WHERE OrderDate >= '20270101'")
   in
       Result
   ```

   The text in `#"..."` is the data source's name, exactly as the model has it. If the SQL contains double quotes, write each one twice.
3. Put it in the model:
   - **In `model.bim`:** set the source's `type` to `m`, add `expression`, and remove `query` and `dataSource`.
   - **In TMDL:** in the table's file, change `= query` to `= m` and replace the whole `source` block, with its `query` and `dataSource`. Leave `dataSources.tmdl` as it is. The partition stays one tab inside its table.

     ```tmdl
     partition 'Sales 2027' = m
     	mode: import
     	source =
     			let
     			    Source = #"SQL/sql01;Contoso",
     			    Result = Value.NativeQuery(Source, "SELECT OrderKey, Quantity FROM dbo.Sales WHERE OrderDate >= '20270101'")
     			in
     			    Result
     ```

   - **In Tabular Editor:** add a Power Query partition to the table, paste the expression, and delete the old partition. Do both before you refresh: two partitions that load the same rows double the totals, or make the refresh fail if the table has a key column.
4. Repeat for every partition in the findings, with its own SQL and date range.
5. Deploy to a test workspace first. A deployment can't carry the data source's password. Set it in the semantic model's settings, under **Data source credentials**.
6. Refresh the table, then compare its row count and one or two totals with the old model.

Keep the query's column names as they are. Each model column finds its data by that name (`sourceColumn`), so a renamed or missing column makes the refresh fail. If the names stay, measures and reports need no change.

`trailsbi diff` compares the two versions of the model: only the partitions should differ. TrailsBI's Lineage view shows what uses the table, so you know which reports to open afterwards.

### Keep the SQL partitions instead

You can also go the other way and point the partitions at a `provider` data source. Power BI supports that pair, but only with a supported data provider: for SQL Server, Microsoft says to use the .NET Framework Data Provider. It suits a model with many SQL partitions that you want to move with few edits. For anything else, choose Power Query: Microsoft recommends structured data sources.

## When to leave it

The model stays on Azure Analysis Services or SQL Server Analysis Services. Microsoft documents this mix as supported in Azure Analysis Services, and if your refreshes work today, there is nothing to repair. TrailsBI doesn't know where a model will be deployed, so it reports the partition either way.

## Good to know

- To find the two halves in TMDL yourself, look in `definition/dataSources.tmdl` for `= structured`, as in `dataSource 'SQL/sql01;Contoso' = structured`, then in the table files for partitions with `= query`.
- In `model.bim`, a partition with a `query` and no `type` in its `source` is a SQL partition too, and is reported.
- The opposite mix, an `m` partition on a `provider` data source, isn't supported in Power BI either. This rule doesn't check for it.
- After the fix you may get [Minimize Power Query transformations](minimize-power-query-transformations.md) for the same partition, because that rule looks for `Value.NativeQuery`. The SQL still runs in the database as before, so the fix hasn't added work. If the query only reads one table or view, you can avoid that finding by selecting it instead: `Source{[Schema = "dbo", Item = "Sales"]}[Data]`. That loads all its rows, so keep any filter the SQL had.

## Related rules

- [Remove data sources not referenced by any partitions](remove-data-sources-not-referenced-by-any-partitions.md)
- [Minimize Power Query transformations](minimize-power-query-transformations.md)
- [Data columns must have a source column](data-columns-must-have-a-source-column.md)

## Links

- [Troubleshoot XMLA endpoint connectivity](https://learn.microsoft.com/fabric/enterprise/powerbi/troubleshoot-xml-analysis-endpoint)
- [Semantic model connectivity and management with the XMLA endpoint](https://learn.microsoft.com/fabric/enterprise/powerbi/service-premium-connect-tools)
- [Avoid Provider Partitions with Structured Data Sources (Tabular Editor)](https://docs.tabulareditor.com/en/kb/bpa-avoid-provider-partitions-structured.html)
- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
