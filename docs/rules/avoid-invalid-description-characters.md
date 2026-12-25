# Avoid invalid characters in descriptions

A description contains an invisible control character, usually pasted in with the text. It can show as garbled text or make a deployment fail.

## What it checks

The descriptions of the model, tables, columns, measures, hierarchies and their levels, partitions, calculation items, roles, perspectives, shared expressions, DAX functions, KPIs, calculation groups and data sources, hidden ones included. For a KPI the finding names its measure, and for a calculation group its table; the note says which it is. A description is reported if it contains a control character, anywhere in the text: codes 0 to 31, or 127 to 159. Tabs and line breaks are allowed.

The finding gives the kind of object, its name, and its table if it has one. It has no note, so it doesn't say which character it is or where. A description with several of them gives one finding.

## Why it matters

These characters have no use in a description. They come along when you paste from Word, a web page or an email, or when a script copies descriptions from another system. A common one is the vertical tab (code 11): it's what Word uses for a line break made with **Shift+Enter**. Codes 128 to 159 usually mean that text was read with the wrong encoding: a curly apostrophe from an old Windows file turns into code 146.

- **Deployment.** Tools that deploy through the XMLA endpoint talk to the model in XML. XML 1.0 doesn't allow control characters other than tab and line breaks (it does allow 127 to 159), so the model may be rejected. Tabular Editor's documentation gives the same warning. Whether it fails depends on the tool and the character.
- **Text.** Report authors read descriptions in Power BI. The character can show as a box or make two words run together.

It doesn't change any numbers, refresh or speed. If your model already deploys without errors, this is a quick cleanup, not an emergency.

## Example

`<VT>` stands for the invisible vertical tab, which you can't see in most editors.

Before:

```tmdl
table Sales

	/// Sales after discounts.<VT>Returns are not included.
	measure 'Net Sales' = SUM(Sales[Net Amount])
		formatString: #,##0
```

After:

```tmdl
table Sales

	/// Sales after discounts.
	/// Returns are not included.
	measure 'Net Sales' = SUM(Sales[Net Amount])
		formatString: #,##0
```

The control character is gone and a normal line break takes its place. A space works too.

## How to fix it

Changing a description can't break a visual or a measure.

For one or two objects:

1. In Power BI Desktop, open **Model view** and select the object in the **Data** pane.
2. In the **Properties** pane, clear the whole **Description** box. Deleting only the part that looks wrong can leave the character behind.
3. Type the description again. Don't paste the old text back: the character comes with it.

For many objects, or for anything without a **Description** box, use **TMDL view**. Levels and partitions are in their table's script:

1. Drag the objects from the **Data** pane onto the editor, or right-click one and select **Script TMDL**.
2. Press **Ctrl+F**, turn on the regular expression option, and search for:

   ```text
   [\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F]
   ```

3. Look at each match, and change only those in description lines, which start with `///`. The search also finds these characters in names and formulas, and changing a name can break visuals. Don't use **Replace All**.
4. Replace the character with a space, or with nothing if it sits inside a word. If it stands where an apostrophe, quote or dash should be, type that instead.
5. Select **Preview** to check that only descriptions changed, then **Apply**.

In a PBIP project you can run the same search in Visual Studio Code over the `definition` folder. Save the project in Desktop first, and select **Apply external changes** there when you're done (August 2026 release or later). If the model is saved as `model.bim`, codes 0 to 31 are written as text such as `\u000b` or `\f`, so search for that as well.

Run TrailsBI again to check that the finding is gone. If a script or another system writes your descriptions, clean the text there too, or the character comes back with the next run.

## When to leave it

There's no good reason to keep one. It can wait if the model deploys without errors and the description reads well.

## Good to know

- If the search finds a control character in a name, read [Avoid invalid characters in names](avoid-invalid-name-characters.md) before you change it.
- Other invisible characters, such as the zero-width space and the non-breaking space, aren't control characters and aren't reported. XML allows them.

## Related rules

- [Avoid invalid characters in names](avoid-invalid-name-characters.md)
- [Visible objects with no description](objects-with-no-description.md)
- [Descriptions longer than 200 characters](ai-description-too-long.md)

## Links

- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
- [Avoid Invalid Characters in Descriptions (Tabular Editor)](https://docs.tabulareditor.com/en/kb/bpa-avoid-invalid-characters-descriptions.html)
- [Extensible Markup Language (XML) 1.0: Characters](https://www.w3.org/TR/xml/#charsets)
