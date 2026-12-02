"""Tests for normalized NBIB loading."""

from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import load
from bibliography_io.loaders.nbib import normalize_without_source

DATA = Path(__file__).parents[1] / "data" / "nbib"


def test_load_nbib_fixture() -> None:
    with pytest.raises(bibio.MissingRecordIDError):
        load(DATA / "load.nbib")


def test_nbib_doi_qualifier_is_removed_during_field_normalization() -> None:
    records = normalize_without_source([{"AID": "10.1234/example [doi]"}])

    assert records[0]["doi"] == "10.1234/example"
