# SPDX-License-Identifier: Apache-2.0
"""What the review of diff found: a test for each finding."""

from __future__ import annotations

import copy
import json
import shutil
import time

import pytest

from test_diff import MODEL, PAGES, Compare, build, chart, edited, model, swap, text_of, visual
from test_ids import platform, write_json
from test_snapshot import column, level, measure, picked
from trailsbi.cli import read
from trailsbi.impact import impact
from trailsbi.impact_text import markdown, terminal

L = {"kind": "folder", "label": "x"}
S = "tables/Sales.tmdl"


@pytest.fixture
def compare(tmp_path):
    return lambda old=None, new=None: Compare(tmp_path, old, new)


def folder(root):
    return read([str(root)], None)[0]


def swapped(files, *edits):
    return {"files": swap(*edits, files=files)}


def renamed_field(pages, table, old, new):
    entity = json.dumps({"SourceRef": {"Entity": table}}) + ", " + '"Property": '
    out = text_of(pages, f'{entity}"{old}"', f'{entity}"{new}"')
    return text_of(out, f'"queryRef": "{table}.{old}"', f'"queryRef": "{table}.{new}"')


# ---------------------------------------------------------------- 1: many causes


def test_more_than_fifty_causes_are_told(compare):
    def many(old):
        a = "".join(f"\tmeasure A{i} = {i}\n\n" for i in range(55)) if old else ""
        return {**MODEL, "tables/Many.tmdl": "table Many\n\n" + a + "".join(f"\tmeasure B{i} = [A{i}] + {i}\n\n" for i in range(55))}  # fmt: skip

    doc = compare({"files": many(True)}, {"files": many(False)}).doc
    assert len(doc["broken"]) == 55
    assert "5 more causes" in terminal(doc) and "5 more causes" in markdown(doc)


# ---------------------------------------------------------------- 2 and 3: date hierarchies

DAY = "column {}\n\t\tdataType: dateTime\n\t\tlineageTag: c1\n\t\tsourceColumn: Day\n"
LOCAL = (
    "table LocalDateTable_{0}\n\tisHidden\n\tlineageTag: a{0}\n\n\tcolumn Date\n\t\tsourceColumn: [Date]\n\n"
    "\tcolumn Year = YEAR([Date])\n\n\thierarchy 'Date Hierarchy'\n\n\t\tlevel Year\n\t\t\tcolumn: Year\n\n"
    "\tpartition LocalDateTable_{0} = calculated\n\t\tsource = Calendar(Date(2020,1,1), Date(2021,1,1))\n"
)


def year_of(name):
    source = {"Expression": {"SourceRef": {"Entity": "Sales"}}, "Name": "Variation", "Property": name}
    h = {"Expression": {"PropertyVariationSource": source}, "Hierarchy": "Date Hierarchy"}
    return {"HierarchyLevel": {"Expression": {"Hierarchy": h}, "Level": "Year"}}


def dates(name="Day", auto=True, n="1"):
    """The model with automatic date/time, and a visual on the date hierarchy of Sales[Day]."""
    variation = (
        "\n\t\tvariation Variation\n\t\t\tisDefault\n\t\t\trelationship: rv\n"
        f"\t\t\tdefaultHierarchy: LocalDateTable_{n}.'Date Hierarchy'\n"
    )
    files = swap(
        (S, DAY.format("Day"), DAY.format(name) + (variation if auto else "")),
        (S, "measure Unused = 7", f"measure Unused = SUMX(Sales, Sales[{name}].[Year])"),
        ("relationships.tmdl", "Sales.Day", f"Sales.{name}"),
    )
    if auto:
        files["tables/L.tmdl"] = LOCAL.format(n)
        files["relationships.tmdl"] += (
            f"\nrelationship rv\n\tjoinOnDateBehavior: datePartOnly\n\tfromColumn: Sales.{name}\n"
            f"\ttoColumn: LocalDateTable_{n}.Date\n"
        )
    v = chart("v9", "By year", Y=[measure("Sales", "Total")])
    q = {"field": year_of(name), "queryRef": f"Sales.{name}.Variation.Date Hierarchy.Year"}
    v["visual"]["query"]["queryState"]["Category"] = {"projections": [q]}
    return {"files": files, "pages": edited(lambda p: p["one"][1].update(z=v))}


def test_turning_automatic_dates_off_breaks_what_uses_the_hierarchy(compare):
    got = compare(dates(), dates(auto=False))
    assert got.broken() == {("By year", "field"), ("Unused", "dax")}
    assert got.cause("By year") == got.cause("Unused") == ("changed", "Day")
    assert "Unused" in terminal(got.doc)


