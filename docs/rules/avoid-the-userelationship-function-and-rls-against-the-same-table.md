# Avoid the USERELATIONSHIP function and RLS against the same table

A measure switches relationships on a table that a role filters. Visuals that use it can fail for the people in that role.

## What it checks

Relationships that meet both conditions:

- DAX that runs when a report is used names the relationship's two columns in `USERELATIONSHIP` or `CROSSFILTER`, in either order. Calculated columns and calculated tables don't count: they are made at refresh, when no role applies. Measures in the reports that TrailsBI reads with the model count too.
- A role's row filter is on the table on the one side of the relationship, or reaches that table through active relationships.

The finding names the one-side table. In a one-to-one or many-to-many relationship, it can name either table, or both.

- **No note**: a role filters the named table itself.
- **"filtered through Region"**: the role's filter is on `Region`, and it reaches the named table from there.

The finding doesn't say which DAX or role is involved. To find them, search the model for `USERELATIONSHIP` and `CROSSFILTER`, and look at the table, or the one in the note, in **Manage roles**.

## Why it matters

A filter on `Store` protects `Sales` through the active relationship between them. `USERELATIONSHIP` would replace that relationship with another one, and the protection would go with it. `CROSSFILTER` could turn it off. Power BI refuses both: the measure returns an error that says `Sales` is constrained by row-level security, and visuals that use it don't load.

It's easy to miss, because you don't see it yourself. Roles don't apply to you in Desktop until you use **View as**. In the service they apply only to people with Viewer permissions, not to workspace admins, members or contributors. The first person to see the error is often a reader.

No data leaks: the error is what prevents it. But if the measure is on a page that readers use, treat this as urgent.

## Example

`Sales` has the store that sold the order and the store that shipped it. Readers in the role may only see orders sold in the North region.

Before, one `Store` table does both jobs, and `Shipped Sales` fails for the role:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	measure 'Shipped Sales' = CALCULATE([Total Sales], USERELATIONSHIP(Sales[Ship Store Key], Store[Store Key]))

relationship sales_store
	fromColumn: Sales.'Store Key'
	toColumn: Store.'Store Key'

relationship sales_ship_store
	isActive: false
	fromColumn: Sales.'Ship Store Key'
	toColumn: Store.'Store Key'

role North
	modelPermission: read

	tablePermission Store = Store[Region] = "North"
```

After, a second table has the shipping stores, and both relationships are active:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

relationship sales_store
	fromColumn: Sales.'Store Key'
	toColumn: Store.'Store Key'

relationship sales_shipping_store
	fromColumn: Sales.'Ship Store Key'
	toColumn: 'Shipping Store'.'Store Key'

role North
	modelPermission: read

	tablePermission Store = Store[Region] = "North"
```

`Total Sales` by `'Shipping Store'[Region]` now gives what `Shipped Sales` was meant to give. The role still limits `Sales` to orders sold in the North, whatever store shipped them.

## How to fix it

First see the error. On the **Modeling** tab, select **View as**, choose the role, and open the pages that use the measure. For a role that uses `USERPRINCIPALNAME()`, also select **Other user** and enter a reader's sign-in name.

