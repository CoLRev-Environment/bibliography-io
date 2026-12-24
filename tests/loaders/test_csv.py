"""Tests for loading CSV."""

import json
from pathlib import Path

from bibliography_io import load, load_raw, loads

DATA = Path(__file__).parents[1] / "data" / "csv"


def test_csv_load_raw_preserves_source_headers() -> None:
    records = load_raw(DATA / "load.csv")

    assert len(records) == 2
    assert records[0]["PMID"] == "11223344"
    assert records[0]["Title"] == "Paper title"
    assert records[0]["Publication Year"] == "2021"


def test_load_csv_fixture() -> None:
    source = DATA / "load.csv"
    expected = json.loads((DATA / "load_expected.json").read_text(encoding="utf-8"))

    assert load(source) == expected
    assert loads(source.read_text(encoding="utf-8"), format="csv") == expected
