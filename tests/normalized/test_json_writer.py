"""Tests for the generic-records and CSL JSON writers."""

import json
from pathlib import Path

import pytest

import bibliography_io as bibio


def test_records_json_flavor_preserves_values_and_sorts_by_id() -> None:
    records = [
        {
            "ID": "z-last",
            "ENTRYTYPE": "article",
            "title": "Last",
            "metadata": {"rank": 1, "tags": ["one", "two"]},
        },
        {"ID": "a-first", "ENTRYTYPE": "book", "title": "First"},
    ]

    output = json.loads(bibio.to_string(records, format="json"))

    assert [record["ID"] for record in output] == ["a-first", "z-last"]
    assert output[1]["metadata"] == {"rank": 1, "tags": ["one", "two"]}
    assert output[0]["ENTRYTYPE"] == "book"


def test_records_json_flavor_can_preserve_input_order_and_write_file(
    tmp_path: Path,
) -> None:
    records = [
        {"ID": "z-last", "ENTRYTYPE": "article", "title": "Last"},
        {"ID": "a-first", "ENTRYTYPE": "book", "title": "First"},
    ]

    text = bibio.to_string(records, format="json", sort_by_id=False)
    path = tmp_path / "records.json"
    bibio.write(records, path=path, sort_by_id=False)

    assert [record["ID"] for record in json.loads(text)] == ["z-last", "a-first"]
    assert json.loads(path.read_text(encoding="utf-8")) == json.loads(text)


def test_csl_json_maps_common_fields_and_preserves_extra_fields_in_custom() -> None:
    records = {
        "paper": {
            "ID": "paper",
            "ENTRYTYPE": "article",
            "author": "Doe, Jane and Smith, John",
            "title": "A paper",
            "journal": "Journal of Examples",
            "year": "2024",
            "doi": "10.1234/example",
            "abstract": "An abstract",
            "categories": ["research", "example"],
            "colrev_origin": ["source/123"],
            "custom": {"reviewed": True},
        }
    }

    text = bibio.to_string(records, format="json", json_flavor="csl")
    output = json.loads(text)
    assert json.loads(bibio.write_string(records, "json", json_flavor="csl")) == output

    assert output == [
        {
            "id": "paper",
            "type": "article-journal",
            "author": [
                {"family": "Doe", "given": "Jane"},
                {"family": "Smith", "given": "John"},
            ],
            "title": "A paper",
            "container-title": "Journal of Examples",
            "issued": {"date-parts": [[2024]]},
            "DOI": "10.1234/example",
            "abstract": "An abstract",
            "categories": ["research", "example"],
            "custom": {
                "reviewed": True,
                "colrev_origin": ["source/123"],
            },
        }
    ]


def test_csl_json_maps_structured_names_and_dates() -> None:
    records = {
        "paper": {
            "ID": "paper",
            "ENTRYTYPE": "inproceedings",
            "author": [{"family": "Doe", "given": "Jane"}],
            "editor": ["Smith, John"],
            "issued": {"date-parts": [[2020, 5, 2]]},
            "pages": "10-20",
        }
    }

    output = json.loads(bibio.to_string(records, format="json", json_flavor="csl"))[0]

    assert output["type"] == "paper-conference"
    assert output["author"] == [{"family": "Doe", "given": "Jane"}]
    assert output["editor"] == [{"family": "Smith", "given": "John"}]
    assert output["issued"] == {"date-parts": [[2020, 5, 2]]}
    assert output["page"] == "10-20"


def test_csl_json_writer_supports_file_output(tmp_path: Path) -> None:
    path = tmp_path / "records.json"
    bibio.write(
        {"paper": {"ENTRYTYPE": "book", "title": "A book"}},
        path=path,
        json_flavor="csl",
    )

    assert json.loads(path.read_text(encoding="utf-8"))[0]["type"] == "book"


def test_json_flavor_validation_and_csl_type_errors() -> None:
    with pytest.raises(bibio.UnsupportedFormatError, match="records' or 'csl"):
        bibio.to_string({}, format="json", json_flavor="unknown")
    with pytest.raises(bibio.UnsupportedFormatError, match="only supported for JSON"):
        bibio.to_string({}, format="bib", json_flavor="csl")
    with pytest.raises(bibio.SerializationError, match="Unsupported CSL type"):
        bibio.to_string(
            {"paper": {"ENTRYTYPE": "unsupported-type"}},
            format="json",
            json_flavor="csl",
        )


def test_json_serialization_errors_for_non_json_values() -> None:
    with pytest.raises(bibio.SerializationError, match="Cannot serialize records"):
        bibio.to_string(
            {"paper": {"ENTRYTYPE": "article", "custom_value": object()}},
            format="json",
        )
    with pytest.raises(bibio.SerializationError, match="Cannot serialize records"):
        bibio.to_string(
            {"paper": {"ENTRYTYPE": "article", "value": float("nan")}},
            format="json",
        )
