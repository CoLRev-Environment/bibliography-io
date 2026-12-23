"""Tests for ENL loading and writing using repository fixtures."""

import json
from pathlib import Path

import pytest

from bibliography_io import load_raw, loads_raw, to_string, write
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


def test_enl_string_writer_maps_supported_fields() -> None:
    records = {
        "example": {
            "ID": "example",
            "ENTRYTYPE": "article",
            "title": "An example",
            "author": "One, A. and Two, B.",
            "year": "2024",
            "journal": "Example Journal",
            "volume": "12",
            "number": "3",
            "pages": "10-20",
            "date": "May 1, 2024",
            "url": "https://example.com",
            "abstract": "A summary",
            "doi": "10.1234/example",
            "keywords": "one; two",
            "editor": "Editor, E.",
            "publisher": "Example Press",
            "address": "Example City",
        }
    }

    text = to_string(records, format="enl")
    parsed = loads_raw(text, format="enl")

    assert text.startswith("%0 Journal Article\n%T An example\n%A One, A.\n%A Two, B.")
    assert parsed == [
        {
            "0": "Journal Article",
            "T": "An example",
            "A": ["One, A.", "Two, B."],
            "D": "2024",
            "B": "Example Journal",
            "V": "12",
            "N": "3",
            "P": "10-20",
            "8": "May 1, 2024",
            "U": "https://example.com",
            "X": "A summary",
            "R": "10.1234/example",
            "K": ["one", "two"],
            "E": "Editor, E.",
            "I": "Example Press",
            "C": "Example City",
        }
    ]


def test_enl_writer_warns_and_skips_unknown_fields() -> None:
    records = {"example": {"ENTRYTYPE": "article", "custom_field": "ignored"}}

    with pytest.warns(
        UserWarning, match="Skipping unsupported ENL field 'custom_field'"
    ):
        text = to_string(records, format="enl")

    assert text == "%0 Journal Article"


@pytest.mark.parametrize(
    ("entrytype", "reference_type"),
    [
        ("software", "Computer Program"),
        ("dataset", "Dataset"),
        ("inproceedings", "Conference Paper"),
        ("proceedings", "Conference Proceeding"),
    ],
)
def test_enl_writer_writes_endnote_reference_types(
    entrytype: str, reference_type: str
) -> None:
    records = {"example": {"ENTRYTYPE": entrytype, "title": "Example"}}

    assert to_string(records, format="enl") == f"%0 {reference_type}\n%T Example"


def test_enl_file_writer(tmp_path: Path) -> None:
    records = [{"ID": "example", "ENTRYTYPE": "article", "title": "An example"}]
    output = tmp_path / "output.enl"

    write(records, path=output)

    assert output.read_text(encoding="utf-8") == "%0 Journal Article\n%T An example"
