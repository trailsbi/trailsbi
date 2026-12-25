# Visible measures with no description

These measures have no description, so Copilot, data agents and report authors have to guess from the name which one to use.

## What it checks

Each finding names one measure, with its table, whose description is missing or holds only spaces. There is no note.

A measure is checked when all of these are true:

- the measure isn't hidden
- its table isn't hidden
- neither is set to `Hidden` in the AI data schema (`Copilot/schema.json`)

The rule only asks whether there is a description. Other rules look at what it says.

## Why it matters

Numbers, speed and refresh are the same with or without descriptions. What suffers is the choice of measure. If a model has `Net Sales` and `Gross Sales`, nothing in the names says which one your company calls "sales". The DAX shows how each is calculated, not which one to use.

How much it matters depends on who reads the model:

- **People who build reports** see a measure's name and description when they choose one.
- **Copilot** uses descriptions when it writes DAX queries and when it searches for data. According to Microsoft's current table of features, it doesn't use them to answer questions about the model or to create report pages. That's why this rule doesn't count in the AI Readiness score.
- **Fabric data agents** write DAX from the model's metadata. Microsoft advises describing measures for them.

So this is worth doing first for measures that are easy to confuse. For a measure whose name can be read in only one way, it matters little.

## Example

**Before:** two findings. Nothing says which measure answers "what were sales in March 2027?".

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])
		formatString: #,0

	measure 'Gross Sales' = SUM(Sales[Gross Amount])
		formatString: #,0
```

**After:** no findings. The `///` lines are the descriptions.

```tmdl
table Sales

	/// Revenue in euros after discounts and returns, without VAT. Use for "sales", "revenue" and targets.
	measure 'Net Sales' = SUM(Sales[Net Amount])
		formatString: #,0

	/// List price value in euros, before discounts and returns, without VAT. Use only to work out discount rates.
	measure 'Gross Sales' = SUM(Sales[Gross Amount])
		formatString: #,0
```

Each description gives the meaning, the unit, what is left out, and when to use the measure. Little of that is in the names.

## How to fix it

Adding a description doesn't change any result or visual. Start with measures that have similar names, then the ones people use most.

1. In Power BI Desktop, open **Model view** and select the measure in the **Data** pane.
2. In the **Properties** pane, fill in **Description**. Copilot reads only the first 200 characters, so put them in this order:
   - what the number means for the business
   - its unit or currency
   - what it leaves out
   - when to use it, or which measure to use instead
3. If you don't know what a measure means, ask the person who does. A wrong description is worse than none.
4. Save the project and run TrailsBI again. `trailsbi diff` against the earlier version should show only descriptions as changed.
5. Publish the model, so that people and AI tools get the descriptions.

**Create with Copilot**, under the **Description** box, writes a draft from the DAX. It needs a workspace on a Fabric capacity and a measure without errors. It ignores comments and text in double quotes in the formula. Add the business meaning yourself, because the formula doesn't hold it.

### In TMDL

This is quicker for many measures. Put one or more `///` lines directly above `measure`, with the same indentation and no blank line in between.

- **In TMDL view:** right-click the measure or its table in the **Data** pane, select **Script TMDL to** and a new tab, add the lines, and select **Apply**.
- **In the project's files:** save your work in Desktop first, because loading the change discards unsaved work. Edit the table's file in `definition/tables` in the `.SemanticModel` folder, then select **Apply external changes** in Desktop. Before the August 2026 release, close the project before you edit and open it again afterwards.

### If people shouldn't pick the measure

A measure that only feeds other measures may not need a description. You can hide it instead, which also clears the finding:

- **Hide it in the model.** Visuals and measures that use it keep working, but a Copilot verified answer that uses it stops working. Check in TrailsBI's Lineage view what uses the measure, and check your verified answers.
- **Leave it out of the AI data schema only**, if report authors still need it and Copilot shouldn't answer questions with it. Verified answers may need it there too. This clears the finding but doesn't replace a description: see "Good to know".

## When to leave it

- The name says everything and no other measure is close to it, such as `Order Count` in a small model. "The count of orders" adds nothing.
- Only you build reports on the model, and nobody uses Copilot or a data agent with it.
- The measure is a draft whose meaning may still change.

## Good to know

- **A comment isn't a description.** `//` lines inside the DAX don't count, only the **Description** property, which is `///` in TMDL.
- **Descriptions can go out of date.** Nothing updates them when the DAX changes. Read the description again whenever you edit the measure.
- **They don't replace AI instructions.** To make Copilot take `Net Sales` for "sales" when it answers a question, say so under **Prep data for AI**, on the **Add AI instructions** tab, or leave `Gross Sales` out of the AI data schema.
- **Leaving a measure out of the AI data schema doesn't hide it everywhere.** Copilot's DAX queries and search, the two places where it uses descriptions, read the whole model and ignore the AI data schema. Report authors still see the measure too. If people use it, describe it anyway.
- **Measures made in a report aren't checked here.** The rule reads the semantic model only.
- **Health can show the same measure**, under "Visible objects with no description". One description clears both. That rule ignores the AI data schema, so a measure you only left out there stays on its list.

## Related rules

- [Visible objects with no description](objects-with-no-description.md)
- [Descriptions that only restate the name](ai-description-restates-name.md)
- [Descriptions longer than 200 characters](ai-description-too-long.md)
- [Visible helper measures](ai-helper-measures.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Frequently asked questions about preparing data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Use Copilot to create measure descriptions](https://learn.microsoft.com/power-bi/transform-model/desktop-measure-copilot-descriptions)
- [Configure semantic model sources in Fabric data agent](https://learn.microsoft.com/fabric/data-science/semantic-model-best-practices)
