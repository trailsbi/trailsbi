# Time-intelligence names used both as prefix and suffix

Some measures start with a term such as YTD and others end with it, so related measures are harder to find, sort and tell apart.

## What it checks

The rule looks at the first and the last word of every visible measure's name, in the whole model, for these terms:

`YTD`, `MTD`, `QTD`, `WTD`, `PY`, `LY`, `YOY`, `MOM`, `QOQ`, `WOW`

Upper or lower case doesn't matter. Only letters make a word: brackets, underscores, signs and digits are skipped. So `Sales (YTD)`, `Sales_YTD`, `Sales YTD 2027` and `YTD Sales` all count, and `Sales YoY %` ends in YoY.

If a term comes first in one name and last in another, it's mixed. TrailsBI then lists **every** visible measure that starts or ends with that term, including the ones already named the way you want. So `Sales Amount YTD` and `YTD Margin` give two findings, and renaming one of them clears both.

Each finding names the measure and its table. The note names the mixed term and where it is in this measure: "YTD comes first here, last in other names". A measure with two mixed terms, one at each end, has both in its note.

Each term is judged alone. `YTD Margin` next to `Margin PY` gives no finding, because neither term is in both places.

## Why it matters

This is about names. The numbers, speed, refresh and model size aren't affected, and the severity is info.

- **People**: in a list sorted by name, `Margin YTD` sits next to `Margin`, while `YTD Margin` sits under Y. Someone who finds one may not know the other kind exists, and may build it again.
- **Copilot and other AI tools**: measure names are part of what they use to choose a measure. Microsoft advises names that clearly say what a measure calculates. A regular pattern makes it easier to see that `Margin YTD` is a version of `Margin`. Microsoft doesn't prescribe a position for these terms, and a mixed position alone is unlikely to cause a wrong answer.

## Example

**Before:** YTD is a suffix in one measure and a prefix in another. Both are listed, with the notes "YTD comes last here, first in other names" and "YTD comes first here, last in other names".

```tmdl
table Sales

	measure 'Sales Amount' = SUM(Sales[Amount])

	measure Margin = SUM(Sales[Margin Amount])

	measure 'Sales Amount YTD' = TOTALYTD([Sales Amount], 'Date'[Date])

	measure 'YTD Margin' = TOTALYTD([Margin], 'Date'[Date])

	measure 'Margin PY' = CALCULATE([Margin], SAMEPERIODLASTYEAR('Date'[Date]))
```

**After:** only the name of the fourth measure is different. Every term is now a suffix, and nothing is listed.

```tmdl
table Sales

	measure 'Sales Amount' = SUM(Sales[Amount])

	measure Margin = SUM(Sales[Margin Amount])

	measure 'Sales Amount YTD' = TOTALYTD([Sales Amount], 'Date'[Date])

	measure 'Margin YTD' = TOTALYTD([Margin], 'Date'[Date])

	measure 'Margin PY' = CALCULATE([Margin], SAMEPERIODLASTYEAR('Date'[Date]))
```

## How to fix it

**Renaming a measure can break reports.** Reports in other files that use this model keep asking for the old name. So do DAX queries and Excel formulas that name the measure. Before you start, open TrailsBI's Lineage view to see what uses each measure, and list the other reports connected to the model.

First choose the position. A suffix is the usual choice: SQLBI's naming conventions use it, and it keeps each version next to its base measure. If nearly all your measures use a prefix, keeping the prefix means fewer renames and clears the finding just as well.

### In Power BI Desktop

1. In the **Data** pane, right-click a measure that has the term in the wrong place and select **Rename**.
2. Type the new name, for example `Margin YTD`, and press Enter. If the name is taken, compare the two measures: they may be the same calculation made twice.
3. Check the measures and visuals that use it. Desktop normally updates the formulas in the model and the visuals in the open report.
4. If the model is prepared for Copilot, select **Prep data for AI** on the **Home** ribbon. Correct the old name in **Add AI instructions**, check that the measure is still selected in **Simplify data schema**, and test any verified answer that shows it.
5. Run TrailsBI again: the findings for that term should be gone. `trailsbi diff` compares the versions before and after, so you can see that only names and references changed.
6. Publish, then open the other reports connected to the model and replace the field where a visual is broken.

### In the TMDL files

This is quicker for many measures, but a text edit changes only what you edit. You have to correct every reference yourself.

1. Save the project in Desktop.
2. In the table's `.tmdl` file, change the name after `measure`. Keep the single quotes around a name with spaces, and leave `lineageTag` as it is.
3. Search the whole project for the old name and correct it in other formulas, perspectives, translations, the `Copilot` folder and the visuals in the report's files.
4. Save the files and select **Apply external changes** in Desktop (August 2026 release or later). This discards anything you haven't saved in Desktop. In an older version, close the project before you edit and open it again after.

**TMDL view** can rename measures too, if you script their table. Microsoft warns that a rename there may break visuals that use the field.

## When to leave it

- Many reports outside your control use the measures. Tidier names are worth less than working reports. Use one position for new measures, and rename the old ones when you change the model for another reason.
- The names are official terms in your company, and people search for them as they are.
- The term means something else in your model, for example `PY` as a country code for Paraguay.

## Good to know

- **Hidden measures don't count.** That goes for a measure that is hidden, one in a hidden table, and one set to `Hidden` in the AI data schema. Don't hide a measure only to clear this finding: a verified answer that uses a hidden field stops working.
- **A term in the middle isn't seen.** `Sales YTD PY` counts only as ending in PY, and `Sales YTD (USD)` doesn't count as ending in YTD.
- **The term has to be a word of its own.** `SalesYTD` isn't seen. Only the letters A to Z are read, so a name such as `YTD 売上` isn't checked either.
- **Different terms for the same thing aren't compared.** `PY Sales` and `Cost LY` both mean last year, but no finding tells you. Choose one of the two anyway.
- **Other terms aren't checked**, such as `PYTD` or `Rolling 12M`. Neither are columns or calculation items.
- **Position doesn't explain the term.** Say in the measure's description what it means, for example whether YTD follows the calendar or the fiscal year.
- **Many versions of many measures?** A calculation group can hold YTD, PY and the rest once, so there are fewer names to keep in step. It's a bigger change than a rename, and it affects how the model works with implicit measures.

## Related rules

- [Abbreviations in visible names](ai-abbreviations.md)
- [Technical names on visible objects](ai-technical-names.md)
- [Visible measures with no description](ai-measure-no-description.md)
- [No two measures should have the same definition](avoid-duplicate-measures.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [DAX naming conventions (SQLBI)](https://docs.sqlbi.com/dax-style/dax-naming-conventions)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Create calculation groups in Power BI](https://learn.microsoft.com/power-bi/transform-model/calculation-groups)
