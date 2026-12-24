"""Tests for loading NBIB."""

import json
from pathlib import Path

import pytest

from bibliography_io import load, load_raw, loads, loads_raw

DATA = Path(__file__).parents[1] / "data" / "nbib"
FIXTURES = ("load", "pubmed")


@pytest.mark.parametrize("name", FIXTURES)
def test_nbib_fixtures_load_raw(name: str) -> None:
    source = DATA / f"{name}.nbib"
    expected = json.loads(
        (DATA / f"{name}_raw_expected.json").read_text(encoding="utf-8")
    )

    assert load_raw(source) == expected
    assert loads_raw(source.read_text(encoding="utf-8"), format="nbib") == expected


def test_nbib_raw_records_keep_tags_without_entrytype() -> None:
    assert loads_raw("PMID- 1\nTI  - First\n\nPMID- 2\n", format="nbib") == [
        {"PMID": "1", "TI": "First"},
        {"PMID": "2"},
    ]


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


@pytest.mark.parametrize("name", FIXTURES)
def test_nbib_fixtures_load_normalized(name: str) -> None:
    source = DATA / f"{name}.nbib"
    expected = json.loads((DATA / f"{name}_expected.json").read_text(encoding="utf-8"))

    assert load(source) == expected
    assert loads(source.read_text(encoding="utf-8"), format="nbib") == expected


def test_nbib_records_are_articles() -> None:
    assert loads("PMID- 1\nPT  - Letter\n", format="nbib") == {
        "000001": {
            "ID": "000001",
            "ENTRYTYPE": "article",
            "pmid": "1",
            "type": "letter",
        }
    }


@pytest.mark.parametrize(
    ("aid", "doi", "other_ids"),
    [
        ("10.1234/example [doi]", "10.1234/example", None),
        (
            "http://dx.doi.org/10.1234/example",
            "http://dx.doi.org/10.1234/example",
            None,
        ),
        ("S0000-0000(18)00001-1 [pii]", None, "S0000-0000(18)00001-1 [pii]"),
        (
            "AID  - 10.1234/example [doi]\nAID - S0000-0000(18)00001-1 [pii]",
            "10.1234/example",
            "S0000-0000(18)00001-1 [pii]",
        ),
    ],
)
def test_nbib_only_doi_article_ids_map_to_doi(
    aid: str, doi: str | None, other_ids: str | None
) -> None:
    text = aid if aid.startswith("AID") else f"AID - {aid}"

    record = loads(f"PMID- 1\n{text}\n", format="nbib")["000001"]

    assert record.get("doi") == doi
    assert record.get("AID") == other_ids


@pytest.mark.parametrize(
    ("dp", "year", "date"),
    [
        ("2020", "2020", None),
        ("2018 Jul", "2018", "2018 Jul"),
        ("2018 Jul-Aug", "2018", "2018 Jul-Aug"),
        ("In press", "In press", None),
    ],
)
def test_nbib_publication_date_maps_to_year_and_date(
    dp: str, year: str, date: str | None
) -> None:
    record = loads(f"PMID- 1\nDP  - {dp}\n", format="nbib")["000001"]

    assert record["year"] == year
    assert record.get("date") == date
