"""Tests for normalized EndNote tagged import (ENW) loading."""

import json
from pathlib import Path

import pytest

from bibliography_io import load, loads

DATA = Path(__file__).parents[1] / "data" / "enw"
FIXTURES = ("google_scholar", "acm", "endnote_export")


@pytest.mark.parametrize("name", FIXTURES)
def test_enw_fixtures_load_normalized(name: str) -> None:
    source = DATA / f"{name}.enw"
    expected = json.loads((DATA / f"{name}_expected.json").read_text(encoding="utf-8"))

    assert load(source) == expected
    assert loads(source.read_text(encoding="utf-8"), format="enw") == expected


@pytest.mark.parametrize(
    ("reference_type", "entrytype"),
    [
        ("Journal Article", "article"),
        ("Electronic Article", "article"),
        ("Book", "book"),
        ("Edited Book", "book"),
        ("Book Section", "incollection"),
        ("Conference Paper", "inproceedings"),
        ("Conference Proceeding", "inproceedings"),
        ("Conference Proceedings", "inproceedings"),
        ("Thesis", "phdthesis"),
        ("Report", "techreport"),
        ("Unpublished Work", "unpublished"),
        ("Computer Program", "software"),
        ("Dataset", "dataset"),
        ("Web Page", "misc"),
    ],
)
def test_enw_reference_types(reference_type: str, entrytype: str) -> None:
    records = loads(f"%0 {reference_type}\n%T Title\n", format="enw")

    assert records["000001"]["ENTRYTYPE"] == entrytype


def test_enw_records_without_blank_line_get_their_own_ids() -> None:
    records = loads("%0 Journal Article\n%T First\n%0 Book\n%T Second\n", format="enw")

    assert records == {
        "000001": {"ID": "000001", "ENTRYTYPE": "article", "title": "First"},
        "000002": {"ID": "000002", "ENTRYTYPE": "book", "title": "Second"},
    }


def test_enw_record_without_reference_type_is_misc() -> None:
    records = loads("%T Title\n", format="enw")

    assert records == {
        "000001": {"ID": "000001", "ENTRYTYPE": "misc", "title": "Title"}
    }


@pytest.mark.parametrize(
    ("reference_type", "fields"),
    [
        ("Journal Article", {"journal": "Container", "issn": "1234-5678"}),
        ("Book", {"series": "Container", "isbn": "1234-5678"}),
        ("Book Section", {"booktitle": "Container", "isbn": "1234-5678"}),
    ],
)
def test_enw_secondary_title_and_isbn_issn_depend_on_reference_type(
    reference_type: str, fields: dict[str, str]
) -> None:
    records = loads(f"%0 {reference_type}\n%B Container\n%@ 1234-5678\n", format="enw")

    assert {key: records["000001"][key] for key in fields} == fields


def test_enw_journal_tags_are_combined_for_articles() -> None:
    records = loads(
        "%0 Journal Article\n%J Journal of Examples\n%B Journal of Examples\n",
        format="enw",
    )

    assert records["000001"]["journal"] == "Journal of Examples"


def test_enw_name_lists_are_joined_with_and() -> None:
    records = loads(
        "%0 Book\n%E Brown, Chris\n%E White, Dana\n%Y Black, Sam\n"
        "%? Grey, Alex\n%H Green, Pat\n",
        format="enw",
    )

    record = records["000001"]
    assert record["editor"] == "Brown, Chris and White, Dana"
    assert record["tertiary_author"] == "Black, Sam"
    assert record["subsidiary_author"] == "Grey, Alex"
    assert record["translated_author"] == "Green, Pat"


def test_enw_year_keeps_text_without_four_digit_year() -> None:
    records = loads("%0 Book\n%D in press\n", format="enw")

    assert records["000001"]["year"] == "in press"


def test_enw_undocumented_tags_are_preserved() -> None:
    records = loads("%0 Book\n%5 Unlisted value\n", format="enw")

    assert records["000001"]["5"] == "Unlisted value"
