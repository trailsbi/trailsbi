# Do not use floating point data types

A column stores decimal numbers as approximations, so totals and comparisons can be off by a tiny amount. Money and counts have exact types.

## What it checks

Every column whose data type in the model is `double`. Power BI Desktop calls it **Decimal number**. The rule looks at imported columns, calculated columns and columns of calculated tables, hidden or not.

Each finding names one column and its table. It has no note. The rule looks only at the type: it doesn't know what the column holds, or whether any total is wrong today.

The names are easy to mix up:

| Power BI Desktop | TMDL `dataType` | Power Query | Holds |
| --- | --- | --- | --- |
| **Decimal number** | `double` | `type number` | About 15 significant digits, approximate |
| **Fixed decimal number** | `decimal` | `Currency.Type` | Exactly four decimals, up to about 922 trillion |
| **Whole number** | `int64` | `Int64.Type` | Whole numbers, exact |

## Why it matters

**Numbers.** A value such as 0.1 has no exact form in a `double`. The error is tiny, but it shows up in three places:

- **Comparisons.** Two amounts that look the same can differ far behind the decimal point, so `=` returns false and a "difference" column isn't quite zero.
- **Ranking.** Microsoft names `RANKX` as the function where this is easiest to notice: an item can get the wrong rank.
- **Totals.** The result depends on the order the rows are added in. On a large table, the same query can return slightly different totals from one run to the next.

**Speed and size.** The gain is usually small. Whole and fixed decimal numbers are both stored as integers, which the engine calculates with and can compress well. But what mostly decides a column's size is how many different values it has. Changing the type reduces that only if it also rounds values away.

For most reports, a total that is off by a billionth does no harm. Start with money columns, columns used in reconciliations or rankings, and counts that have no decimals at all.

## Example

Before:

```tmdl
table Sales

	column Quantity
		dataType: double
		summarizeBy: sum
		sourceColumn: Quantity

	column 'Unit Price'
		dataType: double
		summarizeBy: none
		sourceColumn: Unit Price

	partition Sales = m
		mode: import
		source =
				let
					Source = Csv.Document(File.Contents("C:\Data\sales.csv"), [Delimiter = ","]),
					Headers = Table.PromoteHeaders(Source),
					Typed = Table.TransformColumnTypes(Headers, {{"Quantity", type number}, {"Unit Price", type number}})
				in
					Typed
```

After:

```tmdl
table Sales

	column Quantity
		dataType: int64
		summarizeBy: sum
		sourceColumn: Quantity

	column 'Unit Price'
		dataType: decimal
		summarizeBy: none
		sourceColumn: Unit Price

	partition Sales = m
		mode: import
		source =
				let
					Source = Csv.Document(File.Contents("C:\Data\sales.csv"), [Delimiter = ","]),
					Headers = Table.PromoteHeaders(Source),
					Typed = Table.TransformColumnTypes(Headers, {{"Quantity", Int64.Type}, {"Unit Price", Currency.Type}})
				in
					Typed
```

`Quantity` is now a whole number and `Unit Price` a fixed decimal, in the query and in the model.

## How to fix it

**This change can round your data and change results.** A fixed decimal keeps four decimals and a whole number keeps none. Measures that multiply or divide the column can change too: see the next section before you publish.

1. Look at the values in the source. If any have more than four decimals that matter, leave the column as it is.
2. In TrailsBI's Lineage view, look up the column to see which measures, relationships and visuals use it.
3. Write down a few totals: the grand total, and one or two small groups.
4. On the **Home** ribbon, select **Transform data** to open Power Query Editor, and select the column.
5. In the **Transform** group, open **Data Type** and choose **Fixed decimal number**, or **Whole number** if it never has decimals. If Power Query asks, replace the current type step instead of adding a second one, so the value is converted once.
6. Select **Close & Apply** and compare the totals with the ones you wrote down.

