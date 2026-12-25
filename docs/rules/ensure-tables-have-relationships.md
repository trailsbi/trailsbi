# Ensure tables have relationships

This table isn't related to any other table, so slicers and filters on other tables don't reach it. Its totals can repeat on every row.

## What it checks

Tables that are on neither side of any relationship to another table you made or loaded. A relationship to one of the hidden date tables that **Auto date/time** makes doesn't count, so a table with a date column can be reported although the file has a relationship for it. You get one finding per table. It names the table and has no note.

Hidden tables count too. These don't:

- calculation groups
- those hidden date tables

An inactive relationship is enough to pass, and so is a relationship to any other table, even the wrong one.

## Why it matters

Filters travel along relationships. If a table has none, choosing a product, a month or a region elsewhere in the report does nothing to it. There is no error with a measure: a visual that shows `Total Budget` by product category repeats the whole budget on every row.

**Security.** Row-level security travels the same way. A role that limits `Region` doesn't limit a table that has no relationship. Unless the role has its own filter on that table, everyone who can open the report can see all its rows.

**Many of these findings are harmless.** Tables that only hold measures, and parameter tables, are meant to stand alone. The finding matters when the table holds data that people compare with, or filter by, other tables. Start with those.

## Example

Before, `Sales` is related to `Product` and `Budget` isn't. In `relationships.tmdl`:

```tmdl
relationship SalesToProduct
	fromColumn: Sales.'Product Key'
	toColumn: Product.'Product Key'
```

After, `Budget` is related too:

```tmdl
relationship SalesToProduct
	fromColumn: Sales.'Product Key'
	toColumn: Product.'Product Key'

relationship BudgetToProduct
	fromColumn: Budget.'Product Key'
	toColumn: Product.'Product Key'
```

`Product` now filters both tables. In a table visual by category, this is the change:

| Category | Total Sales | Total Budget before | Total Budget after |
| --- | --- | --- | --- |
| Bikes | 700 | 1,000 | 600 |
| Helmets | 350 | 1,000 | 400 |
| Total | 1,050 | 1,000 | 1,000 |

## How to fix it

First decide what the table is for:

- **It holds data to analyze:** relate it, with the steps below.
- **It stands alone on purpose:** leave it. See the next section.
- **Nothing uses it:** check TrailsBI's Lineage view for visuals, measures and other queries that use it, and ask about reports kept elsewhere. If there are none, delete it.

### Relate the table

**This changes numbers in existing reports.** Slicers and roles that didn't affect the table will now filter it. Keep a copy of the project.

1. Find the column that both tables share, such as a product key. Relate a fact table to a dimension, such as `Budget` to `Product`, not to another fact table. If the only relationship it has is to an automatic date table, relate its date column to your own date table.
2. Give both columns the same data type. For dates, remove the time of day in Power Query, or the values won't match.
3. Check the keys in **DAX query view**, with your own names:

   ```dax
   EVALUATE
   ROW(
       "Product rows", COUNTROWS('Product'),
       "Different keys", DISTINCTCOUNT('Product'[Product Key]),
       "Budget rows without a product",
           COUNTROWS(
               FILTER(
                   Budget,
                   NOT Budget[Product Key] IN DISTINCT('Product'[Product Key])
               )
           )
   )
   ```

   The first two numbers should be equal, with no blank key in `Product`, and the last should be blank. Budget rows without a product will show under a blank category.
4. On the **Modeling** ribbon, select **Manage relationships** > **New**. Choose `Budget` first and `Product` second, and select the key column in each. You can also drag one column onto the other in **Model view**.
5. Check the settings: **Cardinality** is **Many to one** from the fact table to the dimension, **Cross filter direction** is **Single**, and **Make this relationship active** is selected. Then confirm.

In a PBIP project you can add the relationship to `definition/relationships.tmdl` instead, as in the example. `fromColumn` is the many side. If the project is open in Desktop, save it there first, because loading the edit discards unsaved work. Then select **Apply external changes** in the banner (August 2026 release or later). In an older version, close the project before you edit.

### If the columns don't fit

- **The key repeats in both tables.** Add a dimension with one row per key and relate both tables to it.
- **The match needs two columns.** A relationship uses one column from each table. Combine the two into one key column in both tables, in Power Query or the source.
- **The table is less detailed**, such as a budget per category. Relate it to a table with one row per category that also filters `Product`, so that sales and budget follow the same category. Or read Microsoft's guidance on many-to-many relationships first.

### Check the result

Put a measure from the table in a visual by a column of the dimension. The rows should now differ, and the total without filters should be the same as before. If you use row-level security, test it with **View as** on the **Modeling** ribbon.

Lineage shows which visuals use the table's measures, so you know which pages to look at. `trailsbi diff` against your copy shows the new relationship. Neither calculates the numbers.

## When to leave it

- **A table that only holds measures.** It has no data to filter. The measures inside it still follow the relationships of the tables they read.
- **Parameters.** Numeric range parameters and field parameters are separate tables by design. A measure or a visual reads the reader's choice.
- **A table for a slicer that a measure reads**, such as a list of currencies or thresholds read with `SELECTEDVALUE`. A relationship could change what the measure returns.
- **A table filtered in DAX**, with `TREATAS` for example. Relate it only if a normal relationship can do the same, and then remove the `TREATAS`.
- **A table that only a role's filter reads**, such as a list of who may see which region, looked up with `LOOKUPVALUE`.
- **A table of facts about the report**, such as the last refresh time.
- **A model with one table.** There is nothing to relate it to.

A description on the table that says why it stands alone saves the next person the question.

## Good to know

- **The rule doesn't know a table's purpose.** It reports measure tables and parameters like any other table.
- **Passing doesn't mean the relationship works.** The rule doesn't check the columns, the direction or whether the keys match. Two tables related only to each other both pass, even if the rest of the model can't reach them.
- **An inactive relationship filters nothing** until a measure turns it on with `USERELATIONSHIP`. It doesn't carry row-level security either.
- **Autodetect can guess wrong.** **Manage relationships** > **Autodetect** goes by column names. Check what it adds.
- **Duplicates can arrive later.** If a refresh brings a repeated key to the "one" side, the whole refresh fails. Remove duplicates at the source.

## Related rules

- [Inactive relationships that are never activated](inactive-relationships-that-are-never-activated.md)
- [Relationship columns should be of the same data type](relationship-columns-same-data-type.md)
- [Tables not used in the report](tables-not-used-in-reports.md)
- [Use the TREATAS function instead of INTERSECT for virtual relationships](use-the-treatas-function-instead-of-intersect.md)

## Links

- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Create and manage relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-create-and-manage-relationships)
- [Row-level security (RLS) guidance in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/rls-guidance)
- [Many-to-many relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-many-to-many)
