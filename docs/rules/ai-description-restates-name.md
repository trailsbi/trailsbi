# Descriptions that only restate the name

These descriptions repeat the object's name in other words, so neither people nor Copilot learn anything from them.

## What it checks

Each finding names a table, column or measure whose description repeats at least one word of the object's own name, and has no word beyond these:

- the words of its own name, also when they are written together: `OrderAmount` counts as "order" and "amount"
- the words of its table's name
- `column`, `measure`, `table`, `value`, `field` and `total`
- `the`, `a`, `an`, `of`, `for`, `in`, `is` and `this`

Letter case, word order and common punctuation don't matter. For a measure `Net Sales`, both "Net sales" and "The total value of net sales" are reported. One other word is enough to pass, and so is a sign that the name doesn't have, such as `€` or `%`.

The note is the description itself, up to its first 60 characters. Hidden objects are checked too. Empty descriptions aren't: other rules list those.

## Why it matters

Nothing is broken, and the numbers don't change. The finding is information only.

The cost is that the gap looks filled. A report author who hovers over `Net Sales` reads "The net sales" and still doesn't know whether VAT or returns are in it. You don't notice either, because the rules for missing descriptions count this one as done.

Copilot reads descriptions when it writes DAX queries and when it searches. A repeated name gives it nothing to choose between two similar fields.

It matters most for measures that can be read in two ways, and for dates and amounts that have several versions. For a column such as `Customer Name`, it hardly matters.

## Example

**Before:** four findings, one for each description.

```tmdl
/// Sales table
table Sales

	/// The net sales
	measure 'Net Sales' = SUM(Sales[Net Amount])

	/// Order date
	column 'Order Date'
		dataType: dateTime
		sourceColumn: OrderDate

	/// Net amount
	column 'Net Amount'
		dataType: decimal
		isHidden
		sourceColumn: NetAmount
```

**After:** no findings.

```tmdl
/// One row per order line, from the web shop and the stores. Starts in January 2027.
table Sales

	/// Sales after discounts and returns, without VAT, in euros. Use this one for revenue targets.
	measure 'Net Sales' = SUM(Sales[Net Amount])

	/// The day the customer placed the order, in local time. Not the delivery date.
	column 'Order Date'
		dataType: dateTime
		sourceColumn: OrderDate

	column 'Net Amount'
		dataType: decimal
		isHidden
		sourceColumn: NetAmount
```

Three descriptions now say what the name can't: what a row is, what is left out, which date it is. The hidden column lost its description, because nobody picks it from a list.

## How to fix it

Changing or removing a description can't break a report. For each finding, decide whether there is something to add. If there is, rewrite the description. If there isn't, delete it.

Useful things to add:

- **For a measure:** what it includes and leaves out, its unit, and when to use it instead of a similar one.
- **For a column:** which of several possible meanings it has, the values to expect, or where it comes from.
- **For a table:** what one row is, and which period or part of the business it covers.

Ask the person who owns the number if you don't know. A guess is worse than no description.

1. In Power BI Desktop, open **Model view**.
2. Select the table, column or measure in the **Data** pane.
3. In the **Properties** pane, edit **Description**. Put the business meaning first, then the unit, then what is left out. Copilot uses only the first 200 characters.
4. Save the project and run TrailsBI again. `trailsbi diff` against the earlier version should list only descriptions as changed.

### In TMDL

This is quicker for many objects. The description is the `///` lines directly above the object. Change their text, or delete the lines. Leave no blank line between them and the object.

- **In TMDL view:** right-click the table in the **Data** pane, use **Script TMDL** to script it to a new tab, edit the lines, and select **Apply**.
- **In the project's files:** save your work in Desktop first, because loading outside changes discards what isn't saved. Edit the files in `definition/tables` in the `.SemanticModel` folder and save them. Then select **Apply external changes** in Desktop (August 2026 release or later). In an older version, close the project before you edit and open it again after.

## When to leave it

- The name says everything, and your team requires a description on every object.
- The object is hidden and nobody chooses it by hand.

## Good to know

- **Deleting can raise another finding.** A visible table, column or measure with no description is listed by [Visible objects with no description](objects-with-no-description.md). A visible table or measure is also listed by [Visible tables with no description](ai-table-no-description.md) or [Visible measures with no description](ai-measure-no-description.md), and a visible column whose name is in several tables by [Ambiguous columns with no description](ai-ambiguous-no-description.md). Those findings are more honest, but the list doesn't get shorter. So delete only where the object is hidden, or where you accept that.
- **It compares whole words.** "Order dates" on `Order Date` passes, because "dates" isn't "date".
- **A sign can be enough.** "Net sales (€)" on `Net Sales` passes, because the currency is new.
- **Passing doesn't mean good.** "Sum of net sales" passes because of "sum", and says little more than the formula does.
- **A description that is about something else isn't found.** "Total sales value" on a measure `Margin` in the table `Sales` passes, because it doesn't repeat the word "margin". It may still be wrong, so check such texts against the DAX.
- **Not everything is checked.** The descriptions of the model, hierarchies and calculation items aren't.

## Related rules

- [Visible objects with no description](objects-with-no-description.md)
- [Descriptions that repeat the DAX](ai-description-restates-dax.md)
- [Same description on several objects](ai-duplicate-descriptions.md)
- [Descriptions longer than 200 characters](ai-description-too-long.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Frequently asked questions about preparing data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Work with TMDL view](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
