# Queries and parameters not referenced

A Power Query query, function or parameter is still in the model, but no table or other query uses it. It loads nothing and confuses people.

## What it checks

The model's shared expressions: the queries that aren't loaded as tables, the custom functions and the parameters. In a TMDL project they are in `definition/expressions.tmdl`; in `model.bim` they are under `expressions`.

You get a finding when nothing in these places names the query, function or parameter:

- the Power Query code of a table's partitions
- the Power Query code of another query or function
- the source or polling expression of an incremental refresh policy
- a Direct Lake table that takes its source from it

A name in a comment or in a text doesn't count as a use. Tables are never listed, even when no report uses them.

Each finding names one query, function or parameter. There is no note.

## Why it matters

Mostly tidiness. A query that no table reads puts no rows in the model, so numbers, model size and report speed stay the same without it. The cost is for people:

- Someone who changes a source or a business rule has to work out which of five similar queries is the real one.
- Old queries can keep server names, file paths and test filters, which travel with every copy of the project.
- Parameters appear in the semantic model's settings in the Power BI service. Changing one that nothing uses has no effect, and nothing there says so.

Sometimes it points to a real mistake: a parameter was meant to control a query, but the query has the value typed in. Changing the parameter then does nothing.

## Example

Before, `expressions.tmdl` has a test query and the parameter for an old server, next to the parameter that the `Sales` table reads:

```tmdl
expression ServerName = "sql.contoso.com" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

expression OldServer = "sql-old.contoso.com" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

expression 'Sales 2027 test' =
		let
			Source = Sql.Database(OldServer, "Shop"),
			dbo_Sales = Source{[Schema="dbo", Item="Sales"]}[Data],
			Only2027 = Table.SelectRows(dbo_Sales, each [OrderDate] >= #date(2027, 1, 1))
		in
			Only2027
```

TrailsBI lists `Sales 2027 test`. It doesn't list `OldServer` yet, because the test query still names it.

After, both are gone:

```tmdl
expression ServerName = "sql.contoso.com" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
```

The `Sales` table is the same in both.

## How to fix it

**Some findings are for queries that Power BI needs in ways this rule doesn't see.** Read [When to leave it](#when-to-leave-it) before you delete, above all if the query belongs to a **Combine files** group.

1. Keep a copy of the project, or commit it.
2. In Power BI Desktop, select **Transform data** on the **Home** ribbon to open Power Query Editor.
3. Find the query in the **Queries** pane and look at what it does. If it's a parameter, check whether a query has the same value typed in. If so, use the parameter there instead of deleting it.
4. Check for uses the rule misses. Open **Manage Parameters** and see whether a parameter takes its **Suggested Values** or its **Current Value** from the query. In the legacy Power Query Editor, **Query Dependencies** on the **View** tab shows how the queries connect.
5. If it's a parameter and you use deployment pipelines, look for a parameter rule on it. **If a rule points to a parameter that you removed, the next deployment fails.** Remove the rule as well.
6. Right-click the query and select **Delete**, then confirm.
7. Select **Close & Apply**, refresh, and save the project.
8. Run TrailsBI again. If the deleted query was the only one that used another query or parameter, that one is listed now. Repeat until the list holds only what you want to keep.

You can also delete the `expression` block from `definition/expressions.tmdl`, with everything indented under it and any `///` description above it. Save your work in Desktop first. If the project is open, select **Apply external changes** in Desktop afterwards. Then refresh: a query that names something you removed fails there. If the project has unapplied Power Query changes, apply or discard them before you edit the file, because applying them later puts the old queries back.

To check the result, compare the two versions with `trailsbi diff`. It should show only the queries and parameters you removed, and no change to a table.

## When to leave it

- **The helper queries of Combine files.** Power Query creates `Sample File` and `Transform Sample File` when you combine files from a folder. Both can be listed. `Transform Sample File` is linked to the function that your table calls: you edit the sample, and Power Query updates the function. Without it, you have to edit the function's code by hand.
- **The sample query of any function made with Create Function.** The same link applies.
- **A list that fills a parameter's suggested values.** The rule doesn't read what a parameter refers to, so the list is reported although the parameter uses it.
- **A query you keep on purpose**, for example to check row counts against the source. Give it a clear name and a description, so the next person knows.
- **A query for work in progress.**

## Good to know

- **Parameters' own definitions aren't read.** That is why `Sample File` and lists of suggested values are reported.
- **`#shared` and `Expression.Evaluate` aren't followed.** A query that is only reached through `#shared[Name]`, or by a name inside a text, is reported although it's used.
- **An argument with the same name counts as a use.** In `(Region) => ...`, `Region` is the function's own argument, but the rule takes it for the parameter `Region`. So a parameter that nothing uses can be missing from the list.
- **Several models at once can hide a finding.** If two models have a parameter with the same name and the same value, TrailsBI treats them as one. A use in either model clears both. Run it on one project at a time to see each model's own list.
- **Letter case has to match**, as in Power Query itself. `servername` isn't `ServerName`.
- **`RangeStart` or `RangeEnd` in the list** means that no table's query uses that parameter. If you meant to use incremental refresh, add the filter instead of deleting the parameter: Power BI needs both.
- **A parameter bound to a column** (a dynamic M query parameter) is reported if no query names it. In that case, the slicer changes the parameter but not the data.
- **Being referenced isn't the same as being needed.** Two old queries can be there only for each other's sake: one reads the other, and no table reads either. Only the last one in the chain is listed, which is why step 8 repeats the check.
- **Turning off Enable load doesn't clear the finding.** It keeps a query out of the model as a table, but the query itself stays.

## Related rules

- [Remove data sources not referenced by any partitions](remove-data-sources-not-referenced-by-any-partitions.md)
- [Minimize Power Query transformations](minimize-power-query-transformations.md)

## Links

- [Using the Queries pane](https://learn.microsoft.com/power-query/queries-pane)
- [Parameters in Power Query](https://learn.microsoft.com/power-query/power-query-query-parameters)
- [Combine files overview](https://learn.microsoft.com/power-query/combine-files-overview)
- [Create deployment rules](https://learn.microsoft.com/fabric/cicd/deployment-pipelines/create-rules)
