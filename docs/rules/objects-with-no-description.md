# Visible objects with no description

These tables, columns or measures have no description, so people building reports have only the name to tell them what a field means.

## What it checks

Each finding names one visible object whose description is empty or only spaces:

- **Tables** that aren't hidden.
- **Columns** that aren't hidden, in a table that isn't hidden. Calculated columns count too.
- **Measures** that aren't hidden, in a table that isn't hidden.

There is no note, because the object is the whole finding. The date tables Power BI generates for auto date/time are left out. The rule only asks whether a description exists, not whether it's any good.

## Why it matters

Nothing is broken. Numbers, speed and refresh are the same with or without descriptions, and the finding is information only.

The cost falls on people. Someone building a report on your model sees a measure's name and description, but not necessarily its DAX. With no description, they can't tell whether `Net Sales` includes VAT, or whether `Date` is the order date or the delivery date. They ask you, or they guess. Power BI Desktop shows the description when you hover over a field in the **Data** pane, which is where that choice is made.

Copilot uses descriptions too, but only for DAX queries and search, and only the first 200 characters of each.

It matters most in a model that several people build reports on. In a model only you use, it matters little.

## Example

**Before:** three findings, for the table, the measure and `Channel`. `Net Amount` is hidden, so it isn't reported.

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])

	column 'Net Amount'
		dataType: decimal
		isHidden
		sourceColumn: NetAmount

	column Channel
		dataType: string
		sourceColumn: Channel
```

**After:** no findings. The lines that start with `///` are the descriptions.

```tmdl
/// One row per order line, from the web shop and the stores. Starts in January 2027.
table Sales

	/// Sales after discounts and returns, without VAT, in euros. Use this one for revenue targets.
	measure 'Net Sales' = SUM(Sales[Net Amount])

	column 'Net Amount'
		dataType: decimal
		isHidden
		sourceColumn: NetAmount

	/// Where the order was placed: Web, Store or Phone. Returns keep the channel of the original order.
	column Channel
		dataType: string
		sourceColumn: Channel
```

Each one says something the name doesn't: what a row is, what is left out, which values to expect.

## How to fix it

Adding a description can't break a report. Don't try to clear the whole list in one go. Start with the measures people use most, then the tables, then columns whose names can be read in two ways.

1. In Power BI Desktop, open **Model view**.
2. Select the table, column or measure in the **Data** pane.
3. In the **Properties** pane, fill in **Description**. Put the meaning first, then the unit, then what is left out. For a table, say what one row is.
4. If a field is there only to support others, such as a key or a helper measure, hide it instead of describing it. Visuals that use it keep working, but a Copilot verified answer that uses it stops working. Check the field in TrailsBI's Lineage view first.
5. Save the project and run TrailsBI again. `trailsbi diff` against the earlier version should list only the descriptions, and the fields you hid, as changed.

For measures, **Create with Copilot** under the **Description** box writes a draft from the DAX. It needs a workspace on a Fabric capacity and a measure without errors. It doesn't use comments or text in double quotes in the DAX, and it can't know your business rules, so read the draft and add what the formula doesn't say.

### In TMDL

This is quicker for many fields. Put one or more `///` lines directly above the object, with the same indentation and no blank line between them and the object.

- **In TMDL view:** right-click the table in the **Data** pane, select **Script TMDL to** and a new tab, add the lines, and select **Apply**.
- **In the project's files:** save your work in Desktop first. Edit the files in `definition/tables` in the `.SemanticModel` folder and save them. Then select **Apply external changes** when Desktop shows the banner, or reopen the project.

## When to leave it

- The name says everything: `Customer Name` or `Year` in a well-known date table. "The name of the customer" helps nobody.
- You are the only person who builds reports on the model.
- The model is a prototype whose fields still change every week.

## Good to know

- **A comment in the DAX isn't a description.** Only `///` lines above the object count in TMDL, not `//` lines inside a measure.
- **A blank line after `///` isn't valid TMDL.** TrailsBI accepts it and reports nothing, but Power BI doesn't allow it.
- **Nothing in a hidden table is reported**, even a column or measure that isn't hidden itself. If you show the table later, its fields can appear here.
- **Hierarchies, calculation items and roles aren't checked.** A calculation group's table and column are. Copilot doesn't get the calculation items, so list and explain them in the column's description.
- **The same gap can show in AI Readiness.** Tables, measures and ambiguous columns have their own rules there. One description clears both.

## Related rules

- [Visible measures with no description](ai-measure-no-description.md)
- [Visible tables with no description](ai-table-no-description.md)
- [Descriptions that only restate the name](ai-description-restates-name.md)
- [Descriptions longer than 200 characters](ai-description-too-long.md)

## Links

- [Use Copilot to create measure descriptions](https://learn.microsoft.com/power-bi/transform-model/desktop-measure-copilot-descriptions)
- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
- [Frequently asked questions about preparing data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
