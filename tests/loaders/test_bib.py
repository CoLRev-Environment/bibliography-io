"""Tests for loading BibTeX."""

import json
from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import load, load_raw, loads, loads_raw, to_string
from bibliography_io.exceptions import ParseError

DATA = Path(__file__).parents[1] / "data" / "bib"
ORIGINAL_DUPLICATE_FIXTURE = DATA / "load.bib"


def test_loading_preserves_duplicate_record_ids() -> None:
    records = load_raw(ORIGINAL_DUPLICATE_FIXTURE)
    repeated = [
        record
        for record in records
        if record["ID"] == "articlewriter_firstrandomword_2020"
    ]

    assert len(repeated) == 2
    assert len(records) == 6
    assert {record["doi"] for record in repeated} == {
        "10.3333/XYZ.V4444.04",
        "10.3333/XYZ.V4444.04a",
    }


def test_loading_matches_expected_records() -> None:
    source = DATA / "load.bib"
    expected = json.loads((DATA / "load_raw_expected.json").read_text(encoding="utf-8"))

    assert load_raw(source) == expected
    assert loads_raw(source.read_text(encoding="utf-8"), format="bib") == expected


def test_load_raw_bibtex_replaces_whitespace_in_field_names() -> None:
    records = loads_raw(
        "@article{a,\n  key words = {x},\n  author \t name={y},\n  title = {z}\n}",
        format="bib",
    )

    assert records == [
        {
            "ID": "a",
            "ENTRYTYPE": "article",
            "key_words": "x",
            "author_name": "y",
            "title": "z",
        }
    ]


def test_load_raw_bibtex_with_quoted_values() -> None:
    records = load_raw(DATA / "load_quoted.bib")

    assert records == [
        {
            "ID": "quoted_fields",
            "ENTRYTYPE": "article",
            "author": "Smith, Jane and Doe, John",
            "title": "A title delimited by double quotes",
            "journal": "Journal of Examples",
            "year": "2024",
        }
    ]


def test_malformed_bibtex_raises_parse_error() -> None:
    with pytest.raises(ParseError):
        loads_raw("not a BibTeX entry", format="bib")


def test_bibtex_dotted_field_names_are_preserved_when_loading() -> None:
    text = """\
@article{example,
  colrev.vendor.identifier={abc123},
}"""

    parsed = loads_raw(text, format="bib")

    assert parsed[0]["colrev.vendor.identifier"] == "abc123"
    assert "colrev_vendor_identifier" not in parsed[0]


def test_bibtex_plus_and_colon_field_names_are_loaded_and_written() -> None:
    text = """\
@article{example,
  author+an:orcid={0000-0000-0000-0000},
  legacy++field::part={custom value},
}"""
    expected_fields = {
        "author+an:orcid": "0000-0000-0000-0000",
        "legacy++field::part": "custom value",
    }

    raw = loads_raw(text, format="bib")
    normalized = loads(text, format="bib")
    written = to_string(
        raw,
        format="bib",
        field_order=["legacy++field::part", "author+an:orcid"],
    )

    assert {field: raw[0][field] for field in expected_fields} == expected_fields
    assert {
        field: normalized["example"][field] for field in expected_fields
    } == expected_fields
    assert "author+an:orcid" in written
    assert "legacy++field::part" in written
    assert [
        line.split(" = ", 1)[0].strip()
        for line in written.splitlines()
        if " = " in line
    ] == ["legacy++field::part", "author+an:orcid"]


def test_malformed_declared_provenance_mapping_raises_parse_error() -> None:
    text = """\
@misc{example,
  provenance={author:source-without-terminator},
}"""
    with pytest.raises(ParseError, match="Malformed provenance mapping"):
        loads_raw(text, format="bib", mapping_fields=["provenance"])


def test_declared_field_rejects_wrong_legacy_container_format() -> None:
    records = {"example": {"ENTRYTYPE": "misc", "data": ["item"]}}
    text = to_string(records, format="bib", list_fields=["data"])

    with pytest.raises(ParseError, match="Malformed provenance mapping"):
        loads_raw(text, format="bib", mapping_fields=["data"])


def test_raw_bibtex_preserves_missing_duplicate_and_hash_ids() -> None:
    records = loads_raw(
        """\
@article{same#key,
  title={First},
}
@article{same#key,
  title={Second},
}""",
        format="bib",
    )
    assert [record.get("ID") for record in records] == ["same#key", "same#key"]
    assert [record["title"] for record in records] == ["First", "Second"]
    assert loads_raw('[{"title": "No ID"}]', format="json")[0].get("ID") is None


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


def test_bibtex_metadata_remains_payload_data() -> None:
    records = bibio.loads_raw(
        """\
@article{sample,
  colrev_status={md_imported},
}""",
        format="bib",
    )
    assert records[0]["colrev_status"] == "md_imported"
    assert isinstance(records[0]["colrev_status"], str)
