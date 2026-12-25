# No verified answers

Copilot has no approved visuals for this model, so even the questions people ask most get an answer it works out by itself.

## What it checks

Each semantic model is checked once, and the finding names the model. There is no note.

TrailsBI looks in `Copilot/VerifiedAnswers` in the `.SemanticModel` folder, where a Power BI project keeps verified answers. Each answer has a folder of its own with a `definition.json` file. The rule reports the model when there is no such file: the `Copilot` folder is missing, or `VerifiedAnswers` holds nothing but its `version.json`.

One answer is enough to pass. The rule doesn't open it, so it can't say whether its trigger phrases are good or whether it still works.

## Why it matters

A verified answer is a visual you approved, linked to the phrases people use to ask for it. When a question matches a phrase, or means the same, Copilot returns that visual with a checkmark. Without one, Copilot picks the fields, the grouping and the filters each time. The result can be a valid number that answers a different question, and it can differ from one time to the next.

This matters most for a few questions: the ones asked every week, and the ones with a word that has two meanings in your model. It changes nothing in your reports, refresh or model size. If nobody asks Copilot about this model, the finding has no effect today.

## Example

A retail model has sales by product category and by region. People ask for "sales by area" and mean the region.

**Before:** the project has no answers. Copilot may read "area" as product area and list categories.

```text
Shop.SemanticModel/
	Copilot/
		VerifiedAnswers/
			version.json
```

**After:** a bar chart of `Net Sales` by `Region` is a verified answer, with these trigger phrases:

```text
sales by area
sales by region
net sales per region
which region sells the most
how are sales split across regions
```

The project now has a folder for it. Power BI chooses the folder's name:

```text
Shop.SemanticModel/
	Copilot/
		VerifiedAnswers/
			definitions/
				<id of the answer>/
					definition.json
			version.json
```

The difference is that "sales by area" now leads to the chart you chose. A question such as "sales by area for March 2027" can use it too, if the report has a date filter without a value and you make it available to users.

## How to fix it

Adding a verified answer doesn't change your report or your measures. It does change what Copilot shows in every report that uses the model, so check the visual's numbers first.

1. List the five or ten questions people ask most, in their own words. Start with those that Copilot gets wrong.
2. In Power BI Desktop, select **Prep data for AI** on the **Home** ribbon. If the dialog offers **Turn on Q&A**, select it: these features need it. If you use **Simplify data schema**, set it up before the answers, and keep every field they need, also the ones in filters.
3. Go to a report page and find, or build, a visual that answers one of the questions. Check that:
   - none of its fields, including those in filters, is hidden in the model
   - it uses measures from the model, not from the report
   - its type is supported. Custom visuals, text boxes, Q&A visuals, narratives, key influencers, decomposition trees, and R and Python visuals aren't.
4. Look at the slicers on the page, and at the filters on the visual, the page and the report. A value you leave set can be saved in the answer, and people can't change it from Copilot. Clear the ones that shouldn't always apply. In the setup dialog, **Applied to this visual** shows what is saved.
5. Open the visual's **...** menu and select **Set up a verified answer**.
6. Add five to seven trigger phrases, as people would type them. Different wording of the same question is matched for you. A different measure or grouping isn't, so give that its own answer.
7. To let people narrow the answer, select up to three filters under **Available to users**. Only filters that are already in the report, have no value, and aren't locked or hidden are listed there. Slicers and relative date filters, such as the last three months, can't be used.
8. Select **Apply**, and save the project.
9. Test it. Close and reopen the **Copilot** pane, and use its skill picker to allow only answers about the data. Ask with a trigger phrase, then in other words. Look for the checkmark and the matched phrase, and compare the number with your report.
10. Run TrailsBI again. The finding is gone once the first answer is in the project.
11. Publish from Desktop. Changes usually take about 15 minutes to appear in the service.

You can also do this in the Power BI service. Open a report in edit mode, in a workspace with Copilot, and use the same menu on the visual. You need permission to edit the semantic model. This is the way for Direct Lake models, which Desktop doesn't support here.

Don't write the files by hand. Microsoft's documentation of the folder doesn't describe what these files must hold. To change phrases and filters, or to delete an answer, go to **Prep data for AI** > **Verified answers**.

## When to leave it

- Nobody uses Copilot with this model.
- The model is still changing. Answers depend on its fields, so wait until names and measures have settled.
- The model is only used through a Fabric data agent that has imported its settings. The agent then stops reading the model's verified answers. Use example queries in the agent instead.
- Copilot runs with Fabric IQ enabled. It doesn't return verified answers then.

Don't add an answer nobody needs only to clear the finding.

## Good to know

- **An answer is a copy.** Changing or deleting the visual in the report later doesn't change the answer. To give it a new visual, delete it and set it up again.
- **Changes in the model can stop an answer.** Hiding a field it uses does. After you rename a table, column or measure it uses, update and save the answer again, then test it.
- **AI instructions can get in the way.** An instruction such as "always filter Region to North" can stop a match when the answer doesn't offer that filter.
- **Deployment needs care.** Microsoft says Git integration, deployment pipelines and the REST APIs aren't supported for verified answers. If you deploy that way, refresh the model in the target workspace and test the answers there. TrailsBI can pass the project while the published model has none.
- **It isn't security.** Row-level and object-level security usually keep an answer from people who shouldn't see its data, but Microsoft says not to rely on that. It names the files in Git as one place where such data can show up, so check who can read the repository.
- **The project may be behind.** TrailsBI reads files, not the service. Answers made only in the service still give the finding. They are stored in the published model, and publishing from Desktop replaces that model, so write down their phrases and filters before you publish over it.
- **Limits:** 250 answers per model, and per answer 15 trigger phrases of up to 500 characters and 10 filter permutations.
- **The score:** this rule counts toward the AI Readiness score.

## Related rules

- [No AI data schema](ai-no-schema.md)
- [No example prompts](ai-no-example-prompts.md)
- [No AI instructions](ai-no-instructions.md)
- [Measures defined only in reports](ai-report-measures.md)

## Links

- [Prepare your data for AI: Verified answers](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-verified-answers)
- [Prepare your data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai)
- [Prepare your data for AI: FAQ](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Configure semantic model sources in Fabric data agent](https://learn.microsoft.com/fabric/data-science/semantic-model-best-practices)
