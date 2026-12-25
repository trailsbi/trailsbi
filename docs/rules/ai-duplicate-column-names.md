# Same column name in several tables

Two or more visible columns have the same name, such as Country in Customer and in Store. Copilot can pick the wrong one, and the answer still looks right.

## What it checks

TrailsBI compares the names of all visible columns in the model, across tables. When two or more tables have a column with the same name, each of those columns is a finding. Upper and lower case don't matter: `country` and `Country` are the same name.

The finding names the column and its table. The note lists the other tables, for example **also in Store**. Two tables that share one name give two findings, one for each side.

A column doesn't count if:

- the column or its table is hidden in the model
- the column or its table is set to `Hidden` in the AI data schema (`Copilot/schema.json`)
- it's in one of the automatic date tables that Power BI adds

Only names are compared. The rule doesn't look at the data, the relationships or the descriptions.

## Why it matters

Ask "How many units did we sell in Australia?" and Copilot has to choose between the customer's country and the store's country. Both work, and they give different numbers. Nothing in the answer says that the other one was meant. Microsoft's own documentation shows this happening with two `Country` columns.

People have the same problem. A slicer or a column header that says "Country" doesn't tell the reader whose country it is, and a report author has to check the table each time.

Your existing measures, visuals, refresh and model size aren't affected. A formula that writes `Customer[Country]` always gets that column. If nobody asks AI questions about this model, this is only about clear labels.

Start with columns people filter and group by: country, city, name, status, category, year.

## Example

`Customer` and `Store` both have a `Country`. The key that joins `Sales` to `Customer` is visible in both tables.

Before, with four findings:

```tmdl
table Customer

	column 'Customer Key'
		dataType: int64
		summarizeBy: none
		sourceColumn: CustomerKey

	column Country
		dataType: string
		summarizeBy: none
		sourceColumn: Country

table Store

	column Country
		dataType: string
		summarizeBy: none
		sourceColumn: Country

table Sales

	column 'Customer Key'
		dataType: int64
		summarizeBy: none
		sourceColumn: CustomerKey
```

After, with none:

```tmdl
table Customer

	column 'Customer Key'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: CustomerKey

	column 'Customer Country'
		dataType: string
		summarizeBy: none
		sourceColumn: Country

table Store

	column 'Store Country'
		dataType: string
		summarizeBy: none
		sourceColumn: Country

table Sales

	column 'Customer Key'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: CustomerKey
```

The countries now say whose they are. The keys keep their shared name and are hidden, because nobody asks about them. `sourceColumn` stays the same, so the query doesn't change.

## How to fix it

First decide what each column needs:

| The column is | Do this |
| --- | --- |
| A key that joins two tables | Hide it in both. Keep the name |
| A copy of something another table already has, such as `Category` in both `Sales` and `Product` | Hide the copy, usually the one in the fact table |
| A different thing with the same name | Rename it so the name is clear without its table |
| In a second date table, such as `Ship Date` | Rename its columns: `Ship Year`, `Ship Month` |

Before you change anything, open TrailsBI's Lineage view to see what uses the column.

### Hide a column

Visuals and measures that use a hidden column keep working. A verified answer that uses it doesn't, so check those first.

1. In the **Data** pane, right-click the column and select **Hide in report view**. For several columns at once, select them in **Model view** and turn on **Is hidden** in the **Properties** pane.
2. Save, then run TrailsBI again.

In TMDL, add `isHidden` under the column.

If report authors still need the column, leave it out of the AI data schema instead: **Prep data for AI** on the **Home** ribbon, then **Simplify data schema**. Clear the column, select **Apply** and save. This also clears the finding. It can stop a verified answer that has the column as a filter, so check those here too. Copilot still sees the column when it creates a report page or writes a DAX query, because those use the whole model.

### Rename a column

**Renaming can break reports.** Reports in other files that use this model keep looking for the old name. List them first, and plan the change with the people who own them.

1. In the **Data** pane, right-click the column and select **Rename**. Use a name people would say, such as `Customer Country`.
2. Check the measures and visuals that use it. Desktop normally updates the formulas in the model and the visuals in the open report. Headers and titles that came from the field name now show the new one.
3. If other queries build on this table's query, check them in Power Query Editor. A rename in Desktop can add a rename step to the query, and a later step that expects the old name then fails.
4. If the model has verified answers that use the column, test them. Only trigger phrases and filters can be edited, so if one no longer works, delete it and create it again from the visual. In the AI instructions, replace the old name.
5. Refresh and publish. Then open the other reports connected to the model and replace the field where a visual is broken.

To rename many columns of one table, use **TMDL view**: drag the table into the editor, change the names after `column`, leave `sourceColumn` alone, and select **Preview**, then **Apply**. Microsoft warns that this can break visuals that use the field, also in the open report.

You can also edit the `.tmdl` files of a PBIP project. Neither TMDL route changes the visuals for you. In the files you also have to correct every other reference: formulas, relationships, sort columns, hierarchy levels, role filters, perspectives, translations and `Copilot/schema.json`. Save your work in Desktop first, edit the files, then select **Apply external changes** in Desktop. It discards anything you haven't saved there. Versions before August 2026 need the project closed and opened again.

### Check the result

Run `trailsbi diff` on the versions before and after. It should show only the renames and hidden columns you meant to make. Then open the Copilot pane, choose **Answer data question** in the skill picker, and ask a question that used to be unclear, once for each column. Check which field it used.

## When to leave it

- Nobody uses Copilot or a data agent with this model, and many reports outside your control use the names.
- The columns hold the same thing and must both stay visible, for example because each table is used on its own. A different name would suggest a difference that isn't there.

If you keep a shared name, give each column a description that tells them apart, with the difference in the first 200 characters. For example: "Country where the store is. For the customer's address, use Customer[Country]." You can also state the default in the AI instructions: "Country means the store's country unless the question mentions customers." Instructions guide Copilot but aren't enforced.

## Good to know

- **A description doesn't clear this finding.** It clears a different one, [Ambiguous columns with no description](ai-ambiguous-no-description.md). Descriptions also help less than a clear name: Microsoft's FAQ lists them as used for search and DAX queries, not for questions about the model.
- **Shared names for keys are fine.** The same name on both sides of a relationship makes it easy to see what joins to what. The problem is only that the keys are visible.
- **Hide or rename until one is left.** With three visible `Country` columns, hiding one still leaves two findings. Renaming all but one also clears them, but the last plain `Country` is still unclear to a reader.
- **Near matches aren't found.** `Customer Name` and `CustomerName`, or `Country` and `Nation`, count as different names.
- **Measures aren't compared.** Two measures in a model can't share a name anyway.
- **Calculation groups count too.** Their column is often called `Name`, so it can match a `Name` column in another table. Rename it to what it does, such as `Time Calculation`, after checking the DAX and visuals that use it.
- **Second date tables give many findings.** Two date tables with 12 visible columns each and the same names give 24.
- **Joins by name.** `NATURALINNERJOIN` and `NATURALLEFTOUTERJOIN` match columns by name. If a formula uses them on these tables, check its result after a rename.

## Related rules

- [Ambiguous columns with no description](ai-ambiguous-no-description.md)
- [Visible key and ID columns](ai-visible-keys.md)
- [No AI data schema](ai-no-schema.md)

## Links

- [Use Copilot with semantic models in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-semantic-models)
- [Prepare your data for AI: FAQ](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Use TMDL view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
