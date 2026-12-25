# Check if dynamic row level security (RLS) is necessary

A role filters rows by who is signed in. That's often the right design, but for a few fixed groups, plain roles can be faster and easier to check.

## What it checks

The rule reads the filters in your roles and lists those that call `USERNAME`, `USERPRINCIPALNAME`, `USEROBJECTID` or `CUSTOMDATA`. A filter also counts when it gets there through a measure or a DAX function you wrote, such as `Users[Email] = [Current user]`. Each finding names the table that is filtered, and its note names the role. A role that filters two tables this way gives two findings.

It's a question, not an error. The severity is info.

## Why it matters

Row-level security adds filters to every query, so its design affects every visual. A dynamic filter often needs more than a static one:

- **A longer path to the facts.** A table of people and what they may see has to filter a dimension, which then filters the facts. That often takes a relationship with **Apply security filter in both directions** turned on, and Microsoft warns that this can slow queries.
- **A table to maintain.** A missing or misspelled sign-in name leaves someone with an empty report. A wrong row shows them someone else's data.
- **More to test.** You test a static role once. A dynamic one depends on the data for each person.

Static roles have their own cost: a new region means a new role, and publishing the model again. If your access table is small and the reports are fast, there may be nothing to gain.

## Example

Before, one role looks up the regions of the person signed in:

```tmdl
role 'Regional sales'
	modelPermission: read

	tablePermission 'User Access' = 'User Access'[Email] = USERPRINCIPALNAME()

relationship UserAccessRegion
	crossFilteringBehavior: bothDirections
	securityFilteringBehavior: bothDirections
	fromColumn: 'User Access'.Region
	toColumn: Region.Region
```

After, for a company with two sales regions that rarely change:

```tmdl
role North
	modelPermission: read

	tablePermission Region = Region[Region] = "North"

role South
	modelPermission: read

	tablePermission Region = Region[Region] = "South"
```

Each role filters the dimension directly. The `User Access` table and its two-way relationship are no longer needed, and who belongs to which region is decided by the members of each role.

## How to fix it

First decide. Count the different sets of rows people may see, not the people. A few sets that seldom change suit static roles. Many sets, or sets that change often, suit a dynamic one.

For two or three separate audiences, Microsoft also suggests having no roles at all: publish one model for each audience to its own workspace, and filter the data with a Power Query parameter. Queries have fewer filters to apply, but you then keep several copies of the reports.

### If you keep it dynamic

1. Filter a small table, and let relationships carry the filter to the facts. Avoid `LOOKUPVALUE` in the role filter where a relationship can do the same.
2. If each row of a dimension belongs to one person, as in a `Salesperson` table with an `Email` column, filter that dimension. You then need no access table and no two-way relationship.
3. Measure it. Run **Performance analyzer** without a role, then again with **Modeling** > **View as**, and compare the times. In **View as**, select the role and also **Other user**, and enter a sign-in name that's in your data. Without it, the filter uses your own name and may return nothing.

### If you change to static roles

**This changes who can see what.** Someone who is in none of the new roles sees no data, and someone in several sees the rows of all of them. Keep the old role until the new ones are tested.

1. On the **Modeling** tab, select **Manage roles**, then **New**. Make one role for each set of rows, and filter a dimension such as `Region`. If the old role also filters other tables, or hides tables or columns with object-level security, repeat that in every new role. Otherwise people see more than before.
2. Use **View as** to check each role against totals you know.
3. Publish. In the service, open the semantic model's **More options** menu, select **Security**, and add a security group to each role. Microsoft 365 groups aren't supported.
4. Test with **More options** > **Test as role**, next to the role's name.
5. Take people out of the old role. Until you do, they see the rows of both roles.
6. Once everyone sees the right rows, delete the old role in **Manage roles**. Check the access table in TrailsBI's Lineage view: if nothing else uses it, remove it and its relationship. Don't leave it in: the new roles don't filter it by person, so people could read who else has access. Publish again.

In a PBIP project, each role is a `.tmdl` file under `definition/roles`. Save in Desktop first, because loading the change discards unsaved work there. Edit the files, then select **Apply external changes** in Desktop's banner. Before the August 2026 release, close the project and open it again instead. `trailsbi diff` compares the two versions, including the role filters. It can't see who is in a role in the service, so check that there.

## When to leave it

- Access differs for each person, or changes often. A new row in the access table takes effect at the next refresh (at once in DirectQuery), with no new role.
- Static roles would mean dozens of roles to create and keep in step.
- Some readers are guests from other organizations. Security groups with guests in them don't always work for role membership. Microsoft suggests adding guests to the role by email address or, when there are many, using a dynamic filter.
- The model is fast enough with the role on.

## Good to know

- The finding stays for as long as the role is dynamic, also when that is the right choice.
- The note doesn't say which function was found. If you don't see one in the filter, open the measures and DAX functions that the filter uses.
- Members added in the service aren't in the project's files, so the files can't tell you whether anyone is in a role. Look in the service before you delete one.
- In Desktop, `USERNAME()` returns `DOMAIN\user`. In the service it returns the user principal name, such as `ana@contoso.com`. `USERPRINCIPALNAME()` has the same form in both. That name can differ from a person's email address.
- Row-level security limits people who can't edit the model, such as those with the Viewer role in a workspace. Admins, members and contributors see every row, whatever the filter says.

## Related rules

- [Limit row level security (RLS) logic](limit-row-level-security-rls-logic.md)
- [Avoid using many-to-many relationships on tables used for dynamic row level security](avoid-using-many-to-many-relationships-on-tables-used-for-dynamic-row-level-security.md)
- [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md)

## Links

- [Restrict access to Power BI model data](https://learn.microsoft.com/training/modules/enforce-power-bi-model-security/2-restrict-access-to-power-bi-model-data)
- [Row-level security (RLS) with Power BI](https://learn.microsoft.com/fabric/security/service-admin-row-level-security)
- [Row-level security (RLS) guidance in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/rls-guidance)
- [Row-level security (RLS) in Power BI Report Server](https://learn.microsoft.com/power-bi/report-server/row-level-security-report-server)
