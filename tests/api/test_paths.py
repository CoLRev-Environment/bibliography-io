"""Tests for format inference and missing paths."""

from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import load, load_primary, load_raw
from bibliography_io.exceptions import ParseError, UnsupportedFormatError


def test_unknown_suffix_raises_unsupported_format(tmp_path: Path) -> None:
    with pytest.raises(UnsupportedFormatError):
        load_raw(tmp_path / "records.unknown")


def test_load_format_can_override_suffix(tmp_path: Path) -> None:
    source = tmp_path / "references.txt"
    source.write_text("TY  - JOUR\nTI  - A title\nER  -", encoding="utf-8")

    assert bibio.load(source, format="ris") == {
        "000001": {"ENTRYTYPE": "article", "ID": "000001", "title": "A title"}
    }


def test_load_df_forwards_format_override(tmp_path: Path) -> None:
    pytest.importorskip("pandas")
    source = tmp_path / "references.txt"
    source.write_text("TY  - JOUR\nTI  - A title\nER  -", encoding="utf-8")

    records = bibio.load_df(source, format="ris")

    assert records.loc["000001", "ENTRYTYPE"] == "article"
    assert records.loc["000001", "title"] == "A title"


def test_missing_file_helpers_return_empty_results(tmp_path: Path) -> None:
    missing = tmp_path / "missing.bib"

    assert bibio.get_nr_records(missing) == 0


def test_missing_path_opt_in_returns_empty_values(tmp_path: Path) -> None:
    missing = tmp_path / "not-created.json"

    assert load_raw(missing, missing_ok=True) == []
    assert load(missing, missing_ok=True) == {}


def test_missing_path_is_strict_by_default(tmp_path: Path) -> None:
    missing = tmp_path / "not-created.json"

    with pytest.raises(FileNotFoundError):
        load_raw(missing)
    with pytest.raises(FileNotFoundError):
        load(missing)


def test_missing_ok_does_not_suppress_non_file_paths(tmp_path: Path) -> None:
    directory = tmp_path / "existing.json"
    directory.mkdir()

    with pytest.raises(FileNotFoundError):
        load_raw(directory, missing_ok=True)
    with pytest.raises(FileNotFoundError):
        load(directory, missing_ok=True)


def test_missing_ok_does_not_suppress_parse_errors(tmp_path: Path) -> None:
    malformed = tmp_path / "malformed.json"
    malformed.write_text("{invalid json", encoding="utf-8")

    with pytest.raises(ParseError):
        load_raw(malformed, missing_ok=True)
    with pytest.raises(ParseError):
        load(malformed, missing_ok=True)


def test_load_primary_keeps_missing_path_behavior(tmp_path: Path) -> None:
    assert load_primary(tmp_path / "not-created.bib") == {}
