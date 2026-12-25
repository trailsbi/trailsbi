# Whole numbers should be formatted with thousands separators and no decimals

A measure's number format has no thousands separator, so large values are harder to read and easy to mistake for one another.

## What it checks

Measures that have a plain number format without a thousands separator. These are the usual ones:

| Format string | 1234567.891 shows as |
| --- | --- |
| `0` | 1234568 |
| `0.00` | 1234567.89 |
| `General Number` | 1234567.891 |
| `Fixed` | 1234567.89 |

Variants count too, such as `0.0`, `0000`, or `0;(0)` with parentheses for negative numbers. Hidden measures are included.

The finding names the measure and its table. The note is the format string it has now.

Despite the rule's name, decimals alone don't raise it: `#,0.00` is fine, and so is `#,##0`. The rule looks only for the missing separator. It doesn't know whether the measure returns a whole number, so check that before you choose the new format.

## Why it matters

It's about reading, not about the numbers. `1234567` takes a moment to read and is easy to mistake for `12345670`. `1,234,567` isn't. The stored value, the speed and the size of the model stay the same.

Start with counts, quantities and amounts that people see in tables, matrices and tooltips. If a measure never reaches 1,000, nobody will see a difference.

## Example

Before:

```tmdl
table Sales

	measure 'Order Count' = DISTINCTCOUNT(Sales[Order Number])
		formatString: 0

	measure 'Average Order Value' = DIVIDE(SUM(Sales[Amount]), [Order Count])
		formatString: 0.00
```

After:

```tmdl
table Sales

	measure 'Order Count' = DISTINCTCOUNT(Sales[Order Number])
		formatString: #,0

	measure 'Average Order Value' = DIVIDE(SUM(Sales[Amount]), [Order Count])
		formatString: #,0.00
```

Only the format strings are different. An order count of 1234567 now shows as 1,234,567, and an average of 1234.5 as 1,234.50. The average keeps its two decimals.

## How to fix it

First choose the format. Keep the decimals you have now, unless you want to hide them:

| Now | Change to |
| --- | --- |
| `0` | `#,0` |
| `0.0` | `#,0.0` |
| `0.00` or `Fixed` | `#,0.00` |
| `0;(0)` | `#,0;(#,0)` |
| `General Number` | `#,0` for whole numbers, `#,0.00` for two decimals |

**`#,0` hides decimals.** An average price of 2.75 would show as 3, with no sign that it was rounded.

### In Power BI Desktop

1. In **Model** view, select the measure in the **Data** pane.
2. In the **Properties** pane, open the list under **Format**. If it's set to **Dynamic**, stop: see "When to leave it".
3. Select **Custom** and enter the new format string.
4. Look at the measure in a table visual, with a large value and, if it can have one, a negative value.

### In TMDL

This is quicker for several measures.

1. In **TMDL view**, hold Ctrl and select the measures in the **Data** pane, then drag them into the editor.
2. Change the `formatString` line under each measure, for example to `formatString: #,0`.
3. Select **Apply**.

In a PBIP project you can edit the same line in the table's `.tmdl` file, under `definition/tables`. Save your work in Desktop first. After the edit, select **Apply external changes** in Desktop (August 2026 release or later), which discards anything not saved there. In an older version, close the project before you edit.

### Check the result

Run TrailsBI again: the finding should be gone. The change reaches every report on the model, but formulas and visuals keep working. Longer numbers can need a wider column or card. TrailsBI's Lineage view shows which visuals use the measure, and `trailsbi diff` lists the measures you changed.

If a visual doesn't change:

- **It shows 1.23M or 12K.** **Display units** is applied on top of the format string, and most visuals start on **Auto**. Set it to **None** in the **Format** pane to see the full number.
- **It has its own format.** A format set on the visual, or on a part of it such as the data labels, wins over the measure's. Look in the **Format** pane under **General** > **Data format**.

## When to leave it

- **Separators would mislead.** A measure that returns a year, an order number or another code should stay as it is: 2027 is clearer than 2,027, and `00000` keeps its leading zeros.
- **The values are always small**, such as a rating from 1 to 5. The new format would look the same.
- **The measure has a dynamic format string.** The rule reads only the fixed one, so it can list a measure that has both. Don't pick another format in Desktop to clear the finding: that deletes the dynamic format string's formula, and there's no undo.
- **It returns text.** A number format does nothing there. The rule skips measures whose formula plainly gives text, but not one that only returns another text measure.

## Good to know

- A measure with no format string isn't reported here. [Provide format string for measures](provide-format-string-for-measures.md) lists it, if it's visible.
- The rule skips percentages, dates, scientific notation, and formats with a currency symbol or a unit, also when they have no separator: `$0` and `0 "km"` aren't reported. They can need one just as much.
- It reads only the first part of the format, the one for positive numbers. `#,0;-0` isn't reported, although negative numbers have no separator.
- It doesn't check columns, calculation items, dynamic format strings or formats set in a report.
- Write the comma and the point as shown, whatever your language. Which characters the reader sees depends on the locale.
- The format changes only what is shown. Totals use the full values, so with hidden decimals, two rows that show 1 can have a total of 3.
- Don't use the `FORMAT` function in the measure instead. It turns the number into text, which charts can't plot and which sorts alphabetically.

## Related rules

- [Provide format string for measures](provide-format-string-for-measures.md)
- [Percentages should be formatted with thousands separators and 1 or 2 decimals](percentage-formatting.md)

## Links

- [Display format strings overview](https://learn.microsoft.com/power-bi/create-reports/power-bi-format-strings-overview)
- [Use custom format strings in Power BI Desktop](https://learn.microsoft.com/power-bi/create-reports/desktop-custom-format-strings)
- [Create dynamic format strings for measures](https://learn.microsoft.com/power-bi/create-reports/desktop-dynamic-format-strings)
- [Set display units in Power BI](https://learn.microsoft.com/power-bi/create-reports/power-bi-display-units)
