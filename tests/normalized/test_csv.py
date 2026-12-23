"""Tests for normalized CSV loading."""

import json
from pathlib import Path

from bibliography_io import load, loads

DATA = Path(__file__).parents[1] / "data" / "csv"


def test_load_csv_fixture() -> None:
    source = DATA / "load.csv"
    expected = json.loads((DATA / "load_expected.json").read_text(encoding="utf-8"))

    assert load(source) == expected
    assert loads(source.read_text(encoding="utf-8"), format="csv") == expected
