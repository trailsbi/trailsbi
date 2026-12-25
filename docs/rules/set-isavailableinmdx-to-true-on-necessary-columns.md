# Set IsAvailableInMdx to true on necessary columns

A column used for sorting, in a hierarchy or in a calendar has IsAvailableInMdx turned off. Saving or publishing the model can fail with an unclear error.

## What it checks

A column is reported when `isAvailableInMdx` is `false` and at least one of these is true:

- Another column in the table is sorted by it, as `Month` is by `Month Number`.
- It's sorted by another column itself.
- It's a level in a hierarchy.
- It has a variation, the link from a date column to its automatic date hierarchy, or it's the default column of one.
- It belongs to a `calendar`, the definition that calendar-based time intelligence uses.

Each finding names one column and its table, and has no note. To see which case you have, look in the table's TMDL for `sortByColumn`, for a `variation` under the column, and for `level` and `calendarColumnGroup` entries that name it. Hidden and visible columns are both checked. The tables Power BI generates for auto date/time are left out.

## Why it matters

For each column, the engine normally builds an internal structure called an attribute hierarchy. Setting `isAvailableInMdx` to `false` stops that, usually to save memory. But sorting, hierarchies, variations and calendars rely on the structure.

The usual result is a model that won't save or deploy, with a message that doesn't mention the property. Two that people have reported:

- "The column X in table Y has the SortByColumn property set to invalid column ID"
- "The column X does not have an attribute hierarchy enabled", for a column that is sorted by another one

Tabular Editor's documentation also describes hierarchies that can't be used, months in alphabetical order and time intelligence that fails.

This is a fault to fix, not tuning. It often appears after someone turned the property off on many columns at once. The memory you give back is small for typical sort and hierarchy columns, which have few distinct values.

## Example

Before, `Month` is sorted by a column that has the property off:

```tmdl
table Date

	column Month
		dataType: string
		summarizeBy: none
		sourceColumn: Month
		sortByColumn: 'Month Number'

	column 'Month Number'
		dataType: int64
		isHidden
		isAvailableInMdx: false
		summarizeBy: none
		sourceColumn: Month Number
```

After:

```tmdl
table Date

	column Month
		dataType: string
		summarizeBy: none
		sourceColumn: Month
		sortByColumn: 'Month Number'

	column 'Month Number'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: Month Number
```

Only the `isAvailableInMdx: false` line is gone. The property is on by default, so you don't need a line that says `true`. The column can stay hidden.

## How to fix it

Turning the property on doesn't rename or remove anything, so visuals and measures keep their fields. The table needs a refresh afterwards. Until then, visuals that use the column can show an error, so do both in one go.

Power BI Desktop has no switch for this property in its panes. In **TMDL view**:

1. Select **TMDL view** on the left side of the window.
2. In the **Data** pane, right-click the column and select **Script TMDL**, then a new tab. If the table has several findings, script the whole table.
3. Delete the `isAvailableInMdx: false` line under each reported column.
4. Select **Preview** to check that nothing else changes, then **Apply**.
5. Refresh the table. **Apply** changes only the definition, and the structure is built when the data is processed.

In a project (PBIP), you can edit the file instead:

1. Save in Power BI Desktop. Applying outside changes discards what you haven't saved there.
2. Delete the line in `definition/tables/<table>.tmdl` and save the file.
3. Select **Apply external changes** in Desktop's banner. Versions before August 2026 have no banner: close the project before you edit, and open it again after.
4. Refresh the table.

In Tabular Editor, select the column and set **Available in MDX** (`IsAvailableInMDX`) to **True**. Then save and refresh the table.

If you edit a published model directly, or deploy only its definition, refresh it there too.

To check the result:

1. Run `trailsbi diff` on the old and new versions. This property should be the only change on each column.
2. Open a visual that uses the sorted column or the hierarchy, and check the order and the drill-down. TrailsBI's Lineage view shows which visuals use the field.

### If you don't need the sort, the hierarchy or the calendar

You can remove that instead and leave the property off. **This can change or break reports.** Without the sort, visuals fall back to the column's own order, so months become alphabetical. Without the hierarchy, visuals built on it lose their field. Without the calendar, measures that name it return an error. Check in the Lineage view first.

## When to leave it

There's no good reason to keep this combination. If the model loads and works today, fix it anyway: the next save or deployment may not go through. The change costs one line and a refresh.

## Good to know

- **Both columns of a sort need it.** If you fix `Month Number` and `Month` has the property off too, `Month` is still reported.
- **It won't bounce back.** The rule that suggests turning the property off skips the same columns, so this fix doesn't create a finding there. The exception is a time-related column that was missed, as above: leave the property on. If you remove the sort, the hierarchy or the calendar later, a hidden column can show up in that rule.
- **"Cannot query internal supporting structures".** If a visual shows this error for the column after your change, refresh the table. That's what the message itself asks for.
- **Other uses aren't covered.** A column that's only filtered or grouped by isn't reported, even though having the property off can make those queries slower or keep the column out of PivotTable rows and columns.

## Related rules

- [Set IsAvailableInMdx to false on non-attribute columns](isavailableinmdx-false-nonattribute-columns.md)

## Links

- [Set IsAvailableInMDX to True When Necessary (Tabular Editor)](https://docs.tabulareditor.com/en/kb/bpa-set-isavailableinmdx-true-necessary.html)
- [SSAS Tabular: "SortByColumn property set to invalid column ID"](https://www.sqlservercentral.com/blogs/ssas-tabular-sortbycolumn-property-set-to-invalid-column-id)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- ["No attribute hierarchy enabled" (Microsoft Analysis Services on GitHub)](https://github.com/microsoft/Analysis-Services/issues/190)
