"""Tests for normalized NBIB loading."""

import json
from pathlib import Path

from bibliography_io import load
from bibliography_io.loaders.nbib import normalize_without_source

DATA = Path(__file__).parents[1] / "data" / "nbib"


def test_load_nbib_fixture() -> None:
    records = load(DATA / "load.nbib")
    expected = json.loads((DATA / "load_expected.json").read_text(encoding="utf-8"))

    assert list(records) == ["000001"]
    assert list(records.values()) == expected


def test_nbib_doi_qualifier_is_removed_during_field_normalization() -> None:
    records = normalize_without_source([{"AID": "10.1234/example [doi]"}])

    assert records[0]["doi"] == "10.1234/example"
