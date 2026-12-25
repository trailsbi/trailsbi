# Remove redundant columns in related tables

A column has the same name as a column in a related table. If it holds the same data, it takes up space and splits filters between two fields.

## What it checks

For each active relationship, the rule compares the table on the "from" side with the table on the "to" side. In a one-to-many relationship, "from" is the many side: usually the fact table. A column on the "from" side is listed when both are true:

- the table it points at has a column with the same name, whatever the letter case
- the column itself isn't part of any relationship, active or inactive, so keys are left out

Only names are compared, not values. Hidden columns and calculated columns count.

The finding names the column to look at and its table. The note names the related table that has the other column, such as "also in Product". If several related tables have one, it lists them all.

## Why it matters

**Filters.** With `Sales[Category]` and `Product[Category]` in the model, two fields called Category do different things. In a one-to-many relationship that filters in a single direction:

- A slicer on `Product[Category]` filters `Product`, `Sales`, and any other fact table related to `Product`.
- A slicer on `Sales[Category]` filters `Sales` only. A sales target or a product count beside it doesn't change.

Measures can go wrong too. A percentage of total that uses `REMOVEFILTERS('Product'[Category])` doesn't remove a filter that comes from `Sales[Category]`, so the total stays filtered.

**Size.** In an Import table, the copy is stored for every row of the larger table. A column with a few distinct values compresses well and costs little. A long text or a column with many distinct values can cost a lot.

The filter problem is the main reason to fix a visible column. If the copy is hidden and small, this can wait.

## Example

`Sales` points at `Product`, and both have `Category`. The finding is `Category` in `Sales`, with the note "also in Product".

Before:

```tmdl
table Sales

	column 'Product Key'
		dataType: int64
		sourceColumn: Product Key

	column Category
		dataType: string
		sourceColumn: Category

	column Amount
		dataType: decimal
		sourceColumn: Amount
```

After:

```tmdl
table Sales

	column 'Product Key'
		dataType: int64
		sourceColumn: Product Key

	column Amount
		dataType: decimal
		sourceColumn: Amount
```

`Sales` keeps the key. Reports use `'Product'[Category]`, which filters `Sales` through the relationship.

## How to fix it

### 1. Compare the values

In **DAX query view**, run this with your own names:

```dax
EVALUATE
FILTER(
    SUMMARIZE(Sales, Sales[Category], 'Product'[Category]),
    NOT (Sales[Category] == 'Product'[Category])
)
```

It lists each pair of values that differs. It needs an active relationship between the two tables that isn't many-to-many and doesn't cross two sources in a composite model.

- **No rows:** the column is a copy. Go to step 2.
- **Rows with a blank on the `Product` side:** some sales have no matching product, or the product has no category. Fix that first, or those sales move to a blank category.
- **Rows with a blank on the `Sales` side:** the product has a category that the sales row lacks. Those sales move from blank to that category, which is usually what you want.
- **Other rows:** the columns may mean different things. See "If the columns mean different things" below.

### 2. Move everything to the related table's column

**Removing a column breaks the visuals, measures and roles that use it.** Move them first.

1. Open the column in TrailsBI's Lineage view to see what uses it.
2. In those visuals, slicers and filters, replace `Sales[Category]` with `'Product'[Category]`.
3. Change the measures. Inside an iterator over `Sales`, such as `SUMX`, use `RELATED('Product'[Category])`.
4. Check **Manage roles** for row-level security filters on the column. Moving a filter to `Product` also limits the rows people see in `Product` and in every other table it filters, so test the role with **View as**.
5. Check any reports kept outside this project that use the same model. They break without a warning in this one.

A slicer on `'Product'[Category]` also lists categories that have no sales. That's expected.

### 3. Remove the column

1. Select **Transform data** and open the table's query.
2. Go to the last step, then select **Choose columns** on the **Home** tab and clear the column. Removing it earlier can break a later step that names it.
3. Select **Close & Apply**.

If the source is a database, you can leave the column out of the view instead. If it's a calculated column, there is nothing to change in Power Query: right-click it in the **Data** pane and select **Delete from model**.

In a PBIP project you can also delete the `column` block from the table's `.tmdl` file under `definition/tables`. Save in Desktop first. Also remove what refers to it in the model, such as a hierarchy level or a `sortByColumn`, or the project may not open. Remove the column from the query in the table's `partition` too, or the query still returns it. Then select **Apply external changes** in Desktop's banner, which discards anything you haven't saved there. In versions before August 2026, close the project before you edit and open it again after.

### 4. Check the result

Refresh, then compare a few totals by category with the old report. `trailsbi diff` compares the two versions of the project and shows what the change affects. It doesn't calculate the numbers.

### If the columns mean different things

Rename one so that the name says what it holds, for example `Sales[Category at Sale]`. Rename it in the **Data** pane in Desktop, with the report open. Renaming in TMDL view or in the `.tmdl` file can break visuals that use the field. Reports kept in other files need to be changed by hand in either case.

## When to leave it

- **The value on the row is history.** `Sales[Unit Price]` is what the customer paid, and `'Product'[Unit Price]` is today's price. Keep both, and rename one.
- **The names match by chance.** `Status`, `Name` or `Modified Date` on an order and on a customer are separate facts. Clearer names help the reader and clear the finding.
- **The dates are different dates.** `Sales[Year]` may be the shipping year while the relationship to `Date` uses the order date. Call it `Ship Year`.

## Good to know

- **In a snowflake, the other column may be the one to remove.** If `Product` points at `Category` and both hold the category name, `Product[Category]` is listed. Keeping it and dropping the `Category` table is often simpler, if nothing else needs that table.
- In a one-to-one relationship, which table counts as "from" depends on how the relationship was made. Decide yourself which copy to keep.
- Tables linked only by an inactive relationship aren't compared. There, the related table's column doesn't filter the other table unless a measure uses `USERELATIONSHIP`, so a copy can have a purpose.
- Hiding the column stops people picking it by mistake, but it doesn't save space and the finding stays.
- The rule misses copies with another name (`Product Category`) and copies in a table two relationships away.

## Related rules

- [Same column name in several tables](ai-duplicate-column-names.md)
- [Remove unnecessary columns](unnecessary-columns.md)
- [Reduce usage of calculated columns that use the RELATED function](reduce-usage-of-calculated-columns-that-use-the-related-function.md)
- [Consider a star-schema instead of a snowflake architecture](snowflake-schema-architecture.md)

## Links

- [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Choose or remove columns](https://learn.microsoft.com/power-query/choose-remove-columns)
- [Data reduction techniques for Import modeling](https://learn.microsoft.com/power-bi/guidance/import-modeling-data-reduction)
