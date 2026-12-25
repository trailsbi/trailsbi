# Descriptions that repeat the DAX

The description holds DAX instead of the meaning. Say what the number is, its unit and what it leaves out.

## What it checks

TrailsBI reads the descriptions of tables, columns and measures, hidden ones included. The automatic date tables are skipped. A description is listed when at least one of these is true:

- **It has a DAX function call in it**: the name of a DAX function in capitals, with an opening parenthesis right after it, such as `SUM(`. With a space before the parenthesis, it counts only when a bracket, a quote or another parenthesis follows inside, as in `SUM ( Sales[Amount] )`. The note lists the functions, for example `CALCULATE, SUM`. One is enough.
- **It contains the object's whole formula**, for a measure or a calculated column. The note says `contains the expression`. Letter case, spaces and line breaks don't matter. The formula has to be at least 15 characters long, not counting spaces. If the description also has a function call, the note lists the functions instead.

The finding names the table, column or measure.

## Why it matters

This is a documentation problem. It changes no number, and nothing about speed, size or refresh.

- **Report authors get no help.** Someone choosing a measure sees its name and description. A formula there makes them work out the meaning, and it can't tell them the currency, or why some rows are left out.
- **It takes up space.** Copilot reads only the first 200 characters of a description. An agent that works on the model can read the DAX itself, so a copy tells it nothing new.
- **It goes out of date.** Change the measure and the copy still shows the old formula.

Copilot uses descriptions when it writes DAX queries and in search. It doesn't use them to answer questions about the model, so TrailsBI leaves this rule out of the AI readiness score.

## Example

**Before:** the description is a copy of the formula.

```tmdl
table Sales

	/// CALCULATE(SUM(Sales[Amount]), Sales[Order Status] <> "Cancelled")
	measure 'Net Sales' = CALCULATE(SUM(Sales[Amount]), Sales[Order Status] <> "Cancelled")
		formatString: #,0
```

**After:** the DAX is the same. The description now says what the formula can't: the currency, and how discounts and tax are treated. It also gives the exclusion in words, and when to use the measure.

```tmdl
table Sales

	/// Sales in USD, after discounts and before tax. Leaves out cancelled orders.
	/// Use it to compare with revenue targets.
	measure 'Net Sales' = CALCULATE(SUM(Sales[Amount]), Sales[Order Status] <> "Cancelled")
		formatString: #,0
```

## How to fix it

Changing a description can't break a report or change a number.

1. In Power BI Desktop, open **Model view** and select the table, column or measure in the **Data** pane.
2. In the **Properties** pane, find **Description** and take out the DAX.
3. Write what the formula doesn't say. Start with the business meaning, then the unit, then what is left out. Add when to use it if another measure is similar. Keep it within 200 characters.
4. If you don't know the unit or the reason for a filter, ask the person who owns the number. Don't guess from the formula.
5. If the description explained a tricky step in the DAX, move that explanation into the formula as a `//` comment.
6. Save the project and run TrailsBI again. `trailsbi diff` against the earlier version should show only the descriptions, and any comments you added, as changed.

For measures, **Create with Copilot** under the **Description** box can write a draft. It needs a workspace on a Fabric capacity. The draft comes from the DAX and leaves out comments and text in double quotes, so it can miss a filter value such as "Cancelled". Add the meaning yourself.

### In the project's files

This is quicker for many objects. In a Power BI project, descriptions are the `///` lines directly above each object in `definition/tables`, in the `.SemanticModel` folder. Save your work in Desktop first, because loading the change discards unsaved work. Edit the lines, save the file, and select **Apply external changes** in Desktop (August 2026 release or later). In an older version, close the project before you edit and open it again after.

## When to leave it

- The description explains the meaning and names a function for a good reason, such as "Ignores the region filter. Don't wrap it in ALL()." You can write the name without the parentheses, and the finding goes away.
- The capitals aren't DAX at all. See below.
- The object is hidden and only model developers read its description.

## Good to know

- **A false alarm is possible without the space.** `VALUE` and `DATE` are DAX functions, so "Order VALUE(USD)" is listed. "Order VALUE (USD)" and "Order value(USD)" are fine.
- **Some DAX gets through.** `sum(` in small letters, and `COUNTROWS ( Sales )` with a space and only a table name inside, don't count as function calls. They are found only as part of a copy of the whole formula.
- **A formula in plain words isn't found.** "Sum of Amount where the status isn't Cancelled" passes, though it says little more than the DAX does.
- **Small differences can hide a copy without functions.** Spacing doesn't matter: `[Price] * [Quantity]` matches a formula written as `[Price]*[Quantity]`. It doesn't match when the formula also has a comment in it, or when the names are written differently, such as `Sales[Price]`.
- **Calculated tables** are checked only for function calls, not for a copy of the formula.
- **Calculation items, hierarchies and DAX functions you define** aren't checked.
- **An empty description passes here.** Deleting the text clears this finding, but a visible measure is then listed as having no description.

## Related rules

- [Descriptions that only restate the name](ai-description-restates-name.md)
- [Visible measures with no description](ai-measure-no-description.md)
- [Descriptions longer than 200 characters](ai-description-too-long.md)
- [Long measures with no comments](ai-dax-no-comments.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Use Copilot to create measure descriptions](https://learn.microsoft.com/power-bi/transform-model/desktop-measure-copilot-descriptions)
- [Frequently asked questions about preparing data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
