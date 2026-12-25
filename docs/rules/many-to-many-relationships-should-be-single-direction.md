# Many-to-many relationships should be single-direction

A many-to-many relationship filters in both directions, so a choice made on one table can quietly change totals that come from another.

## What it checks

Active relationships with the cardinality **Many to many** and the cross filter direction **Both**. In TMDL: `toCardinality: many` with `crossFilteringBehavior: bothDirections`. The value `automatic`, which lets the engine choose the direction, counts as both ways too.

Each finding names one relationship by its two columns, for example `Target[Category] → Product[Category]`. The arrow goes from the relationship's "from" column to its "to" column. It doesn't show how filters flow. The finding has no note.

## Why it matters

**Numbers.** This is the main reason to act. Say `Target` holds sales targets per category, and is related to `Product` on `Category`. `Product` should filter `Target`, so that you can see the target for a category. With **Both**, `Target` filters `Product` too, and `Product` filters `Sales`. A slicer on a `Target` column then changes total sales, and nothing on the page says why.

**Ambiguity.** A second direction can open a second path between two tables. Desktop refuses some of these, but not all. Where it allows one, Power BI picks a path by its own priority rules, and it may not be the one you had in mind.

**Speed.** Power BI builds no join structure at refresh for a many-to-many relationship, so it works out the join when a visual runs. A filter in both directions adds work to that. On small tables you may not notice. On columns with many different values, or in DirectQuery, you may.

## Example

`Target` has a row per category and scenario. The **Base** scenario covers all categories, **Stretch** only Clothing.

Before:

```tmdl
relationship target_product
	toCardinality: many
	crossFilteringBehavior: bothDirections
	fromColumn: Target.Category
	toColumn: Product.Category

relationship sales_product
	fromColumn: Sales.ProductKey
	toColumn: Product.ProductKey
```

After:

```tmdl
relationship target_product
	toCardinality: many
	crossFilteringBehavior: oneDirection
	fromColumn: Target.Category
	toColumn: Product.Category

relationship sales_product
	fromColumn: Sales.ProductKey
	toColumn: Product.ProductKey
```

`Product` still filters `Target`, but `Target` no longer filters `Product`. With sales of 800 in Clothing and 200 in Accessories, a card with total sales shows:

| Slicer on `Target[Scenario]` | Before | After |
| --- | --- | --- |
| nothing selected | 1,000 | 1,000 |
| Base | 1,000 | 1,000 |
| Stretch | 800 | 1,000 |

## How to fix it

**This can change numbers in reports without an error.** A visual that shows sales by a `Target` column depends on the direction you remove: after the change it repeats the same total on every row. Look for such visuals first. TrailsBI's Lineage view shows which visuals use the columns of each table.

1. Decide which table should filter the other. It's usually the one that describes things (products, customers), and the one it filters holds the amounts (targets, budgets).
2. Note a few totals from the reports that use both tables, with and without a slicer set.
3. In **Model view**, double-click the line between the two tables. Or select **Manage relationships**, the relationship, then **Edit**.
4. Under **Cross filter direction**, there are two **Single** options, one for each direction. Choose the one where the table from step 1 filters the other, and save.
5. Check that the line now has one arrowhead, and that it points at the table with the amounts.
6. Compare the totals from step 2. For each one that changed, decide whether the old or the new number is right.
7. If the model has row-level security, test each role with **Modeling** > **View as**. See below.

In a PBIP project, you can edit `definition/relationships.tmdl` instead. Save your work in Desktop before you edit the file, then select **Apply external changes** in the banner that Desktop shows. Versions before August 2026 need the project closed and opened again. Set `crossFilteringBehavior: oneDirection`, or delete the line, because that's the default. If the relationship also has `securityFilteringBehavior: bothDirections`, delete that line too: it belongs with **Both**. **The table in `toColumn` filters the table in `fromColumn`.** If that's the wrong way round, swap the two columns.

`trailsbi diff` compares the two versions of the project. It shows the change of direction and how many visuals may show different numbers. It doesn't calculate totals.

### If something needed the other direction

- **One measure needs it.** Turn it on for that measure only:

  ```dax
  Products In Scenario =
  CALCULATE(
      COUNTROWS('Product'),
      CROSSFILTER(Target[Category], 'Product'[Category], Both)
  )
  ```

- **A slicer should list only items with data.** Add a measure such as `[Total Target]` to the slicer's filters in the **Filters** pane and set it to **is not blank**.

### If neither table should filter the other

Two tables with amounts, such as orders and shipments, are better joined through a table that has each value once. Add that table, give it a one-to-many relationship to each of the two, and delete the many-to-many one. Before you delete it, search the measures for `USERELATIONSHIP` and `CROSSFILTER` on its columns: they return an error once the relationship is gone. The new table's key column can't have duplicates or blanks. Visuals and slicers must then use the new table's column: one that still uses a column from orders no longer filters shipments.

## When to leave it

- **Both directions are wanted and tested.** Reports slice each table by the other, the people who read them expect it, and the totals are checked. If only a few measures need the second direction, `CROSSFILTER` is still the safer choice.
- **You don't own the reports.** If others build on the model, find out what depends on the second direction before you remove it.

## Good to know

- **Row-level security.** A role's filter normally goes one way, even when the relationship is set to **Both**. If you choose the other direction, or **Apply security filter in both directions** was on, a role can start to show rows it used to hide. This is why step 7 matters.
- **Single doesn't make a many-to-many relationship an ordinary one.** Values without a match on the other side still get no blank row, so they can be missing from a visual, and `RELATED` still doesn't work across it.
- **A bridge table is a different case.** Customers and accounts joined through a table of pairs use one-to-many relationships, and one of them has to filter both ways. This rule doesn't report it.
- The rule reads the settings, not the data, and it doesn't look for `CROSSFILTER` in measures.
- **Inactive relationships aren't reported**, because they filter nothing until a measure activates them. If a measure does that with `USERELATIONSHIP`, a relationship set to **Both** filters both ways in that measure. Making a relationship inactive to clear the finding also stops the filter you do want.
- After the fix, [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md) still lists the relationship, because it's still many-to-many.

## Related rules

- [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md)
- [Avoid excessive bi-directional or many-to-many relationships](avoid-excessive-bi-directional-or-many-to-many-relationships.md)
- [Avoid using many-to-many relationships on tables used for dynamic row level security](avoid-using-many-to-many-relationships-on-tables-used-for-dynamic-row-level-security.md)

## Links

- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Many-to-many relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-many-to-many)
- [Bi-directional relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-bidirectional-filtering)
- [CROSSFILTER function (DAX)](https://learn.microsoft.com/dax/crossfilter-function-dax)
