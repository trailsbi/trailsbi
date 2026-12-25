# Column references should be fully qualified

A formula uses a column without naming its table. It looks like a measure, and it can break or change when the model does.

## What it checks

Measures and calculation items that contain a name in brackets with no table in front, where:

- a column in the model has that name, and
- no measure has it, and
- the formula doesn't make a column with that name itself.

The finding names the measure or calculation item, and its table. The note lists the names to fix, such as `[Net Price], [Quantity]`. Upper and lower case don't matter, and comments and text in double quotes are never taken for a reference. Calculated columns, calculated tables and role filters (row-level security) aren't checked. A role filter belongs to one table, so in `[Region] = "West"` the column can only come from that table.

## Why it matters

The formula works today, and adding the table name doesn't make it faster or change its result. This is about what happens later, and who reads it.

**It can break.** A column name only has to be unique within its table, so DAX has to work out which table you mean. In a measure, that can depend on the row context, such as the table `SUMX` goes through, or on the measure's home table. Move a measure with `SUM([Quantity])` to another home table and it can stop working.

**It can change.** Power BI doesn't let you create a measure with the name of an existing column. It does let you add a column with the name of a measure in another table. After that, one bare name can mean two things, and which one you get depends on where it's used. With the table name in front, a column reference isn't open to that.

**It's harder to read.** By convention `Sales[Quantity]` is a column and `[Total Sales]` is a measure. The difference matters inside `SUMX` or `FILTER`: a measure there is calculated again for each row, with that row as a filter. A column is only read.

TrailsBI lists this as an error because Microsoft's Best Practice Analyzer rules do. It isn't a sign that your numbers are wrong.

## Example

Before:

```tmdl
table Sales

	measure 'Total Sales' = SUMX(Sales, [Quantity] * [Net Price])

	measure 'Sales per Unit' = DIVIDE([Total Sales], SUM([Quantity]))
```

After:

```tmdl
table Sales

	measure 'Total Sales' = SUMX(Sales, Sales[Quantity] * Sales[Net Price])

	measure 'Sales per Unit' = DIVIDE([Total Sales], SUM(Sales[Quantity]))
```

The columns now have their table. `[Total Sales]` stays as it was, because it's a measure. The results are the same.

## How to fix it

**Pick the table the formula already uses.** Several tables can have a column with the same name, and the wrong one gives an error or a different number. Look for the table in the function around the reference: in `SUMX(Sales, [Quantity])` it's `Sales`. In a plain `SUM([Quantity])` it's the measure's home table. If that table has no such column, look at the next function out.

Leave other names in brackets as they are, unless you know they are columns of the model. They can be measures, or columns the formula makes itself. See [Good to know](#good-to-know).

### Measures

1. In **DAX query view**, right-click the measure in the **Data** pane and select **Quick queries** > **Define and evaluate**. To do many at once, use **Define all measures in this table** on the table instead.
2. Put the table in front of each name in the note: `Sales[Quantity]`. Use single quotes if the table name has spaces or special characters, or is a reserved word: `'Order Lines'[Quantity]`.
3. Select **Run** and check that the result is the same as before.
4. Select **Update model: Overwrite measure** above the formula, or **Update model with changes** for all of them.

### Calculation items

Select the item in **Model view** and edit it in the formula bar.

### In the files

In a PBIP project, measures and calculation items are in the `.tmdl` files in `definition/tables`. Save in Desktop before you edit them. Desktop notices the change and asks you to apply it.

Tabular Editor 3 suggests the same fix in its DAX editor: put the cursor on the reference, press **Ctrl+.** and choose the action that adds the table name.

### Check it

Compare the version before with the version after using `trailsbi diff`. For a bare name it takes the column in the formula's own table (the measure's home table). If there's none, it takes the only column in the model with that name.

- **The name is in one table only.** Adding the right table shows as **No changes**. If the formula is listed as rewritten, you picked another column or changed something else.
- **Several tables have the name.** Check these yourself, because `trailsbi diff` doesn't follow which table `SUMX` or `FILTER` goes through. In a measure in `Sales`, changing `SUMX(Product, [ProductKey])` to `Product[ProductKey]` is right but can be listed as rewritten, and changing it to `Sales[ProductKey]` is wrong but shows no change. Compare the results in **DAX query view**.

## When to leave it

- **The column comes from a user-defined function.** In `SUMX(RegionTotals(), [Amount])`, `[Amount]` can be a column that your function `RegionTotals` makes. It then has no table to put in front. The rule reads only the formula, not the function, so it reports the name if a column in your model has it too.

## Good to know

- Columns that the formula makes aren't reported, and you shouldn't put a table in front of them. Here `[Amount]` is the column `ADDCOLUMNS` just added, not `Sales[Amount]`:

  ```dax
  SUMX(
      ADDCOLUMNS(VALUES(Sales[Region]), "Amount", [Total Sales]),
      [Amount]
  )
  ```

  You can name such a column `"@Amount"` and use `[@Amount]`: the `@` tells readers it's temporary.
- The same goes for `[Date]` in a formula with `CALENDAR` or `CALENDARAUTO`, for `[Value]` with `GENERATESERIES` or a list like `{1, 2, 3}`, and for the parts of a date hierarchy, as in `Sales[Order Date].[Year]`.
- The rule recognizes a name the formula makes by finding it in quotes, in a formula with a function that names columns, such as `ADDCOLUMNS`. So it misses a real column whose name is also a text in such a formula: with `"Color"` anywhere in it, a bare `[Color]` isn't reported. It also misses a name that a measure has too. When you fix a formula, read all of it.
- It doesn't check user-defined functions or dynamic format strings.
- Calculated columns can have the same problem: `[Quantity] * 2` means the current row of the same table. They aren't reported, but the same way of writing is worth using there.
- Some functions, such as `VALUES`, `ALL` and the time intelligence functions, need the table name anyway.

## Related rules

- [Measure references should be unqualified](dax-measures-unqualified.md)
- [Filter column values with proper syntax](filter-column-values.md)

## Links

- [Column and measure references in DAX](https://learn.microsoft.com/dax/best-practices/dax-column-measure-references)
- [DAX syntax](https://learn.microsoft.com/dax/dax-syntax-reference)
- [Duplicated names in DAX (SQLBI)](https://www.sqlbi.com/articles/duplicated-names-in-dax/)
