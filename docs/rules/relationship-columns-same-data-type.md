# Relationship columns should be of the same data type

A relationship joins two columns with different data types. Values that look equal may not match, so filters can fail and totals can land under blank.

## What it checks

Every relationship whose two columns have different data types in the model. Inactive and many-to-many relationships are checked too.

The finding names the relationship, such as `Sales[Product Key] → Product[Product Key]`. The note gives the two types in the same order: `string vs int64` means `Sales[Product Key]` is text and `Product[Product Key]` is a whole number.

The note uses the names from the model's files:

| In the note | In Power BI Desktop |
| --- | --- |
| `string` | Text |
| `int64` | Whole number |
| `double` | Decimal number |
| `decimal` | Fixed decimal number |
| `datetime` | Date/time, Date or Time |
| `boolean` | True/false |

## Why it matters

Power BI lets you relate a text column to a whole number column, but no values match, even when both show `1042`. You get no error. Instead:

- In a many-to-one relationship in an import model, sales by product category all land on one **(Blank)** row.
- Picking a category in a slicer leaves the sales visuals empty.
- `RELATED` returns blank.

How much it matters depends on the pair:

- **Text and a number**: fix it first. The relationship doesn't work.
- **A number and a date**: fix it soon. A date is stored as a count of days, so a key like `20270315` isn't 15 March 2027.
- **Two number types**: whole values can still match, so your reports may be right today. A Decimal number is approximate, though, and a key that isn't exactly whole has no match.

In **DirectQuery**, a join on different types can make the source convert values in every query, which is slow. **Direct Lake** requires the types of related columns to match.

## Example

`Sales` comes from a CSV file where the product key was loaded as text. `Product` comes from a database where it's a whole number.

Before:

```tmdl
table Sales

	column 'Product Key'
		dataType: string
		summarizeBy: none
		sourceColumn: ProductKey

table Product

	column 'Product Key'
		dataType: int64
		isHidden
		isKey
		summarizeBy: none
		sourceColumn: ProductKey

relationship Sales_Product
	fromColumn: Sales.'Product Key'
	toColumn: Product.'Product Key'
```

After, only the type in `Sales` is different:

```tmdl
table Sales

	column 'Product Key'
		dataType: int64
		summarizeBy: none
		sourceColumn: ProductKey
```

The query for `Sales` now sets the same type:

```powerquery
#"Changed Type" = Table.TransformColumnTypes(Source, {{"ProductKey", Int64.Type}})
```

## How to fix it

**Changing a type can break things that use the column.** A measure with `Sales[Product Key] = "1042"` gives an error once the column is a number, and so does a role filter written that way. A report filter saved with a text value may stop working. Other relationships on the same column get a mismatch of their own if their other side keeps the old type. Before you start, open TrailsBI's Lineage view and see what uses the column you plan to change.

1. Decide which type is right. If the key in the dimension table also joins other tables, keep its type if you can and change the odd one out.
   - **Whole number** if every key is a whole number.
   - **Text** if any key has letters or leading zeros that matter. As a number, `00123` becomes `123`. If `123` is also a key, the one side now has a duplicate and the refresh fails.
   - **Date** for dates, on both sides.
2. Select **Transform data** to open Power Query Editor, and select the query with the wrong type.
3. Select the column, then pick the type under **Data type** on the **Home** tab. If the query already has a step that sets this column's type, change it there.
4. Look for values that couldn't be converted. Turn on **Column quality** on the **View** tab, and in the lower-left corner switch to **Column profiling based on entire data set**. Fix the errors in the source or the query, because those rows would have no key.
5. Select **Close & Apply**.
6. In **Model view**, check that the relationship is still there, with the same cardinality, filter direction and active state. If it's gone, create it again.
7. In **DAX query view**, list the keys that still have no match:

   ```dax
   EVALUATE
   EXCEPT(
       DISTINCT(Sales[Product Key]),
       DISTINCT('Product'[Product Key])
   )
   ```

   An empty result means every key in `Sales` has a product.
8. Compare a few reports with what they showed before. If the relationship didn't work, the numbers per category should change, and that's the fix. The grand total should stay the same unless a filter was involved.
9. Run `trailsbi diff` on the old and new versions of the project to confirm that only the type and its query step changed.

In a PBIP project you can edit the table's `.tmdl` file under `definition/tables` instead. Change both the column's `dataType` and the type in the partition's Power Query code, so they agree. Save your work in Desktop first, because loading the files discards unsaved changes there. After the edit, select **Apply external changes** in Desktop (August 2026 release or later), or close the project and open it again. Then refresh, because the loaded data still has the old type, and continue from step 6.

For **DirectQuery** and **Direct Lake**, change the type in the source table where you can. A conversion in Power Query over DirectQuery runs again with each query, and Direct Lake tables take their types from the Delta table.

### A number like 20270315 against a date

Changing the type isn't enough here, because the number would be read as a count of days. You have two choices:

- Relate it to a whole number column of the same form in the date table, if there is one, such as `'Date'[Date Key]`.
- Turn it into a date with a custom column in Power Query, set its type to **Date**, and relate that column instead:

```powerquery
Date.FromText(Text.From([OrderDateKey]), [Format = "yyyyMMdd", Culture = "en-US"])
```

## When to leave it

- The pair is two number types, all keys are whole, and the check in step 7 finds nothing you didn't expect. The fix is still small, so do it when you next change the query.
- The relationship is inactive and nothing turns it on with `USERELATIONSHIP`. Delete it instead of fixing it. Don't delete an active one just to clear the finding: `RELATED` across it then gives an error, and visuals repeat the total for every category.

Leave a text and number pair only if nothing reports across those two tables.

## Good to know

- **Date and Date/time look the same to this rule.** Both are `dateTime` in the model, so a date table joined to a column that holds times gets no finding, though 15 March 2027 14:30 doesn't match 15 March 2027. Changing the format, or choosing **Date** in Table view, only hides the time. Change the type to **Date** in Power Query.
- **The same type doesn't mean the values match.** Text keys with leading spaces, or keys missing from the dimension, still end up under **(Blank)**. Step 7 finds those.
- **A column without a `dataType` in its file is skipped**, because there's nothing to compare. This can happen with calculated columns.
- **Fixing it with text can leave another finding.** Text keys are reported by the rule on integer data types. That one is minor. Matching types matter more.

## Related rules

- [Relationship columns should be of integer data type](relationship-columns-should-be-of-integer-data-type.md)
- [Do not use floating point data types](avoid-floating-point-data-types.md)
- [Split date and time](split-date-and-time.md)

## Links

- [Relationship troubleshooting guidance](https://learn.microsoft.com/power-bi/guidance/relationships-troubleshoot)
- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Data types in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-data-types)
- [Direct Lake overview](https://learn.microsoft.com/fabric/fundamentals/direct-lake-overview)
