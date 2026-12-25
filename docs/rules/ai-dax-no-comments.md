# Long measures with no comments

A long measure without a comment shows what it calculates, but not why. The next person or AI agent to edit it has to guess.

## What it checks

The rule lists a measure when both of these are true:

- Its DAX is longer than 250 characters, or it has three or more variables (`VAR`).
- It has no comment. DAX has three ways to write one: `//` and `--` for the rest of a line, and `/* ... */` for a block.

Each finding names the measure and its table. The note gives the length of the formula, such as "350 characters". Spaces and line breaks inside the formula count. A measure can be listed with fewer than 250 characters, because of its variables.

Hidden measures are checked too. Calculated columns, calculated tables, calculation items, DAX functions and measures that exist only in a report aren't. A comment in a measure's dynamic format string doesn't count, only one in its formula.

## Why it matters

This is about people and tools that edit the model. A comment changes no number and has no effect on speed.

DAX shows the steps. It can't show that finance asked for a certain cut-off, or that a filter that looks redundant is there for a reason. Without that, someone tidying the measure can remove the part that made it right. The same goes for an AI agent that reads the model's files: it sees the formula, but not which parts are deliberate, unless something says so.

Don't expect better answers from Copilot in Power BI. Microsoft documents that Copilot ignores comments when it writes a measure's description. For its data questions and DAX queries, what helps is the measure's name and its description. People who build reports don't see the comments either, only the name and description.

## Example

This measure compares sales with the same days of last year.

**Before:** the formula has three variables and no comment. Nothing says why it looks for the last sale.

```tmdl
table Sales

	measure 'Sales Growth %' =
			VAR LastSaleDate = CALCULATE(MAX(Sales[Order Date]), REMOVEFILTERS())
			VAR CurrentSales = [Net Sales]
			VAR PriorSales =
				CALCULATE(
					[Net Sales],
					CALCULATETABLE(
						SAMEPERIODLASTYEAR('Date'[Date]),
						KEEPFILTERS('Date'[Date] <= LastSaleDate)
					)
				)
			RETURN
				DIVIDE(CurrentSales - PriorSales, PriorSales)
		formatString: #,0.0%
```

**After:** two comments give the reasons. The calculation is the same.

```tmdl
table Sales

	measure 'Sales Growth %' =
			// The current year is incomplete. Compare only the days up to the last sale,
			// or a part of 2027 would be set against all of 2026.
			VAR LastSaleDate = CALCULATE(MAX(Sales[Order Date]), REMOVEFILTERS())
			VAR CurrentSales = [Net Sales]
			VAR PriorSales =
				CALCULATE(
					[Net Sales],
					CALCULATETABLE(
						SAMEPERIODLASTYEAR('Date'[Date]),
						// KEEPFILTERS keeps the period chosen in the report.
						KEEPFILTERS('Date'[Date] <= LastSaleDate)
					)
				)
			RETURN
				DIVIDE(CurrentSales - PriorSales, PriorSales)
		formatString: #,0.0%
```

A comment such as `// Get the last sale date` would clear the finding too, but it only repeats the code.

## How to fix it

1. Find out why the measure is written this way. Ask its author or whoever owns the number. A wrong comment is worse than none.
2. In Power BI Desktop, select the measure in the **Data** pane to open it in the formula bar.
3. Put the cursor after the equals sign and press **Shift+Enter** for a new line. Write `//` and your comment there. Don't put it before the measure's name.
4. Add a comment above any other step that needs one. Good subjects are:
   - a business rule and where it comes from
   - what is left out, such as returns or internal customers
   - a filter that looks unnecessary but isn't
   - a fixed number or date, and when to review it
5. Press **Enter** to save the measure.
6. Check a visual that uses the measure. The numbers should be the same. If they changed or you get an error, a `//` or `--` probably sits in front of code on the same line.

You can also do this in **DAX query view**, where a long formula is easier to edit. Right-click a measure in the **Data** pane and choose **Quick queries**, then **Define and evaluate**. Add the comments inside the formula, after the equals sign, run the query to check the result, and select **Update model: Overwrite measure** above the measure.

In a Power BI project you can also edit the table's `.tmdl` file. Put the comment inside the expression, with the same indentation as the DAX around it. If the formula is on the same line as `measure`, first move it to the next line, two tabs deeper than `measure`. Lines that start with `///` above `measure` are the measure's description, not a DAX comment, and don't clear this finding. If the project is open in Desktop, save your work there before you edit the file, then select **Apply external changes** (August 2026 release or later). It discards unsaved work in Desktop.

To check that you added only comments, run `trailsbi diff` against the earlier version. It ignores comments, so the measure shouldn't be listed as changed. If it is, some of the DAX changed too.

## When to leave it

- The measure is long but plain, such as a `SWITCH` with many simple cases, and its names explain it.
- The variable names already say everything, and there is no business rule behind the formula.
- The measure is generated by a tool that will overwrite your comment.

If a measure is long because it does several jobs, splitting it into smaller, well-named measures can help more than a comment.

## Good to know

- **Any comment passes.** The rule doesn't judge what it says. A line of old code that is commented out counts too.
- **Signs inside quoted text or a name don't count.** A measure that builds a web address with `https://` is still listed if it has no real comment. The same goes for `--` inside a text, a table name or a column name.
- **Comments aren't private.** They are part of the formula, so anyone who can open the model can read them. Leave out passwords and personal details.
- **Use both.** The comment is for whoever edits the DAX. The description is for whoever uses the measure. Copilot may use only the first 200 characters of a description, so start it with what the number means.

## Related rules

- [Visible measures with no description](ai-measure-no-description.md)
- [Descriptions that repeat the DAX](ai-description-restates-dax.md)
- [Remove variables that are never used](unused-dax-variables.md)

## Links

- [Use Copilot to create measure descriptions](https://learn.microsoft.com/power-bi/transform-model/desktop-measure-copilot-descriptions)
- [Write DAX queries with Copilot](https://learn.microsoft.com/dax/dax-copilot)
- [DAX query view](https://learn.microsoft.com/power-bi/transform-model/dax-query-view)
- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
