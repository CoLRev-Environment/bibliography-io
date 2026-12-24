"""Tests that write every fixture in tests/data/writers and compare exact output.

Fixtures are grouped in one folder per format, named after the format. Each case
consists of these files:

- ``<case>_records.json``: the records to write.
- ``<case>_expected.<format>``: the exact output of ``write()`` and
  ``to_string()``. Excel output is compared by cell values and column widths.
- ``<case>_warnings.json``: the exact warning messages of writing. Absent when
  writing must not warn.
"""

import json
import warnings
from pathlib import Path
from typing import Any

import pytest

from bibliography_io import to_string, write

DATA = Path(__file__).parents[1] / "data" / "writers"
REQUIRED_MODULES = {"xlsx": ("openpyxl", "pandas")}
BINARY_FORMATS = {"xlsx"}

CASES = [
    pytest.param(
        records,
        mode,
        id=f"{records.parent.name}/{records.name.removesuffix('_records.json')}-{mode}",
    )
    for records in sorted(DATA.glob("*/*_records.json"))
    for mode in (
        ("path",) if records.parent.name in BINARY_FORMATS else ("path", "string")
    )
]


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _assert_same_workbook(actual: Path, expected: Path) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    actual_sheet = openpyxl.load_workbook(actual)["Sheet1"]
    expected_sheet = openpyxl.load_workbook(expected)["Sheet1"]

    assert list(actual_sheet.iter_rows(values_only=True)) == list(
        expected_sheet.iter_rows(values_only=True)
    )
    assert {
        column: dimension.width
        for column, dimension in actual_sheet.column_dimensions.items()
    } == {
        column: dimension.width
        for column, dimension in expected_sheet.column_dimensions.items()
    }


def test_every_fixture_file_belongs_to_a_case() -> None:
    problems = []
    for path in sorted(DATA.glob("*/*")):
        name, format_name = path.relative_to(DATA), path.parent.name
        suffixes = ("_records.json", f"_expected.{format_name}", "_warnings.json")
        suffix = next((suffix for suffix in suffixes if path.name.endswith(suffix)), "")
        if not suffix:
            problems.append(f"{name}: not a case file of format {format_name}")
            continue
        case = path.name.removesuffix(suffix)
        if not (path.parent / f"{case}_records.json").exists():
            problems.append(f"{name}: missing {case}_records.json")
        if not (path.parent / f"{case}_expected.{format_name}").exists():
            problems.append(f"{name}: missing {case}_expected.{format_name}")

    assert problems == []


@pytest.mark.parametrize(("records_path", "mode"), CASES)
def test_write_matches_expected_output(
    records_path: Path, mode: str, tmp_path: Path
) -> None:
    format_name = records_path.parent.name
    for module in REQUIRED_MODULES.get(format_name, ()):
        pytest.importorskip(module)
    case = records_path.name.removesuffix("_records.json")
    expected = records_path.with_name(f"{case}_expected.{format_name}")
    warnings_path = records_path.with_name(f"{case}_warnings.json")
    records = _read_json(records_path)
    output = tmp_path / f"written.{format_name}"

    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        if mode == "path":
            write(records, path=output)
        else:
            text = to_string(records, format=format_name)

    assert [str(warning.message) for warning in captured] == (
        _read_json(warnings_path) if warnings_path.exists() else []
    )
    if format_name in BINARY_FORMATS:
        _assert_same_workbook(output, expected)
    elif mode == "path":
        assert output.read_bytes() == expected.read_bytes()
    else:
        assert text == expected.read_bytes().decode("utf-8")
