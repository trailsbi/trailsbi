# Visible tables with no description

Nothing says what one row of the table is or what it leaves out, so Copilot and report builders have to guess from its name.

## What it checks

Every table that has an empty description, unless it's hidden in the model or set to `Hidden` in the AI data schema (`Copilot/schema.json`). A description of only spaces counts as empty. The finding names the table and has no note.

Calculated tables, measure tables, calculation groups and field parameters are checked like any other table. The tables that Power BI creates for **Auto date/time** are skipped.

The rule only checks that there is a description, not that it's a good one.

## Why it matters

A name such as `Sales` leaves the important questions open. Is a row an order, an order line or a day's total? Are cancelled orders in it? Someone who gets the grain wrong can count rows and call them orders, and the number looks plausible.

Microsoft's guidance for Copilot is to describe the level of detail of fact tables, such as one row per order line. Copilot uses descriptions when it writes DAX queries and when it searches for data, but not everywhere, and it reads only the first 200 characters. A description makes a good answer more likely. It doesn't guarantee one.

It also helps the people who build on the model or take it over from you. It changes no numbers, refresh times or visuals, so this is a gap in documentation, not a fault in the model.

## Example

**Before:** the table has a name and nothing else to explain it.

```tmdl
table Sales

	column 'Order Number'
		dataType: string
		sourceColumn: OrderNumber

	column 'Net Amount'
		dataType: decimal
		sourceColumn: NetAmount
```

**After:** two `///` lines above the table give the grain, the period, the unit and what is left out.

```tmdl
/// One row per order line, from January 2027. Amounts are in AED, without VAT.
/// Cancelled orders are left out. Returns are in the Returns table.
table Sales

	column 'Order Number'
		dataType: string
		sourceColumn: OrderNumber

	column 'Net Amount'
		dataType: decimal
		sourceColumn: NetAmount
```

Now it's clear that counting the rows of `Sales` counts order lines, not orders.

## How to fix it

Adding a description can't break a report. Start with the fact tables, where a wrong guess costs most.

1. In Power BI Desktop, open **Model view**.
2. Select the table in the **Data** pane.
3. In the **Properties** pane, fill in **Description**. Aim for 200 characters or fewer, the most important part first:
   - **Fact table:** what one row is, then the unit and what is left out.
   - **Dimension:** what one row is, and which one to use if two are alike. For example: "One row per customer who has ordered. Prospects are in the Leads table."
   - **Measure table:** which measures it holds, and that it has no data of its own.
   - **Calculation group:** what the group does. Explain its items in the description of the group's column, because Copilot doesn't get the items themselves.
4. If you aren't sure of the grain, check it before you write it down. Compare the table's row count with the distinct count of the column you think identifies a row. A wrong description is worse than none.
5. Save the project and run TrailsBI again. `trailsbi diff` against the earlier version should list only the descriptions as changed, and say that no visual changes.

If a table is only there to support others, hide it instead: select it in **Model view** and turn on **Is hidden** in the **Properties** pane. Visuals that use it keep working, but a Copilot verified answer that uses its fields stops working. Check what uses the table in TrailsBI's Lineage view first.

### In TMDL

This is quicker for several tables. Put the `///` lines directly above the `table` line, with the same indentation and no blank line between them.

- **In TMDL view:** right-click the table in the **Data** pane, use **Script TMDL** to script it to a new tab, add the lines, and select **Apply**.
- **In a PBIP project:** save your work in Desktop first, because loading the change discards unsaved work. Edit the table's file in `definition/tables` in the `.SemanticModel` folder, save the file, then select **Apply external changes** in Desktop. Before the August 2026 release, close the project and open it again instead.

## When to leave it

- Nobody asks AI questions about this model, and you are the only one who builds on it.
- The table is a standard date table with one row per day, and nothing about it is unusual. If it has a fiscal calendar, say when the year starts.
- The model is a prototype whose tables still change every week.

Don't write "Sales table" to clear the finding. It tells nobody anything, and another rule reports it.

## Good to know

- **Leaving a table out of the AI data schema clears the finding, but not the gap.** DAX queries and search, the two places where Copilot uses descriptions, read the whole model and ignore the AI data schema. Report builders still see the table too. If people use it, describe it anyway.
- **Hiding only the fields isn't enough.** A table whose fields are all hidden, in the model or in the AI data schema, is still listed if the table itself isn't.
- **The description has to be on the table.** Descriptions on its columns or measures don't count, and neither do comments in its DAX or Power Query.
- **The same gap can show in Health.** "Visible objects with no description" lists tables too. One description clears both. That rule ignores the AI data schema, so a table you only left out there stays on its list.

## Related rules

- [Visible measures with no description](ai-measure-no-description.md)
- [Visible objects with no description](objects-with-no-description.md)
- [Descriptions that only restate the name](ai-description-restates-name.md)
- [Descriptions longer than 200 characters](ai-description-too-long.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Frequently asked questions about preparing data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