def test_turning_them_on_fixes_it(compare):
    got = compare(dates(auto=False), dates())
    assert got.broken() == set() and got.broken("fixed") == {("By year", "field"), ("Unused", "dax")}


def test_what_was_broken_stays_already_broken(compare):
    got = compare(dates(auto=False), dates(auto=False))
    assert got.doc["changes"] == [] and got.broken() == set()
    assert got.broken("alreadyBroken") == {("By year", "field"), ("Unused", "dax")}


def test_a_renamed_date_column_is_only_a_rename(compare):
    got = compare(dates(), dates("Ship"))
    assert got.changes() == {("Ship", "column"): ("renamed", "display")} and not got.doc["broken"]


def test_a_regenerated_date_table_is_no_change(compare):
    assert compare(dates(), dates(n="2")).doc["changes"] == []


# ---------------------------------------------------------------- 4: columns that DAX makes


def calendar(name):
    cal = (
        f"table Cal\n\tlineageTag: k\n\n\tcolumn {name}\n\t\tlineageTag: k1\n\t\tsourceColumn: [Date]\n\n"
        '\tpartition Cal = calculated\n\t\tsource = ADDCOLUMNS(CALENDARAUTO(), "Year", YEAR([Date]))\n'
    )
    return {"files": {**MODEL, "tables/Cal.tmdl": cal}}


def value(name):
    col = f"\tcolumn {name}\n\t\tlineageTag: kv\n\t\tsourceColumn: V\n\n\tpartition"
    return model(
        (S, "measure Unused = 7", "measure Unused = SUMX(GENERATESERIES(1, 5), [Value])"),
        ("tables/Region.tmdl", "\tpartition", col),
    )


def test_a_calculated_table_s_own_column_is_renamed(compare):
    got = compare(calendar("Date"), calendar("Day2"))
    assert got.doc["broken"] == [] and [c["change"] for c in got.doc["changes"]] == ["renamed"]


def test_an_unrelated_column_with_a_name_that_dax_makes_is_renamed(compare):
    assert compare(value("Value"), value("Worth")).doc["broken"] == []


def test_a_measure_that_a_made_column_is_named_after_is_renamed(compare):
    def files(name):
        return swap(
            (S, "measure Total =", f"measure {name} ="),
            (S, "[Total] * 2", f"[{name}] * 2"),
            (S, "AddTax([Total])", f"AddTax([{name}])"),
            (
                S,
                "measure Unused = 7",
                f'measure Unused = MAXX(ADDCOLUMNS(Sales, "Total", [{name}]), [Total])',
            ),
        )

    got = compare({"files": files("Total")}, {"files": files("Sum2"), "pages": renamed_field(PAGES, "Sales", "Total", "Sum2")})  # fmt: skip
    assert got.doc["broken"] == []


def test_a_real_use_of_a_renamed_column_still_breaks(compare):
    old = model((S, "measure Unused = 7", "measure Unused = SUMX(Sales, [Amount])"))
    got = compare(old, swapped(old["files"], (S, "column Amount", "column Money"), (S, "SUM(Sales[Amount])", "SUM(Sales[Money])")))  # fmt: skip
    assert ("Unused", "dax") in got.broken()


# ---------------------------------------------------------------- 5: what a partition breaks


def test_a_removed_query_breaks_what_is_made_from_its_tables(compare):
    files = {**MODEL, "expressions.tmdl": MODEL["expressions.tmdl"].split("expression Orders")[0]}
    got = compare(None, {"files": files})
    broken = {(b["kind"], b["name"]) for b in got.doc["broken"]}
    assert {
        ("partition", "Sales"),
        ("table", "Sales"),
        ("measure", "Total"),
        ("visual", "Sales by kind"),
    } <= broken
    assert got.doc["headline"].startswith("6 visuals") and got.cause("Sales by kind") == ("removed", "Orders")


# ---------------------------------------------------------------- 6: the model is gone


def without_model(tmp_path):
    a, b = build(tmp_path / "a"), build(tmp_path / "b")
    shutil.rmtree(b / "Shop.SemanticModel")
    return folder(a), folder(b)


def test_a_model_that_is_gone_breaks_the_report(tmp_path):
    a, b = without_model(tmp_path)
    got = impact(a, b, L, L)
    (x,) = got["broken"]
    assert (x["kind"], x["name"], x["in"]) == ("report", "Shop", "model")
    cause = next(c for c in got["changes"] if c["id"] == x["cause"])
    assert (cause["change"], cause["kind"], cause["effect"]) == ("removed", "semanticModel", "breaks")
    assert got["headline"] == "1 report breaks"
    for text in (terminal(got), markdown(got)):
        assert "semantic model" in text and "can't open without it" in text


