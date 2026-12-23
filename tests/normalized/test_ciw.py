"""Tests for normalized Web of Science field-tagged (CIW) loading."""

import json
from pathlib import Path

import pytest

from bibliography_io import load, loads

DATA = Path(__file__).parents[1] / "data" / "ciw"
FIXTURES = ("journal_article", "proceedings_paper", "book_chapter")


@pytest.mark.parametrize("name", FIXTURES)
def test_ciw_fixtures_load_normalized(name: str) -> None:
    source = DATA / f"{name}.ciw"
    expected = json.loads((DATA / f"{name}_expected.json").read_text(encoding="utf-8"))

    assert load(source) == expected
    assert loads(source.read_text(encoding="utf-8"), format="ciw") == expected


@pytest.mark.parametrize(
    ("publication_type", "document_type", "entrytype"),
    [
        ("J", "Article", "article"),
        ("J", "Review; Early Access", "article"),
        ("J", "Article; Proceedings Paper", "article"),
        ("C", "Article", "inproceedings"),
        ("S", "Proceedings Paper", "inproceedings"),
        ("B", "Proceedings Paper", "inproceedings"),
        ("B", "Book Chapter", "incollection"),
        ("S", "Book Chapter", "incollection"),
        ("B", "Book", "book"),
        ("B", "Editorial Material", "misc"),
        ("P", "Patent", "misc"),
    ],
)
def test_ciw_publication_and_document_types(
    publication_type: str, document_type: str, entrytype: str
) -> None:
    records = loads(
        f"PT {publication_type}\nTI Title\nDT {document_type}\nER\n", format="ciw"
    )

    assert records["000001"]["ENTRYTYPE"] == entrytype


def test_ciw_record_without_types_is_misc() -> None:
    records = loads("TI Title\nER\n", format="ciw")

    assert records == {
        "000001": {"ID": "000001", "ENTRYTYPE": "misc", "title": "Title"}
    }


@pytest.mark.parametrize(
    ("publication_type", "document_type", "field"),
    [
        ("J", "Article", "journal"),
        ("C", "Proceedings Paper", "booktitle"),
        ("B", "Book Chapter", "booktitle"),
    ],
)
def test_ciw_source_depends_on_entrytype(
    publication_type: str, document_type: str, field: str
) -> None:
    records = loads(
        f"PT {publication_type}\nDT {document_type}\nSO SOURCE TITLE\nER\n",
        format="ciw",
    )

    assert records["000001"][field] == "SOURCE TITLE"


def test_ciw_full_names_are_preferred_for_author() -> None:
    records = loads(
        "PT J\nAU Doe, J\n   Smith, JA\nAF Doe, Jane\n   Smith, John A\nER\n",
        format="ciw",
    )

    record = records["000001"]
    assert record["author"] == "Doe, Jane and Smith, John A"
    assert record["author_abbreviated"] == "Doe, J and Smith, JA"


def test_ciw_abbreviated_names_stand_in_for_missing_full_names() -> None:
    records = loads("PT J\nAU Doe, J\n   Smith, JA\nER\n", format="ciw")

    record = records["000001"]
    assert record["author"] == "Doe, J and Smith, JA"
    assert record["author_abbreviated"] == "Doe, J and Smith, JA"


def test_ciw_wrapped_text_is_joined_with_spaces() -> None:
    records = loads(
        "PT J\nTI A title wrapped\n   across lines\nDE first; second;\n   third\nER\n",
        format="ciw",
    )

    record = records["000001"]
    assert record["title"] == "A title wrapped across lines"
    assert record["keywords"] == "first; second; third"


def test_ciw_abstract_addresses_and_references_keep_one_item_per_line() -> None:
    records = loads(
        "PT J\nAB First paragraph.\n   Second paragraph.\n"
        "C1 [Doe, J] Univ A.\n   [Smith, J] Univ B.\nCR Ref A\n   Ref B\nER\n",
        format="ciw",
    )

    record = records["000001"]
    assert record["abstract"] == "First paragraph.\nSecond paragraph."
    assert record["author_address"] == "[Doe, J] Univ A.\n[Smith, J] Univ B."
    assert record["cited_references"] == "Ref A\nRef B"


@pytest.mark.parametrize(
    ("tags", "pages"),
    [
        ("BP 100\nEP 120\n", "100--120"),
        ("BP 100\n", "100"),
        ("EP 120\n", "120"),
        ("BP 26\nEP +\n", "26+"),
        ("BP 39\nEP &\n", "39+"),
    ],
)
def test_ciw_beginning_and_ending_pages_form_pages(tags: str, pages: str) -> None:
    records = loads(f"PT J\n{tags}ER\n", format="ciw")

    assert records["000001"]["pages"] == pages


def test_ciw_identifiers_and_keywords_plus() -> None:
    records = loads(
        "PT J\nID KEYWORDS PLUS\nUT WOS:000123456700001\nPM 12345678\nER\n",
        format="ciw",
    )

    assert records["000001"] == {
        "ID": "000001",
        "ENTRYTYPE": "article",
        "keywords_plus": "KEYWORDS PLUS",
        "accession_number": "WOS:000123456700001",
        "pmid": "12345678",
    }


def test_ciw_undocumented_tags_are_preserved() -> None:
    records = loads("PT J\nXY Unlisted value\nER\n", format="ciw")

    assert records["000001"]["XY"] == "Unlisted value"
