# Dimension tables with no default label column

The table doesn't say which column names its rows, so Copilot has to guess what to show for a question like "sales by customer".

## What it checks

A table is listed when all of these are true:

- A relationship ends at it (`toColumn`) and that end is the "one" side. In a many-to-one relationship from `Sales` to `Customer`, that is `Customer`. TrailsBI treats such a table as a dimension.
- None of its columns has the property `isDefaultLabel`. Power BI Desktop calls this setting **Row label**.
- The table isn't hidden in the model, and isn't set to **Hidden** in the AI data schema (`Copilot/schema.json`).
- It isn't a marked date table, or one of the automatic date tables Power BI adds.

The finding names the table and has no note. Inactive relationships count too.

## Why it matters

The row label is the column a person would use to say which row they mean: the customer's name, not the key or the city. Without it, "show customers by age" leaves Copilot to pick a column.

In a test published in 2024, Copilot labelled customers by first name until the row label was set, and by the right name column afterwards. The same test showed the limit of the setting. Two customers had the same name, and their ages were added together until the table also had a key column.

The effect is small. The totals of your measures don't change, and neither do refresh or model size. If nobody asks AI questions about this model, you gain little.

## Example

`Sales` is related to `Customer`, and two customers are called Sam Lee:

| CustomerKey | Customer Name | City |
|---|---|---|
| 101 | Sam Lee | Leeds |
| 102 | Sam Lee | Dubai |
| 103 | Ana Ruiz | Madrid |

Before:

```tmdl
table Customer

	column CustomerKey
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: CustomerKey

	column 'Customer Name'
		dataType: string
		summarizeBy: none
		sourceColumn: CustomerName

	column City
		dataType: string
		summarizeBy: none
		sourceColumn: City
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

	column 'Customer Name'
		dataType: string
		isDefaultLabel
		summarizeBy: none
		sourceColumn: CustomerName

	column City
		dataType: string
		summarizeBy: none
		sourceColumn: City
```

Two lines are new. `isDefaultLabel` says that `Customer Name` names the row, and clears the finding. `isKey` keeps the two people called Sam Lee apart.

## How to fix it

**This can change visuals you already have.** When a table has both a row label and a key column, a visual that shows the label column also groups by the key. Sam Lee, one row today, becomes two. That is usually what you want for people, but check it before you publish. It can happen as soon as you set the row label, if the table already has a key.

1. Choose the column. It should be text that people recognise and use in questions, visible, and as close to unique as the table allows: `Customer Name`, `Product Name`, `Store`.
2. In TrailsBI's Lineage view, look up that column and note the visuals that show it.
3. In Power BI Desktop, open **Model view** and select the table, not a column.
4. In the **Properties** pane, set **Row label** to the column.
5. If two rows can have the same label, set **Key column** to the column that identifies each row. That column can't have duplicate or blank values: a refresh that loads them fails. Read [Mark primary keys](mark-primary-keys.md) first: it lists what else a key changes.
6. Go through the visuals from step 2. Compare the number of rows with before.
7. If you use Copilot, close and reopen its pane and ask a question that names the table, such as "show sales by customer". The answer should use the label column.
8. Save and run TrailsBI again. The finding is gone. `trailsbi diff` against the earlier version should list "is default label" on that column, the key if you set one, and nothing else.

In a PBIP project, you can add `isDefaultLabel` to the column in `definition/tables/<table>.tmdl` instead, as in the example. Set it on one column per table. Save your work in Desktop before you edit the file, then select **Apply external changes** in Desktop. It discards anything you haven't saved there. Versions before August 2026 need the project closed and opened again.

## When to leave it

- **No column names the row.** A table of order headers or of flag combinations is on the one side of a relationship, but may have nothing a person would call its name. Don't label it with a column that misleads.
- **The table has a key, and a report depends on equal names being shown as one row.**
- **Nobody uses Copilot with this model.**
- **It's a calendar that isn't marked as a date table.** Mark it instead of giving it a row label. That clears this finding too, but it can change time intelligence results, so first read [Date/calendar tables should be marked as a date table](date-calendar-tables-should-be-marked-as-a-date-table.md).

## Good to know

- **The names differ.** It's **Row label** in Desktop, `isDefaultLabel` in TMDL, and Default Label in Tabular Editor and older Microsoft documents.
- **Sources disagree on how much it does today.** Microsoft documents the row label for Q&A, which goes away in February 2027, and its guide to preparing a model for Copilot doesn't mention it. Tabular Editor's documentation says no current tool uses it, yet a published visual query groups by the key when it shows the row label. The Copilot test above is from 2024. Try it on your own model, as in step 7.
- **TrailsBI doesn't judge the choice.** A label on the key or on `City` clears the finding as well, but helps nobody.
- **Hiding only the columns isn't enough.** A table is skipped when the table itself is hidden, in the model or the AI data schema. If only its columns are hidden, it's still listed.
- **Some tables are never listed**: those with no relationship, and those only on a "many" side, including many-to-many. A row label can still be useful there. In a one-to-one relationship, only the table at the `toColumn` end is checked.

## Related rules

- [Mark primary keys](mark-primary-keys.md)
- [Visible key and ID columns](ai-visible-keys.md)
- [Technical names on visible objects](ai-technical-names.md)
- [Visible tables with no description](ai-table-no-description.md)

## Links

- [Tuning Power BI Copilot with row labels and key columns (Chris Webb)](https://blog.crossjoin.co.uk/2024/08/25/tuning-power-bi-copilot-with-row-labels-and-key-columns/)
- [Intro to Q&A tooling: set a row label](https://learn.microsoft.com/power-bi/natural-language/q-and-a-tooling-intro)
- [Row label and key column in a visual's query (Qiita, in Japanese)](https://qiita.com/PowerBIxyz/items/6156fc614f83bef4dcb9)
- [Column properties (Tabular Editor)](https://docs.tabulareditor.com/en/references/object-properties/columns.html)