def test_a_model_that_comes_back_fixes_it(tmp_path):
    a, b = without_model(tmp_path)
    got = impact(b, a, L, L)
    assert got["broken"] == [] and [x["kind"] for x in got["fixed"]] == ["report"]
    assert [x["kind"] for x in impact(b, b, L, L)["alreadyBroken"]] == ["report"]


def test_a_report_that_turns_to_a_published_model_is_not_broken(compare):
    from test_ids import by_connection

    ref = by_connection("Data Source=powerbi://api.powerbi.com/v1.0/myorg/W;Initial Catalog=M")
    got = compare(None, {"ref_": ref})
    assert got.doc["broken"] == []


# ---------------------------------------------------------------- 7: names in properties

CUST = "table Cust\n\tlineageTag: cu\n\n\tcolumn Name\n\t\tlineageTag: cu1\n\t\tsourceColumn: Name\n"


def two_names(files, name="Name"):
    """The model with a second column called Name, and Region[Name] under another name."""
    files = {**files, "tables/Cust.tmdl": CUST}
    if name != "Name":
        files = swap(("tables/Region.tmdl", "column Name", f"column {name}"), files=files)
        files = {f: t.replace("Region[Name]", f"Region[{name}]") for f, t in files.items()}
    pages = renamed_field(PAGES, "Region", "Name", name)
    return {"files": files, "pages": pages}


def check_only_renamed(got, name="Label"):
    assert [(c["change"], (c["new"] or c["old"])["name"]) for c in got.doc["changes"]] == [("renamed", name)]
    assert got.doc["broken"] == []


def test_column_security_of_another_table_is_no_change(compare):
    def files(name):
        rule = f'Region[{name}] = "West"\n\n\t\tcolumnPermission {name} = none\n\n\ttablePermission Cust\n\n\t\tcolumnPermission Name = none\n'
        return two_names(swap(("roles/R.tmdl", 'Region[Name] = "West"\n', rule)), name)

    check_only_renamed(compare(files("Name"), files("Label")))


def test_perspectives_and_translations_of_another_table_are_no_change(compare):
    def files(name):
        extra = {
            "perspectives/P.tmdl": f"perspective P\n\n\tperspectiveTable Region\n\n\t\tperspectiveColumn {name}\n\n\tperspectiveTable Cust\n\n\t\tperspectiveColumn Name\n",
            "cultures/fr-FR.tmdl": f"cultureInfo fr-FR\n\n\ttranslations\n\n\t\tmodel Model\n\n\t\t\ttable Region\n\n\t\t\t\tcolumn {name}\n\t\t\t\t\tcaption: A\n\n\t\t\ttable Cust\n\n\t\t\t\tcolumn Name\n\t\t\t\t\tcaption: B\n",
        }
        return two_names({**MODEL, **extra}, name)

    check_only_renamed(compare(files("Name"), files("Label")))


def test_the_name_of_a_direct_lake_table_s_source_is_no_name_of_the_model(compare):
    part = "partition Region = entity\n\t\tmode: directLake\n\t\tsource\n\t\t\tentityName: Region\n\t\t\tschemaName: dbo\n\t\t\texpressionSource: Orders"
    old = swap(("tables/Region.tmdl", "partition Region = m\n\t\tmode: import\n\t\tsource = Orders", part))
    new = swap(("tables/Region.tmdl", "table Region", "table Area"), ("roles/R.tmdl", "Region = Region[", "Area = Area["), files=old)  # fmt: skip
    check_only_renamed(
        compare({"files": old}, {"files": new, "pages": text_of(PAGES, '"Region"', '"Area"')}), "Area"
    )


@pytest.mark.parametrize(
    "prop, old, new",
    [
        (
            "alternate",
            "\n\t\talternateOf\n\t\t\tsummarization: sum\n\t\t\tbaseColumn: Region.Name\n",
            "Region.Label",
        ),
        ("group by", "\n\t\trelatedColumnDetails\n\t\t\tgroupByColumn: Kind2\n", None),
    ],
)
def test_properties_that_name_a_renamed_column(compare, prop, old, new):
    extra = {S: MODEL[S].replace("\t\tlineageTag: c2\n", f"\t\tlineageTag: c2\n{old}\n")}
    if new:
        a = two_names({**MODEL, **extra})
        b = two_names({**MODEL, S: extra[S].replace("Region.Name", new)}, "Label")
        check_only_renamed(compare(a, b))
    else:
        files = {**MODEL, S: extra[S].replace("Kind2", "Kind")}
        after = {
            S: files[S]
            .replace("column Kind\n", "column Type\n")
            .replace("groupByColumn: Kind\n", "groupByColumn: Type\n")
        }
        got = compare({"files": files}, {"files": {**files, **after}, "pages": renamed_field(PAGES, "Sales", "Kind", "Type")})  # fmt: skip
        check_only_renamed(got, "Type")


