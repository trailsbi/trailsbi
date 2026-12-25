# No AI instructions

Copilot has nothing in writing about your terms, default measures or fiscal year, so it has to guess what a question means.

## What it checks

Each semantic model is checked once, and the finding names the model. TrailsBI reads `Copilot/Instructions/instructions.md` in the `.SemanticModel` folder, where a Power BI project keeps the AI instructions. The note says which case you have:

- **Copilot folder not found**: the project has no `Copilot` folder. Either nothing was set up in **Prep data for AI**, or the project was last saved in an older format (see Good to know).
- **instructions.md is missing or empty**: the folder is there, but the file isn't, or it holds only spaces and blank lines.

Any text is enough to pass. The rule doesn't judge whether the instructions are useful.

## Why it matters

Some of what your team knows isn't in the model. "Revenue" means net sales. The fiscal year starts in July. A lower return rate is good. Without that, Copilot has to guess, and a wrong guess still gives a normal-looking number.

AI instructions are text saved with the model. Copilot uses it when it answers questions about the data. They matter most when a common word fits several measures, when a table has more than one date, or when your calendar isn't the usual one.

They change nothing in your visuals, refresh or model size. If nobody asks Copilot about this model, the finding has no effect today.

## Example

A `Sales` table has two sales measures and two dates (its three amount columns are left out here):

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])

	measure 'Gross Sales' = SUM(Sales[Gross Amount])

	measure 'Return Rate' = DIVIDE(SUM(Sales[Returned Amount]), [Gross Sales])

	column 'Order Date'
		dataType: dateTime
		sourceColumn: OrderDate

	column 'Ship Date'
		dataType: dateTime
		sourceColumn: ShipDate
```

**Before:** there is no `instructions.md`. For "What was revenue in FY2027?", Copilot has to choose the measure, the date and the months of the year.

**After:** the model is the same, and `Copilot/Instructions/instructions.md` says:

```text
## Metrics
- "Sales" and "revenue" mean [Net Sales]. Use [Gross Sales] only when the user says "gross".
- A lower [Return Rate] is better.

## Dates
- Use 'Sales'[Order Date] unless the user asks about shipping.
- The fiscal year starts on July 1 and is named for the year it ends. FY2027 is July 1, 2026 to June 30, 2027.

## Unclear questions
- If the user asks about "performance" without naming a measure, ask whether they mean sales or returns.
```

Each line settles something the model's names can't.

## How to fix it

Instructions don't change your measures or visuals. They do affect Copilot's answers in every report that uses the model.

1. Fix what the model itself can say first: clear names, correct relationships, a date table. Then set up the AI data schema and verified answers. Microsoft advises adding instructions after those two.
2. Collect the questions people ask, and note where Copilot picks the wrong field or period. Write down only what it can't know from the model:
   - what your business words mean, and which measure each one stands for
   - which date to use by default, and when the fiscal year starts
   - which direction is good, for measures where lower is better
   - when to ask the user instead of guessing
3. In Power BI Desktop, select **Prep data for AI** on the **Home** ribbon. If the tabs are disabled, Q&A is off for the model: select **Turn on Q&A**.
4. Go to **Add AI instructions**. If there is text already, keep it: the project may only need saving in the current format. Otherwise enter yours. Keep each rule short, group rules under headings, and write field names exactly as in the model, with measures and columns in square brackets.
5. Select **Apply**, close the dialog, and save the project.
6. Test it. Close and reopen the **Copilot** pane, and use its skill picker to allow only answers about the data. Ask the questions from step 2 and compare the numbers with your report. Reword or reorder the rules that aren't followed, and reopen the pane after each edit. In Desktop, instructions may be ignored when Copilot creates a page or summarizes the model, so don't judge them by that.
7. Run TrailsBI again. This finding should be gone. If a name in square brackets isn't in the model, another rule reports it.
8. Publish. If you deploy through Git or a deployment pipeline instead, refresh the model in the service afterwards, because the change isn't picked up until then. For DirectQuery and Direct Lake models, that refresh picks up changes only once a day.

You can also do this in the Power BI service: open the semantic model's page and select **Prep data for AI** there. Use this for Direct Lake models, because Desktop offers the feature only for import, DirectQuery and local composite models. Your local project won't have the text until you bring it back, for example through Git integration. Do that before you publish from Desktop again, because publishing replaces the model in the service.

Once `instructions.md` exists, you can edit it in a text editor and review its changes in Git like any other file. Save and close the project in Desktop first, so that Desktop doesn't write over your edit. For the first setup, use the dialog, which creates the files for you.

## When to leave it

- Nobody uses Copilot or a data agent with this model.
- The model is small, its names are the words people use, and Copilot already answers their questions correctly. Text that repeats the field names adds nothing.
- The model is only used through a Fabric data agent that has imported its settings or has its own. Write the rules in the agent's [data source instructions](https://learn.microsoft.com/fabric/data-science/semantic-model-best-practices) instead.

Don't add a line of filler to clear the finding.

## Good to know

- **They are guidance, not rules.** Copilot interprets the text and may not follow it. If a number must always leave out canceled orders, put that in the measure.
- **They can't repair the model.** A wrong relationship or aggregation stays wrong, whatever the instructions say.
- **They aren't security.** "Don't show salaries" protects nothing. Use row-level or object-level security.
- **One text for everyone.** Instructions belong to the model, not to a report, and can't differ by user group. Readers can't see them in Power BI or turn them off.
- **They reach further than the AI data schema.** Microsoft lists them as used for report summaries, questions about visuals and data, new report pages and DAX queries, but not for search.
- **The limit is 10,000 characters.** A few clear rules can work better than many broad ones, and rules that conflict confuse Copilot.
- **Older projects can give a false alarm.** Power BI Desktop has saved instructions in the `Copilot` folder since the February 2026 release. Before that they were part of the linguistic schema, in the model's culture file, and TrailsBI doesn't look there. Open **Prep data for AI** in a current Desktop, accept the upgrade if it offers one, check that your text is there, and save the project.
- **The project may be behind.** TrailsBI reads files, not the service. Instructions written only in the service still give the finding.
- **The score:** this rule counts toward the AI Readiness score.

## Related rules

- [AI instructions refer to fields that don't exist](ai-instructions-unknown-fields.md)
- [AI instructions longer than 10,000 characters](ai-instructions-too-long.md)
- [No AI data schema](ai-no-schema.md)
- [No verified answers](ai-no-verified-answers.md)

## Links

- [Prepare your data for AI: AI instructions](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-instructions)
- [Prepare your data for AI: FAQ](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Prepare your data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai)
- [How to write good AI instructions for a semantic model](https://tabulareditor.com/blog/how-to-write-good-ai-instructions-for-a-semantic-model)
