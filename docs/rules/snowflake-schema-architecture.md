# Consider a star-schema instead of a snowflake architecture

A table sits in the middle of a chain of relationships. Folding the outer tables into one dimension makes the model easier to use, and often faster.

## What it checks

Tables that are on both ends of active relationships: at least one starts from the table, and at least one other leads to it. In TMDL, the table appears in one relationship's `fromColumn` and in another's `toColumn`. The "from" side is normally the many side.

In `Sales → Product → Subcategory → Category` you get two findings, `Product` and `Subcategory`. `Category`, at the end of the chain, isn't listed, though it belongs to the same problem.

Each finding names the table and has no note. Hidden tables count. Inactive relationships don't, and neither do the date tables that Power BI generates for auto date/time.

## Why it matters

- **People.** Someone who wants sales by category has to find it among three product tables, some with only one or two useful columns. A hierarchy can't use columns from more than one table, so Category > Subcategory > Product isn't possible.
- **Speed.** A filter on `Category` has to pass through every relationship on the way to `Sales`. On small dimensions you may never notice.
- **Size.** Each outer table needs key columns on both sides. A single table repeats the category names instead. That usually compresses well, but it can make a very large dimension bigger.

The numbers are normally the same either way. If the chain is short, the tables are small and people find what they need, this can wait.

It matters most when the listed table is really a fact table, such as an order header between order lines and customers. That relationship has one value per order, and it's costly to cross: in an SQLBI test on 1.4 billion rows, a simple sum by country took about 15 times more storage engine CPU time with a header table than with a star schema.

## Example

Before, in `relationships.tmdl`:

```tmdl
relationship Sales_Product
	fromColumn: Sales.'Product Key'
	toColumn: Product.'Product Key'

relationship Product_Subcategory
	fromColumn: Product.'Subcategory Key'
	toColumn: Subcategory.'Subcategory Key'

relationship Subcategory_Category
	fromColumn: Subcategory.'Category Key'
	toColumn: Category.'Category Key'
```

After:

```tmdl
relationship Sales_Product
	fromColumn: Sales.'Product Key'
	toColumn: Product.'Product Key'
```

The `Product` query now brings in the two names:

```powerquery
let
    Source = Sql.Database("sql.contoso.com", "Shop", [CreateNavigationProperties = false]),
    Products = Source{[Schema = "dbo", Item = "Product"]}[Data],
    JoinSubcategory = Table.NestedJoin(Products, {"Subcategory Key"}, Subcategory, {"Subcategory Key"}, "Sub", JoinKind.LeftOuter),
    AddSubcategory = Table.ExpandTableColumn(JoinSubcategory, "Sub", {"Subcategory", "Category Key"}),
    JoinCategory = Table.NestedJoin(AddSubcategory, {"Category Key"}, Category, {"Category Key"}, "Cat", JoinKind.LeftOuter),
    AddCategory = Table.ExpandTableColumn(JoinCategory, "Cat", {"Category"}),
    Result = Table.RemoveColumns(AddCategory, {"Subcategory Key", "Category Key"})
in
    Result
```

`Subcategory` and `Category` are still queries, but no longer tables in the model. `Product` has all three levels, and one relationship is left. `CreateNavigationProperties = false` stops the connector from adding a column for each table that has a foreign key to or from `Product`. One of those could already be called `Subcategory`, and the expand step would then fail.

## How to fix it

**Removing the outer tables breaks every visual, measure, hierarchy and security role that uses them.** Other reports that connect to the published model break too, and Lineage only shows the ones in the folder you open. Add the new columns first, move everything over, and remove the old tables last.

