# Relationship columns should be of integer data type

A relationship uses a column that isn't a whole number or a date. Often that's fine, but long text keys can make a large model bigger than it needs to be.

## What it checks

Every column on either side of a relationship whose data type in the model is neither Whole number (`int64`) nor a date or time (`dateTime`). Inactive relationships count too.

Each finding names one column, so a relationship between two text columns gives two findings. A column in several relationships is listed once. The note is the column's type, as the model's files name it:

| Note | In Power BI Desktop | What to do |
| --- | --- | --- |
| `string` | Text | Worth a look if the table is large or the values are long |
| `double` | Decimal number | Change it if the keys are whole numbers |
| `decimal` | Fixed decimal number | Change it if the keys are whole numbers |
| `boolean` | True/false | Usually leave it |

## Why it matters

For most models this is minor. Your numbers aren't wrong because a key is text.

- **Size, in import models.** Power BI stores each different value of a column once, in a dictionary, and the rows hold a reference to it. Long codes or GUIDs with millions of different values make a big dictionary, in both tables. Whole numbers take less space. With a few hundred short codes, you won't notice the difference.
- **Speed, in import models.** Don't expect much. Relationship columns are stored through a dictionary whatever their type, so the number of different values matters more than the type.
- **DirectQuery.** The source does the join. GUID columns are the case to fix: Power BI has no GUID type, so it adds a conversion to the join, which is often slow.
- **Decimal number keys.** These values are approximate. Two keys that look the same can differ slightly, and then they don't match.

## Example

`Sales` and `Customer` are joined on a code such as `C-10042`. Every code is `C-` and a number.

Before, with two findings:

```tmdl
table Sales

	column 'Customer Code'
		dataType: string
		summarizeBy: none
		sourceColumn: CustomerCode

table Customer

	column 'Customer Code'
		dataType: string
		summarizeBy: none
		sourceColumn: CustomerCode

relationship Sales_Customer
	fromColumn: Sales.'Customer Code'
	toColumn: Customer.'Customer Code'
```

After, with none:

```tmdl
table Sales

	column 'Customer Key'
		dataType: int64
		isHidden
		formatString: 0
		summarizeBy: none
		sourceColumn: CustomerKey

table Customer

	column 'Customer Key'
		dataType: int64
		isHidden
		formatString: 0
		summarizeBy: none
		sourceColumn: CustomerKey

	column 'Customer Code'
		dataType: string
		summarizeBy: none
		sourceColumn: CustomerCode

relationship Sales_Customer
	fromColumn: Sales.'Customer Key'
	toColumn: Customer.'Customer Key'
```

The relationship now uses the number. The code stays in `Customer`, where reports can show it, and is gone from the large `Sales` table. Both queries make the key with the same step:

```powerquery
#"Added Customer Key" = Table.AddColumn(
    Source,
    "CustomerKey",
    each Int64.From(Text.AfterDelimiter([CustomerCode], "-")),
    Int64.Type
)
```

## How to fix it

First decide whether it's worth it: see "When to leave it". Then choose where the number comes from:

- **The source already has a whole number key**: load that column in both tables. This is the best option, and in DirectQuery the one to aim for.
- **The text is a number, or a fixed prefix and a number**: make the number in Power Query, as in the example.
- **Neither**: have a whole number key added in the source or data warehouse. You can also make one in Power Query: add an index column to the dimension's query, then merge that query into the fact table's query to bring the index over. The merge can slow the refresh of a large table.

Add the new key beside the old one. Changing the type of the old column in place can break measures, role filters and report filters that compare it with text.

1. Check that the numbers will be as unique as the text. `C-0042` and `C-42` both become `42`. If the one side gets duplicates, the relationship can't be many-to-one, and duplicates that appear later make the refresh fail.
2. Select **Transform data**. In both queries, add the key column and set its type to **Whole Number**.
3. On the **View** tab, turn on **Column quality**, and in the lower-left corner switch to **Column profiling based on entire data set**. Fix any errors and unexpected empty values in the new columns. Those rows would have no key.
4. Select **Close & Apply**.
5. In **DAX query view**, list the keys in `Sales` that have no customer:

   ```dax
   EVALUATE
   EXCEPT(
       DISTINCT(Sales[Customer Key]),
       DISTINCT(Customer[Customer Key])
   )
   ```

   Run it with the old columns too. Both should return the same number of rows, ideally none.
