"""Tests for source-specific field normalization."""

from pathlib import Path

import pytest

from bibliography_io import get_nr_records, load, load_df
from bibliography_io import loads, loads_raw, to_string


def test_generic_normalization_preserves_unknown_names_and_skips_inference() -> None:
    text = (
        '[{"ID": "a", "Custom Field": "value", "authors": "Ada", "journal_book": "V"}]'
    )

    assert loads(text, format="json") == {
        "a": {
            "ID": "a",
            "ENTRYTYPE": "misc",
            "Custom Field": "value",
            "author": "Ada",
            "journal_book": "V",
        }
    }


def test_writer_does_not_apply_generic_normalization() -> None:
    output = to_string(
        {
            "example": {
                "ID": "example",
                "ENTRYTYPE": "misc",
                "Custom Field": "value",
                "custom.name": "dotted",
                "colrev.vendor.identifier": "namespaced",
                "T1": "tag",
            }
        },
        format="csv",
    )

    assert output.splitlines()[0] == (
        "ID,ENTRYTYPE,colrev.vendor.identifier,custom_field,custom_name,t1"
    )


def test_loaders_apply_their_own_field_aliases() -> None:
    bibtex = loads(
        """\
@article{sample,
  journaltitle={Journal},
}""",
        format="bib",
    )
    ris = loads("TY  - JOUR\nT1  - Title\nER  -", format="ris")
    json_records = loads(
        '[{"ID": "sample", "journaltitle": "Journal", "T1": "Title"}]', format="json"
    )

    assert bibtex["sample"]["journal"] == "Journal"
    assert ris["000001"]["title"] == "Title"
    assert json_records == {
        "sample": {
            "ID": "sample",
            "ENTRYTYPE": "misc",
            "journaltitle": "Journal",
            "T1": "Title",
        }
    }


def test_generic_bibtex_load_preserves_namespaced_and_unknown_field_names(
    tmp_path: Path,
) -> None:
    text = """\
@article{example,
  colrev.google_scholar.uid={GS:123},
  colrev.files_dir.note={checked},
  custom-field={custom value},
}"""
    source = tmp_path / "records.bib"
    source.write_text(text, encoding="utf-8")

    expected = {
        "example": {
            "ID": "example",
            "ENTRYTYPE": "article",
            "colrev.google_scholar.uid": "GS:123",
            "colrev.files_dir.note": "checked",
            "custom-field": "custom value",
        }
    }

    assert load(source) == expected
    assert loads(text, format="bib") == expected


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


def test_load_df_preserves_normalized_record_order(tmp_path: Path) -> None:
    pytest.importorskip("pandas")

    source = tmp_path / "records.bib"
    source.write_text(
        """\
@article{second,
  title={Second},
}
@book{first,
  title={First},
}""",
        encoding="utf-8",
    )

    records = load_df(source)

    assert records.index.tolist() == ["second", "first"]
    assert records["ID"].tolist() == ["second", "first"]
    assert records["title"].tolist() == ["Second", "First"]
    assert get_nr_records(source) == 2
