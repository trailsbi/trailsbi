# Ambiguous columns with no description

Another table has a column with this name, and nothing says how the two differ. People and Copilot have to guess which one is meant.

## What it checks

TrailsBI first looks for visible columns that have the same name in two or more tables. Upper and lower case don't matter: `country` and `Country` are the same name. Of those columns, it reports each one whose description is empty or only spaces.

The finding names the column and its table. There is no note. To see which other tables have the name, look for the same column under [Same column name in several tables](ai-duplicate-column-names.md), where the note lists them.

Each column is judged by itself. If `Customer[Country]` has a description and `Store[Country]` doesn't, only `Store[Country]` is reported.

A column doesn't count if:

- the column or its table is hidden in the model
- the column or its table is set to `Hidden` in the AI data schema (`Copilot/schema.json`)
- it's in one of the automatic date tables that Power BI adds

## Why it matters

"Sales by country" can mean the country of the customer or the country of the store. Both give a valid result, with different numbers. The name can't say which is which, so the description is the next place to look.

- **People** see the description when they hover over the column in the **Data** pane, which is where they choose between the two.
- **Copilot** uses descriptions when it writes DAX queries and when it searches for data. Microsoft advises them for telling similar fields apart. It reads only the first 200 characters.

For questions people ask Copilot about the data, don't count on descriptions. Microsoft's FAQ says that only DAX queries and search use them, while another of its pages lists them among what Copilot reads for data questions too. A clear name is safer there.

Nothing is broken: your measures, visuals, refresh and model size aren't affected. The finding matters most for columns people filter and group by, such as country, city, status or category.

## Example

`Customer` and `Store` both have a `Country`.

Before, with two findings:

```tmdl
table Customer

	column 'Customer Name'
		dataType: string
		sourceColumn: CustomerName

	column Country
		dataType: string
		sourceColumn: Country

table Store

	column 'Store Name'
		dataType: string
		sourceColumn: StoreName

	column Country
		dataType: string
		sourceColumn: Country
```

After, with none:

```tmdl
table Customer

	column 'Customer Name'
		dataType: string
		sourceColumn: CustomerName

	/// Country of the customer's billing address. For where the sale took place, use Store[Country].
	column Country
		dataType: string
		sourceColumn: Country

table Store

	column 'Store Name'
		dataType: string
		sourceColumn: StoreName

	/// Country the store is in, so where the sale took place. For the billing address, use Customer[Country].
	column Country
		dataType: string
		sourceColumn: Country
```

The lines that start with `///` are the descriptions. Each one says what the column means and when to use the other one. The columns still share a name, so [Same column name in several tables](ai-duplicate-column-names.md) keeps reporting them.

## How to fix it

First decide whether a description is the right fix:

| The column is | Do this |
| --- | --- |
| A key, or a copy of a column that another table already has | Hide it |
| A different thing with the same name, and you can still rename it | Rename it, for example to `Store Country` |
| A different thing whose name has to stay | Describe it, and the others with that name |

Hiding or renaming also clears the duplicate name, once only one visible column still has it. But either can break something: a rename can break reports, and hiding stops verified answers that use the column. [Same column name in several tables](ai-duplicate-column-names.md) has the steps for both.

Setting a column to hidden in the AI data schema clears the finding too, but it doesn't settle which column is which: people still see both, and so does Copilot when it writes a DAX query.

Adding a description can't break a report:

1. In Power BI Desktop, open **Model view** and select the column in the **Data** pane.
2. In the **Properties** pane, fill in **Description**. Start with what makes this column different. Then name the other column and say when to use it. Stay under 200 characters.
3. Do the same for every other visible column with that name.
4. Save the project and run TrailsBI again. `trailsbi diff` against the earlier version should list only the descriptions as changed.

If you don't know how two columns differ, find out before you write. Compare their values, and look in TrailsBI's Lineage view at the source of each one and at the visuals and measures that use it.

### In TMDL

Put one or more `///` lines directly above `column`, with the same indentation and no blank line in between.

- **In TMDL view:** right-click the table in the **Data** pane, select **Script TMDL to** and a new tab, add the lines, and select **Apply**.
- **In the project's files:** save your work in Desktop first. Edit the table's file in `definition/tables` in the `.SemanticModel` folder, then select **Apply external changes** in Desktop. It discards anything you haven't saved there. Versions before August 2026 need the project closed and opened again.

## When to leave it

- You're about to hide or rename the columns. That clears this finding as well.
- The columns belong to two date tables, and each table's name and description already say which date it is. Describing `Year` and `Month` twice adds little. Clearer names, such as `Ship Year`, help more.
- Only you build reports on the model, and nobody uses Copilot or a data agent with it.

## Good to know

- **The duplicate name is still reported.** A description clears this finding, not the one about the shared name. Hiding or renaming clears both, but only when a single visible column with the name is left: with three `Country` columns, hiding one still leaves two.
- **Any text passes.** The rule doesn't check that the description tells the columns apart. "Customer country" on `Customer[Country]` clears this finding, but another rule reports it because it only repeats the names.
- **Don't paste one text on all of them.** Identical descriptions don't help anyone choose, and three or more objects with the same text give a finding of their own.
- **Names in a description don't update.** If you rename `Store[Country]` later, correct the descriptions that mention it.
- **Only exact names are compared.** `Customer Name` and `CustomerName`, or `Country` and `Nation`, aren't matched, though they may need a description just as much.
- **One gap can show twice.** The same column can also be listed under [Visible objects with no description](objects-with-no-description.md). One description clears both.

## Related rules

- [Same column name in several tables](ai-duplicate-column-names.md)
- [Descriptions that only restate the name](ai-description-restates-name.md)
- [Same description on several objects](ai-duplicate-descriptions.md)
- [Descriptions longer than 200 characters](ai-description-too-long.md)

## Links

- [Use Copilot with semantic models in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-semantic-models)
- [Prepare your data for AI: FAQ](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
