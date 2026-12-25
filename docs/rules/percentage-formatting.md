# Percentages should be formatted with thousands separators and 1 or 2 decimals

A percentage measure uses a different format from the one this rule expects. The numbers are right, but percentages can look inconsistent across reports.

## What it checks

Measures whose format string has a `%` sign, unless every part of it is `#,0.0%` or `#,0.00%`: a thousands separator, and one or two decimals. The full formats are:

```text
#,0.0%;-#,0.0%;#,0.0%
#,0.00%;-#,0.00%;#,0.00%
```

The three parts are for positive numbers, negative numbers and zero.

These count as the same and aren't reported:

- `#,0.0%` or `#,0.00%` alone, without the other parts
- `#,##0.0%` and `#,##0.00%`
- a plus sign, a minus sign or parentheses around a part, such as `#,0.0%;(#,0.0%)`

A `%` that is only text, as in `0.0"%"` or `0.0\%`, isn't a percentage to this rule. The named format `Percent` is one, and it's reported because it has no thousands separator.

The finding names the measure and its table. The note is the format string as written, such as `0.00%;-0.00%;0.00%`. Hidden measures count too.

## Why it matters

This is cosmetic. A format string changes how a value is shown, not the value: calculations, sorting and filtering still use all the decimals. Nothing gets slower or fails.

What you gain is easier reading:

- **The same precision everywhere.** If one measure shows 12% and the next 12.346%, readers may wonder whether the difference means something. The rule accepts one decimal or two, so it won't tell you when a report mixes them: choose one per report.
- **Large percentages.** Growth from a small base can pass 1,000%. `1,234.6%` is easier to read than `1234.56%`.

The exact format is a convention. If your team has chosen another one and uses it everywhere, you already have most of the benefit.

## Example

Before:

```tmdl
table Sales

	measure 'Growth %' = DIVIDE([Sales Amount] - [Sales Last Year], [Sales Last Year])
		formatString: 0.00%;-0.00%;0.00%
```

After:

```tmdl
table Sales

	measure 'Growth %' = DIVIDE([Sales Amount] - [Sales Last Year], [Sales Last Year])
		formatString: #,0.0%;-#,0.0%;#,0.0%
```

Only the format string is different. With US English settings, it shows:

| Value | Before | After |
| --- | --- | --- |
| 12.3456 | 1234.56% | 1,234.6% |
| 0.12346 | 12.35% | 12.3% |
| -0.056 | -5.60% | -5.6% |
| 0.0004 | 0.04% | 0.0% |

The finding is about the missing separator, so `#,0.00%;-#,0.00%;#,0.00%` clears it too and keeps the second decimal. The last row shows when to prefer that: with one decimal, a small rate can become 0.0%.

## How to fix it

**One decimal or two?** Look at the values before you change anything. One is enough for most percentages. Use two when the second decimal matters, as with small rates.

### In Power BI Desktop

1. Open **Model view** and select the measure in the **Data** pane.
2. In the **Properties** pane, open the list under **Format** and select **Custom**.
3. Enter `#,0.0%;-#,0.0%;#,0.0%` as the custom format, or `#,0.00%;-#,0.00%;#,0.00%` for two decimals.
4. Look at the visuals that show the measure. TrailsBI's Lineage view lists them.

### In TMDL

This is quicker for several measures.

1. In **TMDL view**, hold Ctrl and select the measures in the **Data** pane, then drag them into the editor.
2. Set this line under each measure, with `0.00` in place of `0.0` for two decimals:

   ```text
   formatString: #,0.0%;-#,0.0%;#,0.0%
   ```

3. Select **Apply**.

In a PBIP project you can edit the same line in the table's `.tmdl` file, under `definition/tables`. Save your work in Desktop first. After the edit, select **Apply external changes** in Desktop (August 2026 release or later), which discards anything not saved there. In an older version, close the project before you edit.

### Check the result

Run TrailsBI again: the finding should be gone. `trailsbi diff` compares the two versions, so you can confirm that only formats changed.

If a visual still shows the old format, it has its own. A format set on a visual, or on a part of it such as the data labels, wins over the one in the model. Look in the **Format** pane under **General** > **Data format**, and at **Display units** for the part.

## When to leave it

- **Very small rates** that need a third decimal, such as a defect rate where 0.004% and 0.001% must not both show as 0.00%.
- **Whole percentages by choice**, such as `0%` on a dashboard where a decimal is only noise.
- **Formats that say more**, such as an arrow for growth. The rule reads only the number, so text around it, or a dash in quotation marks for zero (`#,0.0%;-#,0.0%;"-"`), doesn't count against you. Copying the expected format over one of these would remove the arrow or the dash: change only the decimals or the separator.
- **A space before the sign**, as in `#,0.0 %`, if that is how your readers write percentages. It's reported too.

## Good to know

- It doesn't check columns, calculation items or dynamic format strings. It also doesn't see formats set in a report.
- It finds percentages by the format, not by the name. A visible measure called `Margin %` with no format is listed by [Provide format string for measures](provide-format-string-for-measures.md). With the format `0.00`, it's listed by [Whole numbers should be formatted with thousands separators and no decimals](integer-formatting.md). If it returns a fraction such as 0.25, give it the percentage format in both cases, not `#,0`.
- A `%` in the format multiplies what is shown by 100. A measure that already returns 45.6 for 45.6% needs the sign as text, `#,0.0"%"`. With `#,0.0%` it would show 4,560.0%.
- Write the comma and the point as shown, whatever your language. Which characters the reader sees depends on the locale.

## Related rules

- [Provide format string for measures](provide-format-string-for-measures.md)
- [Whole numbers should be formatted with thousands separators and no decimals](integer-formatting.md)

## Links

- [Display format strings overview](https://learn.microsoft.com/power-bi/create-reports/power-bi-format-strings-overview)
- [Use custom format strings in Power BI Desktop](https://learn.microsoft.com/power-bi/create-reports/desktop-custom-format-strings)
- [Custom numeric format strings (.NET)](https://learn.microsoft.com/dotnet/standard/base-types/custom-numeric-format-strings)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
