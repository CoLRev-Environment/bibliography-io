"""Tests for CSV file APIs using the retained CSV fixture."""

import csv
from io import StringIO
from pathlib import Path

import pytest

from bibliography_io import load_raw, loads_raw, to_string, write
from bibliography_io.writers.csv import write_csv


DATA = Path(__file__).parents[1] / "data" / "csv"


def test_csv_load_raw_preserves_source_headers() -> None:
    records = load_raw(DATA / "load.csv")

    assert len(records) == 2
    assert records[0]["PMID"] == "11223344"
    assert records[0]["Title"] == "Paper title"
    assert records[0]["Publication Year"] == "2021"


def test_csv_load_write_round_trip(tmp_path: Path) -> None:
    records = load_raw(DATA / "write_expected.bib")
    text = to_string(records, format="csv")
    output = tmp_path / "roundtrip.csv"
    write(records, path=output)

    assert len(loads_raw(text, format="csv")) == len(records)
    assert len(load_raw(output)) == len(records)
    assert output.read_text(encoding="utf-8") == (
        DATA / "write_expected.csv"
    ).read_text(encoding="utf-8")


def test_csv_records_with_brace_typos_write_escaped_bibtex() -> None:
    # id_0006185 is copied from ldd-full-benchmark/cardiac/records_pre_merged.csv;
    # its abstract contains two "{" typos for "(".
    records = load_raw(DATA / "unbalanced_braces.csv")

    with pytest.warns(UserWarning) as caught:
        text = to_string(records, format="bib")

    assert text + "\n" == (DATA / "unbalanced_braces_expected.bib").read_text(
        encoding="utf-8"
    )
    assert [str(warning.message) for warning in caught] == [
        "Escaped unbalanced braces in BibTeX record 'id_0006185' (fields: abstract)",
        "Escaped unbalanced braces in BibTeX record 'stray_and_balanced_braces' "
        "(fields: title, abstract)",
        "Escaped unbalanced braces in BibTeX record 'stray_closing_brace' "
        "(fields: title)",
    ]
    original = {record["ID"]: record for record in records}
    written = {record["ID"]: record for record in loads_raw(text, format="bib")}
    assert written["id_0006185"]["abstract"] == (
        original["id_0006185"]["abstract"]
        .replace("ischaemia {remote", r"ischaemia \{remote")
        .replace("RIPost {33.2", r"RIPost \{33.2")
    )
    for field in ("title", "abstract"):
        assert (
            written["balanced_braces_only"][field]
            == (original["balanced_braces_only"][field])
        )


def test_csv_table_writer_uses_legacy_columns_and_sorts_rows() -> None:
    records = {
        "z": {
            "ID": "z",
            "ENTRYTYPE": "article",
            "title": "Zulu",
            "z_extra": "last",
            "a_extra": "",
            "empty": None,
        },
        "a": {
            "ID": "a",
            "ENTRYTYPE": "book",
            "title": "Alpha",
            "z_extra": "first",
            "a_extra": "",
            "empty": "",
        },
    }

    rows = list(csv.reader(StringIO(write_csv(records))))

    assert rows == [
        ["ID", "ENTRYTYPE", "title", "z_extra"],
        ["a", "book", "Alpha", "first"],
        ["z", "article", "Zulu", "last"],
    ]


def test_csv_writer_can_preserve_input_field_and_record_order() -> None:
    records = {
        "z": {
            "ID": "z",
            "ENTRYTYPE": "article",
            "title": "Zulu",
            "zeta": "Z",
            "alpha": "A",
        },
        "a": {
            "ID": "a",
            "ENTRYTYPE": "article",
            "title": "Alpha",
            "alpha": "a",
            "zeta": "z",
        },
    }

    rows = list(
        csv.reader(StringIO(write_csv(records, sort_fields=False, sort_by_id=False)))
    )

    assert rows == [
        ["ID", "ENTRYTYPE", "title", "zeta", "alpha"],
        ["z", "article", "Zulu", "Z", "A"],
        ["a", "article", "Alpha", "z", "a"],
    ]
