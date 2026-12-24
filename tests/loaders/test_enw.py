"""Tests for loading EndNote import (ENW) files."""

import json
from pathlib import Path

import pytest

from bibliography_io import ParseError, load, load_raw, loads, loads_raw

DATA = Path(__file__).parents[1] / "data" / "enw"
FIXTURES = ("google_scholar", "acm", "endnote_export")


@pytest.mark.parametrize("name", FIXTURES)
def test_enw_fixtures_load_raw(name: str) -> None:
    source = DATA / f"{name}.enw"
    expected = json.loads(
        (DATA / f"{name}_raw_expected.json").read_text(encoding="utf-8")
    )

    assert load_raw(source) == expected
    assert loads_raw(source.read_text(encoding="utf-8"), format="enw") == expected


def test_enw_raw_records_keep_tags_without_entrytype() -> None:
    records = load_raw(DATA / "google_scholar.enw")

    assert records[0]["0"] == "Journal Article"
    assert records[0]["A"] == ["Doe, Jane", "Smith, John A"]
    assert records[0]["@"] == "1234-5678"
    assert "ENTRYTYPE" not in records[0]


def test_enw_continuation_lines_are_joined_with_newlines() -> None:
    records = load_raw(DATA / "endnote_export.enw")

    assert records[0]["K"] == "review methods\nexample studies\nevidence synthesis"
    assert records[0]["X"] == (
        "First paragraph of the abstract.\nSecond paragraph, reporting a 50% reduction."
    )


def test_enw_second_reference_type_starts_a_new_record() -> None:
    text = "%0 Journal Article\n%T First\n%0 Book\n%T Second\n%0 Report\n"

    assert loads_raw(text, format="enw") == [
        {"0": "Journal Article", "T": "First"},
        {"0": "Book", "T": "Second"},
        {"0": "Report"},
    ]


def test_enw_second_reference_type_in_record_not_starting_with_it_is_an_error() -> None:
    text = (
        "%T First\n%0 Journal Article\n\nignored\n%T Second\n%0 Journal Article\n"
        "%T Third\n%0 Book\n"
    )

    with pytest.raises(
        ParseError,
        match=(
            r"^ENW line 8 starts a second reference type \(%0\) in the record that "
            r"begins on line 5; separate records with a blank line$"
        ),
    ):
        loads_raw(text, format="enw")


def test_enw_continuation_after_repeated_tag_extends_last_value() -> None:
    records = loads_raw("%K first\n%K second\nthird\n", format="enw")

    assert records == [{"K": ["first", "second\nthird"]}]


def test_enw_percent_text_without_tag_separator_continues_value() -> None:
    records = loads_raw("%X Results\n%50 of participants improved.\n", format="enw")

    assert records == [{"X": "Results\n%50 of participants improved."}]


def test_enw_tag_without_value_takes_following_line() -> None:
    records = loads_raw("%0 Journal Article\n%K\nkeyword\n", format="enw")

    assert records == [{"0": "Journal Article", "K": "keyword"}]


def test_enw_blank_lines_separate_records_and_crlf_is_accepted() -> None:
    text = "%0 Book\r\n%T First\r\n \r\n%0 Book\r\n%T Second\r\n"

    assert loads_raw(text, format="enw") == [
        {"0": "Book", "T": "First"},
        {"0": "Book", "T": "Second"},
    ]


def test_enw_lines_before_the_first_tag_of_a_record_are_ignored() -> None:
    records = loads_raw("Exported references\n%0 Book\n%T Title\n", format="enw")

    assert records == [{"0": "Book", "T": "Title"}]


def test_enw_empty_input_returns_no_records() -> None:
    assert loads_raw("", format="enw") == []
    assert loads_raw(" \n\n", format="enw") == []


def test_enw_text_without_tags_raises_parse_error() -> None:
    with pytest.raises(ParseError, match="No ENW records found"):
        loads_raw("not an EndNote file\n", format="enw")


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
