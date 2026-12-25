# Provide format string for measures

A visible measure has no format string, so visuals show the raw number: no thousands separators, no unit, and as many decimals as the result has.

## What it checks

Every measure that readers can see: neither the measure nor its table is hidden. It's reported when it has no static format string and no dynamic one.

Measures whose formula plainly gives text are skipped, because text has no number format. That means a formula whose result is a string, text joined with `&`, or a text function such as `FORMAT` or `CONCATENATEX`, also as one of the results of `IF` or `SWITCH`. A measure that gets its text from a column or from another measure is still listed (see [When to leave it](#when-to-leave-it)).

The finding names the measure and its table. It has no note.

## Why it matters

The numbers are right either way. A format string changes how a value is shown, never the value. What suffers is how people read it:

- 1234567.891 is harder to read than 1,234,568.
- A ratio of 0.156 doesn't look like 15.6%.
- Without a currency sign, nobody can tell whether "Total Sales" is money or a count.

A format on the measure applies in every report that uses the model. Without one, each report author has to format each visual, and two reports can show the same measure differently. Microsoft also asks for clear measure formats when you prepare a model for Copilot.

Start with the measures that are on report pages. A measure that only other measures use is better hidden than formatted.

## Example

Before:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])

	measure 'Margin %' = DIVIDE([Total Margin], [Total Sales])
```

After:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Amount])
		formatString: #,0

	measure 'Margin %' = DIVIDE([Total Margin], [Total Sales])
		formatString: #,0.0%;-#,0.0%;#,0.0%
```

Only the `formatString` lines are new. 1234567.891 now shows as 1,234,568, and 0.156 as 15.6%. The three parts of the second string are for positive numbers, negative numbers and zero.

## How to fix it

**Before you pick a percentage, check what the measure returns.** The `%` sign multiplies the shown value by 100. A measure that returns 0.156 shows 15.6%. One that already has `* 100` in its formula returns 15.6 and shows 1,560.0%. For that one, use `0.0"%"`, which only adds the sign, or take the `* 100` out after checking what else uses the measure.

1. Select the measure in the **Data** pane.
2. On the **Measure tools** ribbon, under **Formatting**, open the **Format** list and choose a format, such as a whole number, a percentage or a currency.
3. For your own format string, go to **Model** view, select the measure, choose **Custom** under **Format** in the **Properties** pane, and enter it.
4. Look at the visuals that use the measure. TrailsBI's Lineage view lists them. Check that columns are still wide enough and that small values didn't round to 0.

These strings cover most measures:

| Measure | Format string | Example |
| --- | --- | --- |
| Count, quantity, large amount | `#,0` | 1234.56 shows as 1,235 |
| Average, rate | `#,0.0` | 1234.56 shows as 1,234.6 |
| Currency | `\$#,0.00` | 1234.56 shows as $1,234.56 |
| Percentage | `#,0.0%;-#,0.0%;#,0.0%` | 0.156 shows as 15.6% |
| Date, such as the last refresh | `mm/dd/yyyy` | 5 March 2027 shows as 03/05/2027 |

For many measures, editing the text is quicker. In a PBIP project, add a `formatString:` line under each measure in the table's `.tmdl` file, under `definition/tables`, one tab deeper than the `measure` line. Save the project in Desktop before you edit, then select **Apply external changes** in the banner that Desktop shows. It discards anything you didn't save there. Versions before August 2026 need the project closed and opened again. You can make the same edit without a project in **TMDL view**: drag the measures onto the editor, add the lines, and select **Apply**.

Then run `trailsbi diff` on the two versions. It should list format changes and no changed formulas.

### If the format depends on the selection

Choose **Dynamic** in the **Format** list and write a DAX expression that returns the format string, for example a currency format that follows a slicer. In TMDL it's the `formatStringDefinition` property. It counts as a format string for this rule.

## When to leave it

- **The measure returns text that the rule can't recognize**, such as `SELECTEDVALUE('Date'[Month Name])` or a reference to another text measure. Format strings are for numbers and dates, so there's nothing to set. If report authors don't need to pick the measure themselves, you can hide it: visuals that use it keep working, and hidden measures aren't reported. Check first that no verified answer for Copilot uses it, because those stop working with hidden fields.
- **The raw number is what you want**, such as a technical check or a year. For a whole number you can still set `0`, which shows it with no separators. That clears this finding, but [Whole numbers should be formatted with thousands separators and no decimals](integer-formatting.md) then lists the measure.

## Good to know

- A format set on a visual, or on a part of it such as data labels, wins over the measure's format. If a visual doesn't change after the fix, look in its **Format** pane under **General** > **Data format**.
- **Display units** apply on top of the format. With **Auto**, a value with the format `#,0` can still show as 12K. Set it to **None** to see the format as you wrote it.
- The rule only checks that a format exists, not that it suits the measure. A percentage formatted as `#,0` passes and shows 0.
- Two other rules look at the format you choose. [Whole numbers should be formatted with thousands separators and no decimals](integer-formatting.md) lists number formats without a thousands separator, such as `0` and `0.00`. [Percentages should be formatted with thousands separators and 1 or 2 decimals](percentage-formatting.md) lists percentages in any other form than `#,0.0%` or `#,0.00%`, such as `0%` or `0.00%`. The strings in the table above pass both.
- A formula that gives text in only some cases, such as `IF([Orders] > 0, [Total Sales], "n/a")`, is skipped as a whole. Its numbers have no format either, and you won't get a finding for them.
- A measure that uses `FORMAT` to show a number isn't listed, but its result is text: charts can't plot it, and it sorts alphabetically. A format string on the measure does the same job and keeps the number.
- Measures created in a report on a live connection aren't checked, only the model's own. Calculation items aren't checked either.

## Related rules

- [Whole numbers should be formatted with thousands separators and no decimals](integer-formatting.md)
- [Percentages should be formatted with thousands separators and 1 or 2 decimals](percentage-formatting.md)
- [Provide format string for "Date" columns](datecolumn-formatstring.md)

## Links

- [Display format strings overview](https://learn.microsoft.com/power-bi/create-reports/power-bi-format-strings-overview)
- [Use custom format strings in Power BI Desktop](https://learn.microsoft.com/power-bi/create-reports/desktop-custom-format-strings)
- [Create dynamic format strings for measures](https://learn.microsoft.com/power-bi/create-reports/desktop-dynamic-format-strings)
- [Optimize Your Semantic Model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
