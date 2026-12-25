# Check if bi-directional and many-to-many relationships are valid

This relationship filters both ways or is many-to-many. Either can be right, but set by accident it can slow reports and give totals nobody can explain.

## What it checks

Every relationship in the model that has at least one of these settings:

- **Cross filter direction** is **Both**, so a filter on either table also filters the other. `crossFilteringBehavior: automatic` in TMDL, which lets the engine choose the direction, counts as **Both**.
- **Cardinality** is **Many to many**, so neither column is guaranteed to have unique values.

The finding names the two columns, such as `Sales[Product Key] → Product[Product Key]`. The note says `both directions`, `many-to-many`, or `many-to-many · both directions`. Inactive relationships are included.

This is a list to go through, not a list of errors. TrailsBI can't tell from the model's files whether a setting was chosen on purpose.

## Why it matters

**Both directions.** A filter can now travel from one dimension through the fact table to another. That is more work for each query, and it can open a second route between two tables. Power BI then either refuses the relationship or picks a route by its own rules, and the total depends on which one it picked.

**Many-to-many.** Power BI doesn't check that a key is unique, so repeated codes in a dimension go unnoticed. Rows without a match are hidden too: sales with an unknown store code are left out of a visual grouped by store, with no (Blank) row to show it. The stores then don't add up to the total. `RELATED` doesn't work across the relationship, and it's slower than one-to-many.

On a small model with tested totals this may cost you nothing. Look first at relationships of large fact tables, and at those nobody can explain.

## Example

Before:

```tmdl
relationship sales_product
	crossFilteringBehavior: bothDirections
	fromColumn: Sales.'Product Key'
	toColumn: Product.'Product Key'

relationship sales_store
	toCardinality: many
	fromColumn: Sales.'Store Code'
	toColumn: Store.'Store Code'
```

The first filters both ways so that the product slicer lists only products with sales. The second became many-to-many because one store code was in `Store` twice.

After:

```tmdl
relationship sales_product
	fromColumn: Sales.'Product Key'
	toColumn: Product.'Product Key'

relationship sales_store
	fromColumn: Sales.'Store Code'
	toColumn: Store.'Store Code'
```

Both are now many-to-one and filter from the dimension to `Sales`, which are the defaults in TMDL. The slicer has a filter of its own, and the repeated store was removed in Power Query first.

## How to fix it

**Changing a relationship can change numbers in every report on the model, without an error.** Save a copy or commit the project first, and change one relationship at a time.

To open one, go to **Model view** and double-click its line, or select **Manage relationships**, the relationship, then **Edit**.

### It filters both ways

1. Find out what needs it. The usual reasons are a slicer that should list only items with data, and a measure that counts one dimension by another, such as customer countries per product.
2. For a slicer, select it and drag a measure, such as `Total Sales`, to **Filters on this visual** in the **Filters** pane. Set it to **is not blank** and apply it. Do this for each slicer that relied on the relationship.
3. For a measure, turn on both directions in that measure only, with `CROSSFILTER` as shown below.
4. If the model has row-level security, see whether **Apply security filter in both directions** is selected on the relationship. If it is, a role may depend on it, and people could see rows they shouldn't once it's gone. Don't go on until you have another way to secure those rows.
5. Set **Cross filter direction** to **Single**. A many-to-many relationship offers **Single** twice, once for each table: choose the one where the dimension filters the fact table.

The measure from step 3:

```dax
Customer Countries =
CALCULATE(
    DISTINCTCOUNT(Customer[Country]),
    CROSSFILTER(Sales[Customer Key], Customer[Customer Key], BOTH)
)
```

For each product, it counts the countries of the customers who bought it. Where nothing filters `Sales`, such as in a grand total, it counts every country in `Customer`, with or without sales. The two-way relationship does the same.

### It is many-to-many

