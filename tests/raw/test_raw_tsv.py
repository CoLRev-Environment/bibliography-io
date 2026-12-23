"""Tests for raw TSV loading."""

import json
from pathlib import Path

import pytest

from bibliography_io import UnsupportedFormatError
from bibliography_io import load_raw, loads_raw, to_string

DATA = Path(__file__).parents[1] / "data"


def test_tsv_fixture_load_raw() -> None:
    source = DATA / "tsv" / "load.tsv"
    expected = json.loads(
        (DATA / "tsv" / "load_raw_expected.json").read_text(encoding="utf-8")
    )

    assert load_raw(source) == expected
    assert loads_raw(source.read_text(encoding="utf-8"), format="tsv") == expected
    assert load_raw(DATA / "csv" / "load.csv") == expected


def test_tsv_quoted_cells_may_contain_tabs_line_breaks_and_quotes() -> None:
    text = 'title\tnote\n"A\ttabbed title"\t"First line\nsecond ""quoted"" line"\n'

    assert loads_raw(text, format="tsv") == [
        {"title": "A\ttabbed title", "note": 'First line\nsecond "quoted" line'}
    ]


def test_tsv_commas_and_semicolons_are_part_of_cells() -> None:
    records = loads_raw("author\nDoe, Jane; Smith, John\n", format="tsv")

    assert records == [{"author": "Doe, Jane; Smith, John"}]


def test_tsv_empty_input_and_header_only_return_no_records() -> None:
    assert loads_raw("", format="tsv") == []
    assert loads_raw("title\tyear\n", format="tsv") == []


def test_tsv_writing_is_unsupported() -> None:
    with pytest.raises(UnsupportedFormatError):
        to_string({"a": {"ID": "a", "ENTRYTYPE": "misc"}}, format="tsv")
