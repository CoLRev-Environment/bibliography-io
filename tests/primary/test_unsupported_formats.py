"""Tests for formats excluded from primary-data loading and writing."""

from pathlib import Path

import pytest

from bibliography_io import UnsupportedPrimaryFormatError
from bibliography_io import load_primary, load_primary_df, loads_primary, write

UNSUPPORTED_PRIMARY_FORMATS = (
    "nbib",
    "ris",
    "enl",
    "txt",
    "md",
    "csv",
    "json",
    "xls",
    "xlsx",
)


@pytest.mark.parametrize("format_name", UNSUPPORTED_PRIMARY_FORMATS)
def test_primary_loaders_reject_unsupported_formats(
    format_name: str, tmp_path: Path
) -> None:
    with pytest.raises(UnsupportedPrimaryFormatError):
        loads_primary("", format=format_name)

    path = tmp_path / f"records.{format_name}"
    with pytest.raises(UnsupportedPrimaryFormatError):
        load_primary(path)

    with pytest.raises(UnsupportedPrimaryFormatError):
        load_primary_df(path)


@pytest.mark.parametrize("format_name", UNSUPPORTED_PRIMARY_FORMATS)
def test_primary_writer_rejects_unsupported_formats(
    format_name: str, tmp_path: Path
) -> None:
    with pytest.raises(UnsupportedPrimaryFormatError):
        write(
            {},
            path=tmp_path / f"records.{format_name}",
            primary=True,
        )
