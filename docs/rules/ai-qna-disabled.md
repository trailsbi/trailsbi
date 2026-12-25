# Q&A is off, so Copilot can't index values

With Q&A off, Power BI doesn't index the model's text values, so Copilot can miss the names people type in questions.

## What it checks

TrailsBI reads `definition.pbism` in the `.SemanticModel` folder. The finding appears when `settings.qnaEnabled` is `false`. There is one finding per semantic model. It names the model, and the note says **qnaEnabled is false**.

If the file has no `qnaEnabled` setting, or has `"qnaEnabled": null`, the rule doesn't run for that model: the file doesn't say whether Q&A is on.

## Why it matters

Someone asks "How did weather affect visits on Maui?" The word Maui isn't a table, column or measure. It's a value in a text column. To connect the two, Copilot searches an index of the model's text values, and Power BI builds that index only for models with Q&A on.

With Q&A off:

- Copilot's standard data questions aren't available for the model. Microsoft lists Q&A as a requirement for them.
- The tabs in **Prep data for AI** are disabled, so you can't work on the AI data schema or AI instructions there.
- Copilot with Fabric IQ, which people can turn on when they view a report in the service, still runs. Microsoft recommends Q&A for it.
- Fabric data agents lose the value index too, which they use to find the right column value for a filter.

Reports, measures and refresh results don't change. If nobody asks AI questions about this model, the finding has no effect today.

Microsoft is retiring the Q&A experiences, such as the Q&A visual, in February 2027. That isn't a reason to leave the setting off now: it still controls the index. See "Good to know" for what comes after.

## Example

A `Customer` table has a text column that people name values from, such as "sales in Rotterdam in March 2027":

```tmdl
table Customer

	column City
		dataType: string
		sourceColumn: City
```

The TMDL is the same before and after. Only `definition.pbism` differs.

**Before:** Q&A is off, so the city names aren't indexed.

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
  "version": "4.2",
  "settings": {
    "qnaEnabled": false
  }
}
```

**After:** `qnaEnabled` is `true`, so Power BI can index `City` and Copilot can match "Rotterdam" to it.

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
  "version": "4.2",
  "settings": {
    "qnaEnabled": true
  }
}
```

## How to fix it

Turning on Q&A doesn't change tables, measures or visuals. It does make Power BI store an index of text values, and on a DirectQuery model, building it sends queries to your source. If the model holds sensitive text or the source is under load, read "When to leave it" first.

In Power BI Desktop:

1. Go to **File** > **Options and settings** > **Options**.
2. Under **Current File**, select **Data Load**.
3. Select **Turn on Q&A to ask natural language questions about your data**, then **OK**.
4. Save the project and run TrailsBI again. The finding goes away once `qnaEnabled` is `true`.
5. Publish the model, then check the setting in the service, as described below.

There is a shortcut: select **Prep data for AI** on the **Home** ribbon. If Q&A is off, the dialog offers **Turn on Q&A**.

In a text editor: save and close the project in Desktop, set `qnaEnabled` to `true` in `definition.pbism`, and open the project again. Leave the other lines as they are.

In the Power BI service: open the semantic model's settings, expand **Q&A**, select **Turn on Q&A to ask natural language questions about your data**, and choose **Apply**. This changes the published model, not your local project, so the finding stays until the project has the setting too.

To check the result, ask Copilot a question with a value from a text column, such as a city, and look at the filter it used. The first index can take an extra 15 minutes. Until it's ready, Copilot may say that it's syncing with the data model.

## When to leave it

- Nobody uses Copilot or a data agent with this model.
- The text values shouldn't be copied into an index, for example names of patients. If you only need to keep some columns out, turn Q&A on in Desktop and leave those columns out of the AI data schema before you publish: Power BI doesn't index them.
- It's a DirectQuery model on a source that can't take the extra queries, or on one that doesn't support approximate distinct counts. In the second case Power BI doesn't index the columns anyway, but standard data questions and **Prep data for AI** still need Q&A.

## Good to know

- **After February 2027.** Microsoft's data agent documentation says a replacement setting will support value indexing once Q&A is retired. (That page still gives December 2026 as the date.) When it arrives, follow Microsoft's steps for it. This rule only knows `qnaEnabled`.
- **On doesn't mean everything is indexed.** Only text columns are. Values of 100 characters or more are skipped, and the index stops at 5 million values or 1,000 tables and columns. Columns with the fewest distinct values go first, and a column that would pass the limit is skipped whole.
- **The index follows use.** For an import model, a refresh rebuilds it only if Copilot and Q&A were used in the last 14 days. Publishing rebuilds it too. The same 14 days apply to DirectQuery and Direct Lake models, which are indexed at most once a day unless you publish again.
- **Defaults differ.** Q&A is normally on for import models. For DirectQuery you may have to turn it on yourself. Microsoft's pages disagree about Direct Lake, so check the setting.
- **The service may differ from the file.** TrailsBI reads your project, not the published model.
- **`trailsbi diff` shows it under Health.** Comparing the two versions lists this finding as fixed, and the semantic model's settings as changed. There should be no change to measures, columns or visuals.
- **There is a second switch.** `Copilot/settings.json` has its own `indexingEnabled`, which another rule checks.

## Related rules

- [Copilot indexing is turned off](ai-indexing-disabled.md)
- [No AI data schema](ai-no-schema.md)

## Links

- [Prepare your data for AI: FAQ](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Ask data questions with Copilot and Fabric IQ](https://learn.microsoft.com/power-bi/create-reports/copilot-ask-data-question)
- [Data sources for natural language Q&A](https://learn.microsoft.com/power-bi/natural-language/q-and-a-data-sources)
- [Configure semantic model sources in Fabric data agent](https://learn.microsoft.com/fabric/data-science/data-agent-semantic-model-sources)
