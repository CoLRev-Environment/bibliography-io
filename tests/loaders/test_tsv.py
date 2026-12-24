"""Tests for loading TSV."""

import json
from pathlib import Path

from bibliography_io import load, load_raw, loads, loads_raw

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


def test_tsv_fixture_load_normalized() -> None:
    source = DATA / "tsv" / "load.tsv"
    expected = json.loads(
        (DATA / "tsv" / "load_expected.json").read_text(encoding="utf-8")
    )

    assert load(source) == expected
    assert loads(source.read_text(encoding="utf-8"), format="tsv") == expected
    assert load(DATA / "csv" / "load.csv") == expected


def test_tsv_columns_are_normalized_like_csv() -> None:
    records = loads(
        "ID\tType\tAuthors\tPublication Year\tJournal\n"
        "sample2024\tarticle\tDoe, Jane; Smith, John\t2024\tJournal of Examples\n",
        format="tsv",
    )

    assert records == {
        "sample2024": {
            "ID": "sample2024",
            "ENTRYTYPE": "article",
            "author": "Doe, Jane and Smith, John",
            "year": "2024",
            "journal": "Journal of Examples",
        }
    }


def test_tsv_records_without_ids_get_sequential_ids() -> None:
    records = loads("title\tjournal\nFirst\tJournal\nSecond\t\n", format="tsv")

    assert records == {
        "000001": {
            "ID": "000001",
            "ENTRYTYPE": "article",
            "title": "First",
            "journal": "Journal",
        },
        "000002": {"ID": "000002", "ENTRYTYPE": "misc", "title": "Second"},
    }
