# Avoid using many-to-many relationships on tables used for dynamic row level security

A security filter that depends on who is signed in meets a many-to-many relationship. That can slow queries and makes access harder to check.

## What it checks

Tables where a role's filter depends on who is signed in, and that filter meets an active relationship with many-to-many cardinality. Both parts have to be true:

- The filter calls `USERNAME`, `USERPRINCIPALNAME`, `USEROBJECTID` or `CUSTOMDATA`, itself or through a measure or a DAX function it uses.
- The many-to-many relationship is on the filtered table, on either side, or on a table that the filter reaches through other active relationships.

The finding names the table with the filter, not the relationship or the role, and it has no note. A table gives one finding, however many roles or many-to-many relationships it has. To find the relationship, open **Model view** and look for a line from that table with a `*` at both ends. If there is none, follow the filter: from the "one" side to the "many" side, and both ways where **Apply security filter in both directions** is on.

## Why it matters

**Speed.** A role's filter is added to every query its members run. For a one-to-many relationship in an import model, Power BI prepares the join at refresh. For a many-to-many it never does, and works out the join while the reader waits. Microsoft ranks many-to-many cardinality below one-to-many, and also below two one-to-many relationships through a table in between, for passing filters on.

How much you notice depends on the number of different values in the related columns. Ten regions may cost nothing you can measure. A hundred thousand customer IDs can.

**Access.** Role filters follow active relationships, and by default in one direction only. With a many-to-many you choose that direction, so it's easy to protect one table and leave the one on the other side open. A filter on `Sales` doesn't protect `Target` if the relationship only filters from `Target` to `Sales`.

The rule finds a design to check. It doesn't mean that someone sees the wrong rows today.

## Example

`User Access` has one row for each person and region. `Sales` has many rows for each region.

Before, the filter goes from `User Access` straight to `Sales`:

```tmdl
relationship sales_access
	toCardinality: many
	fromColumn: Sales.Region
	toColumn: 'User Access'.Region

role Reader
	modelPermission: read

	tablePermission 'User Access' = 'User Access'[Email] = USERPRINCIPALNAME()
```

After, a `Region` table has each region once, and the role filters that:

```tmdl
relationship sales_region
	fromColumn: Sales.Region
	toColumn: Region.Region

role Reader
	modelPermission: read

	tablePermission Region = Region[Region] IN CALCULATETABLE(VALUES('User Access'[Region]), 'User Access'[Email] = USERPRINCIPALNAME())

	tablePermission 'User Access' = FALSE()
```

`User Access` has no relationship now. The rule on `Region` reads the person's regions from it, and an ordinary one-to-many takes the filter to `Sales`. `FALSE()` stops readers from querying the list of who has access to what.

## How to fix it

**This changes who sees what. Until the last step is done, the role may show everything or nothing.** Work on a copy, and don't publish until you've tested it.

**It can also break reports.** Slicers, visuals and measures that use the access table stop working for readers, and its columns no longer filter the fact table for anyone. Look the table up in TrailsBI's Lineage view first, and move what uses the related column to the new table.

These steps are for a table that lists people and what they may see. If your finding is on another table, or the many-to-many is further on, see below.

1. Select **Transform data**. Trim the related column in the fact table and in the access table, so their values still match. Then make a query with that column only, from both tables: append the two, give the text one case, and use **Remove duplicates** and remove blank rows. Power Query sees `North` and `NORTH` as different and the model doesn't, so without this the refresh can fail on duplicates. If you already have a dimension with this column as its key, use that.
2. Load it. In **Model view**, delete the many-to-many relationship and relate the new table to the fact table, one-to-many. Make sure the new table isn't related to the access table.
3. On the **Modeling** tab, select **Manage roles**. In each role that filters the access table, select **Switch to DAX editor**. Put the lookup from the example on the new table, and `FALSE()` on the access table. Select **Save**.
4. Select **View as**, then **Other user** and the role. Enter the sign-in name of someone with one region, someone with several, and someone who isn't in the list. The last one must see no rows.
5. Compare each person's totals with the old version. Do it for every fact table, not only the one you changed.

