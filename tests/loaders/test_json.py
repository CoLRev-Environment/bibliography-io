"""Tests for loading JSON."""

from pathlib import Path

import bibliography_io as bibio
from bibliography_io import loads, loads_raw


def test_json_load_normalizes_multivalued_fields_by_default() -> None:
    text = """[
      {
        "ENTRYTYPE": "article",
        "ID": "sample",
        "author": ["Ada", "Ada", "Grace"],
        "keywords": ["logic", "logic", "computing"],
        "journal": ["Journal", "Journal", ""],
        "volume": ["", "4", "4"],
        "year": ["2020", "2021"],
        "empty": ["", null]
      }
    ]"""

    assert loads(text, format="json") == {
        "sample": {
            "ENTRYTYPE": "article",
            "ID": "sample",
            "author": "Ada and Grace",
            "keywords": "logic; computing",
            "journal": "Journal",
            "volume": "4",
            "year": "2020; 2021",
        }
    }


def test_non_normalized_json_preserves_source_values() -> None:
    text = '[{"ENTRYTYPE":"article","authors":["Ada","Grace"],"volume":["4","4"]}]'

    assert loads_raw(text, format="json") == [
        {
            "ENTRYTYPE": "article",
            "authors": ["Ada", "Grace"],
            "volume": ["4", "4"],
        }
    ]


def test_json_authors_are_standardized_and_joined_with_and() -> None:
    text = '[{"ID":"sample","authors":["Ada", "Grace"]}]'

    assert loads(text, format="json") == {
        "sample": {"ID": "sample", "author": "Ada and Grace", "ENTRYTYPE": "misc"}
    }
    assert loads_raw(text, format="json") == [
        {"ID": "sample", "authors": ["Ada", "Grace"]}
    ]


def test_load_normalizes_json_field_values_to_strings(tmp_path: Path) -> None:
    source = tmp_path / "records.json"
    source.write_text(
        '[{"ENTRYTYPE":"ARTICLE","ID":7,"Title":42,'
        '"authors":["Ada","Grace"],"metadata":{"rank":2}}]',
        encoding="utf-8",
    )

    record = bibio.load(source)["7"]

    assert record == {
        "ENTRYTYPE": "article",
        "ID": "7",
        "title": "42",
        "author": "Ada and Grace",
        "metadata": "{'rank': 2}",
    }
    assert all(isinstance(value, str) for value in record.values())
