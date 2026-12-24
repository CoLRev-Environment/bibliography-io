"""Tests for writing RIS."""

from pathlib import Path

import pytest

from bibliography_io import load_raw, loads_raw, to_string, write

DATA = Path(__file__).parents[1] / "data" / "ris"


def test_ris_write_file_matches_expected_fixture(tmp_path: Path) -> None:
    records = load_raw(DATA / "write_expected.bib")
    output = tmp_path / "written.ris"
    write(records, path=output)
    assert loads_raw(output.read_text(encoding="utf-8"), format="ris") == load_raw(
        DATA / "write_expected.ris"
    )


def test_ris_writer_uses_legacy_order_and_field_mappings() -> None:
    records = {
        "z-record": {
            "ID": "z-record",
            "ENTRYTYPE": "article",
            "title": "Second",
            "author": "Last, First and Other, Author",
            "year": "2020",
            "pages": "12--19",
            "journal": "Journal",
            "volume": "3",
            "number": "2",
            "abstract": "Abstract",
            "url": "https://example.test",
            "doi": "10.1234/example",
            "issn": "1111-2222",
            "isbn": "978-1-2345-6789-0",
            "publisher": "Unsupported",
        },
        "a-record": {
            "ID": "a-record",
            "ENTRYTYPE": "phdthesis",
            "title": "First",
            "year": "UNKNOWN",
        },
    }

    with pytest.warns(UserWarning, match="unsupported RIS field 'publisher'"):
        text = to_string(records, format="ris")

    assert text == (
        "TY  - THES\nTI  - First\nID  - a-record\nER  -\n\n"
        "TY  - JOUR\nTI  - Second\nAU  - Last, First\nAU  - Other, Author\n"
        "PY  - 2020\nSP  - 12\nEP  - 19\nJO  - Journal\nVL  - 3\n"
        "IS  - 2\nN2  - Abstract\nUR  - https://example.test\n"
        "SN  - 1111-2222\nSN  - 978-1-2345-6789-0\nDO  - 10.1234/example\n"
        "ID  - z-record\nER  -"
    )


def test_ris_writer_writes_software_and_dataset_types() -> None:
    records = {
        "data": {"ID": "data", "ENTRYTYPE": "dataset", "title": "Data"},
        "tool": {"ID": "tool", "ENTRYTYPE": "software", "title": "Tool"},
    }

    assert to_string(records, format="ris") == (
        "TY  - DATA\nTI  - Data\nID  - data\nER  -\n\n"
        "TY  - COMP\nTI  - Tool\nID  - tool\nER  -"
    )


def test_ris_writer_warns_for_each_skipped_field_in_each_record() -> None:
    records = {
        "first": {"ID": "first", "ENTRYTYPE": "misc", "publisher": "One"},
        "second": {
            "ID": "second",
            "ENTRYTYPE": "misc",
            "publisher": "Two",
            "keywords": ["keyword"],
        },
    }

    with pytest.warns(UserWarning) as captured:
        to_string(records, format="ris")

    assert len(captured) == 3
    assert [str(warning.message) for warning in captured] == [
        "Skipping unsupported RIS field 'publisher' in record 'first'",
        "Skipping unsupported RIS field 'publisher' in record 'second'",
        "Skipping unsupported RIS field 'keywords' in record 'second'",
    ]