1. Open TrailsBI's Lineage view and note what uses each outer table's columns and measures. Keep a copy of the project to compare with.
2. If the source is a database you can change, join the tables in a view there and load that. A Direct Lake table has no Power Query step, so there the join belongs in the lakehouse or warehouse, as a table. Otherwise select **Transform data**, select the `Product` query, and then **Home** > **Merge queries**.
3. Choose the outer table, select the key column in both, and keep **Left outer** as the join kind, so that no product is dropped. The two columns must have the same data type.
4. Expand the new column and select only the columns you need, including any that sort another column. Clear **Use original column name as prefix** if the names are clear without it. Repeat for the next table out.
5. Select **Close & Apply**. Leave the old tables in place for now.
6. Set the new columns up like the old ones: **Sort by column**, format, description, data category. Create the hierarchy if people drill through the levels.
7. Move visuals, slicers, filters, measures and verified answers to the new columns. Move measures stored in the outer tables too.
8. In **Manage roles**, rewrite any filter on an outer table as a filter on `Product`. Do this before you remove the table: a filter on a table that's gone protects nothing. Test it with **View as**.
9. In Power Query, right-click each outer query and clear **Enable load**. This takes the table and its relationships out of the model, while the merge can still use the query. If you load a view instead, delete the outer queries.
10. Remove the outer keys from `Product`, if nothing else uses them.

Compare totals by category before and after step 9. `trailsbi diff` on the two versions shows what was removed and what that affects. It doesn't calculate the numbers.

In a PBIP project, the join goes in the partition in `definition/tables/Product.tmdl`, and each new column needs a `column` block there. Relationships are in `definition/relationships.tmdl`. Desktop is safer for this change because it edits all the files together.

### If the table is an order header

Don't fold the header into a dimension. Bring its keys, such as customer and order date, into the order lines, and relate `Customer` and `Date` to the lines directly. Watch amounts stored once per order, such as freight: copied to every line, they add up to too much. Split them over the lines first, or keep them in a separate fact table that has its own relationships to the dimensions.

## When to leave it

- **The outer table filters another fact table.** Targets per category relate to `Category`, not to `Product`. Keeping `Category` as its own table gives you ordinary one-to-many relationships. In a single `Product` table, the category repeats, so targets would need a many-to-many relationship. Either way, the target measure should return blank below category level, or every product shows its category's target or the grand total.
- **A dimension has its own date.** `Product` with a launch date related to a date table is listed. Fold in the launch year or month if that's all you need. Otherwise the relationship can stay.
- **The dimension is very large** and the outer table has many wide columns. Measure the size both ways.
- **You use DirectQuery and can't change the source.** A merge in Power Query becomes a join in the queries sent to the source, so you may gain nothing.

## Good to know

- The rule looks at the shape of the relationships, not at what the tables hold. It can't tell a snowflaked dimension from an order header or a deliberate chain.
- An ordinary bridge table, with a relationship from it to each of two dimensions, isn't listed: both relationships start from it. It's listed if some other active relationship leads to it.
- Making a relationship in the chain inactive can clear the finding, but it isn't a fix. Filters stop passing through it, so sales by category would show the same total for every category.
- Merging changes a few details. A category with no products disappears, and so does its row in visuals that show items with no data. Measures that count rows of the old table need a distinct count of the new column.
- If a key appears twice in the outer table, the merge duplicates products, and the relationship to `Sales` fails at refresh. A one-to-many relationship already rules this out. Check the keys if the old relationship was many-to-many.
- Power Query compares text exactly, including upper and lower case. The model ignores case. Text keys such as `ab1` and `AB1` match in a relationship, but not in a merge that Power Query runs itself. If the source runs the join, the source's rules apply. Look for new blanks in the added columns.
- The AI Readiness check for snowflakes uses the same condition, so one fix clears both.

## Related rules

- [Tables on both sides of relationships (snowflake)](ai-snowflake.md)
- [Reduce usage of calculated columns that use the RELATED function](reduce-usage-of-calculated-columns-that-use-the-related-function.md)
- [Remove redundant columns in related tables](remove-redundant-columns-in-related-tables.md)

## Links

- [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Merge queries overview](https://learn.microsoft.com/power-query/merge-queries-overview)
- [Many-to-many relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-many-to-many)
- [Header/Detail vs Star Schema models in Tabular and Power BI (SQLBI)](https://www.sqlbi.com/articles/header-detail-vs-star-schema-models-in-tabular-and-power-bi/)