def test_a_real_change_in_column_security_is_still_seen(compare):
    rule = 'Region[Name] = "West"\n\n\t\tcolumnPermission Name = {}\n'
    a, b = (model(("roles/R.tmdl", 'Region[Name] = "West"\n', rule.format(x))) for x in ("none", "read"))
    assert compare(a, b).entry("Region", "tablePermission")["effect"] == "security"


# ---------------------------------------------------------------- 8: calculated tables


def aggregate(name, own="Kind"):
    agg = (
        f"table Agg\n\tlineageTag: ag\n\n\tcolumn {own}\n\t\tlineageTag: ag1\n\t\tsourceColumn: Sales[{name}]\n\n"
        f"\tpartition Agg = calculated\n\t\tsource = VALUES(Sales[{name}])\n"
    )
    files = {**swap((S, "column Kind\n", f"column {name}\n")), "tables/Agg.tmdl": agg}
    pages = edited(lambda p: p["one"][1].update(q=chart("v10", "Agg", Y=[column("Agg", own)])))
    return {"files": files, "pages": renamed_field(pages, "Sales", "Kind", name)}


def test_a_renamed_column_that_a_calculated_table_takes(compare):
    check_only_renamed(compare(aggregate("Kind"), aggregate("Type")), "Type")


def test_a_calculated_table_that_takes_another_column_changed(compare):
    new = aggregate("Kind")
    new["files"] = swap(("tables/Agg.tmdl", "sourceColumn: Sales[Kind]", "sourceColumn: Sales[Amount]"), files=new["files"])  # fmt: skip
    assert compare(aggregate("Kind"), new).entry("Kind", "column")["effect"] == "numbers"


# ---------------------------------------------------------------- 9: slicers


def slicer(v, **more):
    objects = (
        {"general": [{"properties": {"filter": picked("Region", "Name", v)["filter"], **more}}]} if v else {}
    )
    return edited(lambda p: visual(p, "two", "b")["visual"].update(objects=objects))


@pytest.mark.parametrize("a, b", [("'a'", "'b'"), (None, "'a'"), ("'a'", None)])
def test_another_selection_in_a_slicer_changes_the_page_s_numbers(compare, a, b):
    got = compare({"pages": slicer(a)}, {"pages": slicer(b)})
    assert got.entry("Regions")["effect"] == "numbers" and got.details("Regions") == {"selection"}
    assert got.touched("Regions") == {"Taxed", "Regions", "Target"}
    (d,) = got.entry("Regions")["details"]
    assert d["values"][0]["field"] == "Region[Name]"
    assert "selection (Region[Name]" in terminal(got.doc)


def test_a_slicer_s_formatting_is_display(compare):
    got = compare({"pages": slicer("'a'")}, {"pages": slicer("'a'", orientation=1)})
    assert got.details("Regions") == {"formatting"} and got.entry("Regions")["effect"] == "display"


@pytest.mark.parametrize("gone", ["old", "new"])
def test_a_slicer_with_a_selection_that_is_added_or_removed(compare, gone):
    has = slicer("'a'")
    hasnt = copy.deepcopy(has)
    hasnt["two"][1].pop("b")
    got = compare(*({"pages": hasnt if gone == side else has} for side in ("old", "new")))
    assert got.entry("Regions")["effect"] == "numbers" and "Taxed" in got.touched("Regions")


def test_a_slicer_without_a_selection_that_is_added(compare):
    hasnt = edited(lambda p: p["two"][1].pop("b"))
    assert compare({"pages": hasnt}).entry("Regions")["effect"] == "display"


# ---------------------------------------------------------------- 10: what changes no numbers


def projection(p, **more):
    visual(p, "one", "a")["visual"]["query"]["queryState"]["Y"]["projections"][0].update(more)


CARD = {"name": "f", "field": column("Sales", "Kind"), "type": "Categorical"}


@pytest.mark.parametrize(
    "change",
    [
        lambda p: projection(p, active=True),
        lambda p: visual(p, "one", "a").update(filterConfig={"filters": [CARD]}),
        lambda p: visual(p, "one", "a").update(filterConfig={"filters": []}),
        lambda p: p["one"][0].update(filterConfig={"filters": [CARD]}),
    ],
    ids=["active", "a card without a condition", "an empty list", "a card on the page"],
)
def test_what_power_bi_writes_by_itself_is_no_change(compare, change):
    assert compare(None, {"pages": edited(change)}).doc["changes"] == []


