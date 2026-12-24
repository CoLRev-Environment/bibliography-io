"""Tests for loading Excel."""

from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import load

DATA = Path(__file__).parents[1] / "data" / "loaders" / "xlsx"
ORIGINAL_DUPLICATE_FIXTURE = DATA / "duplicate_ids.xlsx"


def test_load_xlsx_rejects_duplicate_ids() -> None:
    pytest.importorskip("pandas")
    with pytest.raises(bibio.DuplicateRecordIDError, match="Id_0001"):
        load(ORIGINAL_DUPLICATE_FIXTURE)


def test_load_xlsx_generic_normalization_preserves_explicit_id(
    tmp_path: Path,
) -> None:
    pytest.importorskip("pandas")
    openpyxl = pytest.importorskip("openpyxl")
    source = tmp_path / "records.xlsx"
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.append(["ID", "ENTRYTYPE", "title", "year"])
    worksheet.append(["spreadsheet-1", "article", "A title", 2023])
    workbook.save(source)

    records = load(source)

    assert records == {
        "spreadsheet-1": {
            "ID": "spreadsheet-1",
            "ENTRYTYPE": "article",
            "title": "A title",
            "year": "2023",
        }
    }


def test_load_xlsx_keeps_integers_in_columns_with_blank_cells(
    tmp_path: Path,
) -> None:
    pytest.importorskip("pandas")
    openpyxl = pytest.importorskip("openpyxl")
    source = tmp_path / "records.xlsx"
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.append(["ID", "ENTRYTYPE", "volume"])
    worksheet.append(["one", "article", 12])
    worksheet.append(["two", "article", None])
    workbook.save(source)

    raw = bibio.load_raw(source)

    assert raw == [
        {"ID": "one", "ENTRYTYPE": "article", "volume": 12},
        {"ID": "two", "ENTRYTYPE": "article", "volume": ""},
    ]
    assert type(raw[0]["volume"]) is int
    assert load(source) == {
        "one": {"ID": "one", "ENTRYTYPE": "article", "volume": "12"},
        "two": {"ID": "two", "ENTRYTYPE": "article"},
    }


def test_loads_rejects_excel_formats() -> None:
    for format_name in ("xls", "xlsx"):
        with pytest.raises(bibio.UnsupportedFormatError, match="from text"):
            bibio.loads("not an excel file", format=format_name)
