"""Tests for normalized Zotero RDF loading."""

import json
import warnings
from pathlib import Path
from typing import Any

import pytest

from bibliography_io import load, loads

DATA = Path(__file__).parents[1] / "data" / "rdf"
HEADER = (
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
    'xmlns:z="http://www.zotero.org/namespaces/export#" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/" '
    'xmlns:dcterms="http://purl.org/dc/terms/" '
    'xmlns:bib="http://purl.org/net/biblio#" '
    'xmlns:foaf="http://xmlns.com/foaf/0.1/" '
    'xmlns:prism="http://prismstandard.org/namespaces/1.2/basic/">'
)


def _item(item_type: str, body: str = "") -> str:
    return (
        f'{HEADER}<rdf:Description rdf:about="#item_1">'
        f"<z:itemType>{item_type}</z:itemType>{body}</rdf:Description></rdf:RDF>"
    )


def _person(surname: str, given: str = "", tag: str = "givenName") -> str:
    given_name = f"<foaf:{tag}>{given}</foaf:{tag}>" if given else ""
    return (
        f"<rdf:li><foaf:Person><foaf:surname>{surname}</foaf:surname>"
        f"{given_name}</foaf:Person></rdf:li>"
    )


def _load_one(text: str) -> dict[str, Any]:
    """Load a single RDF item, failing on any dropped-data warning."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        records = loads(text, format="rdf")
    assert list(records) == ["000001"]
    return records["000001"]


def test_rdf_journal_articles_load_normalized() -> None:
    source = DATA / "journal_articles.rdf"
    expected = json.loads(
        (DATA / "journal_articles_expected.json").read_text(encoding="utf-8")
    )

    with pytest.warns(UserWarning, match="Dropped Zotero RDF data"):
        assert load(source) == expected
    with pytest.warns(UserWarning, match="Dropped Zotero RDF data"):
        assert loads(source.read_text(encoding="utf-8"), format="rdf") == expected


def test_rdf_books_and_papers_load_normalized_without_dropped_data() -> None:
    source = DATA / "books_and_papers.rdf"
    expected = json.loads(
        (DATA / "books_and_papers_expected.json").read_text(encoding="utf-8")
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert load(source) == expected
        assert loads(source.read_text(encoding="utf-8"), format="rdf") == expected


def test_rdf_attachments_notes_and_relations_are_reported_once() -> None:
    with pytest.warns(UserWarning) as captured:
        load(DATA / "journal_articles.rdf")

    assert [str(warning.message) for warning in captured] == [
        "Dropped Zotero RDF data without a normalized field mapping: "
        "isReferencedBy, link, relation. Use load_raw() to access it."
    ]


@pytest.mark.parametrize(
    ("item_type", "entrytype"),
    [
        ("journalArticle", "article"),
        ("magazineArticle", "article"),
        ("newspaperArticle", "article"),
        ("book", "book"),
        ("bookSection", "incollection"),
        ("encyclopediaArticle", "incollection"),
        ("dictionaryEntry", "incollection"),
        ("conferencePaper", "inproceedings"),
        ("thesis", "phdthesis"),
        ("report", "techreport"),
        ("manuscript", "unpublished"),
        ("computerProgram", "software"),
        ("dataset", "dataset"),
        ("webpage", "misc"),
        ("preprint", "misc"),
    ],
)
def test_rdf_item_types(item_type: str, entrytype: str) -> None:
    assert _load_one(_item(item_type))["ENTRYTYPE"] == entrytype


@pytest.mark.parametrize(
    ("item_type", "field"),
    [("journalArticle", "journal"), ("bookSection", "booktitle")],
)
def test_rdf_container_title_depends_on_entrytype(item_type: str, field: str) -> None:
    record = _load_one(
        _item(
            item_type,
            "<dcterms:isPartOf><bib:Journal><dc:title>Container</dc:title>"
            "</bib:Journal></dcterms:isPartOf>",
        )
    )

    assert record[field] == "Container"


def test_rdf_second_item_title_is_the_container_title_without_container() -> None:
    record = _load_one(
        _item("conferencePaper", "<dc:title>Paper</dc:title><dc:title>Proc</dc:title>")
    )

    assert record["title"] == "Paper"
    assert record["booktitle"] == "Proc"


def test_rdf_identifiers_are_read_from_item_and_container() -> None:
    record = _load_one(
        _item(
            "journalArticle",
            "<dcterms:isPartOf><bib:Journal>"
            "<dc:identifier>DOI 10.1234/example</dc:identifier>"
            "<dc:identifier>ISSN 1234-5678</dc:identifier>"
            "</bib:Journal></dcterms:isPartOf>"
            "<dc:identifier>WOS:000123</dc:identifier>"
            "<dc:identifier><dcterms:URI><rdf:value>https://example.org</rdf:value>"
            "</dcterms:URI></dc:identifier>",
        )
    )

    assert record["doi"] == "10.1234/example"
    assert record["issn"] == "1234-5678"
    assert record["accession_number"] == "WOS:000123"
    assert record["url"] == "https://example.org"


@pytest.mark.parametrize(
    ("item_type", "field"),
    [("thesis", "school"), ("report", "institution"), ("book", "publisher")],
)
def test_rdf_publisher_field_depends_on_entrytype(item_type: str, field: str) -> None:
    record = _load_one(
        _item(
            item_type,
            "<dc:publisher><foaf:Organization><foaf:name>Org</foaf:name>"
            "</foaf:Organization></dc:publisher>",
        )
    )

    assert record[field] == "Org"


def test_rdf_creator_lists_are_named_by_creator_type() -> None:
    record = _load_one(
        _item(
            "bookSection",
            "<bib:authors><rdf:Seq>"
            + _person("Doe", "Jane")
            + _person("Lee", "Min", tag="givenname")
            + _person("Example Group")
            + "</rdf:Seq></bib:authors><z:translators><rdf:Seq>"
            + _person("Brown", "Chris")
            + "</rdf:Seq></z:translators><z:bookAuthors><rdf:Seq>"
            + _person("White", "Dana")
            + "</rdf:Seq></z:bookAuthors>",
        )
    )

    assert record["author"] == "Doe, Jane and Lee, Min and Example Group"
    assert record["translator"] == "Brown, Chris"
    assert record["book_author"] == "White, Dana"


def test_rdf_tags_and_call_numbers() -> None:
    record = _load_one(
        _item(
            "book",
            "<dc:subject>manual tag</dc:subject>"
            "<dc:subject><z:AutomaticTag><rdf:value>automatic tag</rdf:value>"
            "</z:AutomaticTag></dc:subject>"
            "<dc:subject><dcterms:LCC><rdf:value>QA76</rdf:value></dcterms:LCC>"
            "</dc:subject>",
        )
    )

    assert record["keywords"] == "manual tag; automatic tag"
    assert record["call_number"] == "QA76"


def test_rdf_series_of_the_container() -> None:
    record = _load_one(
        _item(
            "journalArticle",
            "<dcterms:isPartOf><bib:Journal><dc:title>Journal</dc:title>"
            "<dcterms:isPartOf><bib:Series><dc:title>Series</dc:title>"
            "<dcterms:alternative>Series Title</dcterms:alternative>"
            "<dc:description>Series Text</dc:description>"
            "<dc:identifier>7</dc:identifier>"
            "</bib:Series></dcterms:isPartOf></bib:Journal></dcterms:isPartOf>",
        )
    )

    assert record["journal"] == "Journal"
    assert record["series"] == "Series"
    assert record["series_title"] == "Series Title"
    assert record["series_text"] == "Series Text"
    assert record["series_number"] == "7"


def test_rdf_section_holds_the_container() -> None:
    record = _load_one(
        _item(
            "newspaperArticle",
            "<dcterms:isPartOf><bib:Part><dc:title>Science</dc:title>"
            "<dcterms:isPartOf><bib:Newspaper><dc:title>Daily Example</dc:title>"
            "</bib:Newspaper></dcterms:isPartOf></bib:Part></dcterms:isPartOf>",
        )
    )

    assert record["section"] == "Science"
    assert record["journal"] == "Daily Example"


def test_rdf_date_keeps_full_date_and_year() -> None:
    record = _load_one(_item("book", "<dc:date>March 15, 2024</dc:date>"))

    assert record["year"] == "2024"
    assert record["date"] == "March 15, 2024"


def test_rdf_other_text_fields_use_snake_case_names() -> None:
    record = _load_one(
        _item(
            "book",
            "<z:numberOfVolumes>2</z:numberOfVolumes>"
            "<dc:description>PMID: 123</dc:description>"
            "<dcterms:dateSubmitted>2024-01-02</dcterms:dateSubmitted>"
            "<dc:coverage>Box 4</dc:coverage>",
        )
    )

    assert record["number_of_volumes"] == "2"
    assert record["extra"] == "PMID: 123"
    assert record["access_date"] == "2024-01-02"
    assert record["archive_location"] == "Box 4"
