"""Tests for writing CSV."""

import csv
from io import StringIO


from bibliography_io import to_string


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

    rows = list(csv.reader(StringIO(to_string(records, format="csv"))))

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
        csv.reader(
            StringIO(
                to_string(records, format="csv", sort_fields=False, sort_by_id=False)
            )
        )
    )

    assert rows == [
        ["ID", "ENTRYTYPE", "title", "zeta", "alpha"],
        ["z", "article", "Zulu", "Z", "A"],
        ["a", "article", "Alpha", "z", "a"],
    ]
