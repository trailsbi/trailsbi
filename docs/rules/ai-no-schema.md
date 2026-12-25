# No AI data schema

Copilot chooses from the model's fields with nothing left out for it. A smaller choice makes wrong picks less likely.

## What it checks

Each semantic model is checked once, and the finding names the model. TrailsBI reads `Copilot/schema.json` in the `.SemanticModel` folder, where a Power BI project keeps the AI data schema. The note says which of three cases you have:

- **Copilot/schema.json not found**: the project has no AI data schema file.
- **schema.json hides nothing, so Copilot sees every object**: the file is there, but no table, column, measure, hierarchy or hierarchy level in it has the visibility `Hidden`.
- **schema.json can't be read: what it holds isn't valid**: the file is there, but it's damaged, for example by a hand edit or a merge. TrailsBI can't tell what it hides.

One hidden object is enough to pass. The rule doesn't judge whether you chose the right ones.

## Why it matters

The AI data schema is the list of fields Copilot should use when someone asks a question about the data. Models usually hold more than people ask about: keys, sort columns, helper measures, and several measures that could all be called "sales". With all of them on offer, Copilot can pick a field that is valid but not the one your team means, and the answer looks right.

This affects answers from Copilot, and from Fabric data agents that still read the model's **Prep data for AI** settings. It changes nothing in your reports, refresh or model size. If nobody asks AI questions about this model, the finding has no effect today.

Microsoft's advice is to set the schema first, then verified answers, then AI instructions.

## Example

A `Sales` table has two measures that both answer "what were sales in March 2027?", and an ID nobody asks about:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])

	measure 'Gross Sales' = SUM(Sales[Gross Amount])

	column 'Net Amount'
		dataType: decimal
		sourceColumn: NetAmount

	column 'Gross Amount'
		dataType: decimal
		sourceColumn: GrossAmount

	column 'Order Line ID'
		dataType: int64
		sourceColumn: OrderLineID
```

**Before:** there is no `Copilot/schema.json`, so all five fields are candidates.

**After:** the business means net sales, so the gross fields and the ID are left out. The TMDL stays the same. `Copilot/schema.json` now says:

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/copilot/schema/1.0.0/schema.json",
  "tables": [
    {
      "name": "Sales",
      "visibility": "Visible",
      "columns": [
        { "name": "Net Amount", "visibility": "Visible" },
        { "name": "Gross Amount", "visibility": "Hidden" },
        { "name": "Order Line ID", "visibility": "Hidden" }
      ],
      "measures": [
        { "name": "Net Sales", "visibility": "Visible" },
        { "name": "Gross Sales", "visibility": "Hidden" }
      ]
    }
  ]
}
```

Reports can still use `Gross Sales`. Copilot no longer has it to choose when it answers a data question.

## How to fix it

Leaving a field out of the AI data schema doesn't hide it in the model, so visuals and measures that use it keep working. What can change is Copilot's answers: a question that needs a field you left out may get no answer. If the model has verified answers, keep every field they use, including the fields in their filters, or those answers may stop appearing.

1. In Power BI Desktop, select **Prep data for AI** on the **Home** ribbon. If the tabs are disabled, Q&A is off for the model: select **Turn on Q&A**.
2. Go to **Simplify data schema**.
3. Keep the measures and columns people ask about by name. Clear the rest. Good candidates to clear:
   - keys and IDs
   - columns that exist only to sort another column
   - helper measures that only feed other measures
   - the less wanted of two fields with a similar meaning
4. Select **Apply**, close the dialog, and save the project.
5. Test it. Close and reopen the **Copilot** pane, and use its skill picker to allow only answers about the data. Ask a question that needs a field you kept, then one that needs a field you left out. The first should be answered and the second shouldn't. Also ask for a measure you kept that is built on helpers or columns you left out, and check its number. If Copilot can't answer it, put those fields back.
6. Run TrailsBI again. The finding goes away once `Copilot/schema.json` hides something. `trailsbi diff` against the earlier version should show no change to measures, columns or visuals.
7. Publish. If you deploy through Git or a deployment pipeline instead, refresh the model in the service afterwards, because the change isn't picked up until then. For DirectQuery and Direct Lake models, that refresh picks up changes only once a day.

You can also set the schema in the Power BI service: open the semantic model's page and select **Prep data for AI** there. Use this for Direct Lake models, because Desktop offers the feature only for import, DirectQuery and local composite models. Your local project won't have the change until you bring it back, for example through Git integration.

If the project already has a `schema.json`, you can edit it in a text editor. Save and close the project in Desktop first, so that Desktop doesn't write over your edit. Set `visibility` to `Hidden` on a table, column, measure or hierarchy. The names have to match the model's, and the file has to stay valid JSON. For the first setup, use the dialog, which lists every field for you.

## When to leave it

- Nobody uses Copilot or a data agent with this model.
- The model is small, every visible field has a clear and different meaning, and people ask about all of them. Don't hide a useful field to clear the finding.
- The model is only used through a data agent that has its own schema selection. After you import the settings into the agent, it no longer reads the model's.

## Good to know

- **It isn't security.** Relationships still work across fields you left out, and some Copilot features ignore the schema. Use row-level or object-level security to protect data.
- **Not everything in Copilot uses it.** Creating a report page, searching for data and writing DAX queries work from the whole model. Report summaries and answers taken from a report page don't use it either.
- **Fields hidden in the model** start out left out when you first set up the schema. TrailsBI doesn't count them here: a model that hides its keys but has no `schema.json` still gets the finding.
- **Hierarchies bring their columns along.** If you keep a hierarchy, Copilot still gets its columns, even the ones you cleared in the table. Clear the hierarchy too.
- **Text columns you leave out aren't indexed.** Copilot can't look up their values, such as a product or city name. Keep the text columns whose values people type in questions.
- **Only `Hidden` counts.** `schema.json` also allows `Auto` and `Visible`. A file with only those two gets the finding.
- **A damaged file hides nothing for TrailsBI.** While `schema.json` can't be read, other rules count the fields it hides as visible. TrailsBI also prints a warning with the line and column of the error.
- **The project may be behind.** TrailsBI reads files, not the service. A schema set only in the service isn't seen until it's in the project. The same goes for any schema stored somewhere other than `Copilot/schema.json`.
- **Other rules follow the schema.** Fields you set to `Hidden` there also stop counting as visible in rules such as the one on key and ID columns.

## Related rules

- [Visible key and ID columns](ai-visible-keys.md)
- [Visible helper measures](ai-helper-measures.md)
- [Q&A is off, so Copilot can't index values](ai-qna-disabled.md)
- [No verified answers](ai-no-verified-answers.md)

## Links

- [Prepare your data for AI: AI data schemas](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-data-schema)
- [Prepare your data for AI: FAQ](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Prepare your data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai)
- [SemanticModel definition, with the Copilot folder](https://learn.microsoft.com/rest/api/fabric/articles/item-management/definitions/semantic-model-definition)
