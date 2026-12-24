"""Tests for writing options and contracts shared across formats."""

from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import load_raw, to_string, write
from bibliography_io.exceptions import RecordValidationError, UnsupportedFormatError

LOAD_ONLY_FORMATS = ("enw", "txt", "ciw", "tsv", "xml", "rdf", "cff", "xls")


def test_sort_fields_does_not_change_non_bibtex_output() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "article",
            "title": "Title",
            "author": "Author",
            "ID": "example",
        }
    }

    assert to_string(records, format="ris", sort_fields=True) == to_string(
        records, format="ris", sort_fields=False
    )


def test_sort_fields_must_be_a_boolean() -> None:
    with pytest.raises(TypeError, match="sort_fields must be a bool"):
        to_string({"example": {"ENTRYTYPE": "article"}}, format="bib", sort_fields=1)


def test_field_order_is_bibtex_only_and_validated() -> None:
    records = {"example": {"ENTRYTYPE": "article"}}

    with pytest.raises(UnsupportedFormatError, match="only supported for BibTeX"):
        to_string(records, format="json", field_order=["title"])
    with pytest.raises(RecordValidationError, match="iterable of field names"):
        to_string(records, format="bib", field_order="title")
    with pytest.raises(RecordValidationError, match="duplicate fields"):
        to_string(records, format="bib", field_order=["title", "TITLE"])


def test_structured_option_rejected_for_irrelevant_formats() -> None:
    with pytest.raises(UnsupportedFormatError, match="only supported for BibTeX"):
        to_string(
            {"example": {"ENTRYTYPE": "misc"}}, format="json", list_fields=["data"]
        )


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


def test_serializers_sort_list_records_by_id_by_default(tmp_path: Path) -> None:
    records = [
        {"ID": "z-last", "ENTRYTYPE": "article", "title": "Last"},
        {"ID": "a-first", "ENTRYTYPE": "article", "title": "First"},
    ]
    original = [record.copy() for record in records]

    text = bibio.to_string(records, format="bib")
    output = tmp_path / "sorted.bib"
    write(records, path=output)

    assert [record["ID"] for record in bibio.loads_raw(text, format="bib")] == [
        "a-first",
        "z-last",
    ]
    assert [record["ID"] for record in load_raw(output)] == ["a-first", "z-last"]
    assert records == original


def test_serializers_can_preserve_list_input_order(tmp_path: Path) -> None:
    records = [
        {"ID": "z-last", "ENTRYTYPE": "article", "title": "Last"},
        {"ID": "a-first", "ENTRYTYPE": "article", "title": "First"},
    ]

    text = bibio.to_string(records, format="bib", sort_by_id=False)
    output = tmp_path / "input-order.bib"
    write(records, path=output, sort_by_id=False)

    assert [record["ID"] for record in bibio.loads_raw(text, format="bib")] == [
        "z-last",
        "a-first",
    ]
    assert [record["ID"] for record in load_raw(output)] == ["z-last", "a-first"]


@pytest.mark.parametrize("sort_by_id", [True, False])
def test_mapping_input_always_preserves_insertion_order(
    tmp_path: Path, sort_by_id: bool
) -> None:
    records = {
        "z-last": {"ID": "z-last", "ENTRYTYPE": "article", "title": "Last"},
        "a-first": {"ID": "a-first", "ENTRYTYPE": "article", "title": "First"},
    }

    text = bibio.to_string(records, format="bib", sort_by_id=sort_by_id)
    output = tmp_path / f"mapping-{sort_by_id}.bib"
    write(records, path=output, sort_by_id=sort_by_id)

    expected_ids = ["a-first", "z-last"] if sort_by_id else ["z-last", "a-first"]
    assert [record["ID"] for record in bibio.loads_raw(text, format="bib")] == (
        expected_ids
    )
    assert [record["ID"] for record in load_raw(output)] == expected_ids


def test_write_requires_keyword_path(tmp_path: Path) -> None:
    records = {"example": {"ID": "example", "ENTRYTYPE": "article"}}
    output = tmp_path / "example.bib"

    write(records, path=output)
    assert output.is_file()

    with pytest.raises(TypeError):
        write(records, output)


@pytest.mark.parametrize("format_name", LOAD_ONLY_FORMATS)
def test_load_only_formats_cannot_be_written(format_name: str, tmp_path: Path) -> None:
    records = {"a": {"ID": "a", "ENTRYTYPE": "misc"}}

    with pytest.raises(UnsupportedFormatError):
        to_string(records, format=format_name)
    with pytest.raises(UnsupportedFormatError):
        write(records, path=tmp_path / f"records.{format_name}")
