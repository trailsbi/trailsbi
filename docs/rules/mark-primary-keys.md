# Mark primary keys

A column on the one side of a relationship isn't marked as its table's key. Totals stay the same; Copilot and some tools miss which column identifies a row.

## What it checks

A column is listed when all of these are true:

- A relationship ends at it (`toColumn`) and that end is the "one" side. In a many-to-one relationship from `Sales` to `Customer`, that is the column in `Customer`.
- It doesn't have the property `isKey`.
- Its table doesn't have the data category `Time`, which a marked date table has.

The finding names the column and its table, and has no note. Hidden columns, hidden tables and inactive relationships count too. The end of a many-to-many relationship doesn't.

## Why it matters

Usually not much. `isKey` is a label that says "this column identifies each row". The relationship works without it, and your measures' totals don't depend on it. It can change how some visuals group rows, as described under "How to fix it". The rule is informational and doesn't lower the model's score.

The label helps in a few places:

- **Copilot.** Two customers can have the same name. In a published test, Copilot added them together as one person until the table had a key column and a row label. With both set, its chart showed two customers.
- **Dragging a whole table onto the report canvas.** The key column and the row label affect what Power BI makes of it.
- **Columns set to keep unique rows.** `keepUniqueRows` on a name column makes Power BI group by the key as well, so it needs a key.
- **People and tools** that read the model can see what identifies a row without checking the data.

## Example

`Sales` is related to `Customer`:

```tmdl
relationship Sales_Customer
	fromColumn: Sales.CustomerKey
	toColumn: Customer.CustomerKey
```

Before:

```tmdl
table Customer

	column CustomerKey
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: CustomerKey

	column Name
		dataType: string
		summarizeBy: none
		sourceColumn: Name
```

After:

```tmdl
table Customer

	column CustomerKey
		dataType: int64
		isHidden
		isKey
		summarizeBy: none
		sourceColumn: CustomerKey

	column Name
		dataType: string
		summarizeBy: none
		sourceColumn: Name
```

One line is new: `isKey` on `CustomerKey`. The relationship and the data stay the same.

## How to fix it

First check four things, because the change can alter how a report looks or stop a refresh:

- **Does the table have a row label, or a column with `keepUniqueRows`?** Visuals that show that column can then group by the key. Two customers called Sam Lee, shown as one row today, can become two rows.
- **Does the column use Sort by column?** Power BI ignores that setting on a key column and uses the default order.
- **Does the column have a blank value?** Power BI's refresh error for blanks and duplicates names primary key columns as well as the one side of a relationship. Look at the column in **Table view**, and fix a blank in Power Query or the source first.
- **Is it a featured table in Excel?** Changing its key column can affect cells that people have linked to its rows.

Then, in Power BI Desktop:

1. Open **Model view** and select the table, not the column.
2. In the **Properties** pane, set **Key column** to the column in the finding. If another column is already selected there, read "When to leave it" first: a table has one key.
3. Look at the visuals that use the table's row label or name columns, and compare the number of rows with before.
4. Refresh the table, to see that its data is accepted.
5. Save, and run TrailsBI again. The finding is gone. `trailsbi diff` against the earlier version should show "is key none to yes" on this column and nothing else you didn't change. It also says that no visual is touched: it doesn't see the regrouping described above, so do step 3 by eye. TrailsBI's Lineage view shows which visuals use the table's columns.

**If the table is your calendar**, the key should be its date column, not a number such as `DateKey`. Mark it as a date table instead of setting the key yourself. That clears this finding too, even when the relationship uses `DateKey`. It can change time intelligence results, so read [Date/calendar tables should be marked as a date table](date-calendar-tables-should-be-marked-as-a-date-table.md) first.

In a PBIP project, or when **Properties** doesn't show **Key column** for the table, you can add `isKey` to the column in `definition/tables/<table>.tmdl`, as in the example. Take it off any other column of that table. Save your work in Desktop before you edit the file, then select **Apply external changes** in Desktop. It discards anything you haven't saved there. Versions before August 2026 need the project closed and opened again.

## When to leave it

- **The table already has another key.** If `Sales` reaches `Customer` by `CustomerKey` and another table reaches it by `CustomerCode`, both columns are listed, but only one can be the key. Mark the one that identifies the row, and leave the other finding.
- **It's a calendar used only with calendar-based time intelligence.** Power BI doesn't need the date table mark then, and this finding can stay.
- **The column needs its Sort by column setting**, or a report depends on people with the same name being shown together.
- **Nobody uses Copilot with the model** and no column keeps unique rows. Then marking the key is tidy, with little to gain.

## Good to know

- **It doesn't make values unique.** The one side of the relationship already requires that: a refresh that brings duplicates into the column fails. Marking the key doesn't repair such data, and the requirement stays on the column if you remove the relationship later.
- **It isn't a speed setting.** For DirectQuery, the setting that can speed up joins is **Assume referential integrity** on the relationship.
- **It doesn't hide the column.** Hiding a key from report authors is a separate choice.
- **Only relationships count.** A table with no relationship, or with only many-to-many ones, is never listed, even if it has an obvious key.
- **One-to-one relationships** are checked only at the `toColumn` end.

## Related rules

- [Date/calendar tables should be marked as a date table](date-calendar-tables-should-be-marked-as-a-date-table.md)
- [Hide foreign keys](hide-foreign-keys.md)
- [Visible key and ID columns](ai-visible-keys.md)

## Links

- [Tuning Power BI Copilot with row labels and key columns (Chris Webb)](https://blog.crossjoin.co.uk/2024/08/25/tuning-power-bi-copilot-with-row-labels-and-key-columns/)
- [Understanding Group By Columns in Power BI (SQLBI)](https://www.sqlbi.com/articles/understanding-group-by-columns-in-power-bi/)
- [Sort one column by another column in Power BI](https://learn.microsoft.com/power-bi/create-reports/desktop-sort-by-column)
- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
