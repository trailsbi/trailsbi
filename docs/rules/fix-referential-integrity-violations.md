# Fix referential integrity violations

Rows in one table have a key that the related table doesn't have. Their values show under (Blank) in reports, and some measures come out wrong.

## What it checks

Relationships where some rows on the many side have no match on the one side, according to statistics stored in the model. For example, `Sales` has rows for product 1042, and `Product` has no row 1042. Rows with an empty key count too.

The finding names the relationship, such as `Sales[Product Key] → Product[Product Key]`. The note gives the number of rows without a match, such as "4,512 rows". Those are rows of the first table, not missing keys: one missing product can account for all of them.

The count isn't in a project by default. If the model has no VertiPaq statistics, the rule doesn't run. "Good to know" says how to add them.

## Why it matters

Power BI doesn't reject these rows. In a normal one-to-many relationship, it adds an invisible blank row to the one side and links every row without a match to it. Then:

- **Reports show (Blank).** The sales are in the total, but no product, brand or category gets them. Slicers list **(Blank)** as well.
- **Filters lose rows.** Select every real brand in a slicer, and the total is lower than with no selection.
- **Measures can be wrong.** `RELATED('Product'[Unit Cost])` returns blank for these rows, so their cost counts as zero and the margin looks too high.
- **Counts disagree.** `VALUES` includes the blank row and `DISTINCT` doesn't, so a percentage that mixes the two may not add up to 100%.

How much it matters depends on the rows. Compare the number in the note with the size of the table, and look at the amounts on those rows. This is a problem of correct numbers first, not of speed.

## Example

`Sales` has these rows:

| Product Key | Amount |
| --- | --- |
| 1 | 100 |
| 2 | 250 |
| 3 | 80 |

Before, the `Product` query keeps only active products. Product 3 is discontinued, so its row is gone, but its sales are still there:

```powerquery
let
    Source = Sql.Database("sql01", "Shop"),
    Products = Source{[Schema = "dbo", Item = "Product"]}[Data],
    ActiveOnly = Table.SelectRows(Products, each [Is Active] = true)
in
    ActiveOnly
```

After, the query loads every product:

```powerquery
let
    Source = Sql.Database("sql01", "Shop"),
    Products = Source{[Schema = "dbo", Item = "Product"]}[Data]
in
    Products
```

Sales by product changes like this. The total stays the same:

| Product | Before | After |
| --- | --- | --- |
| Bike | 100 | 100 |
| Helmet | 250 | 250 |
| Lamp | | 80 |
| (Blank) | 80 | |
| **Total** | **430** | **430** |

After the refresh and a new run of the statistics script, the relationship in `definition/relationships.tmdl` goes from `1` to `0`, and the finding is gone:

```tmdl
relationship sales_product
	fromColumn: Sales.'Product Key'
	toColumn: Product.'Product Key'

	annotation Vertipaq_RIViolationInvalidRows = 0
```

Don't edit that number by hand. It hides the finding and leaves the data as it was.

## How to fix it

**The fix moves values from (Blank) to real names, so numbers in reports change.** Look for visuals, pages and measures that filter out blanks on this table: they hide these rows today, and their totals will go up. If a security role filters this table, its members may see rows that were hidden from them. In TrailsBI's Lineage view, look up the columns of the one-side table to see what uses them.

1. List the missing keys. Open **DAX query view**, and run this with your own table and column names:

   ```dax
   EVALUATE
   VAR MissingKeys =
       EXCEPT(
           DISTINCT(Sales[Product Key]),
           DISTINCT('Product'[Product Key])
       )
   RETURN
       ADDCOLUMNS(MissingKeys, "Sales Rows", CALCULATE(COUNTROWS(Sales)))
   ORDER BY [Sales Rows] DESC
   ```

2. Look up a few of the keys in the source, and use the table below to find the cause.
3. Make the change in the source if you can, so that every model gets it. Otherwise select **Transform data** and change the query in Power Query. A Direct Lake table has no query here: correct its data in the lakehouse or warehouse.
4. Select **Close & Apply** (for a change in the source, **Refresh**), and run the query from step 1 again. It should return no rows.
5. Compare the totals of your main reports with the ones from before.
6. Run the statistics script again ("Good to know" has it) and save the project. Until then, TrailsBI still reports the old count.

