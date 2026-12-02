"""Tests for NBIB loading using the retained fixture."""

from pathlib import Path

import pytest

from bibliography_io import load_raw, loads_raw, to_string, write
from bibliography_io.exceptions import SerializationError


DATA = Path(__file__).parents[1] / "data" / "nbib"


def test_load_nbib_non_normalized_retains_source_tags() -> None:
    records = load_raw(DATA / "load.nbib")

    assert records[0]["ENTRYTYPE"] == "article"
    assert records[0]["TI"] == "Paper title"
    assert records[0]["AU"] == ["Smith, Tom", "Hunter, Shawn"]
    assert records[0]["OT"] == ["Keyword 1", "Keyword 2", "Keyword 3"]
    assert records[0]["DP"] == "2000"
    assert records[0]["PMID"] == "12345678"


def test_nbib_repeated_publication_types_are_preserved() -> None:
    records = loads_raw(
        "PT  - Journal Articles\nPT  - Reports - Research\n",
        format="nbib",
    )

    assert records[0]["PT"] == ["Journal Articles", "Reports - Research"]


def test_nbib_repeated_authors_are_preserved_as_a_list() -> None:
    records = loads_raw("AU  - Smith, Tom\nAU  - Hunter, Shawn\n", format="nbib")

    assert records[0]["AU"] == ["Smith, Tom", "Hunter, Shawn"]


def test_nbib_single_publication_type_remains_a_scalar() -> None:
    records = loads_raw("PT  - Journal Articles\n", format="nbib")

    assert records[0]["PT"] == "Journal Articles"


def test_nbib_repeated_publication_types_remain_parser_level_values() -> None:
    records = loads_raw(
        "PT  - Journal Articles\nPT  - Reports - Research\n", format="nbib"
    )

    assert records[0]["PT"] == ["Journal Articles", "Reports - Research"]


def test_nbib_continuation_lines_are_joined_to_the_previous_value() -> None:
    records = loads_raw(
        "AB  - A wrapped abstract\n      continues on this line\n",
        format="nbib",
    )

    assert records[0]["AB"] == "A wrapped abstract continues on this line"


def test_nbib_writer_serializes_supported_fields_and_wraps_values(
    tmp_path: Path,
) -> None:
    abstract = "A wrapped abstract with enough words to span multiple lines " * 3
    records = {
        "sample": {
            "ID": "sample",
            "ENTRYTYPE": "article",
            "pmid": "12345678",
            "title": "An NBIB title",
            "author": "Smith, Tom and Hunter, Shawn",
            "keywords": "one; two",
            "type": "Journal Article; Review",
            "year": "2024",
            "journal": "Journal of Examples",
            "doi": "10.1000/example",
            "abstract": abstract,
        }
    }

    text = to_string(records, format="nbib")
    output = tmp_path / "written.nbib"
    write(records, path=output)
    parsed = loads_raw(text, format="nbib")[0]

    nbib_tags = {"PMID", "TI", "AU", "PT", "OT", "JT", "AID", "DP", "AB"}
    assert [
        line[:4].strip() for line in text.splitlines() if line[:4].strip() in nbib_tags
    ] == [
        "PMID",
        "TI",
        "AU",
        "AU",
        "PT",
        "PT",
        "OT",
        "OT",
        "JT",
        "AID",
        "DP",
        "AB",
    ]
    assert text.startswith("PMID- 12345678\nTI  - An NBIB title")
    assert "      " in text
    assert parsed["PMID"] == "12345678"
    assert parsed["AU"] == ["Smith, Tom", "Hunter, Shawn"]
    assert parsed["PT"] == ["Journal Article", "Review"]
    assert parsed["OT"] == ["one", "two"]
    assert parsed["AID"] == "10.1000/example [doi]"
    assert parsed["AB"] == " ".join(abstract.split())
    assert load_raw(output) == [parsed]


def test_nbib_raw_fixture_round_trips_through_writer() -> None:
    records = load_raw(DATA / "load.nbib")

    assert loads_raw(to_string(records, format="nbib"), format="nbib") == records


def test_nbib_writer_rejects_unsupported_fields() -> None:
    records = {
        "sample": {
            "ID": "sample",
            "ENTRYTYPE": "article",
            "title": "An NBIB title",
            "custom_field": "not representable",
        }
    }

    with pytest.raises(
        SerializationError,
        match="Unsupported NBIB field 'custom_field' in record 'sample'",
    ):
        to_string(records, format="nbib")


def test_nbib_writer_rejects_records_without_serializable_fields() -> None:
    with pytest.raises(SerializationError, match="has no serializable fields"):
        to_string({"sample": {"ENTRYTYPE": "article"}}, format="nbib")
