# Descriptions longer than 200 characters

Copilot reads only the first 200 characters of a description. A unit or an exclusion written after that point never reaches it.

## What it checks

Each finding names one table, column or measure whose description has more than 200 characters. Exactly 200 passes. The note gives the length, for example `266 characters`.

Spaces count, but not those at the start and end of the description. In TMDL, each new `///` line adds one character, for the line break.

Hidden tables, columns and measures are checked too, and so are the ones left out of the AI data schema.

## Why it matters

Copilot uses descriptions when it writes DAX queries and when it searches. If the first 200 characters are about who asked for the measure, and "without VAT" comes later, Copilot works without that fact, and nothing in the description it got shows that text is missing.

What matters is what comes after the cut. If the meaning, the unit and the exclusions are in the first 200 characters, you lose little. If they come later, fix it, starting with the measures people use most.

Nothing else is affected. Numbers, speed and refresh stay the same, and people can still read the whole description. If nobody uses Copilot with this model, the finding has no effect today.

## Example

**Before:** 266 characters, and the story comes first.

```tmdl
table Sales

	/// This measure was requested by the finance team in January 2027 for the monthly
	/// board report and replaces the older sales measure from the first version of the
	/// model. Sales after discounts and returns, without VAT, in euros. Leaves out orders
	/// between group companies.
	measure 'Net Sales' = SUM(Sales[Net Amount])

	column 'Net Amount'
		dataType: decimal
		isHidden
		sourceColumn: NetAmount
```

This is all that Copilot gets:

```text
This measure was requested by the finance team in January 2027 for the monthly board report and replaces the older sales measure from the first version of the model. Sales after discounts and returns,
```

VAT, the currency and the group companies are gone.

**After:** 125 characters. The meaning comes first, then the unit, then what is left out. The history is removed.

```tmdl
table Sales

	/// Sales after discounts and returns, without VAT, in euros. Leaves out orders between
	/// group companies. Use for revenue targets.
	measure 'Net Sales' = SUM(Sales[Net Amount])

	column 'Net Amount'
		dataType: decimal
		isHidden
		sourceColumn: NetAmount
```

## How to fix it

Changing a description can't break a report. You do lose the text you cut, so first copy anything worth keeping to your documentation.

1. In Power BI Desktop, open **Model view**.
2. Select the table, column or measure in the **Data** pane.
3. In the **Properties** pane, edit **Description**. Put these first:
   - what it means in the business; for a table, what one row is
   - the unit, such as euros or days
   - what is left out
4. Cut what doesn't help someone choose or use the field: who asked for it, when it changed, and a retelling of the DAX. Notes about how the formula works fit better as comments in the DAX.
5. Save the project and run TrailsBI again. `trailsbi diff` against the earlier version should show only descriptions as changed.

### In TMDL

This is quicker for many fields. The description is the `///` lines directly above the object, with no blank line between them and the object.

- **In TMDL view:** right-click the table in the **Data** pane, select **Script TMDL to** and a new tab, edit the lines, and select **Apply**.
- **In the project's files:** save your work in Desktop first, because loading the change discards unsaved work. Edit the files in `definition/tables` in the `.SemanticModel` folder and save them, then select **Apply external changes** in Desktop. Before the August 2026 release, close the project and open it again instead.

## When to leave it

- The first 200 characters hold everything needed to use the field correctly, and the rest is detail for people. The finding stays, because the rule only counts characters.
- The object is hidden and only the model's developers read its description.
- Nobody uses Copilot with this model.

## Good to know

- **Descriptions don't reach every part of Copilot.** Microsoft lists them for DAX queries and search, not for answers to questions about the data. Put a definition those answers need in the AI instructions, which hold up to 10,000 characters.
- **Calculation groups need the space most.** Copilot doesn't get calculation items, so the group column's description has to list them and say how to use them, within the same 200 characters.
- **Not everything is checked.** Descriptions of the model, hierarchies, calculation items and roles can be any length here.

## Related rules

- [Calculation group column doesn't list its items](ai-calc-items-not-listed.md)
- [Descriptions that repeat the DAX](ai-description-restates-dax.md)
- [Descriptions that only restate the name](ai-description-restates-name.md)
- [Visible measures with no description](ai-measure-no-description.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Frequently asked questions about preparing data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Write DAX queries with Copilot](https://learn.microsoft.com/dax/dax-copilot)
- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
