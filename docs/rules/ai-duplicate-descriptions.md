# Same description on several objects

Three or more objects in the model have the same description, so the text can't help a person or Copilot tell them apart.

## What it checks

TrailsBI compares the descriptions of all tables, columns and measures in a model. When three or more have the same text, each one is a finding.

The note, such as `same text on 3 objects: “loaded from the warehouse.”`, says how many objects share the text and shows how it starts. The text is in lower case there, whatever it is in the model, and is cut with "…" after about 60 characters. Findings with the same note normally belong together.

- Upper and lower case, extra spaces and line breaks make no difference. Any other difference does, even a full stop at the end.
- Tables, columns and measures are compared together, across the whole model.
- Hidden objects count too.
- Empty descriptions are ignored, and so are the date tables Power BI makes for auto date/time.

## Why it matters

Nothing is broken. Numbers, speed and refresh stay the same, and the finding is information only. It doesn't change the AI Readiness score.

A description is there to answer "is this the field I need?". People who build reports on your model can see a measure's name and description, but often not its DAX. If `Net Sales`, `Gross Sales` and `Refunds` all say the same thing, they are back to guessing from the names. Repeated text is also a sign that it was pasted or generated in bulk, so it may be wrong for some of the objects.

Copilot uses descriptions for search and for writing DAX queries. It doesn't use them today when it answers a question about the semantic model. Other AI tools that read the model's metadata can see them as well.

It matters most for visible measures and columns that are easy to confuse. On hidden keys it hardly matters.

## Example

**Before:** three findings, each with the note `same text on 3 objects: “sales amount in euros. use with the date table.”`

```tmdl
table Sales

	/// Sales amount in euros. Use with the Date table.
	measure 'Net Sales' = SUM(Sales[Net Amount])

	/// Sales amount in euros. Use with the Date table.
	measure 'Gross Sales' = SUM(Sales[Gross Amount])

	/// Sales amount in euros. Use with the Date table.
	measure Refunds = SUM(Sales[Refund Amount])
```

**After:** no findings. Each description now says what makes that measure different.

```tmdl
table Sales

	/// After discounts and refunds, without VAT, in euros. Use this one for revenue targets.
	measure 'Net Sales' = SUM(Sales[Net Amount])

	/// Before discounts and refunds, without VAT, in euros. Use it to see the effect of discounts.
	measure 'Gross Sales' = SUM(Sales[Gross Amount])

	/// Money paid back to customers, without VAT, in euros. Counted on the refund date, as a positive number.
	measure Refunds = SUM(Sales[Refund Amount])
```

The old text was also wrong for `Refunds`, which isn't a sales amount.

## How to fix it

Changing a description can't break a report or change a number. Start with the visible measures.

1. In Power BI Desktop, open **Model view** and select one of the listed objects in the **Data** pane.
2. In the **Properties** pane, read its **Description**. The other findings with the same text in their note share it.
3. Rewrite it so that it fits only this object. Start with what differs from its neighbours: what is included or left out, which date it uses, the unit, or when to choose it. Copilot reads only the first 200 characters, so don't open every description with the same long sentence.
4. If there is nothing to add to the name, clear the description. An empty one is better than a copied one, but a visible object without a description can appear under other rules.
5. Do the same for the other objects in the group.
6. If two objects really mean the same thing, don't invent a difference. Check in TrailsBI's Lineage view what uses each one, and consider keeping only one. Removing a field breaks the visuals and DAX that use it, so move those to the other field first.
7. Save the project and run TrailsBI again. If you only edited descriptions, `trailsbi diff` against the earlier version should show no other changes.

For measures, **Create with Copilot** under the **Description** box can write a draft from the DAX. It needs a workspace on a Fabric capacity. Read the draft before you keep it: it's based on the formula, and the formula rarely says which measure the business prefers.

### In TMDL

This is quicker for a whole group, because you see the descriptions together. They are the `///` lines directly above each object.

1. Save your work in Desktop, because loading the change later discards unsaved work.
2. Open the `.SemanticModel` folder in a text editor and search `definition` for a few words from the note, with case matching off. Use only a few words, because a long description can run over several `///` lines and be split differently in different places.
3. Rewrite the `///` lines and save. Keep them directly above the object, with the same indentation and no blank line in between.
4. Select **Apply external changes** in Desktop (August 2026 release or later). In an older version, close the project before you edit and open it again after.

## When to leave it

- The text is true and complete for every object that has it. For example, hidden keys in several tables that all say "Key for relationships. Don't use in reports."
- The same column is in several tables on purpose and means the same in each, such as a load time: "When this row was loaded, in UTC."
- The objects are hidden and only the model's developers see them.

Don't change a word or a full stop just to clear the finding. The rule stops, but the descriptions still don't help anyone.

## Good to know

- **Two objects with the same text aren't reported.** The rule starts at three, so a pair of easily confused measures can still share a description.
- **Nearly the same text isn't found.** "The sales amount for Net Sales" and "The sales amount for Gross Sales" are different to this rule, though they say as little.
- **Long texts can look the same in the note.** Two groups whose descriptions start with the same 60 characters or so, and have the same number of objects, get the same note. Read the full descriptions to tell them apart.
- **Other objects aren't compared.** Hierarchies, calculation items and roles can have descriptions too, but this rule doesn't read them.
- **The AI data schema makes no difference here.** Objects you left out of it still count.

## Related rules

- [Descriptions that only restate the name](ai-description-restates-name.md)
- [Descriptions that repeat the DAX](ai-description-restates-dax.md)
- [Descriptions longer than 200 characters](ai-description-too-long.md)
- [Ambiguous columns with no description](ai-ambiguous-no-description.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Frequently asked questions about preparing data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Use Copilot to create measure descriptions](https://learn.microsoft.com/power-bi/transform-model/desktop-measure-copilot-descriptions)