1. If it also filters both ways, go through steps 1 to 4 above first. Then decide which table should have each key once. If neither should, see "When to leave it".
2. Look for repeated and blank keys in that table. Run the query below in **DAX query view**.
3. No rows means the key is already unique: go to step 5. Otherwise look at the repeated rows. If they are true copies, clean the key in Power Query and keep one row for each, as in the second example below. If they differ, such as two versions of a store, removing one loses information: fix the source, or use a key that tells them apart.
4. Clean the key in the other table the same way, so the values still match. Then load both.
5. Set **Cardinality** to **Many to one** or **One to many**, with the "one" on the table with unique keys, and **Cross filter direction** to **Single**.

The query for step 2 lists keys that are repeated or blank:

```dax
EVALUATE
FILTER(
    SUMMARIZECOLUMNS(Store[Store Code], "Rows", COUNTROWS(Store)),
    [Rows] > 1 || ISBLANK(Store[Store Code])
)
```

The cleaning for step 3, as steps in the query of `Store`. It's for a text key; for a number, leave out the first step and the check for `""`:

```powerquery
Cleaned = Table.TransformColumns(Source, {{"Store Code", each Text.Upper(Text.Trim(_)), type text}}),
WithCode = Table.SelectRows(Cleaned, each [Store Code] <> null and [Store Code] <> ""),
OneRowEach = Table.Distinct(WithCode, {"Store Code"})
```

Two things are different afterwards. Rows without a match appear under (Blank), which is the hidden gap becoming visible. And a refresh fails if a repeated key comes back, so make sure the cleaning is in the query and not a one-time repair.

### In the files

In a PBIP project, relationships are in `definition/relationships.tmdl`. Save your work in Desktop before you edit the file, then select **Apply external changes** in the banner that Desktop shows. Versions before August 2026 need the project closed and opened again. For a single direction, delete `crossFilteringBehavior: bothDirections`, and `securityFilteringBehavior: bothDirections` if it's there. For many-to-one, delete `toCardinality: many`. This is only right when the table with unique keys is in `toColumn`: if it's in `fromColumn`, swap the two columns.

### Check the result

`trailsbi diff old new` lists the visuals that may show different numbers because of the relationship. It doesn't calculate them, so open those pages in both versions and compare, totals and slicers included. If the model has roles, test each with **View as** on the **Modeling** tab.

## When to leave it

- **A bridge table between two dimensions**, such as customers and joint bank accounts. One of its relationships has to filter both ways for the filter to reach the fact table. One is enough.
- **A fact table with less detail than the dimension**, such as targets by product category related to `Product[Category]`. Many-to-many is a reasonable choice here, with a single direction from the dimension to the fact table. Make the measure return blank when someone groups by a lower level, such as product, or it repeats the category's target.
- **One-to-one relationships.** They always filter both ways, and you can't change that. Ask instead whether the two tables should be merged into one.

If you keep one, write down why, for example in the description of the bridge table.

## Good to know

- The finding stays for relationships you decide to keep. It has the lowest severity, information.
- The same relationship is also listed in AI readiness, as a warning, where it does count towards the score.
- For a relationship with `crossFilteringBehavior: automatic`, the note says `both directions`, although the engine may have chosen one. Set the direction you want, so that it's no longer a guess.
- In a model that combines sources, a one-to-many relationship between two sources also hides rows without a match. This rule doesn't list it.
- After a relationship stops being many-to-many, measures that use `CROSSFILTER` on it with `OneWay_LeftFiltersRight` or `OneWay_RightFiltersLeft` no longer work. Use `OneWay` in them.

## Related rules

- [Many-to-many relationships should be single-direction](many-to-many-relationships-should-be-single-direction.md)
- [Avoid excessive bi-directional or many-to-many relationships](avoid-excessive-bi-directional-or-many-to-many-relationships.md)
- [Avoid bi-directional relationships against high-cardinality columns](avoid-bi-directional-relationships-against-high-cardinality-columns.md)
- [Bi-directional or many-to-many relationships](ai-ambiguous-relationships.md)

## Links

- [Bi-directional relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-bidirectional-filtering)
- [Many-to-many relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-many-to-many)
- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Bidirectional relationships and ambiguity in DAX (SQLBI)](https://www.sqlbi.com/articles/bidirectional-relationships-and-ambiguity-in-dax/)