If the function is `CROSSFILTER`, go to [Replace CROSSFILTER](#replace-crossfilter). For `USERELATIONSHIP`, choose a fix:

| Fix | Choose it when |
| --- | --- |
| A second table | You can change the reports. This is the usual answer. |
| `TREATAS` in the measure | Both measures must share one axis or slicer. |
| The role filter on the fact table | The rule is really about the fact table's rows, and the table isn't too large. |

### Add a second table

**Deleting the measure or the old relationship breaks what uses them, so do that last.** TrailsBI's Lineage view shows which visuals and measures use the measure.

1. Copy the table. In an import model, select **New table** on the **Modeling** tab and enter `Shipping Store = Store`. For a DirectQuery table, duplicate its query in Power Query instead.
2. Give the columns names that tell the two tables apart, such as `Shipping Region`. Check the sort orders, hierarchies and formats of a calculated table, and set again what didn't come with it.
3. Select **Manage relationships**, then **New relationship**. Relate the fact table's second key to the new table, many-to-one, with **Make this relationship active** selected.
4. **Decide what readers may see in the new table.** The role on `Store` doesn't filter the copy, so readers can see every row of it. If the names are confidential, add a filter for it in **Manage roles**. Readers then see only orders where both stores are allowed.
5. In the visuals, replace the old measure with the plain one (`Total Sales`), and the fields of `Store` with those of the new table. Check slicers, page filters and drillthrough too.
6. Compare with the old measure, without a role. The totals by store should match.
7. When nothing uses the old measure, delete it, then the inactive relationship.
8. Use **View as** again for each role.

In a PBIP project, relationships are in `definition/relationships.tmdl` and roles in `definition/roles`. Save your work in Desktop before you edit them, then select **Apply external changes** there (August 2026 release or later): it discards unsaved work. In older versions, close the project first and open it again after. `trailsbi diff` lists the changed measures, relationships and role filters between two versions. It doesn't test access: **View as** does.

### Use TREATAS

```dax
Shipped Sales =
CALCULATE(
    [Total Sales],
    REMOVEFILTERS(Store),
    TREATAS(VALUES(Store[Store Key]), Sales[Ship Store Key])
)
```

`TREATAS` puts the selected stores on the shipping key, and `REMOVEFILTERS` clears the selection from the selling store. Neither removes the role's filter, so the relationship keeps protecting `Sales`.

**The numbers can be lower than you expect.** `VALUES` returns only the stores the reader may see. An order sold in the North and shipped from the South is missing, with no error. Orders with a shipping key that isn't in `Store` are missing from the total too, for everyone. If that's wrong for your report, use a second table.

### Move the role filter to the fact table

Remove the role's filter from `Store`, and put this one on `Sales`. If the finding has a note, the filter to remove is on the table in the note.

```dax
RELATED(Store[Region]) = "North"
```

No security passes through the relationship now, so `USERELATIONSHIP` works.

**This removes protection elsewhere.** Readers can see every row of `Store`, and every other fact table that relied on its filter is open until you give it one of its own. The filter is also slower on a large fact table than on a small dimension. Test each fact table with **View as**.

### Replace CROSSFILTER

A measure often uses `CROSSFILTER` with `Both` to count the rows of a dimension that have sales. Use the fact table as a filter instead:

```dax
Stores with Sales = CALCULATE(COUNTROWS(Store), Sales)
```

This counts only stores with sales, even when nothing is selected. `CROSSFILTER` with `Both` counts every store then, so compare the two without a role before you replace the measure.

If the measure uses `None` to ignore the selected store, `REMOVEFILTERS(Store)` does that and keeps the role's filter.

## When to leave it

- **No one in the role can reach the measure's results.** For example, only workspace members use the page. It will fail as soon as you share it with viewers.

## Good to know

- **The order of the arguments doesn't matter**, to the rule or to the error. Swapping them fixes nothing.
- **A filter on only the many side isn't reported.** If the role filters `Sales` itself and nothing filters `Store`, `USERELATIONSHIP` between them works.
- **The rule doesn't read what the filter says.** A role for managers with `TRUE()` on `Store` counts as a filter. Test that role with **View as**.
- **An empty note doesn't mean there is one filter.** If a role filters `Store` and another filter reaches it from `Region`, the finding shows only `Store`. Look at the tables that filter it too.
- **Role filters never follow an inactive relationship.** If the only relationship from the filtered table to a fact table is inactive, that fact table isn't protected at all, and `USERELATIONSHIP` doesn't change that.

## Related rules

- [Inactive relationships that are never activated](inactive-relationships-that-are-never-activated.md)
- [Limit row level security (RLS) logic](limit-row-level-security-rls-logic.md)
- [Check if dynamic row level security (RLS) is necessary](check-if-dynamic-row-level-security-rls-is-necessary.md)

## Links

- [USERELATIONSHIP function (DAX)](https://learn.microsoft.com/dax/userelationship-function-dax)
- [Active vs inactive relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-active-inactive)
- [Row-level security (RLS) with Power BI](https://learn.microsoft.com/fabric/security/service-admin-row-level-security)
- [DAX limitations with inactive relationships and row-level security (SQLBI)](https://www.sqlbi.com/articles/dax-limitations-with-inactive-relationships-and-row-level-security-rls/)