6. **From here on, reports are affected.** In **Model view**, note the relationship's cardinality, cross filter direction, and whether it's active. Double-click its line, choose the new column in both tables, check that those settings are as before, and save.
7. Update DAX that names the old columns in `USERELATIONSHIP` or `CROSSFILTER`. These functions need the columns of an existing relationship, so they give an error otherwise.
8. Hide the new key columns, and set **Summarization** to **Don't summarize** on the **Column tools** tab.
9. Compare a few totals by customer with what they were before.
10. Open TrailsBI's Lineage view and see what still uses the old column in the fact table. Point those visuals and measures to the code in the dimension, then remove the old column from the fact table's query. The size only goes down after this step. **Removing it while something uses it breaks that visual or measure.**
11. Run `trailsbi diff` on the old and new versions of the project to see everything that changed.

For a `double` or `decimal` column that holds only whole numbers, you don't need a new column. Change the type to **Whole Number** on each side that isn't one yet, then check the relationship as in steps 5, 6 and 9. If some keys have decimals, find out why first, because the conversion rounds them.

In a PBIP project you can make the same changes in the `.tmdl` files: the columns and the Power Query code in `definition/tables`, and `fromColumn` and `toColumn` in `definition/relationships.tmdl`. Save your work in Desktop first, because loading the files discards unsaved changes there. Then select **Apply external changes** in Desktop (August 2026 release or later), or close and reopen the project, and refresh.

For **Direct Lake**, add the key to the Delta tables, because the model takes its columns from there.

## When to leave it

- **Short codes with few different values**, such as country or currency codes. The gain is too small to notice.
- **Small tables.** A new key adds a step to maintain and saves almost nothing.
- **Codes with no number in them**, when the only way to get one is a slow merge at every refresh and the model's size isn't a problem.

## Good to know

- **Date columns aren't listed.** A relationship between a Date column and your date table is a good design. SQLBI's tests found almost the same size as with a whole number, and dates make calculations such as days between order and delivery easier. You don't need to change dates to numbers like `20270315`.
- **Dates stored as text are listed.** Change them to **Date** or **Whole Number**, the same type on both sides. Either one clears the finding.
- **It doesn't look at size.** The model's files don't hold row counts or the number of different values, so a table of 10 rows is listed like one of 10 million.
- **A column with no `dataType` in its file is skipped.** This can happen with calculated columns.
- **Make both sides match.** If you change only one side, the relationship joins text to a number and nothing matches. That's much worse than two text columns.
- **An index column isn't a permanent key.** It numbers the rows in the order they load, so a new customer can shift the numbers. That's fine when both tables reload fully each time. With incremental refresh, older rows in the fact table keep the old numbers and can end up with the wrong customer. Use a key stored in the source there.
- **Merges are case sensitive, relationships aren't.** Power Query sees `ab1` and `AB1` as different, while the model treats them as equal. Make the case the same before you merge on a text key, or some rows lose their match.
- **Very large numbers.** A Whole number holds up to 19 digits, but visuals show only up to 9,007,199,254,740,991 exactly. Keep longer codes as text if people need to read them.

## Related rules

- [Relationship columns should be of the same data type](relationship-columns-same-data-type.md)
- [Do not use floating point data types](avoid-floating-point-data-types.md)
- [Reduce usage of long-length columns with high cardinality](reduce-usage-of-long-length-columns-with-high-cardinality.md)
- [Hide foreign keys](hide-foreign-keys.md)

## Links

- [Data reduction techniques for Import modeling](https://learn.microsoft.com/power-bi/guidance/import-modeling-data-reduction)
- [DirectQuery model guidance in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/directquery-model-guidance)
- [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Choosing between Date or Integer to represent dates in Power BI and Tabular](https://www.sqlbi.com/articles/choosing-between-date-or-integer-to-represent-dates-in-power-bi-and-tabular/)
