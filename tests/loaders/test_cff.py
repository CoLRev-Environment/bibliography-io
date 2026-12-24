"""Tests for loading Citation File Format (CFF) files."""

import json
import warnings
from pathlib import Path
from typing import Any

import pytest

from bibliography_io import ParseError, load, load_raw, loads, loads_raw

pytest.importorskip("yaml")

DATA = Path(__file__).parents[1] / "data" / "cff"
FIXTURES = ("software", "preferred_citation")


def _load_one(body: str) -> dict[str, Any]:
    """Load a single CFF file, failing on any dropped-data warning."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        records = loads(
            f'cff-version: 1.2.0\nmessage: "Cite it."\n{body}', format="cff"
        )
    assert list(records) == ["000001"]
    return records["000001"]


@pytest.mark.parametrize("name", FIXTURES)
def test_cff_fixtures_load_raw(name: str) -> None:
    source = DATA / f"{name}.cff"
    expected = json.loads(
        (DATA / f"{name}_raw_expected.json").read_text(encoding="utf-8")
    )

    assert load_raw(source) == expected
    assert loads_raw(source.read_text(encoding="utf-8"), format="cff") == expected


def test_cff_values_are_kept_as_written() -> None:
    text = "cff-version: 1.2.0\nversion: 1.10\ndate-released: 2024-03-15\nissue: 97\n"

    assert loads_raw(text, format="cff") == [
        {
            "cff-version": "1.2.0",
            "version": "1.10",
            "date-released": "2024-03-15",
            "issue": "97",
        }
    ]


def test_cff_empty_input_returns_no_records() -> None:
    assert loads_raw("", format="cff") == []
    assert loads_raw("# no metadata yet\n", format="cff") == []


@pytest.mark.parametrize(
    "text",
    ["- cff-version: 1.2.0\n", "title: Example\n", "cff-version\n"],
    ids=["list", "no-cff-version", "scalar"],
)
def test_cff_without_cff_metadata_raises_parse_error(text: str) -> None:
    with pytest.raises(ParseError, match="No CFF metadata found"):
        loads_raw(text, format="cff")


@pytest.mark.parametrize(
    "text",
    ["cff-version: [1.2.0\n", "cff-version: 1.2.0\n---\ncff-version: 1.2.0\n"],
    ids=["malformed", "several-documents"],
)
def test_cff_invalid_yaml_raises_parse_error(text: str) -> None:
    with pytest.raises(ParseError, match="Could not parse CFF input"):
        loads_raw(text, format="cff")


@pytest.mark.parametrize(
    ("name", "dropped"),
    [
        (
            "software",
            "authors/orcid, authors/affiliation, authors/website, contact/email, "
            "identifiers/description, identifiers",
        ),
        ("preferred_citation", "preferred-citation, references"),
    ],
)
def test_cff_fixtures_load_normalized(name: str, dropped: str) -> None:
    source = DATA / f"{name}.cff"
    expected = json.loads((DATA / f"{name}_expected.json").read_text(encoding="utf-8"))
    message = (
        f"Dropped CFF data without a normalized field mapping: {dropped}. "
        "Use load_raw() to access it."
    )

    for load_fixture in (
        lambda: load(source),
        lambda: loads(source.read_text(encoding="utf-8"), format="cff"),
    ):
        with pytest.warns(UserWarning) as captured:
            assert load_fixture() == expected
        assert [str(warning.message) for warning in captured] == [message]


@pytest.mark.parametrize(
    ("type_line", "entrytype"),
    [
        ("type: software\n", "software"),
        ("type: dataset\n", "dataset"),
        ("", "software"),
        ("type: article\n", "misc"),
    ],
)
def test_cff_types(type_line: str, entrytype: str) -> None:
    assert _load_one(type_line)["ENTRYTYPE"] == entrytype


def test_cff_file_keys_are_not_fields() -> None:
    assert _load_one("title: Example\n") == {
        "ID": "000001",
        "ENTRYTYPE": "software",
        "title": "Example",
    }


def test_cff_person_and_entity_names() -> None:
    record = _load_one(
        "authors:\n"
        "  - {family-names: Doe, given-names: Jane}\n"
        "  - {family-names: Beethoven, given-names: Ludwig, name-particle: van,"
        " name-suffix: Jr.}\n"
        "  - {family-names: Plato}\n"
        "  - {given-names: Madonna}\n"
        "  - {name: The Example Consortium}\n"
        "  - {alias: exampledev}\n"
        "contact:\n"
        "  - {family-names: Lee, given-names: Min}\n"
        "  - {name: Example Lab}\n"
    )

    assert record["author"] == (
        "Doe, Jane and van Beethoven, Jr., Ludwig and Plato and Madonna and "
        "The Example Consortium and exampledev"
    )
    assert record["contact"] == "Lee, Min and Example Lab"


def test_cff_doi_and_url_prefer_their_own_keys_over_identifiers() -> None:
    record = _load_one(
        "doi: 10.1234/root\n"
        "url: https://example.org/root\n"
        "identifiers:\n"
        "  - {type: doi, value: 10.1234/root}\n"
        "  - {type: url, value: https://example.org/root}\n"
    )

    assert record["doi"] == "10.1234/root"
    assert record["url"] == "https://example.org/root"


def test_cff_first_doi_and_url_identifiers_are_used() -> None:
    record = _load_one(
        "identifiers:\n"
        "  - {type: url, value: https://example.org/first}\n"
        "  - {type: doi, value: 10.1234/first}\n"
        "  - {type: doi, value: 10.1234/first}\n"
    )

    assert record["doi"] == "10.1234/first"
    assert record["url"] == "https://example.org/first"


def test_cff_other_identifiers_are_reported() -> None:
    text = (
        "cff-version: 1.2.0\n"
        "doi: 10.1234/root\n"
        "identifiers:\n"
        "  - {type: doi, value: 10.1234/other}\n"
        "  - {type: swh, value: 'swh:1:rel:1'}\n"
    )

    with pytest.warns(UserWarning, match=r"mapping: identifiers\. Use load_raw"):
        record = loads(text, format="cff")["000001"]
    assert record["doi"] == "10.1234/root"


def test_cff_release_date_gives_date_and_year() -> None:
    record = _load_one("date-released: 2024-03-15\n")

    assert record["date"] == "2024-03-15"
    assert record["year"] == "2024"


def test_cff_other_text_fields_use_snake_case_names() -> None:
    record = _load_one(
        "version: 1.10\n"
        "repository-code: https://github.com/example/tool\n"
        "license-url: https://example.org/license\n"
        "license: [MIT, Apache-2.0]\n"
        "keywords: [reviews, bibliographies]\n"
    )

    assert record["version"] == "1.10"
    assert record["repository_code"] == "https://github.com/example/tool"
    assert record["license_url"] == "https://example.org/license"
    assert record["license"] == "MIT; Apache-2.0"
    assert record["keywords"] == "reviews; bibliographies"