@pytest.mark.parametrize("filters", [[], [CARD]])
def test_filters_of_the_report_without_a_condition_are_no_change(compare, filters):
    assert compare(None, {"settings": {"filterConfig": {"filters": filters}}}).doc["changes"] == []


def test_a_filter_that_gets_a_condition_is_numbers(compare):
    with_one = edited(
        lambda p: visual(p, "one", "a").update(filterConfig={"filters": [picked("Sales", "Kind")]})
    )
    got = compare({"pages": edited(lambda p: visual(p, "one", "a").update(filterConfig={"filters": [CARD]}))}, {"pages": with_one})  # fmt: skip
    assert got.entry("Sales by kind")["effect"] == "numbers" and got.details("Sales by kind") == {"filters"}


@pytest.mark.parametrize("key", ["isHiddenInViewMode", "isLockedInViewMode"])
def test_a_filter_that_is_hidden_or_locked_is_display(compare, key):
    got = compare(None, {"pages": edited(lambda p: visual(p, "one", "a").update(filterConfig={"filters": [{**CARD, key: True}]}))})  # fmt: skip
    assert got.entry("Sales by kind")["effect"] == "display" and got.details("Sales by kind") == {
        "filterCards"
    }


def test_a_field_s_name_in_a_visual_is_display(compare):
    got = compare(None, {"pages": edited(lambda p: projection(p, displayName="Money"))})
    assert got.entry("Sales by kind")["effect"] == "display" and got.details("Sales by kind") == {
        "fieldNames"
    }


def test_another_field_is_still_numbers(compare):
    got = compare(None, {"pages": edited(lambda p: projection(p, field=measure("Sales", "Goal")))})
    assert got.entry("Sales by kind")["effect"] == "numbers"


# ---------------------------------------------------------------- 11: what no visual shows


@pytest.mark.parametrize(
    "file, old, new",
    [
        (S, "lineageTag: m1\n", "lineageTag: m1\n\t\tisHidden\n"),
        (S, "lineageTag: c2\n", "lineageTag: c2\n\t\tisHidden\n"),
        (S, "lineageTag: t1\n", "lineageTag: t1\n\tisHidden\n"),
        (S, "lineageTag: m1\n", "lineageTag: m1\n\t\tdisplayFolder: A\n"),
        (S, "lineageTag: c2\n", "lineageTag: c2\n\t\tsourceProviderType: float\n"),
        (S, "lineageTag: c2\n", "lineageTag: c2\n\t\tisAvailableInMdx: false\n"),
        (S, "lineageTag: c2\n", "lineageTag: c2\n\t\tencodingHint: hash\n"),
        (S, "\tpartition Sales = m\n", "\tpartition Sales = m\n\t\tdataView: full\n"),
    ],
)
def test_what_no_visual_shows_has_no_effect(compare, file, old, new):
    got = compare(None, model((file, old, new)))
    (c,) = got.doc["changes"]
    assert c["effect"] == "none" and "look different" not in got.doc["headline"]
    assert "numbers" not in got.doc["headline"]


@pytest.mark.parametrize("edit", [("role R", "role Q"), ("role R\n", "/// Says\nrole R\n")])
def test_a_role_s_name_and_description_have_no_effect(compare, edit):
    got = compare(None, model(("roles/R.tmdl", *edit)))
    (c,) = got.doc["changes"]
    assert (c["effect"], c["touches"]) == ("none", [])


def test_a_role_s_members_are_security(compare):
    got = compare(None, model(("roles/R.tmdl", "role R\n", "role R\n\n\tmember ann@x.com\n\n")))
    assert got.entry("R", "role")["effect"] == "security"


def test_a_hidden_visual_is_display(compare):
    got = compare(None, {"pages": edited(lambda p: visual(p, "one", "a").update(isHidden=True))})
    assert got.entry("Sales by kind")["effect"] == "display"


# ---------------------------------------------------------------- 12: larger effects


