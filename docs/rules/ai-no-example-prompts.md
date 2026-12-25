# No example prompts

The model has no example questions saved for Copilot, so people get no hint from you about what they can ask it.

## What it checks

Each semantic model is checked once, and the finding names the model. TrailsBI reads `Copilot/examplePrompts.json` in the `.SemanticModel` folder and looks for at least one prompt with text in it. You get the finding when:

- the file, or the whole `Copilot` folder, isn't there
- the list of prompts is missing, `null` or empty, or holds only blank text
- the file isn't valid JSON, so TrailsBI can't read it

The finding has no note to tell these apart, so look at the file. For a file that isn't valid JSON, TrailsBI also prints a warning, "Could not parse", with the place of the mistake. One prompt is enough to pass. The rule doesn't judge whether the prompts are good or whether Copilot can answer them.

## Why it matters

This is a small one, and the rule has the lowest severity. Numbers, refresh, size and speed are the same without example prompts, and nothing in Microsoft's documentation says that they make Copilot's answers better.

What's at stake is whether people get started. Someone who opens Copilot on a new model doesn't know which questions it can answer, or what your team calls things. A few real questions show both: "net sales", not "revenue", and "by region", not "by territory".

If you have time for only one thing, set up the AI data schema, verified answers or AI instructions first. Those change the answers.

## Example

**Before:** `Copilot/examplePrompts.json` is there, but its list is empty.

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/copilot/examplePrompts/1.0.0/schema.json",
  "prompts": []
}
```

**After:** it holds three questions that use the model's own names.

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/copilot/examplePrompts/1.0.0/schema.json",
  "prompts": [
    "What were net sales by month in 2027?",
    "Which 10 products had the highest net sales last quarter?",
    "Compare net sales by region with the same period last year"
  ]
}
```

Only this file is different. The TMDL stays the same.

## How to fix it

Microsoft's pages describe no screen for this file. **Prep data for AI** has tabs for the data schema, verified answers and AI instructions, but none for example prompts. So edit the file. Microsoft publishes its format, but doesn't say how Desktop treats an edit made by hand, so keep a copy or commit first:

1. Collect three to five questions that people really ask. Use the names of your measures and columns, and cover different things: a total, a trend, a ranking, a comparison.
2. In Power BI Desktop, open the **Copilot** pane and ask each question. Check the number against a report you trust. Reword or drop any question that gets a wrong answer, because an example that fails is worse than none.
3. Save the project and close it in Desktop, so that Desktop doesn't write over your edit.
4. Open `Copilot/examplePrompts.json` in a text editor and add the questions to `prompts`, as in the example. Each is a string of at most 500 characters. If the `Copilot` folder is there but the file isn't, create the file with the content above. If there is no `Copilot` folder, first save something in **Prep data for AI**, such as AI instructions, then look again.
5. Open the project again, save it, and check that your prompts are still in the file.
6. Run TrailsBI again. The finding should be gone. This edit doesn't touch a measure or a visual. To check, run `trailsbi diff` against the earlier version: the only change it lists should be "Prep data for AI" on the semantic model.
7. Publish. If you deploy through Git or a deployment pipeline, refresh the model in the service afterwards, because changes to its AI settings aren't picked up until then.

## When to leave it

- Nobody uses Copilot with this model.
- The model still changes a lot. Prompts that name a measure you rename next week will mislead people.
- Your users already get their example questions somewhere else, such as on the report page or in training.

## Good to know

- **Where the prompts appear isn't documented.** Microsoft lists the file as part of a semantic model and publishes its format, but doesn't say where Copilot shows the prompts. Check in your own tenant before you count on them.
- **The starter buttons in the Copilot pane are something else.** Microsoft describes those as suggestions for common tasks, such as summarizing the page. Seeing them doesn't mean that the model has example prompts.
- **Q&A has its own list.** **Suggest questions**, in the setup menu of a Q&A visual, sets the questions that the Q&A visual shows. Microsoft doesn't say whether they reach this file, and Q&A experiences go away in February 2027.
- **They aren't trigger phrases.** An example prompt suggests a question. It doesn't fix the answer. To make Copilot return a visual you chose, set up a verified answer. The same question can be both.
- **Nothing keeps them up to date.** They are plain text. After you rename or remove a measure or column, read them again. TrailsBI doesn't compare them with the model.
- **The project may be behind.** TrailsBI reads files, not the service. Prompts that exist only in the service aren't seen.

## Related rules

- [No verified answers](ai-no-verified-answers.md)
- [No AI instructions](ai-no-instructions.md)
- [No AI data schema](ai-no-schema.md)

## Links

- [SemanticModel definition, with the Copilot folder](https://learn.microsoft.com/rest/api/fabric/articles/item-management/definitions/semantic-model-definition)
- [The format of examplePrompts.json](https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/copilot/examplePrompts/1.0.0/schema.json)
- [Prepare your data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai)
- [Intro to Q&A tooling](https://learn.microsoft.com/power-bi/natural-language/q-and-a-tooling-intro)