| What you see | Likely cause | What to do |
| --- | --- | --- |
| The key exists in the source's dimension table | A filter in the query of the one-side table, or an inner join that drops rows | Remove the filter, as in the example. If the table must stay small, keep the rows that the fact table uses |
| Keys newer than the last ones in the dimension | The dimension was loaded before the fact table, or less often | Load both in the same run, and make sure the dimension has every key that the fact table gets |
| Dates before or after the calendar | The date table is too short | Extend it to cover every date in the fact table |
| Dates that are in the calendar | The fact column also has a time | Change its type to **Date** in Power Query. This drops the time: if reports need it, keep it in a column of its own |
| Keys that look the same on both sides | Leading spaces, or codes such as `007` and `7` | Clean both columns the same way, with **Trim** for spaces |
| One empty key | The fact row has no product | Give it an "Unknown" row, see below |
| The key exists nowhere | It was deleted in the source, or is wrong | Correct it in the source, or add an "Unknown" row |

`trailsbi diff` shows what changed in the model and its queries. It doesn't read the data, so steps 4 and 5 are still needed.

### Add an "Unknown" row

When there's no real row to load, give these sales a named place instead of (Blank). Add one row to the dimension with a key that no product uses, such as -1, and the name "Unknown". Then give the fact rows that key. If the key is text, use text in both places, such as `"-1"`.

For empty keys, that's one step in the `Sales` query, where `Source` stands for the step before it:

```powerquery
Table.ReplaceValue(Source, null, -1, Replacer.ReplaceValue, {"Product Key"})
```

And one step at the end of the `Product` query:

```powerquery
Table.InsertRows(
    Products,
    Table.RowCount(Products),
    {[Product Key = -1, Product = "Unknown", Is Active = false]}
)
```

The record needs a value for every column of the table; use `null` where there's nothing to say. For keys that have a value but no match, do the same replacement in the source or the warehouse, where a join is cheap.

The new row counts as a product. Measures such as `COUNTROWS('Product')` go up by one.

## When to leave it

- **The rows really have no match, and readers know what (Blank) means.** For example, orders without a promotion code. A named row such as "No promotion" is still clearer.
- **A few late rows** that get their match at the next refresh.
- **A development copy** where you loaded only part of the dimension on purpose. Check the model that people use instead.

Don't remove the fact rows to get rid of the finding, unless they're wrong. Their amounts would disappear from the totals.

## Good to know

- **Where the count comes from.** The rule reads an annotation called `Vertipaq_RIViolationInvalidRows` on each relationship. Power BI Desktop doesn't write it. A Tabular Editor script does, from a VertiPaq Analyzer (`.vpax`) file or a live connection. The Best Practice Rules page under Links has both scripts. In DAX Studio, **Export Metrics** on the **Advanced** tab makes the `.vpax` file.
- **The count can be old.** It's a copy from the day the script ran. New data can add violations that the rule doesn't know about.
- **No finding isn't proof.** A relationship without the annotation gives no finding, even when others in the model have it.
- **Many-to-many relationships, and relationships between different sources, have no blank row.** There, rows without a match disappear from any visual that groups by the other table, with no (Blank) to warn you. The statistics can miss this, so run the query from step 1.
- **Don't turn on Assume referential integrity to fix this.** In DirectQuery, it makes Power BI use an inner join, so rows without a match drop out of the results without an error. If it's already on for such a relationship with a finding, turn it off until the data is right. In Direct Lake, no rows are lost, but **(Blank)** disappears from slicers while visuals still show it. It hides part of the problem and corrects nothing.
- **In Direct Lake, a slicer can show (Blank) when no key is missing.** A visual that groups a measure by the dimension shows (Blank) only when rows really have no match. SQLBI explains both in [Blank rows and missing keys in Direct Lake](https://www.sqlbi.com/articles/blank-rows-and-missing-keys-in-direct-lake/).
- **Upper and lower case are the same to the model, but not to Power Query.** `ab1` and `AB1` match in a relationship. If you compare keys in Power Query, it can report them as missing, and adding them makes the refresh fail with duplicate values.
- **Inactive relationships count too.** Their blanks appear in measures that use `USERELATIONSHIP`, and can appear in slicers.

## Related rules

- [Relationship columns should be of the same data type](relationship-columns-same-data-type.md)
- [Split date and time](split-date-and-time.md)
- [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md)

## Links

- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Assume referential integrity settings in Power BI Desktop](https://learn.microsoft.com/power-bi/connect-data/desktop-assume-referential-integrity)
- [The blank row in DAX (SQLBI)](https://www.sqlbi.com/articles/blank-row-in-dax/)
- [Best Practice Rules: loading VertiPaq statistics (Microsoft on GitHub)](https://github.com/microsoft/Analysis-Services/tree/master/BestPracticeRules)