@pytest.mark.parametrize(
    "file, old, new, name",
    [
        ("tables/Region.tmdl", "\tpartition Region", "\tpartition More = m\n\t\tmode: import\n\t\tsource = Orders\n\n\tpartition Region", "More"),
        ("tables/CG.tmdl", "\t\tcalculationItem Same", "\t\tcalculationItem X = SELECTEDMEASURE() * 2\n\n\t\tcalculationItem Same", "X"),
        ("tables/Date.tmdl", "lineageTag: l1\n\t\t\tcolumn: Month", "lineageTag: l1\n\t\t\tcolumn: Day", "Month"),
        ("tables/Date.tmdl", "lineageTag: t2\n", "lineageTag: t2\n\tdataCategory: Time\n", "Date"),
        ("tables/Date.tmdl", "lineageTag: c6\n", "lineageTag: c6\n\t\tisKey\n", "Day"),
    ],
)  # fmt: skip
def test_what_can_change_numbers(compare, file, old, new, name):
    got = compare(None, model((file, old, new)))
    (c,) = got.doc["changes"]
    assert ((c["new"] or c["old"])["name"], c["effect"]) == (name, "numbers")
    assert "may show different numbers" in got.doc["headline"]


def test_the_headline_does_not_say_that_none_is_touched_when_some_are(compare):
    got = compare(None, model((S, "\tmeasure Total", "\t/// Says\n\tmeasure Total")))
    assert got.doc["summary"]["touchedVisuals"] == 4
    assert got.doc["headline"] == "Nothing TrailsBI checks breaks, and no visual changes."


def test_the_headline_says_it_when_none_is(compare):
    got = compare(None, model((S, "measure Unused = 7", "measure Unused = 8")))
    assert got.doc["headline"] == "Nothing TrailsBI checks breaks, and no visual is touched."


# ---------------------------------------------------------------- 13: relationships and security

REL = {
    **MODEL,
    "relationships.tmdl": MODEL["relationships.tmdl"]
    + "\nrelationship r2\n\tfromColumn: Sales.RegionKey\n\ttoColumn: Region.Name\n",
}


@pytest.mark.parametrize(
    "new", [MODEL, *(swap(("relationships.tmdl", "relationship r2\n", f"relationship r2\n\t{p}\n"), files=REL) for p in ("isActive: false", "securityFilteringBehavior: bothDirections"))],
    ids=["removed", "inactive", "security both ways"],
)  # fmt: skip
def test_a_relationship_that_carries_security_is_security(compare, new):
    got = compare({"files": REL}, {"files": new})
    (c,) = got.doc["changes"]
    assert (c["kind"], c["effect"]) == ("relationship", "security")
    assert got.doc["headline"] == "Nothing TrailsBI checks breaks. Row-level security changed."


def test_a_relationship_without_a_role_is_numbers(compare):
    got = compare(
        None, model(("relationships.tmdl", "relationship r1\n", "relationship r1\n\tisActive: false\n"))
    )
    assert got.doc["changes"][0]["effect"] == "numbers"


# ---------------------------------------------------------------- 14: broken before, and renamed


def test_what_was_broken_is_still_already_broken_after_a_rename(compare):
    pages = edited(lambda p: p["one"][1].update(q=chart("v10", "Lost", Y=[column("Sales", "Gone")])))
    old = swap((S, "measure Unused = 7", "measure Unused = SUM(Sales[Gone])"))
    new = {k: v.replace("table Sales", "table Orders2").replace("Sales[", "Orders2[").replace("Sales.Day", "Orders2.Day") for k, v in old.items()}  # fmt: skip
    got = compare(
        {"files": old, "pages": pages}, {"files": new, "pages": text_of(pages, '"Sales"', '"Orders2"')}
    )
    assert got.broken() == got.broken("fixed") == set()
    assert got.broken("alreadyBroken") == {("Lost", "field"), ("Unused", "dax")}
    assert [(c["change"], c["kind"]) for c in got.doc["changes"]] == [("renamed", "table")]


# ---------------------------------------------------------------- 15: names that would be more than names

BAD = "x](http://e.com) <img src=x onerror=1> @everyone **B** `c`"


def outside_spans(line):
    import re

    return re.sub(r"(`+)(?!`).*?(?<!`)\1(?!`)", "", line)


def test_a_name_in_a_note_stays_text(compare):
    files = swap((S, "measure Goal = 5\n\t\tlineageTag: m6", f"measure '{BAD}' = 5\n\t\tlineageTag: m5"))
    doc = compare({"files": files}, {"files": files}).doc
    (line,) = [x for x in markdown(doc).splitlines() if "everyone" in x]
    assert not set(outside_spans(line)) & set("@<[*`")
    assert BAD in terminal(doc)


def test_a_name_in_what_was_not_checked_stays_text(tmp_path):
    root = build(tmp_path / "a", tags=False)
    write_json(root / "Shop.Report" / ".platform", {"metadata": {"displayName": BAD}, "config": {}})
    write_json(root / "Shop.Report" / "definition.pbir", {"version": "4.0"})
    (root / "Shop.SemanticModel").rename(root / "Other.SemanticModel")
    d = folder(root)
    lines = [x for x in markdown(impact(d, d, L, L)).splitlines() if "everyone" in x]
    assert lines and all(not set(outside_spans(x)) & set("@<[*`") for x in lines)


