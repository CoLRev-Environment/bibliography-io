"""Tests for raw EndNote XML, PubMed XML, and MODS loading."""

import json
from pathlib import Path

import pytest

from bibliography_io import ParseError, UnsupportedFormatError
from bibliography_io import load_raw, loads_raw, to_string


DATA = Path(__file__).parents[1] / "data" / "xml"
FLAVORS = ("endnote", "pubmed", "mods")


@pytest.mark.parametrize("flavor", FLAVORS)
def test_xml_fixtures_load_raw(flavor: str) -> None:
    source = DATA / f"{flavor}.xml"
    expected = json.loads(
        (DATA / f"{flavor}_raw_expected.json").read_text(encoding="utf-8")
    )

    assert load_raw(source) == expected
    assert loads_raw(source.read_text(encoding="utf-8"), format="xml") == expected


def test_endnote_xml_style_runs_are_flattened_and_attributes_kept() -> None:
    records = load_raw(DATA / "endnote.xml")

    assert len(records) == 3
    assert records[0]["titles"]["title"] == (
        "Effects of Escherichia coli on example outcomes"
    )
    assert records[0]["ref-type"] == {"@name": "Journal Article", "#text": "17"}
    assert records[0]["contributors"]["authors"]["author"] == [
        "Doe, Jane",
        "Smith, John A.",
    ]
    assert records[1]["contributors"]["secondary-authors"]["author"] == "Brown, Chris"
    assert records[0]["abstract"] == "Outcomes improved by 10<sup>3</sup>-fold."
    assert records[2]["contributors"]["authors"]["author"] == "Nguyen, Thi"
    assert records[2]["abstract"] == "First paragraph.\rSecond paragraph."


def test_pubmed_xml_inline_markup_is_flattened_and_attributes_kept() -> None:
    records = load_raw(DATA / "pubmed.xml")

    assert len(records) == 2
    article = records[0]["MedlineCitation"]["Article"]
    assert article["ArticleTitle"] == "Effects of Escherichia coli on example outcomes."
    assert article["Abstract"]["AbstractText"][0] == {
        "@Label": "BACKGROUND",
        "@NlmCategory": "BACKGROUND",
        "#text": "Example background with CO<sub>2</sub> levels.",
    }
    assert article["Abstract"]["AbstractText"][1]["#text"] == (
        "Outcomes improved by 10<sup>3</sup>-fold."
    )
    assert records[0]["PubmedData"]["ArticleIdList"]["ArticleId"][1] == {
        "@IdType": "doi",
        "#text": "10.1234/example.2024.001",
    }
    assert records[1]["BookDocument"]["PMID"] == {"@Version": "1", "#text": "23456789"}


def test_pubmed_xml_title_fully_wrapped_in_inline_markup_is_flattened() -> None:
    text = (
        "<PubmedArticleSet><PubmedArticle><MedlineCitation><Article>"
        "<ArticleTitle><i>Escherichia coli</i></ArticleTitle>"
        "</Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"
    )

    records = loads_raw(text, format="xml")

    assert records == [
        {"MedlineCitation": {"Article": {"ArticleTitle": "Escherichia coli"}}}
    ]


def test_mods_xml_namespaces_are_removed_from_elements_and_attributes() -> None:
    records = load_raw(DATA / "mods.xml")

    assert len(records) == 2
    assert records[0]["@ID"] == "doe2024"
    assert records[0]["identifier"] == {
        "@type": "doi",
        "#text": "10.1234/example.2024.001",
    }
    assert records[1]["titleInfo"][1] == {
        "@type": "translated",
        "@lang": "de",
        "title": "Handbuch für Beispielmethoden",
    }
    assert records[1]["relatedItem"]["@href"] == "https://example.org/series/methods"


def test_single_mods_root_is_loaded_as_one_record() -> None:
    text = (
        '<mods xmlns="http://www.loc.gov/mods/v3">'
        "<titleInfo><title>Single</title></titleInfo></mods>"
    )

    assert loads_raw(text, format="xml") == [{"titleInfo": {"title": "Single"}}]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "  \n",
        "<xml><records/></xml>",
        "<PubmedArticleSet></PubmedArticleSet>",
        '<modsCollection xmlns="http://www.loc.gov/mods/v3"/>',
    ],
)
def test_empty_xml_inputs_return_no_records(text: str) -> None:
    assert loads_raw(text, format="xml") == []


def test_unknown_xml_root_raises_parse_error() -> None:
    with pytest.raises(ParseError, match="Unsupported XML root element 'catalog'"):
        loads_raw("<catalog><book/></catalog>", format="xml")


def test_malformed_xml_raises_parse_error() -> None:
    with pytest.raises(ParseError, match="Could not parse XML input"):
        loads_raw("<xml><records><record>", format="xml")


def test_nested_inline_markup_inside_scripts_is_flattened() -> None:
    text = (
        "<PubmedArticleSet><PubmedArticle><MedlineCitation><Article>"
        "<ArticleTitle>Mice<sup><i>-/-</i></sup></ArticleTitle>"
        "</Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"
    )

    records = loads_raw(text, format="xml")

    assert records[0]["MedlineCitation"]["Article"]["ArticleTitle"] == (
        "Mice<sup>-/-</sup>"
    )


def test_xml_writing_is_unsupported() -> None:
    with pytest.raises(UnsupportedFormatError):
        to_string({"a": {"ID": "a", "ENTRYTYPE": "misc"}}, format="xml")
