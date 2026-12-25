# Hide foreign keys

Report authors can pick the key in the fact table instead of the dimension's column. Filters on that key reach only its own table.

## What it checks

TrailsBI reports a column when all of these are true:

- it's on the "many" side of a relationship (the "from" column in the model file)
- the column is visible
- its table is visible

Each finding names the column and its table, and has no note. A column with several relationships is listed once. Inactive relationships count too, so a `Ship Date` with an inactive relationship to the date table is listed.

The rule looks at relationships, not names. A column called `CustomerID` that has no relationship isn't listed, and a date column that has one is.

## Why it matters

The column exists twice: once in the fact table and once in the dimension it points to. In the **Data** pane they look alike, but they filter differently. With the usual single-direction relationship:

- **`'Date'[Date]`** filters `Sales` and every other fact table related to `Date`.
- **`Sales[Order Date]`** filters only `Sales`. A slicer on it leaves a budget measure from another table unchanged, and nothing warns the reader.

Time intelligence goes wrong as well. A measure such as this one moves the filter on the date table, not the one on `Sales[Order Date]`:

```dax
Net Sales LY =
CALCULATE ( [Net Sales], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )
```

Put it in a visual by `Sales[Order Date]`, with nothing filtering `Date`. Each row still keeps only its own order date, so it never shows last year's sales. With a date table for 2025 to 2027, the rows of 2025 and 2026 repeat their own `Net Sales`, and the rows of 2027 are blank.

For a number such as `ProductKey`, the risk is smaller. Few people pick it, so it's mostly clutter, unless Power BI adds it up. Dates, and codes that people recognize, matter most.

Hiding changes only what people see in the field list. It doesn't change results, model size or refresh time, and the relationship keeps working.

## Example

`Sales` has a relationship to `Product` on `ProductKey` and one to `Date` on `Order Date`.

**Before:** both columns are offered to report authors.

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])
		formatString: #,0.00

	column ProductKey
		dataType: int64
		summarizeBy: none
		sourceColumn: ProductKey

	column 'Order Date'
		dataType: dateTime
		summarizeBy: none
		sourceColumn: OrderDate

	column 'Net Amount'
		dataType: decimal
		isHidden
		summarizeBy: none
		sourceColumn: NetAmount
```

**After:** both have `isHidden`. Authors use the columns of `Product` and `Date` instead.

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])
		formatString: #,0.00

	column ProductKey
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: ProductKey

	column 'Order Date'
		dataType: dateTime
		isHidden
		summarizeBy: none
		sourceColumn: OrderDate

	column 'Net Amount'
		dataType: decimal
		isHidden
		summarizeBy: none
		sourceColumn: NetAmount
```

## How to fix it

Visuals, measures and relationships that use a column keep working after you hide it. The exception is Copilot: a verified answer that uses a hidden field, also in a filter, stops being returned. Change those answers first.

1. Check that the dimension has a visible column people can use instead, such as the product's name or `'Date'[Date]`.
2. Look up the column in TrailsBI's Lineage view to see which visuals and filters use it.
3. In those visuals, replace it with the dimension's column. **This can change numbers**, so compare before and after:
   - The new field also filters other tables.
   - Rows in the fact table with no match in the dimension are grouped under a blank. With a many-to-many relationship, or one between different sources, they disappear from the visual instead.
   - **Don't swap a column whose relationship is inactive.** `'Date'[Date]` groups sales by the active relationship, so a visual by `Ship Date` would show order dates without a warning. First add a second date table for shipping with an active relationship, or a measure that uses `USERELATIONSHIP`.
4. Hide the column. In **Model view**, select the eye icon next to it, then **Hide in report view**. Or select it and turn on **Is hidden** in the **Properties** pane. In **Report view**, right-click it in the **Data** pane and select **Hide**.
5. Run TrailsBI again to see that the finding is gone. If hiding is all you did, `trailsbi diff` against the earlier version shows a visibility change for each column and nothing broken.

You can hide the column before you finish step 3, once you have dealt with the verified answers. Old visuals keep showing it, but they keep its filtering problem too.

### In TMDL

Add one line to the column, in **TMDL view** or in `definition/tables/<table>.tmdl` of a PBIP project:

```tmdl
		isHidden
```

In **TMDL view**, drag the table into the editor, add the lines, and select **Apply**. If you edit the file, save your work in Desktop first, then select **Apply external changes** there afterwards. It discards anything you haven't saved. Versions before August 2026 need the project closed and opened again.

## When to leave it

- **People need the value, and the dimension doesn't offer it.** It's usually better to show the column in the dimension, then hide this one. Until you can, leaving it visible is reasonable.
- **Its relationship is inactive and people group by it.** Until there is a dimension for that role, such as a ship date table, `Sales[Ship Date]` may be the only direct way to show those dates.
- **You want to find rows with no match.** The key in the fact table shows which values are missing from the dimension. You can also do this with the column hidden, in **Table view** or a DAX query.
- **It's a small model for one report that you look after yourself**, and you know which column to use.

## Good to know

- **It isn't security.** Authors with a live connection in Desktop can choose to show hidden fields, and DAX queries can still read them. Use object-level security to protect a column.
- **Hide the whole table if it holds only keys.** A bridge table between two dimensions is the common case. The rule skips every column of a hidden table.
- **Many-to-many relationships are checked on one side.** Only the "from" column is listed. Look at the other one yourself.
- **One-to-one relationships aren't checked.**
- **Snowflaked dimensions are.** A `CategoryKey` in `Product` that points to a `Category` table is on the "many" side, so it's listed.
- **The "one" side is a separate choice.** This rule doesn't list `Product[ProductKey]`. Hide it too if it's a meaningless number. Keep it visible if people know it, as with a date or a product code.
- **Relationships to automatic date tables don't count.** Power BI makes those itself when **Auto date/time** is on.
- **Hiding can bring a new finding**, [Set IsAvailableInMdx to false on non-attribute columns](isavailableinmdx-false-nonattribute-columns.md), because that rule looks at hidden columns. Read that page before you change the setting.

## Related rules

- [Visible key and ID columns](ai-visible-keys.md)
- [Hide fact table columns](hide-fact-table-columns.md)
- [Do not summarize numeric columns](numeric-column-summarize-by.md)
- [Mark primary keys](mark-primary-keys.md)

## Links

- [Many-to-many relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-many-to-many)
- [Active vs inactive relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-active-inactive)
- [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Prepare your data for AI: verified answers](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-verified-answers)