def test_control_characters_in_a_note_are_not_printed(compare):
    doc = compare().doc
    bidi = chr(0x202E)
    doc["notes"] = ["a\x1b[31mb" + bidi]
    assert "\x1b" not in terminal(doc) + markdown(doc) and bidi not in terminal(doc) + markdown(doc)


def test_a_property_s_name_stays_text(compare):
    doc = compare(None, model((S, "measure Unused = 7", "measure Unused = 8"))).doc
    doc["changes"][0]["details"] = [{"property": "<img src=x> @everyone | [x](http://e)", "old": 1, "new": 2}]
    (row,) = [x for x in markdown(doc).splitlines() if "everyone" in x]
    assert not set(outside_spans(row)) & set("@<[") and len(row.replace("\\|", "").split("|")) == 5


def test_an_ordinary_note_is_shown_as_it_is(compare):
    doc = compare().doc
    assert (
        "- Not checked: Models that read another semantic model: what they show wasn't followed."
        in markdown(doc)
    )


# ---------------------------------------------------------------- 16: which model, which report


def ws(root, value, names=("A", "B"), reads=True):
    for k in names:
        r = build(root / k, files=swap((S, "measure Goal = 5", f"measure Goal = {value}")), tags=False)
        page = r / "Shop.Report/definition/pages/one/page.json"
        page.write_text(json.dumps({**json.loads(page.read_text()), "displayName": f"Overview {value}"}))
        (r / "Shop.SemanticModel").rename(r / f"{k}.SemanticModel")
        (r / "Shop.Report").rename(r / f"{k}.Report")
        write_json(r / f"{k}.Report/definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{k}.SemanticModel"}}})  # fmt: skip
    return folder(root) if reads else None


def test_a_workspace_s_changes_say_where_they_are(tmp_path):
    doc = impact(ws(tmp_path / "a", 5), ws(tmp_path / "b", 6), L, L)
    for text in (terminal(doc), markdown(doc).replace("`", "")):
        for k in ("A", "B"):
            assert f"measure Goal in Sales (model {k})" in text
            assert f"page Overview 5 to Overview 6 (report {k})" in text


def test_models_of_one_name_are_told_apart_by_their_path(tmp_path):
    def both(root, value):
        for k in ("Dev", "Prod"):
            ws(root / k, value, ("A",), False)
        return folder(root)

    text = terminal(impact(both(tmp_path / "a", 5), both(tmp_path / "b", 6), L, L))
    assert "(model Dev/A/A.SemanticModel)" in text and "(report Prod/A/A.Report)" in text


def test_one_project_does_not_say_it(compare):
    assert "(model" not in terminal(compare(None, model((S, "measure Unused = 7", "measure Unused = 8"))).doc)


# ---------------------------------------------------------------- 17 and 18: findings


def test_findings_of_different_selections_are_not_compared(tmp_path):
    ws(tmp_path / "a", 5)
    one = {"models": ["A"], "reports": [], "workspaces": [], "withReports": False, "filter": None}
    a, b = folder(tmp_path / "a"), read([str(tmp_path / "a")], one)[0]
    for x, y in ((a, b), (b, a)):
        got = impact(x, y, L, L)
        assert got["findings"] == {"new": [], "fixed": []} and got["readiness"] == {"old": None, "new": None}
        assert any("selection" in n for n in got["notes"])
    assert not any("selection" in n for n in impact(a, a, L, L)["notes"])


@pytest.mark.parametrize("old, new", [("Date", "Dates"), ("Sales", "Orders2")])
def test_findings_on_a_renamed_table_s_relationships_are_the_same(compare, old, new):
    files = swap(
        (
            "relationships.tmdl",
            "relationship r1\n",
            "relationship r1\n\tcrossFilteringBehavior: bothDirections\n",
        )
    )
    after = {k: v.replace(f"table {old}\n", f"table {new}\n").replace(f"'{old}'[", f"'{new}'[").replace(f"{old}[", f"{new}[").replace(f"{old}.Day", f"{new}.Day") for k, v in files.items()}  # fmt: skip
    got = compare({"files": files}, {"files": after, "pages": text_of(PAGES, f'"{old}"', f'"{new}"')})
    both = got.doc["findings"]["new"] + got.doc["findings"]["fixed"]
    assert [f for f in both if "→" in f["label"]] == []


# ---------------------------------------------------------------- 19, 21 and 24: pairing