In a PBIP project, relationships are in `definition/relationships.tmdl` and roles in `definition/roles`. Save in Desktop first, because loading the change discards unsaved work there. Edit the files, then select **Apply external changes** in Desktop's banner. Before the August 2026 release, close the project and open it again instead.

Afterwards, `trailsbi diff` lists the changed relationships and role filters. It doesn't test access: step 4 does that.

### Keep the filter on the access table

Microsoft advises letting relationships carry a role's filter, instead of a lookup in DAX, where they can. For that, relate the access table to the new table and leave the role as it was:

```tmdl
relationship access_region
	crossFilteringBehavior: bothDirections
	securityFilteringBehavior: bothDirections
	fromColumn: 'User Access'.Region
	toColumn: Region.Region
```

In Desktop, set **Cross filter direction** to **Both** and select **Apply security filter in both directions**. **Don't miss the second one.** Without it the filter stops at `User Access`, and everyone in the role sees all sales. Don't combine this with `FALSE()` on the access table, or nobody sees any.

### The finding is on a fact table or a dimension

If the role filters `Sales` itself, and `Sales` has a many-to-many relationship with, say, `Target`, add the same kind of shared table. Delete the many-to-many, relate both tables to the shared one, one-to-many, and move the role's filter from `Sales` to the shared table. Both are then filtered the same way. If `Target` was open before, readers now see less of it. In reports, replace the related column of `Sales` or `Target` with the one in the shared table, or a slicer on it filters only its own table.

### The many-to-many is further on

Say the role filters `Region`, `Region` filters `Sales`, and `Sales` filters `Target` through a many-to-many on the region. Delete the many-to-many and relate `Target` to `Region` directly, one-to-many. The role stays as it is. Readers can now also see targets for their regions that have no sales, so compare the totals of `Target` for each person.

## When to leave it

- **The related column has few different values, and the filter runs one way, from the access table to a dimension.** SQLBI recommends this design for access by manager in an organization, because the filter can never be longer than the list of managers.
- **You measured it and it's fast enough.** In Desktop, record the page in **Performance analyzer** without a role, then again with **View as**. If the times are close, a new design gains little.

In both cases, test the access as in step 4.

## Good to know

- Fixed filters, such as `[Region] = "North"` or `FALSE()`, aren't reported. A fixed filter that goes through a many-to-many can be slow too, so check those yourself.
- Inactive relationships don't count, because role filters don't use them.
- A many-to-many on the filtered table itself counts even if the filter doesn't pass through it. With a filter on `Sales` and a relationship that only filters from `Target` to `Sales`, the finding is about access more than speed: `Target` stays open.
- After the fix, [Check if dynamic row level security (RLS) is necessary](check-if-dynamic-row-level-security-rls-is-necessary.md) still reports the role, because it still looks at who is signed in. The version with both directions also gives a finding in [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md).
- Measures that read the access table return blank for readers once it has `FALSE()`.
- Roles only limit people with the Viewer role in a workspace. Admins, members and contributors see every row, so don't test with their accounts in the service.

## Related rules

- [Check if dynamic row level security (RLS) is necessary](check-if-dynamic-row-level-security-rls-is-necessary.md)
- [Many-to-many relationships should be single-direction](many-to-many-relationships-should-be-single-direction.md)
- [Limit row level security (RLS) logic](limit-row-level-security-rls-logic.md)

## Links

- [Row-level security (RLS) guidance in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/rls-guidance)
- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Row-level security (RLS) with Power BI](https://learn.microsoft.com/fabric/security/service-admin-row-level-security)
- [Managing hierarchical organizations in Power BI security roles (SQLBI)](https://www.sqlbi.com/articles/managing-hierarchical-organizations-in-power-bi-security-roles/)
