# Limit row level security (RLS) logic

A role's filter works out text for each row, which can slow every visual its members open. Store the value as a column and compare that.

## What it checks

Tables where a role's filter applies one of these functions to a column or a measure, directly or through a variable: `LEFT`, `RIGHT`, `MID`, `UPPER`, `LOWER`, `FIND`, `SEARCH`, `CONTAINSSTRING` or `CONTAINSSTRINGEXACT`.

The finding names the table that has the filter. Its note names the role and the functions, as in "role UK sales: LEFT". If several roles filter the same table this way, you get one finding, and the note lists each role.

## Why it matters

Power BI adds a role's filter to every DAX query from that role's members. A plain comparison such as `Account[Account Country] = "UK"` is cheap. A text function has to be worked out from the row's value first.

How much that costs depends mostly on the number of rows. SQLBI describes two ways the engine applies the filter:

- **Smaller tables, complex filter.** The engine tests each row once per user session and keeps the list of allowed rows. The first query pays, later ones reuse it.
- **Larger tables.** The filter becomes part of the queries themselves, so a complex one is worked out again and again. SQLBI puts the limit at 524,288 rows since June 2026, and 131,072 rows in older engines.

So a finding on a fact table with millions of rows deserves attention. On a small dimension, the gain may be too small to notice.

You may not have seen the slowness yourself. RLS doesn't apply to workspace admins, members and contributors, only to people with view access.

## Example

Accounts have codes such as `UK-10452`, and the role filters the fact table by the first two letters. Before:

```tmdl
role 'UK sales'
	modelPermission: read

	tablePermission Sales = LEFT(Sales[Account Code], 2) = "UK"
```

After:

```tmdl
role 'UK sales'
	modelPermission: read

	tablePermission Account = Account[Account Country] = "UK"
```

Two things are different. `Account Country` is a new column, filled at refresh, so the filter only compares. And the filter is on `Account`, which has far fewer rows than `Sales` and passes the filter on through the relationship.

## How to fix it

**This changes who sees what if you get it wrong.** Before you start, note a few totals for each role, using **Modeling** > **View as**.

1. Find the filter. In Desktop, open **Modeling** > **Manage roles** and select the role in the note, then the table in the finding. In a PBIP project, search the files in `definition/roles` for the table's name.
2. If the function is only `UPPER` or `LOWER` in a comparison with `=`, try removing it. In an import model, DAX compares text without regard to case by default, so `UPPER(Users[Email]) = UPPER(USERPRINCIPALNAME())` gives the same rows as `Users[Email] = USERPRINCIPALNAME()`. In DirectQuery, the source may compare case, so make the text one case there instead. If you removed the function, go to step 5.
3. Otherwise, add a column with the finished value, on the dimension if there is one. The best place is the source, in a view or table. In Power Query, use **Add Column** > **Custom Column**, or this step:

    ```powerquery
    WithCountry = Table.AddColumn(Accounts, "Account Country", each Text.Start([Account Code], 2), type text)
    ```

4. Load the column with **Close & Apply**, check its values in **Table view**, and hide it if readers don't need it. A hidden column still works in a role.
5. In **Manage roles**, change the filter. If you move it to the dimension, remove the old one from the fact table. Use **Switch to DAX editor** if the default editor can't show the expression. Select **Save**.
6. Use **View as** for each role and compare with the totals from the start. Check that the rows a role shouldn't see are gone, as well as that the others are there.

In a PBIP project you can edit the `tablePermission` line in the role's `.tmdl` file. Save in Desktop first, because loading the change discards unsaved work there. Edit the files, then select **Apply external changes** in Desktop's banner. Before the August 2026 release, close the project and open it again instead. If you add the column in the files too, add both the Power Query step and a `column` block with its `dataType` and `sourceColumn` to the table's file, then refresh the model before anyone relies on the role: until then the column has no data to filter on.

To see whether it's faster, record the page in **Performance analyzer** with **View as** on, before and after.

TrailsBI's Lineage view lists the role filters and what uses each column. `trailsbi diff` says when row-level security changed and which visuals that touches. Neither knows which rows a role returns: step 6 does that.

### Before you move a filter to a dimension

The two filters don't always allow the same rows:

- The relationship has to be active, and has to filter from the dimension to the fact table. RLS doesn't pass through inactive relationships.
- Sales with a code that isn't in `Account` were visible if the code matched. With the filter on `Account`, they disappear.
- Readers now also see fewer accounts in slicers, and other tables that `Account` filters are restricted too. That's often what you want, but it's a change.

If any of these is a problem, add the finished column to the fact table and filter it there. You still get rid of the text function.

### Filters with FIND

`FIND` respects case, and it returns an error if the text isn't there and you gave no value for that. `CONTAINSSTRING` and `SEARCH` ignore case, so they can let more rows through, and this rule reports them too. In Power Query, `Text.Contains([Account Name], "Retail")` respects case, like `FIND`. Use it to make a true/false column and filter on that.

## When to leave it

- **The table is small** and the pages are fast enough with **View as** on.
- **The function works on one value that is looked up for the user**, as in `Account[Account Country] = LEFT(LOOKUPVALUE(Users[Office], Users[Email], USERPRINCIPALNAME()), 2)`. The rule sees a column inside `LEFT`, but the result is the same for every row of `Account`, so there is little to gain.

## Good to know

- Other functions can cost as much and aren't looked for, such as `SUBSTITUTE`, `TRIM` and `LOOKUPVALUE`. Changing `LEFT` to one of them makes the finding go away and fixes nothing.
- A function applied only to the signed-in name isn't reported, as in `Users[Domain] = RIGHT(USERPRINCIPALNAME(), 11)`. It gives one value for all rows.
- The rule reads the role's filter only. If the filter uses a measure or a DAX function you wrote, and the `LEFT` is in there, there is no finding.
- It doesn't look at the size of the table.
- Microsoft lists `LEFT`, `RIGHT` and `FIND` as not supported in RLS rules in DirectQuery mode. There, make the column in the source.
- A Power Query step with `Table.AddColumn` can give you a finding from [Minimize Power Query transformations](minimize-power-query-transformations.md). A column made in the source avoids it.
- Some models compare text with regard to case. Direct Lake models made in the Fabric portal have been seen to do so. In those, removing `UPPER` or `LOWER` can hide rows from people who should see them. Step 6 shows it.

## Related rules

- [Check if dynamic row level security (RLS) is necessary](check-if-dynamic-row-level-security-rls-is-necessary.md)
- [Minimize Power Query transformations](minimize-power-query-transformations.md)

## Links

- [Row-level security (RLS) guidance in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/rls-guidance)
- [Row-level security (RLS) with Power BI](https://learn.microsoft.com/fabric/security/service-admin-row-level-security)
- [FIND function (DAX)](https://learn.microsoft.com/dax/find-function-dax)
- [Security cost in Analysis Services Tabular (SQLBI)](https://www.sqlbi.com/articles/security-cost-in-analysis-services-tabular/)