def untitled():
    pages = copy.deepcopy(PAGES)
    for v in pages["one"][1].values():
        v["visual"].get("visualContainerObjects", {}).pop("title", None)
    return pages


def test_a_page_renamed_in_its_file_keeps_its_visuals(compare):
    new = {("uno" if k == "one" else k): v for k, v in untitled().items()}
    new["uno"][0]["name"] = "pOne"
    got = compare({"pages": untitled()}, {"pages": new})
    assert not any(c["change"] in ("added", "removed") for c in got.doc["changes"])


@pytest.mark.parametrize("swap_", [False, True])
def test_a_title_that_is_removed_or_added_is_no_rename(compare, swap_):
    bare = edited(lambda p: visual(p, "one", "a")["visual"]["visualContainerObjects"].pop("title"))
    sides = ({"pages": PAGES}, {"pages": bare})
    got = compare(*(reversed(sides) if swap_ else sides))
    (c,) = got.doc["changes"]
    assert (c["change"], c["effect"]) == ("changed", "display")
    assert [d["property"] for d in c["details"]] == ["title"]
    assert "Sales by kind" in terminal(got.doc)


def other_project(root, name="Store"):
    build(root)
    for k, n in (("SemanticModel", 1), ("Report", 2)):
        (root / f"Shop.{k}").rename(root / f"{name}.{k}")
        platform(root / f"{name}.{k}", f"22222222-aaaa-4bbb-8ccc-00000000000{n}", name)
    write_json(root / f"{name}.Report/definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{name}.SemanticModel"}}})  # fmt: skip
    return folder(root)


def test_one_project_on_each_side_is_compared_whatever_it_is_called(tmp_path):
    got = impact(folder(build(tmp_path / "a")), other_project(tmp_path / "b"), L, L)
    assert {(c["kind"], c["change"]) for c in got["changes"]} == {
        ("report", "renamed"),
        ("semanticModel", "renamed"),
    }


def test_in_a_workspace_a_new_model_is_not_the_one_that_is_gone(tmp_path):
    for k in ("a", "b"):
        ws(tmp_path / k, 5, ("A",), False)
        other_project(tmp_path / k / "X", "X" if k == "a" else "Y")
        for f in (tmp_path / k / "X").glob("*/.platform"):
            d = json.loads(f.read_text())
            d["config"]["logicalId"] = d["config"]["logicalId"].replace(
                "2222", "3333" if k == "a" else "4444"
            )
            f.write_text(json.dumps(d))
    got = impact(folder(tmp_path / "a"), folder(tmp_path / "b"), L, L)
    assert ("semanticModel", "added") in {(c["kind"], c["change"]) for c in got["changes"]}


# ---------------------------------------------------------------- 20: speed


def test_many_changed_relationships_are_fast(tmp_path):
    files, rel = dict(MODEL), ""
    for i in range(40):
        files[f"tables/D{i}.tmdl"] = f"table D{i}\n\n\tcolumn K\n\t\tsourceColumn: K\n"
        rel += f"\nrelationship z{i}\n\tfromColumn: Sales.RegionKey\n\ttoColumn: D{i}.K\n"
    files["relationships.tmdl"] += rel
    fields = {
        "Category": [column("Sales", "Kind")],
        "Y": [measure("Sales", "Total"), level("Date", "Calendar", "Month")],
    }
    pages = {
        f"p{j}": ({"name": f"p{j}"}, {f"v{k}": chart(f"v{k}", **fields) for k in range(30)})
        for j in range(20)
    }
    both = rel.replace("\ttoColumn: D", "\tcrossFilteringBehavior: bothDirections\n\ttoColumn: D")
    a = folder(build(tmp_path / "a", files=files, pages=pages))
    b = folder(build(tmp_path / "b", files={**files, "relationships.tmdl": files["relationships.tmdl"].replace(rel, both)}, pages=pages))  # fmt: skip
    t = time.perf_counter()
    got = impact(a, b, L, L)
    assert len(got["changes"]) == 40
    assert time.perf_counter() - t < 2.5


# ---------------------------------------------------------------- 22 and 23: settings


def test_a_new_theme_is_in_the_headline(compare):
    got = compare(None, {"settings": {"themeCollection": {"baseTheme": {"name": "X"}}}})
    assert got.doc["headline"] == "Nothing TrailsBI checks breaks. Report settings changed."


def test_the_name_of_the_database_is_no_change(compare):
    a, b = (
        {"files": {**MODEL, "database.tmdl": f"database{n}\n\tcompatibilityLevel: 1600\n"}}
        for n in (" abc", "")
    )
    assert compare(a, b).doc["changes"] == []
