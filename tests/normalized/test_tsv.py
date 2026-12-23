"""Tests for normalized TSV loading."""

import json
from pathlib import Path

from bibliography_io import load, loads

DATA = Path(__file__).parents[1] / "data"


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
