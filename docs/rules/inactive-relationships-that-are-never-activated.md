# Inactive relationships that are never activated

An inactive relationship filters nothing until DAX activates it, and TrailsBI found none that does. It may be a leftover, or a sign of a missing measure.

## What it checks

Relationships with `isActive: false`. The rule looks for a `USERELATIONSHIP` that names the relationship's two columns, in either order, in:

- measures, calculation items, calculated columns and calculated tables
- row-level security filters and DAX functions defined in the model
- dynamic format strings, detail rows expressions and KPIs
- measures stored in the reports that TrailsBI reads together with the model

If there is none, you get a finding.

The finding names the two columns, such as `Sales[Ship Date] → Date[Date]`. It has no note. Commented-out DAX doesn't count, and relationships to Power BI's automatic date tables are skipped.

## Why it matters

Power BI allows one active filter path between two tables. When a second relationship would add another path, it has to be inactive. Model view draws it as a dashed line.

The risk is a wrong reading of the numbers. Someone sees `Ship Date` connected to `Date` and expects a chart by month to show shipments. It shows orders by order month, because only the active relationship filters. There is no error.

If nobody needs the second path, this is mostly clutter. The relationship has a small cost too: in an import model, Power BI builds a lookup structure for each regular relationship at refresh, and ship dates with no match in `Date` can add a (Blank) entry to date slicers.

## Example

`Sales` has two dates, and `Date` can filter by only one of them at a time. The relationships are the same before and after:

```tmdl
relationship sales_order_date
	fromColumn: Sales.'Order Date'
	toColumn: Date.Date

relationship sales_ship_date
	isActive: false
	fromColumn: Sales.'Ship Date'
	toColumn: Date.Date
```

Before, no measure uses the second one:

```tmdl
table Sales

	measure Orders = COUNTROWS(Sales)
```

After, a new measure does:

```tmdl
table Sales

	measure Orders = COUNTROWS(Sales)

	measure 'Orders Shipped' = CALCULATE([Orders], USERELATIONSHIP(Sales[Ship Date], 'Date'[Date]))
```

By month, `Orders` counts orders placed in March 2027 and `Orders Shipped` counts orders shipped in March 2027.

## How to fix it

First decide what the relationship is for:

| What you need | What to do |
| --- | --- |
| A few measures by the second date or role | Add measures that activate it |
| Filtering or grouping by both roles at once, or any measure by either role | Add a second dimension table |
| Nothing | Delete the relationship |

### Add a measure

1. Right-click the table in the **Data** pane and select **New measure**.
2. Wrap the existing measure in `CALCULATE` with `USERELATIONSHIP`, as in the example. Give it a name that says which date or role it uses.
3. Put the old and new measures side by side in a table by month, and check one month against the source.

Existing measures and visuals don't change. If row-level security is defined on one of the two tables, use a second table instead: `USERELATIONSHIP` can return an error there.

### Add a second table

1. Create a copy of the dimension. In an import model you can use a calculated table: `Ship Date = 'Date'`. For a DirectQuery table, duplicate its query in Power Query.
2. Rename the columns so visuals are clear, for example `Ship Month`. Set up sorting, hierarchies and hidden columns as in the original. If the original is marked as a date table, mark the copy too.
3. Delete the inactive relationship, as described below.
4. Create an active relationship from `Sales[Ship Date]` to the new table.
5. If security roles filter the original table, decide whether they need a filter on the new one.

Visuals that use the original table keep working. The model grows by one table, usually a small one.

### Delete it

**Deleting a relationship can break DAX that this rule doesn't read.** A `USERELATIONSHIP` or `CROSSFILTER` on it returns an error once it's gone. Before you delete, search the project's files for both, and check the measures written in reports that connect to this model but aren't in the folder TrailsBI read.

1. Save a copy of the project. Desktop can't undo this deletion.
2. In **Model view**, select the dashed line. Check in the **Properties** pane that it joins the two columns in the finding.
3. Press **Delete** and confirm.

In a PBIP project, you can remove the whole `relationship` block from `definition/relationships.tmdl` instead. If Desktop is open, save there first. Then select **Apply external changes** in the banner that appears.

Afterwards, open the reports and look for visuals with errors. TrailsBI's Lineage view shows what uses the two columns, and `trailsbi diff` compares the versions before and after. Neither calculates numbers.

### Don't just make it active

Selecting **Make this relationship active** also removes the finding. If another relationship joins the same two tables, you have to make that one inactive first, and then every measure that relied on it changes. Do this only if the wrong relationship was active. If the two tables are also connected through other tables, Power BI may refuse, because filters could then take two paths. If there is no other path between the tables, activating it may be the right fix, but visuals that combine the two tables will show different numbers.

## When to leave it

- **DAX that the rule doesn't read uses it**, such as a measure in a connected report that is stored elsewhere. "Good to know" lists the other places.
- **It's there for people who write their own measures** on a shared model. Say so in the model's documentation, because the dashed line doesn't explain itself.
- **The measure is planned** and will be added soon.

## Good to know

- A relationship activated only in a report that TrailsBI didn't read is a false alarm.
- `CROSSFILTER` alone doesn't count: it changes the direction of a relationship, and doesn't activate it.
- One measure or other expression is enough to pass, even if no visual uses it.
- `RELATED` doesn't follow an inactive relationship, and `USERELATIONSHIP` in a calculated column often doesn't give the result you expect. To fetch a value by the second date in a calculated column, use `LOOKUPVALUE`.
- Row-level security filters never pass through an inactive relationship, even when a measure activates it.

## Related rules

- [Avoid the USERELATIONSHIP function and RLS against the same table](avoid-the-userelationship-function-and-rls-against-the-same-table.md)
- [Ensure tables have relationships](ensure-tables-have-relationships.md)

## Links

- [Active vs inactive relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-active-inactive)
- [USERELATIONSHIP function (DAX)](https://learn.microsoft.com/dax/userelationship-function-dax)
- [Create and manage relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-create-and-manage-relationships)
- [USERELATIONSHIP in calculated columns (SQLBI)](https://www.sqlbi.com/articles/userelationship-in-calculated-columns/)
