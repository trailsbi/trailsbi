# Calculation group column doesn't list its items

Copilot isn't told which calculation items a group has. Unless the column's description names them, it can miss them or guess.

## What it checks

Every calculation group with at least one item. TrailsBI looks at the column that shows the item names, such as `Time Calculation`, and reads the first 200 characters of its description. Each item's name has to appear there as a whole name: `PY` isn't named by `PY MTD`, nor `Current` by `currently`. Upper and lower case don't matter.

The finding names that column and its table. The note says which case you have:

- **no description; items Current, YTD, ...**: the column has no description. The note lists all the group's items.
- **doesn't name YTD, ...**: there is a description, but these items aren't in its first 200 characters.

A group is skipped if its table or that column is hidden, in the model or in the AI data schema.

## Why it matters

A calculation item, such as `YTD` or `Prior Year`, changes how a measure is calculated. The metadata that Copilot gets about a model doesn't include these items, so Microsoft advises listing them in the description of the group's column. Copilot reads only the first 200 characters of a description.

Without the list, Copilot may not use the group when someone asks for "sales year to date", or may filter the column on an item name that doesn't exist. This matters most when the group is the only place where year to date or prior year is defined.

It affects AI answers only. Your reports, numbers and refresh don't change.

## Example

Before:

```tmdl
table 'Time Intelligence'

	calculationGroup
		precedence: 10

		calculationItem Current = SELECTEDMEASURE()

		calculationItem YTD = CALCULATE(SELECTEDMEASURE(), DATESYTD('Date'[Date]))

		calculationItem 'Prior Year' = CALCULATE(SELECTEDMEASURE(), SAMEPERIODLASTYEAR('Date'[Date]))

	column 'Time Calculation'
		dataType: string
		summarizeBy: none
		sourceColumn: Name
		sortByColumn: Ordinal

	column Ordinal
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: Ordinal
```

After, only the `Time Calculation` column changes:

```tmdl
	/// Use with a measure and dates. Current: value as is. YTD: year to date.
	/// Prior Year: same period last year.
	column 'Time Calculation'
		dataType: string
		summarizeBy: none
		sourceColumn: Name
		sortByColumn: Ordinal
```

The description names all three items, says what each one does, and is well under 200 characters.

## How to fix it

A description changes no result, so this is safe for existing reports.

1. In Power BI Desktop, open **Model view** and select the calculation group's column in the **Data** pane. Select the column, not the group or an item.
2. In the **Properties** pane, write the **Description**. Copy each item's name exactly, followed by a few words on what it does.
3. Keep it within 200 characters. Put the item names before any other explanation.
4. Save, and run TrailsBI again. The finding goes away when every name is found.
5. Ask Copilot a question that needs an item, such as "total sales year to date by month in 2027", and compare the answer with a visual that uses the same item.

In a PBIP project, you can write the description in the group's `.tmdl` file, under `definition/tables`. Put it on one or more lines that start with `///`, directly above `column`, with no blank line between them. Keep each item's name on one line. If the project is open in Desktop, select **Apply external changes** to load the edit (August 2026 release or later). It discards unsaved work in Desktop, so save there before you edit the file. On an older release, close the project before you edit and open it again. `trailsbi diff` against the earlier version should show only the description.

### If the items don't fit

- Shorten the explanations first. A clear name, such as `Prior Year`, can stand without one.
- If the names alone are too long, list the items people ask about most. Explain the others in the AI instructions, under **Prep data for AI** > **Add AI instructions**. The finding stays for the items you left out.
- Don't rename items only to save space. Filters, slicers and DAX that select an item by its name can stop working.

## When to leave it

- Nobody uses Copilot with this model.
- The group isn't meant for questions, for example one that only switches the format in a report.
- The group has more items than 200 characters can hold, and the most important ones are listed.

## Good to know

- **Only the names are checked.** A description that lists the names and nothing else passes. Copilot still needs to know what an unclear name means.
- **An ordinary word can count as a name.** "Shows the current value" names an item called `Current`. Check short, common names yourself.
- **Hiding the column clears the finding, but doesn't explain the items.** It also takes the column out of the field list for people who build reports. Hide it only if nobody should pick it.
- **Descriptions elsewhere don't count.** The rule doesn't read the descriptions of the group's table or of the items, or the AI instructions.
- **The list doesn't update itself.** When you add or rename an item, change the description too. The rule reports a missing name, but not an old name that's still there.

## Related rules

- [Descriptions longer than 200 characters](ai-description-too-long.md)
- [No AI instructions](ai-no-instructions.md)
- [Calculation items that ignore the measure](calc-items-ignore-the-measure.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Use Copilot with semantic models in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-semantic-models)
- [Create calculation groups in Power BI](https://learn.microsoft.com/power-bi/transform-model/calculation-groups)
- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
