# Visible helper measures

These measures look like steps inside other measures. While they're visible, Copilot can answer with a step instead of the final number.

## What it checks

TrailsBI lists a visible measure when either of these is true:

- **Another measure uses it, and no visual or filter does.** A page filter or a report filter counts as a use, the same as a visual. This part runs only when a report that TrailsBI read uses the model. Without one, nothing says what people see.
- **Its name starts with `_` or `.`**, two common ways to mark a helper. These are always listed: with or without a report, even when a visual shows them, and even when no other measure uses them.

A measure isn't listed if it's hidden, if its table is hidden, or if either is set to `Hidden` in the AI data schema (`Copilot/schema.json`).

Each finding names the measure and its table. There is no note.

## Why it matters

A helper is often close to a real answer. If `Gross Margin` is built on `Margin Before Rebates`, both have "margin" in the name and both return a believable amount. Someone who asks Copilot for the margin can get the wrong one, and nothing on the screen looks broken. People who build reports can make the same mistake in the **Data** pane.

The effect is limited to choosing a field. Helpers don't make existing numbers wrong, and hiding them doesn't change speed, size or refresh. If nobody uses Copilot or a data agent with the model, this is only about a tidier field list.

## Example

`Net Sales` and `Gross Margin` are shown in visuals. `Margin Before Rebates` is only a step towards `Gross Margin`.

Before:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Amount])
		formatString: #,0

	measure 'Margin Before Rebates' = [Net Sales] - SUM(Sales[Cost])
		formatString: #,0

	measure 'Gross Margin' = [Margin Before Rebates] + SUM(Sales[Rebate])
		formatString: #,0
```

After:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Amount])
		formatString: #,0

	measure 'Margin Before Rebates' = [Net Sales] - SUM(Sales[Cost])
		formatString: #,0
		isHidden

	measure 'Gross Margin' = [Margin Before Rebates] + SUM(Sales[Rebate])
		formatString: #,0
```

The only difference is `isHidden`. `Gross Margin` returns the same number. `Net Sales` is also used by another measure, but a visual shows it, so it isn't listed.

## How to fix it

First decide what each measure is: would someone ask for it by name? If so, keep it visible (see "When to leave it"). If it's only a step, hide it.

Measures and visuals that use a hidden measure keep working. **Verified answers don't:** Copilot stops returning one that uses a hidden field, in its visual or in its filters. In **Prep data for AI**, open **Verified answers** and check that none uses the measure.

1. In TrailsBI's Lineage view, select the measure to see which measures and visuals use it.
2. In Power BI Desktop, open **Report view**, right-click the measure in the **Data** pane and select **Hide**. For several at once, open **Model view**, select them with **Ctrl**, and turn on **Is hidden** in the **Properties** pane.
3. If the model already has an AI data schema, go to **Prep data for AI** on the **Home** ribbon, open **Simplify data schema**, clear the measure and select **Apply**. Fields hidden in the model are left out automatically only when the schema is first set up.
4. Close and reopen the **Copilot** pane and ask for the final measure. Check that the number matches your report.
5. Save and run TrailsBI again. `trailsbi diff` against the earlier version should show a visibility change for each measure you hid in the model, and nothing broken.

### Hide it from Copilot only

If report authors need the measure, leave it visible in the model and do only steps 3 to 5. The finding goes away too, and `trailsbi diff` shows one change to the model, **Prep data for AI**. Don't clear a measure that a verified answer uses: that answer may stop appearing. Test the measures built on the helper, and select it again if Copilot can't answer them.

### In TMDL

Add one line to the measure, in **TMDL view** or in `definition/tables/<table>.tmdl` of a PBIP project:

```tmdl
		isHidden
```

In **TMDL view**, select **Apply**. If you edit the file, save your work in Desktop first, then select **Apply external changes** there afterwards. It discards anything you haven't saved. Versions before August 2026 need the project closed and opened again.

## When to leave it

- **It's a real measure that no visual shows yet.** `Total Sales` is often the base of `Sales YTD` and `Sales Growth %`. If the reports show only those two, `Total Sales` is listed, but it's what people ask for most. Keep it visible.
- **Its reports weren't read.** Other reports, Excel files or paginated reports may show it.
- **People need it to check the final number**, such as the numerator and denominator of a ratio they review.

## Good to know

- **Without a report, only names are checked.** If no report that TrailsBI read uses the model, it lists only measures that start with `_` or `.`. The same goes for a model beside a report that connects to a published model. An empty list then doesn't mean there are no helpers. Read the model together with its reports for the full check.
- **A dynamic format string counts as use in a measure.** A measure that only picks another measure's format is listed. So is one that a measure reaches through a DAX function. Hiding them is safe.
- **A choice in a field parameter doesn't count as a visual.** A measure that another measure uses, and that people can pick in a field parameter, can be listed although they see it. Keep it visible.
- **Use in a report's own measure counts as use in a measure.** If a report measure is all that uses a model measure, the model measure is listed. That report keeps working after you hide it.
- **Some helpers aren't listed.** A measure used only by a calculated column or a calculation item isn't, unless its name starts with `_` or `.`. The same goes for one that only serves as a KPI's target or status.
- **Renaming a `_` measure isn't a fix.** Without the underscore it can still be listed for its use, and it still looks like an answer to Copilot.
- **Hiding isn't security.** Report authors can choose to show hidden fields, and DAX queries can still use them.
- **Parts of Copilot still see the whole model.** Creating report pages, searching for data and writing DAX queries don't use the AI data schema.
- **A Fabric data agent can have its own copy.** Once it has imported the settings from **Prep data for AI**, it no longer reads them from the model. Import again after you change the schema.

## Related rules

- [No AI data schema](ai-no-schema.md)
- [Visible objects nothing uses](ai-unused-visible.md)
- [Visible sort-order helper columns](ai-visible-sort-helpers.md)
- [Measures not used in the report](measures-not-used-in-reports.md)

## Links

- [Prepare your data for AI: AI data schemas](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-data-schema)
- [Prepare your data for AI: verified answers](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-verified-answers)
- [Optimization guide for Power BI](https://learn.microsoft.com/power-bi/guidance/power-bi-optimization)
- [Configure semantic model sources in Fabric data agent](https://learn.microsoft.com/fabric/data-science/data-agent-semantic-model-sources)
