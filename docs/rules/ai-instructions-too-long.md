# AI instructions longer than 10,000 characters

The model's AI instructions are over Power BI's limit of 10,000 characters, so you can't rely on Copilot following all of them.

## What it checks

TrailsBI reads `Copilot/Instructions/instructions.md` in the `.SemanticModel` folder, where a Power BI project keeps the AI instructions. It reports the model when the text has more than 10,000 characters. Exactly 10,000 passes.

Spaces, headings and line breaks inside the text count. Blank space at the very start and end doesn't, and a line break counts as one character. The finding names the model, and the note gives the length, such as "12,480 characters".

## Why it matters

Microsoft limits AI instructions to 10,000 characters. Its documentation doesn't say what happens to text over the limit, so don't assume that Copilot reads the rest. If a rule such as "sales means `[Net Sales]`" isn't read, Copilot can answer with a different measure, and nobody sees a warning.

Length is a problem below the limit too. Instructions are guidance that Copilot interprets, not rules it has to follow. Microsoft notes that a few focused instructions can work better than many broad ones, and that conflicts confuse the language model. A long text is more likely to hold two rules that disagree.

This affects only Copilot and data agents that use the model's instructions. Report visuals, refresh and model size don't change.

## Example

Instructions often grow this long when they repeat what the model already says. These are extracts.

**Before:** 12,480 characters. Most of the file is a list of every field.

```text
# Fields
- Sales[Net Amount] is the line amount in USD after discounts.
- Sales[Order Date] is the date the customer placed the order.
- Sales[Load Batch] is technical. Never use it.
(and 150 more lines like these)

# Terms
- Sales and revenue mean [Net Sales].
- When people say revenue, use the Net Sales measure.
- The fiscal year starts on July 1. FY2027 ends on June 30, 2027.
```

**After:** 1,960 characters. Only what the model can't say for itself is left.

```text
# Terms
- Sales and revenue mean [Net Sales].

# Dates
- Use 'Date'[Date], the order date, unless the user asks for another date.
- The fiscal year starts on July 1. FY2027 ends on June 30, 2027.

# Ask first
- If "performance" could mean sales or margin, ask which one.
```

What a field means has moved to the field's description:

```tmdl
table Sales

	/// Line amount in USD, after discounts.
	column 'Net Amount'
		dataType: decimal
		sourceColumn: NetAmount
```

`Load Batch` is left out in **Simplify data schema**, so Copilot doesn't answer data questions with it and the "never use it" line can go. The rule about revenue is written once.

## How to fix it

This doesn't change your measures or reports, but it can change Copilot's answers in every report that uses the model. Before you start, copy the current text somewhere safe, and write down a few questions that Copilot answers correctly today.

1. In Power BI Desktop, select **Prep data for AI** on the **Home** ribbon, then go to **Add AI instructions**. If the tabs are disabled, turn on Q&A for the model first.
2. Copy the text to an editor that counts characters, and work there.
3. Delete repeated rules. Where two rules disagree, decide which one is right.
4. Move what belongs elsewhere:
   - **What one field means:** to its description, in the **Properties** pane of Model view. Copilot uses only the first 200 characters, so put the meaning first.
   - **"Don't use this field":** clear the field in **Simplify data schema**. First check that no verified answer uses it, also as a filter: that answer may stop appearing. Copilot ignores this selection when it creates report pages, searches for data or writes DAX queries, so keep the line if the field matters there.
   - **How to calculate something:** to a measure. The instructions then only have to name it.
   - **Fixes for wrong totals:** to the model. Instructions can't correct a wrong relationship or aggregation.
5. Delete what the instructions can't do: change the look of visuals, turn Copilot features off, or set different rules for each person or report.
6. Group the rest under short headings, such as terms, dates and when to ask. Keep one rule per line, with the exact names of measures and columns.
7. Aim well below 10,000 characters, so there is room for the next rule. Paste the text back, select **Apply**, close the dialog and save the project.
8. Close and reopen the **Copilot** pane. In its skill picker, choose the skill that answers questions about the data. Ask your saved questions again and compare the answers.
9. Run TrailsBI again. The finding goes away at 10,000 characters or fewer. If you changed descriptions or measures, `trailsbi diff` against the earlier version shows exactly what.
10. Publish. If you deploy through Git or a deployment pipeline instead, refresh the model in the service afterwards, because Copilot doesn't get the change until then. For DirectQuery and Direct Lake models, a refresh does this only once a day.

You can also edit `Copilot/Instructions/instructions.md` directly. Save and close the project in Desktop first, so that Desktop doesn't write over your edit, and save the file as UTF-8 without BOM. For a model you edit in the service, open its page and select **Prep data for AI** there.

## When to leave it

If nobody uses Copilot or a data agent with this model, the finding has no effect today. Otherwise, fix it: the text is over a documented limit.

If the instructions are only for a data agent, you can import them into the agent and edit them there (preview). A data source's instructions in a data agent can have 15,000 characters. After the import, the agent stops using all of the model's **Prep data for AI** settings, including verified answers, which aren't imported. The import also overwrites what the agent already had for this model. The model keeps its own text, which Copilot in Power BI still uses, so the finding stays until you shorten that too.

## Good to know

- **Only length is checked.** Passing doesn't mean the instructions are clear or correct. A separate rule looks for names in square brackets that aren't in the model.
- **There is no early warning.** A text of 9,990 characters passes.
- **Splitting the file doesn't help.** The limit is for the model, and instructions can't be set for each report. TrailsBI reads only `instructions.md`.
- **The project may be behind.** TrailsBI reads files, not the service. Instructions changed only in the service aren't seen until they are in the project.
- **Your count may differ a little.** An editor may count each Windows line break as two characters, where TrailsBI counts one.

## Related rules

- [AI instructions refer to fields that don't exist](ai-instructions-unknown-fields.md)
- [No AI instructions](ai-no-instructions.md)
- [Ambiguous columns with no description](ai-ambiguous-no-description.md)
- [No AI data schema](ai-no-schema.md)

## Links

- [Prepare your data for AI: AI instructions](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-instructions)
- [Prepare your data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai)
- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Configure semantic model sources in Fabric data agent](https://learn.microsoft.com/fabric/data-science/semantic-model-best-practices)
