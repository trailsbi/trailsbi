# AI instructions refer to fields that don't exist

The AI instructions name a field in brackets that the model doesn't have there, so Copilot may ignore that line or choose another field.

## What it checks

TrailsBI reads the AI instructions from `Copilot/Instructions/instructions.md` in the `.SemanticModel` folder. It looks at every name of up to 100 characters in square brackets, and at the table written directly before it, as in `Customer[Region]`. Each finding shows the name, and its note says what's wrong:

| Note | Meaning |
|---|---|
| **not a measure, column, hierarchy or table** | Nothing in the model has this name. Hierarchy levels and calculation items are checked too, so it isn't one of those either. |
| **the table Customer has no field of that name** | The name exists, but not in the table you wrote. The finding reads `[Net Amount] in Customer`. |
| **no table is named Slaes** | The name exists, but the table in single quotes before it doesn't, as in `'Slaes'[Net Sales]`. |

A measure is accepted after any table that exists, because its name is unique in the model. The same goes for a calculation item.

A name that appears several times is listed once, so search the whole text for it. Upper and lower case don't matter, but spaces inside the name do: `[Net  Sales]` with two spaces doesn't match `Net Sales`. Hidden fields count as existing.

Check boxes, Markdown links such as `[Sales glossary](https://example.com)`, web addresses, footnotes and plain numbers in brackets are skipped.

## Why it matters

AI instructions tell Copilot which field your team means by a word. They're plain text, and Copilot interprets them. If a line says to use `[Total Sales]` and the measure is now called `Net Sales`, Copilot has to guess. It may find the right measure, choose a similar one, or write its own calculation. The answer can look right and still use the wrong definition.

The usual causes are a renamed or deleted field, a column moved to another table, a typing mistake, and instructions copied from another model.

Reports, refresh and DAX aren't affected. If nobody asks Copilot about this model, the finding has no effect today. If people do, fix it: the line was written because Copilot needed help there.

## Example

The model has these fields:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])
		formatString: #,0

	column 'Net Amount'
		dataType: decimal
		sourceColumn: NetAmount

	column 'Order Date'
		dataType: dateTime
		sourceColumn: OrderDate

table Customer

	column Region
		dataType: string
		sourceColumn: Region
```

**Before:** the instructions use two old names and one wrong table. TrailsBI lists `[Total Sales]`, `[Sales Region]` and `[Order Date] in Customer`.

```text
- When someone asks about "sales" or "revenue", use [Total Sales].
- For sales by area, group by Customer[Sales Region].
- A month means the calendar month of Customer[Order Date].
```

**After:** all three names match the model, and there are no findings.

```text
- When someone asks about "sales" or "revenue", use [Net Sales].
- For sales by area, group by Customer[Region].
- A month means the calendar month of Sales[Order Date].
```

## How to fix it

First find out what each name should be:

- **Renamed:** use the new name. If you don't know it, compare with an earlier version of the project: `trailsbi diff` shows what changed in the model.
- **Deleted:** point to the field that replaced it, or remove the line. Check that a replacement means the same thing: gross sales isn't a new name for net sales.
- **In another table:** write the table that has the column now. Check that it's the column you mean, because two tables can have columns with the same name.
- **Mistyped:** copy the exact name from the model.
- **Only in a report:** if the name is a report measure, create it in the model or refer to a model measure instead.

Then change the instructions in Power BI Desktop:

1. Select **Prep data for AI** on the **Home** ribbon. If the tabs are disabled, Q&A is off for the model: select **Turn on Q&A**.
2. Go to **Add AI instructions**.
3. Correct every place that uses the name, then select **Apply**.
4. Close the dialog and save the project.
5. Close and reopen the **Copilot** pane, so it reads the new text. In its skill picker, choose **Answers questions about the data**.
6. Ask a question that depends on the line you changed, such as "What was revenue in March 2027?", and check which measure Copilot used.
7. Run TrailsBI again. The name should be gone from the findings.

You can also edit `Copilot/Instructions/instructions.md` in a text editor. Save and close the project in Desktop first, so Desktop doesn't write over your edit. If you deploy through Git or a deployment pipeline, refresh the model in the service afterwards, because the change isn't picked up until then. For DirectQuery and Direct Lake models, that refresh picks up changes only once a day.

**Prep data for AI** is also on the semantic model's page in the service. If you make the change there, your local project needs it too, for example through Git integration. Otherwise the finding stays, and publishing the project can put the old text back.

Editing the instructions doesn't change any visual or measure. Don't rename a field back to clear the finding, because that can break reports that use the new name.

## When to leave it

Leave it when the brackets aren't a field reference:

- a placeholder, such as `[YYYY-MM]`
- the second part of a reference link, such as `[glossary][terms]`

You can write these without brackets if you want the finding gone.

## Good to know

- **Only names in brackets are checked.** "Use Total Sales" gets no finding, even if there is no such measure. Write `[Net Sales]` for measures and `'Customer'[Region]` for columns, so TrailsBI can check them. Microsoft's own example is written this way.
- **A name directly followed by an opening parenthesis isn't checked**, because it looks like a Markdown link. A wrong name there gets no finding. Put a space after the name.
- **Put table names in single quotes.** Without them, a table that doesn't exist gets no finding if the field exists somewhere: `Slaes[Net Sales]` passes. If the table's name has a space, only its last word is read.
- **A table name in brackets passes**, even where you meant a measure: `[Sales]` is accepted if there is a table called `Sales`.
- **Quotes inside the brackets count as part of the name.** Write `'Sales'[Net Sales]`, not `Sales['Net Sales']`.
- **If a name contains `]`**, write that bracket twice, as in DAX: `[Odd]]Name]` for a field called `Odd]Name`.
- **An existing field isn't always one Copilot can use.** The rule doesn't compare the instructions with the AI data schema. If a line names a field, check that you kept it under **Simplify data schema**.
- **Correct names don't guarantee correct answers.** Copilot isn't forced to follow instructions. For a common question that needs one fixed answer, set up a verified answer.
- **The project may be behind.** TrailsBI reads files, not the service. Instructions changed only in the service aren't seen until they're in the project.

## Related rules

- [No AI instructions](ai-no-instructions.md)
- [AI instructions longer than 10,000 characters](ai-instructions-too-long.md)
- [No AI data schema](ai-no-schema.md)

## Links

- [Prepare your data for AI: AI instructions](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-instructions)
- [Prepare your data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai)
- [Prepare your data for AI: FAQ](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
