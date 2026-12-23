"""Tests for raw Zotero RDF loading."""

import json
from pathlib import Path

import pytest

from bibliography_io import ParseError, UnsupportedFormatError
from bibliography_io import load_raw, loads_raw, to_string

DATA = Path(__file__).parents[1] / "data" / "rdf"
FIXTURES = ("journal_articles", "books_and_papers")
HEADER = (
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
    'xmlns:z="http://www.zotero.org/namespaces/export#" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/" '
    'xmlns:dcterms="http://purl.org/dc/terms/" '
    'xmlns:bib="http://purl.org/net/biblio#">'
)


def _rdf(body: str) -> str:
    return f"{HEADER}{body}</rdf:RDF>"


@pytest.mark.parametrize("name", FIXTURES)
def test_rdf_fixtures_load_raw(name: str) -> None:
    source = DATA / f"{name}.rdf"
    expected = json.loads(
        (DATA / f"{name}_raw_expected.json").read_text(encoding="utf-8")
    )

    assert load_raw(source) == expected
    assert loads_raw(source.read_text(encoding="utf-8"), format="rdf") == expected


def test_rdf_attachments_notes_and_collections_are_not_records() -> None:
    records = load_raw(DATA / "journal_articles.rdf")

    assert [record["@about"] for record in records] == [
        "https://doi.org/10.1234/je.2024.100",
        "#item_20",
    ]


def test_rdf_referenced_nodes_are_nested_like_inline_nodes() -> None:
    referenced = _rdf(
        '<bib:Article rdf:about="#item_1"><z:itemType>journalArticle</z:itemType>'
        '<dcterms:isPartOf rdf:resource="urn:issn:1234-5678"/></bib:Article>'
        '<bib:Journal rdf:about="urn:issn:1234-5678"><dc:title>Journal</dc:title>'
        "</bib:Journal>"
    )
    inline = _rdf(
        '<bib:Article rdf:about="#item_1"><z:itemType>journalArticle</z:itemType>'
        "<dcterms:isPartOf><bib:Journal><dc:title>Journal</dc:title></bib:Journal>"
        "</dcterms:isPartOf></bib:Article>"
    )

    assert loads_raw(referenced, format="rdf")[0]["isPartOf"] == {
        "Journal": {"@about": "urn:issn:1234-5678", "title": "Journal"}
    }
    assert loads_raw(inline, format="rdf")[0]["isPartOf"] == {
        "Journal": {"title": "Journal"}
    }


def test_rdf_references_to_records_are_kept() -> None:
    records = load_raw(DATA / "journal_articles.rdf")

    assert records[0]["relation"] == {"@resource": "#item_20"}
    assert records[1]["relation"] == {
        "@resource": "https://doi.org/10.1234/je.2024.100"
    }


def test_rdf_cyclic_references_between_other_nodes_are_kept() -> None:
    text = _rdf(
        '<bib:Article rdf:about="#item_1"><z:itemType>journalArticle</z:itemType>'
        '<dcterms:isPartOf rdf:resource="#a"/></bib:Article>'
        '<bib:Journal rdf:about="#a"><dcterms:isPartOf rdf:resource="#b"/>'
        "</bib:Journal>"
        '<bib:Series rdf:about="#b"><dcterms:isPartOf rdf:resource="#a"/>'
        "</bib:Series>"
    )

    assert loads_raw(text, format="rdf")[0]["isPartOf"] == {
        "Journal": {
            "@about": "#a",
            "isPartOf": {"Series": {"@about": "#b", "isPartOf": {"@resource": "#a"}}},
        }
    }


def test_rdf_empty_input_and_export_return_no_records() -> None:
    assert loads_raw("", format="rdf") == []
    assert loads_raw(_rdf(""), format="rdf") == []


def test_rdf_with_only_child_items_returns_no_records() -> None:
    text = _rdf(
        '<bib:Memo rdf:about="#item_1"><z:itemType>note</z:itemType></bib:Memo>'
    )

    assert loads_raw(text, format="rdf") == []


def test_rdf_without_zotero_items_raises_parse_error() -> None:
    text = _rdf(
        '<rdf:Description rdf:about="#a"><dc:title>T</dc:title></rdf:Description>'
    )

    with pytest.raises(ParseError, match="No Zotero RDF items found"):
        loads_raw(text, format="rdf")


def test_rdf_other_root_elements_raise_parse_error() -> None:
    with pytest.raises(ParseError, match="Unsupported RDF root element 'xml'"):
        loads_raw("<xml><records/></xml>", format="rdf")


def test_rdf_malformed_input_raises_parse_error() -> None:
    with pytest.raises(ParseError, match="Could not parse RDF input"):
        loads_raw("<rdf:RDF", format="rdf")


def test_rdf_writing_is_unsupported() -> None:
    with pytest.raises(UnsupportedFormatError):
        to_string({"a": {"ID": "a", "ENTRYTYPE": "misc"}}, format="rdf")
