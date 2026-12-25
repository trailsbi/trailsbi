# Measure references should be unqualified

A formula puts a table name in front of a measure. The numbers are right, but it reads like a column and can break if the measure moves to another table.

## What it checks

Measures, calculated columns and calculation items whose DAX refers to a measure with a table name in front of it, such as `Sales[Total Sales]` or `'Sales'[Total Sales]` instead of `[Total Sales]`.

The finding names the object that contains the references. Its note lists them as the formula writes them, such as `Sales[Total Cost], Sales[Total Sales]`. Upper and lower case don't matter, and comments and text in double quotes don't count.

## Why it matters

This is about readable, sturdy formulas. It doesn't change the result or the speed, so fix findings that show wrong numbers first.

- **You can tell measures from columns.** If columns always have a table name and measures never do, `[Total Sales]` is a measure at a glance. That matters inside `SUMX`, `FILTER` or a calculated column, where a measure turns the current row into a filter (context transition). That can change the result and take time.
- **Moving a measure doesn't break formulas.** A measure's name is unique in the whole model. Its home table only decides where it's listed. Microsoft warns that if you change the home table, formulas that name the old table break and need editing. You run into this when you gather measures into one measures table.

## Example

Before:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	measure 'Total Cost' = SUM(Sales[Cost])

	measure 'Margin %' = DIVIDE(Sales[Total Sales] - Sales[Total Cost], Sales[Total Sales])
```

After:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	measure 'Total Cost' = SUM(Sales[Cost])

	measure 'Margin %' = DIVIDE([Total Sales] - [Total Cost], [Total Sales])
```

Only `Margin %` had a finding, with the note `Sales[Total Cost], Sales[Total Sales]`. `Sales[Amount]` and `Sales[Cost]` are columns, so they keep their table name.

## How to fix it

**First check that no column in another table has the same name as the measure.** If one does, `[Margin]` can mean the column instead, and the numbers can change without an error. Search for the name in **Table view**, where columns hidden from reports still show, greyed out. If you find such a column, see [When to leave it](#when-to-leave-it).

### One formula

1. Select the measure or calculated column in the **Data** pane. For a calculation item, open **Model view** and select it there.
2. In the formula bar, delete the table name in front of each measure in the note. Keep it in front of columns.
3. Confirm the formula, and check that a visual that uses it shows the same numbers as before.

### Many measures at once

1. Open **TMDL view** and drag the measures, or the whole table, from the **Data** pane into the editor.
2. Press Ctrl+F and open the replace box. Replace `Sales[Total Sales]` with `[Total Sales]`, and do the same for `'Sales'[Total Sales]`. Search for the full reference: replacing every `Sales[` would strip your columns too.
3. Select **Preview** and read the changes, then select **Apply**. If you changed a calculated column, refresh the table.

You can also do this in **DAX query view**, with **Quick queries** > **Define all measures in this table** and then **Update model with changes**. Be careful with replacing everything there: the line `MEASURE Sales[Total Sales] = ...` that defines a measure needs its table name.

In a PBIP project you can edit the `.tmdl` files under `definition/tables` instead. Save your work in Desktop first. When you have saved the files, Desktop notices the change and offers to apply it, or you can open the project again. Refresh the table if you changed a calculated column.

### Check the result

`trailsbi diff` compares the two versions of the project: only the formulas you edited should have changed. TrailsBI's Lineage view shows which visuals and measures use them. Neither calculates the numbers, so compare a few values yourself. The measures keep their names and home tables, so visuals still find them.

## When to leave it

- **A column in another table has the measure's name.** Say `Customers` has a measure `Margin`, and `Countries` gets a column `Margin`. In `SUMX(Countries, [Margin])`, `[Margin]` is now the column. `Customers[Margin]` still gets the measure. A measure stored in `Countries` can pick up the column even without `SUMX`. Keep the table name until you have renamed the column or the measure, then remove it.
- **The measures come from a generator.** Quick measures and other tools often write the table name on purpose, to avoid that name conflict. If a tool writes the formulas again each time, your edit will be lost.

## Good to know

- The rule doesn't check that the table name is right. `Budget[Total Sales]` is reported too when the measure is in `Sales`. That can be what a formula looks like after the measure moved, and removing the table name repairs it.
- It doesn't check row-level security filters, calculated tables, user-defined functions or dynamic format strings. Before you move a measure, search those for its name as well.

## Related rules

- [Column references should be fully qualified](dax-columns-fully-qualified.md)
- [Measures should not be direct references of other measures](measures-should-not-be-direct-references-of-other-measures.md)

## Links

- [Column and measure references in DAX](https://learn.microsoft.com/dax/best-practices/dax-column-measure-references)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [DAX query view](https://learn.microsoft.com/power-bi/transform-model/dax-query-view)
- [Duplicated names in DAX (SQLBI)](https://www.sqlbi.com/articles/duplicated-names-in-dax/)
