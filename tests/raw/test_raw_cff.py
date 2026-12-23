"""Tests for raw Citation File Format (CFF) loading."""

import json
import sys
from pathlib import Path

import pytest

from bibliography_io import OptionalBackendUnavailableError, ParseError
from bibliography_io import UnsupportedFormatError
from bibliography_io import load_raw, loads_raw, to_string

pytest.importorskip("yaml")

DATA = Path(__file__).parents[1] / "data" / "cff"
FIXTURES = ("software", "preferred_citation")


@pytest.mark.parametrize("name", FIXTURES)
def test_cff_fixtures_load_raw(name: str) -> None:
    source = DATA / f"{name}.cff"
    expected = json.loads(
        (DATA / f"{name}_raw_expected.json").read_text(encoding="utf-8")
    )

    assert load_raw(source) == expected
    assert loads_raw(source.read_text(encoding="utf-8"), format="cff") == expected


def test_cff_values_are_kept_as_written() -> None:
    text = "cff-version: 1.2.0\nversion: 1.10\ndate-released: 2024-03-15\nissue: 97\n"

    assert loads_raw(text, format="cff") == [
        {
            "cff-version": "1.2.0",
            "version": "1.10",
            "date-released": "2024-03-15",
            "issue": "97",
        }
    ]


def test_cff_empty_input_returns_no_records() -> None:
    assert loads_raw("", format="cff") == []
    assert loads_raw("# no metadata yet\n", format="cff") == []


@pytest.mark.parametrize(
    "text",
    ["- cff-version: 1.2.0\n", "title: Example\n", "cff-version\n"],
    ids=["list", "no-cff-version", "scalar"],
)
def test_cff_without_cff_metadata_raises_parse_error(text: str) -> None:
    with pytest.raises(ParseError, match="No CFF metadata found"):
        loads_raw(text, format="cff")


@pytest.mark.parametrize(
    "text",
    ["cff-version: [1.2.0\n", "cff-version: 1.2.0\n---\ncff-version: 1.2.0\n"],
    ids=["malformed", "several-documents"],
)
def test_cff_invalid_yaml_raises_parse_error(text: str) -> None:
    with pytest.raises(ParseError, match="Could not parse CFF input"):
        loads_raw(text, format="cff")


def test_cff_requires_pyyaml(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "yaml", None)

    with pytest.raises(OptionalBackendUnavailableError, match=r"\[cff\]"):
        load_raw(DATA / "software.cff")


def test_cff_writing_is_unsupported() -> None:
    with pytest.raises(UnsupportedFormatError):
        to_string({"a": {"ID": "a", "ENTRYTYPE": "misc"}}, format="cff")