If the column is in a relationship, change the column at the other end to the same type.

**In a PBIP project**, close Desktop and edit the table's `.tmdl` file under `definition/tables`. Change both places, as in the example: the type in the partition's query and the column's `dataType`. If you change only `dataType`, a refresh can set it back to the type the query returns. Reopen the project and refresh the table. `trailsbi diff` shows what changed between the two versions. It doesn't calculate totals, so still do the comparison.

**For a calculated column**, wrap the formula in `CURRENCY( ... )`, or select the column and set **Data type** on the **Column tools** tab. For a column of a calculated table, use `CURRENCY( ... )` in the table's formula.

**For a Direct Lake table**, there is no Power Query step to change. The column's type comes from the Delta table, so change it where that table is written, then update the model. Test it on a copy first: a type that no longer matches can stop the model from updating.

### Check measures that multiply or divide the column

In DAX, a fixed decimal multiplied or divided by a decimal number gives a fixed decimal. The result is rounded to four decimals at that step, for each row if it's inside `SUMX`:

```dax
Net Sales =
SUMX(
    Sales,
    Sales[Unit Price] * (1 - Sales[Discount Rate]) * Sales[Quantity]
)
```

Take a price of 19.99, a discount of 3.33% and a quantity of 10,000. With `Unit Price` as a decimal number, the row gives 193,243.33. As a fixed decimal, the discounted price is rounded to 19.3243 first, and the row gives 193,243.00.

Decide which one your business uses. To keep full precision in the steps between, convert inside the measure:

```dax
Net Sales =
SUMX(
    Sales,
    CONVERT(Sales[Unit Price], DOUBLE) * (1 - Sales[Discount Rate]) * Sales[Quantity]
)
```

The same goes for averages worked out as an amount divided by a whole number, such as `DIVIDE([Total Sales], [Order Count])`: the result has four decimals. An amount divided by another fixed decimal, such as a margin percentage, keeps its precision.

## When to leave it

- **More than four decimals matter**: exchange rates, coordinates, unit costs of very cheap items, scientific readings, rates and percentages such as 0.03125.
- **Very large numbers.** A fixed decimal ends at about 922 trillion, and that includes totals. A sum that goes past it doesn't give an error, it gives a wrong number.
- **Measured values**, such as temperature or weight, that nobody compares for equality or reconciles to the cent.

If you keep a decimal number, don't compare it with `=` in DAX. Round both sides with `ROUND`, or test that the difference is small.

## Good to know

- The format doesn't change the type. A column shown as currency with two decimals can still be a `double`.
- `DECIMAL` and `NUMERIC` columns from SQL Server arrive as **Decimal number** by default, even when they're declared with two decimals. `MONEY` arrives as **Fixed decimal number**. That's why this rule often lists many columns in one table.
- **Percentage** and **Duration** in Power Query also become **Decimal number** in the model, so the rule lists them. Percentages are usually fine as they are.
- The rule reads the `dataType` written in the file. If a calculated column or a calculated table's column has none, the rule can't see its type and doesn't list it.
- Measures aren't checked. A measure can return a decimal number even when every column it uses is exact.

## Related rules

- [Relationship columns should be of the same data type](relationship-columns-same-data-type.md)
- [Relationship columns should be of integer data type](relationship-columns-should-be-of-integer-data-type.md)
- [Whole numbers should be formatted with thousands separators and no decimals](integer-formatting.md)

## Links

- [Data types in Power BI](https://learn.microsoft.com/power-bi/connect-data/desktop-data-types)
- [Data types in Power Query](https://learn.microsoft.com/power-query/data-types)
- [Choosing Numeric Data Types in DAX (SQLBI)](https://www.sqlbi.com/articles/choosing-numeric-data-types-in-dax/)
- [Rounding errors with different data types in DAX (SQLBI)](https://www.sqlbi.com/articles/rounding-errors-with-different-data-types-in-dax/)
