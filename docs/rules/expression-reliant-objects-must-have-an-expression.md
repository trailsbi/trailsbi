# Expression-reliant objects must have an expression

A measure, calculated column or calculation item has no DAX, so it can't return a value, and whatever depends on it can fail too.

## What it checks

TrailsBI looks at the formula of every measure, calculated column and calculation item, visible or hidden. A finding means the formula is missing, or holds only spaces, blank lines or comments. A measure whose whole formula is `// to do` is reported too. Each finding names the object and its table, and has no note.

The rule only asks whether there is a formula. It doesn't check that the DAX is valid.

In TMDL, the `=` after the name is what makes a column a calculated one. `column Margin =` with nothing after it is reported here. Without the `=`, it's read as a data column: see "Good to know".

## Why it matters

These objects are nothing but their formula. Without it:

- the object has no value to give, although it can still be listed as a field that people pick
- measures that refer to it can fail as well, and so can the visuals that use them
- saving the model with an external tool, or deploying it, can fail. Tabular Editor's documentation warns that the Power BI service and Analysis Services reject models with empty expressions

If nothing uses the object, no number is wrong today. It's still worth a minute, because the finding often means that something was lost. The usual causes:

- someone created the measure to fill in later, and forgot
- a script, template or AI tool wrote the name and format but not the DAX
- a merge conflict was resolved by keeping the first line of the measure and dropping the lines below it
- the whole formula was commented out during a test and never put back

## Example

Before, `Average Order Value` has a name and a format, but nothing after the equals sign:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])
		formatString: #,0

	measure 'Average Order Value' =
		formatString: #,0.00

	column Amount
		dataType: decimal
		sourceColumn: Amount

	column 'Order ID'
		dataType: int64
		sourceColumn: OrderID
```

After, the measure has its formula. Nothing else changed:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])
		formatString: #,0

	measure 'Average Order Value' = DIVIDE([Total Sales], DISTINCTCOUNT(Sales[Order ID]))
		formatString: #,0.00

	column Amount
		dataType: decimal
		sourceColumn: Amount

	column 'Order ID'
		dataType: int64
		sourceColumn: OrderID
```

## How to fix it

First find out whether the formula was lost or never written. Look at the object in an earlier version of the project, for example in your Git history. `trailsbi diff old new` shows whether the formula changed between two versions. If there was one, put that one back.

Then check in TrailsBI's Lineage view what uses the object. That tells you whether to write the formula or delete the object.

### Write the formula

1. In Power BI Desktop, select the measure or calculated column in the **Data** pane. For a calculation item, go to **Model view** and select it under its calculation group in **Model explorer**.
2. Type the DAX after the equals sign in the formula bar.
3. Press **Enter** or select **Commit** (the checkmark).
4. Put the measure in a table visual and compare it with a number you know. For a calculation item, apply it to a measure you know.
5. Save, and run TrailsBI again. The finding should be gone.

In a Power BI project you can edit the table's `.tmdl` file instead. Save your work in Desktop first. A short formula goes on the same line, after `=`. A longer one starts on the next line, indented one level deeper than the object's properties:

```tmdl
	measure 'Average Order Value' =
			VAR Orders = DISTINCTCOUNT(Sales[Order ID])
			RETURN DIVIDE([Total Sales], Orders)
		formatString: #,0.00
```

Save the file, then select **Apply external changes** in Desktop. It discards anything you haven't saved there. In versions before August 2026, close the project before you edit and open it again afterwards. If you changed a calculated column this way, refresh its table so its values are calculated.

### Delete the object

Deleting a field breaks every visual and formula that refers to it, and TrailsBI can't see reports that aren't in the folder. If something uses the object, write the formula or take those references out first.

1. Right-click the object in the **Data** pane or **Model explorer** and select **Delete from model**.
2. Save, and run `trailsbi diff` against the earlier version. The object should be the only thing removed, with nothing broken.

## When to leave it

There's no good reason to publish one of these. While you're still building, a placeholder is fine if you know about it. To keep the name before the logic is agreed, give the measure a formula that says so. A comment alone isn't enough:

```dax
Average Order Value = BLANK() // Definition to be agreed with Finance by 15 March 2027
```

This is valid and clears the finding, but the measure shows blanks with no error. Hide it until the real formula is in, so nobody takes the blank for a result.

## Good to know

- **A calculated column that lost its `=` too is reported elsewhere.** `column Margin` with no `=` and no `sourceColumn` looks like a data column, so it comes up under [Data columns must have a source column](data-columns-must-have-a-source-column.md). If you meant it to be calculated, the fix is still to add the DAX.
- **Wrong indentation isn't reported.** If a multi-line formula sits at the same level as the measure's properties, TrailsBI still reads it. Power BI's own TMDL rules are stricter and treat wrong indentation as an error.
- **Other formulas aren't checked.** Calculated tables, dynamic format strings, DAX user-defined functions and row-level security filters are outside this rule.
- **Measures defined in a report** aren't checked either, only those in the semantic model.

## Related rules

- [Data columns must have a source column](data-columns-must-have-a-source-column.md)
- [Fields missing from the semantic model](missing-fields.md)
- [Provide format string for measures](provide-format-string-for-measures.md)

## Links

- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
- [Tutorial: Create your own measures in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-tutorial-create-measures)
- [Expression Required for Calculated Objects (Tabular Editor)](https://docs.tabulareditor.com/en/kb/bpa-expression-required.html)
