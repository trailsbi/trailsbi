"""The Filters pane on the Reports view: what each filter keeps, and whether it is locked or hidden."""

from trailsbi.report import filter_notes
from trailsbi.workspace import _folder_row


def _col(ent, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": ent}}, "Property": prop}}


def _ref(prop):
    return {"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": prop}}


def _where(cond):
    return {
        "Version": 2,
        "From": [{"Name": "s", "Entity": "Store", "Type": 0}],
        "Where": [{"Condition": cond}],
    }


def _in(*vals):
    return {
        "In": {"Expressions": [_ref("Store type")], "Values": [[{"Literal": {"Value": v}}] for v in vals]}
    }


def test_a_picked_value_reads_as_is_and_the_marks_are_kept():
    notes = filter_notes(
        {
            "filters": [
                {
                    "field": _col("Store", "Store type"),
                    "filter": _where(_in("'New Store'")),
                    "isLockedInViewMode": True,
                },
                {"field": _col("Date", "Fiscal Month"), "isHiddenInViewMode": True},
            ]
        }
    )
    assert notes[("column", "Store", "Store type")] == {
        "cond": "is New Store",
        "locked": True,
        "hidden": False,
    }
    assert notes[("column", "Date", "Fiscal Month")] == {"cond": "All", "locked": False, "hidden": True}


def test_conditions_in_words():
    def one(cond):
        return filter_notes([{"field": _col("Store", "Store type"), "filter": _where(cond)}])[
            ("column", "Store", "Store type")
        ]["cond"]

    assert one({"Not": {"Expression": _in("'A'", "'B'")}}) == "is not A or B"
    assert one(_in("'A'", "'B'", "'C'", "'D'")) == "is A, B and 2 more"
    assert (
        one({"Comparison": {"ComparisonKind": 1, "Left": _ref("x"), "Right": {"Literal": {"Value": "10L"}}}})
        == "> 10"
    )
    assert one(_in("null")) == "is (Blank)"
    assert one(_in("datetime'2024-01-31T00:00:00'")) == "is 2024-01-31"
    assert one({"Contains": {"Left": _ref("x"), "Right": {"Literal": {"Value": "'ab'"}}}}) == "contains ab"


def test_the_folder_row_shows_only_a_folder_inside_the_workspace():
    assert _folder_row("Sales.SemanticModel", "") == []
    assert _folder_row("Finance/Sales.SemanticModel", "") == [["Folder", "Finance"]]
    assert _folder_row("Sample Datasets/Sales.SemanticModel", "Sample Datasets") == []
    assert _folder_row("Sample Datasets/Retail/Sales.Report", "Sample Datasets") == [["Folder", "Retail"]]
    # a folder with the item's own name is not one set up for it
    name = "Sample Datasets/Competitive Marketing Analysis/Competitive Marketing Analysis.SemanticModel"
    assert _folder_row(name, "Sample Datasets") == []
    assert _folder_row("Finance/Sales/Sales.Report", "") == [["Folder", "Finance"]]
