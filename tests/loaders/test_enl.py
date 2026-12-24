"""Tests for loading ENL."""

import json
from pathlib import Path

import pytest

from bibliography_io import load, load_raw, loads, loads_raw
from bibliography_io.exceptions import ParseError

DATA = Path(__file__).parents[1] / "data" / "enl"


def test_enl_load_raw_preserves_source_tags_and_repeated_values() -> None:
    source = DATA / "load.enl"
    expected = json.loads((DATA / "load_raw_expected.json").read_text(encoding="utf-8"))

    assert load_raw(source) == expected
    assert loads_raw(source.read_text(encoding="utf-8"), format="enl") == expected


def test_enl_raw_records_keep_tags_without_entrytype() -> None:
    assert loads_raw("%0 Journal Article\n%T Title\n\n%T Other\n", format="enl") == [
        {"0": "Journal Article", "T": "Title"},
        {"T": "Other"},
    ]


def test_enl_second_reference_type_starts_a_new_record() -> None:
    text = "%0 Journal Article\n%T First\n%0 Book\n%T Second\n%0 Report\n"

    assert loads_raw(text, format="enl") == [
        {"0": "Journal Article", "T": "First"},
        {"0": "Book", "T": "Second"},
        {"0": "Report"},
    ]


def test_enl_second_reference_type_in_record_not_starting_with_it_is_an_error() -> None:
    text = "%T First\n%0 Journal Article\n\n%T Second\n%0 Journal Article\n%T Third\n%0 Book\n"

    with pytest.raises(
        ParseError,
        match=(
            r"^ENL line 7 starts a second reference type \(%0\) in the record that "
            r"begins on line 4; separate records with a blank line$"
        ),
    ):
        loads_raw(text, format="enl")


def test_enl_untagged_lines_continue_the_previous_value() -> None:
    text = (
        "%0 Journal Article\n%T A title\n%K first\nsecond\n%K third\nfourth\n"
        "%X First paragraph.\nSecond paragraph.\n%50 of participants improved.\n"
        "%U\nhttps://example.com\n\nline before the first tag\n%0 Book\n%T Other\n"
    )

    assert loads_raw(text, format="enl") == [
        {
            "0": "Journal Article",
            "T": "A title",
            "K": ["first\nsecond", "third\nfourth"],
            "X": "First paragraph.\nSecond paragraph.\n%50 of participants improved.",
            "U": "https://example.com",
        },
        {"0": "Book", "T": "Other"},
    ]


def test_enl_tag_without_value_is_read_as_empty() -> None:
    assert loads_raw("%0\n%T Title\n\n%0   \n%T\n", format="enl") == [
        {"0": "", "T": "Title"},
        {"0": "", "T": ""},
    ]


@pytest.mark.parametrize(
    ("reference_type", "entrytype"),
    [
        ("Journal Article", "article"),
        ("Electronic Article", "article"),
        ("Magazine Article", "article"),
        ("Newspaper Article", "article"),
        ("Book", "book"),
        ("Edited Book", "book"),
        ("Electronic Book", "book"),
        ("Book Section", "incollection"),
        ("Electronic Book Section", "incollection"),
        ("Conference Paper", "inproceedings"),
        ("Conference Proceeding", "inproceedings"),
        ("Conference Proceedings", "inproceedings"),
        ("Inproceedings", "inproceedings"),
        ("Thesis", "phdthesis"),
        ("Report", "techreport"),
        ("Manuscript", "unpublished"),
        ("Unpublished Work", "unpublished"),
        ("Computer Program", "software"),
        ("Dataset", "dataset"),
        ("Generic", "misc"),
        ("Web Page", "misc"),
    ],
)
def test_enl_reference_types(reference_type: str, entrytype: str) -> None:
    records = loads(f"%0 {reference_type}\n%T Title\n", format="enl")

    assert records["000001"]["ENTRYTYPE"] == entrytype


@pytest.mark.parametrize("type_line", ["", "%0\n", "%0   \n", "%0 Unknown Type\n"])
def test_enl_record_without_known_reference_type_is_misc(type_line: str) -> None:
    records = loads(f"{type_line}%T Title\n%V 12\n", format="enl")

    assert records == {
        "000001": {
            "ID": "000001",
            "ENTRYTYPE": "misc",
            "title": "Title",
            "volume": "12",
        }
    }


def test_enl_keywords_split_at_line_breaks() -> None:
    records = loads("%0 Journal Article\n%K first\nsecond\n\n%K third\n", format="enl")

    assert records["000001"]["keywords"] == "first; second"
    assert records["000002"]["keywords"] == "third"


def test_enl_multiline_abstract_keeps_its_line_breaks() -> None:
    records = loads("%0 Journal Article\n%X First.\nSecond.\n", format="enl")

    assert records["000001"]["abstract"] == "First.\nSecond."


def test_enl_reference_type_ignores_surrounding_whitespace() -> None:
    records = loads("%0 Journal Article  \n%T Title\n", format="enl")

    assert records["000001"]["ENTRYTYPE"] == "article"


def test_enl_records_without_blank_line_get_their_own_ids() -> None:
    records = loads("%0 Journal Article\n%T First\n%0 Book\n%T Second\n", format="enl")

    assert records == {
        "000001": {"ID": "000001", "ENTRYTYPE": "article", "title": "First"},
        "000002": {"ID": "000002", "ENTRYTYPE": "book", "title": "Second"},
    }


def test_load_enl_fixture() -> None:
    source = DATA / "load.enl"
    expected = json.loads((DATA / "load_expected.json").read_text(encoding="utf-8"))

    assert load(source) == expected
    assert loads(source.read_text(encoding="utf-8"), format="enl") == expected
