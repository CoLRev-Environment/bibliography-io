"""Tests for loading EndNote XML, PubMed XML, and MODS."""

import json
import warnings
from pathlib import Path
from typing import Any

import pytest

from bibliography_io import ParseError, load, load_raw, loads, loads_raw

DATA = Path(__file__).parents[1] / "data" / "xml"
FLAVORS = ("endnote", "pubmed", "mods")
MODS = 'xmlns="http://www.loc.gov/mods/v3"'


def _load_one(text: str) -> dict[str, Any]:
    """Load a single XML record, failing on any dropped-data warning."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        records = loads(text, format="xml")
    assert list(records) == ["000001"]
    return records["000001"]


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


@pytest.mark.parametrize("flavor", FLAVORS)
def test_xml_fixtures_load_normalized(flavor: str) -> None:
    source = DATA / f"{flavor}.xml"
    expected = json.loads(
        (DATA / f"{flavor}_expected.json").read_text(encoding="utf-8")
    )

    with pytest.warns(UserWarning, match="Dropped XML data"):
        assert load(source) == expected
    with pytest.warns(UserWarning, match="Dropped XML data"):
        assert loads(source.read_text(encoding="utf-8"), format="xml") == expected


def test_xml_dropped_data_is_reported_once_per_load() -> None:
    with pytest.warns(UserWarning) as captured:
        load(DATA / "endnote.xml")

    assert [str(warning.message) for warning in captured] == [
        "Dropped XML data without a normalized field mapping: database, "
        "source-app, rec-number, foreign-keys, section. Use load_raw() to "
        "access it."
    ]


def test_xml_dropped_data_reports_partially_used_elements() -> None:
    with pytest.warns(UserWarning) as captured:
        load(DATA / "pubmed.xml")

    message = str(captured[0].message)
    assert "MedlineCitation/Article/AuthorList/Author/AffiliationInfo" in message
    assert "MedlineCitation/MeshHeadingList" in message
    assert "PubmedData/ArticleIdList/ArticleId" in message
    assert "MedlineCitation/Article/ArticleTitle" not in message


def test_endnote_xml_unknown_reference_type_is_misc() -> None:
    record = _load_one(
        "<xml><records><record>"
        '<ref-type name="Web Page">12</ref-type>'
        "<titles><title>A page</title></titles>"
        "</record></records></xml>"
    )

    assert record == {"ID": "000001", "ENTRYTYPE": "misc", "title": "A page"}


def test_endnote_xml_conference_proceeding_is_inproceedings() -> None:
    record = _load_one(
        "<xml><records><record>"
        '<ref-type name="Conference Proceeding">10</ref-type>'
        "<titles><title>A paper</title></titles>"
        "</record></records></xml>"
    )

    assert record == {"ID": "000001", "ENTRYTYPE": "inproceedings", "title": "A paper"}


def test_endnote_xml_computer_program_is_software() -> None:
    record = _load_one(
        "<xml><records><record>"
        '<ref-type name="Computer Program">9</ref-type>'
        "<titles><title>A tool</title></titles>"
        "</record></records></xml>"
    )

    assert record == {"ID": "000001", "ENTRYTYPE": "software", "title": "A tool"}


def test_endnote_xml_book_maps_secondary_title_and_isbn() -> None:
    record = _load_one(
        "<xml><records><record>"
        '<ref-type name="Book">6</ref-type>'
        "<titles><title>A book</title><secondary-title>A series</secondary-title>"
        "</titles><isbn>978-0-00-000000-2</isbn>"
        "</record></records></xml>"
    )

    assert record == {
        "ID": "000001",
        "ENTRYTYPE": "book",
        "title": "A book",
        "series": "A series",
        "isbn": "978-0-00-000000-2",
    }


def test_pubmed_xml_medline_date_elocation_doi_and_start_page() -> None:
    record = _load_one(
        "<PubmedArticleSet><PubmedArticle><MedlineCitation><Article>"
        "<Journal><JournalIssue><PubDate><MedlineDate>2023 Dec-2024 Jan"
        "</MedlineDate></PubDate></JournalIssue></Journal>"
        "<ArticleTitle>A title</ArticleTitle>"
        "<Pagination><StartPage>e101</StartPage></Pagination>"
        '<ELocationID EIdType="doi">10.1234/eloc</ELocationID>'
        "<Abstract><AbstractText>Unlabeled abstract.</AbstractText></Abstract>"
        "<AuthorList><Author><LastName>Doe</LastName><Initials>J</Initials>"
        "</Author></AuthorList>"
        "</Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"
    )

    assert record == {
        "ID": "000001",
        "ENTRYTYPE": "article",
        "title": "A title",
        "author": "Doe, J",
        "year": "2023",
        "pages": "e101",
        "doi": "10.1234/eloc",
        "abstract": "Unlabeled abstract.",
    }


def test_pubmed_xml_sparse_record_omits_missing_fields() -> None:
    record = _load_one(
        "<PubmedArticleSet><PubmedArticle><MedlineCitation>"
        "<PMID>12345678</PMID>"
        "</MedlineCitation></PubmedArticle></PubmedArticleSet>"
    )

    assert record == {"ID": "000001", "ENTRYTYPE": "article", "pmid": "12345678"}


def test_pubmed_xml_book_without_chapter_title_is_a_book() -> None:
    record = _load_one(
        "<PubmedArticleSet><PubmedBookArticle><BookDocument>"
        '<PMID Version="1">34567890</PMID>'
        "<Book><BookTitle>A book</BookTitle>"
        "<PubDate><Year>2020</Year></PubDate>"
        '<AuthorList Type="authors"><Author><LastName>Lee</LastName>'
        "<ForeName>Min</ForeName></Author></AuthorList>"
        "<Isbn>978-0-00-000000-3</Isbn></Book>"
        "</BookDocument></PubmedBookArticle></PubmedArticleSet>"
    )

    assert record == {
        "ID": "000001",
        "ENTRYTYPE": "book",
        "pmid": "34567890",
        "title": "A book",
        "author": "Lee, Min",
        "year": "2020",
        "isbn": "978-0-00-000000-3",
    }


def test_mods_zotero_genre_unroled_names_and_non_sort_title() -> None:
    record = _load_one(
        f"<modsCollection {MODS}><mods>"
        '<genre authority="local">journalArticle</genre>'
        "<titleInfo><nonSort>The</nonSort><title>example</title></titleInfo>"
        '<name><namePart type="family">Doe</namePart>'
        '<namePart type="given">Jane</namePart></name>'
        "<name><namePart>Example Study Group</namePart></name>"
        '<relatedItem type="host"><titleInfo><title>Journal</title></titleInfo>'
        '<part><extent unit="pages"><list>e101</list></extent></part>'
        "</relatedItem>"
        "</mods></modsCollection>"
    )

    assert record == {
        "ID": "000001",
        "ENTRYTYPE": "article",
        "title": "The example",
        "author": "Doe, Jane and Example Study Group",
        "journal": "Journal",
        "pages": "e101",
    }


@pytest.mark.parametrize(
    ("host", "entrytype", "container"),
    [
        (
            "<originInfo><issuance>continuing</issuance></originInfo>",
            "article",
            "journal",
        ),
        ('<genre authority="marcgt">book</genre>', "incollection", "booktitle"),
        ("<genre>conference publication</genre>", "inproceedings", "booktitle"),
    ],
)
def test_mods_entrytype_is_inferred_from_host_item(
    host: str, entrytype: str, container: str
) -> None:
    record = _load_one(
        f"<mods {MODS}><titleInfo><title>Part</title></titleInfo>"
        f'<relatedItem type="host"><titleInfo><title>Host</title></titleInfo>'
        f"{host}</relatedItem></mods>"
    )

    assert record == {
        "ID": "000001",
        "ENTRYTYPE": entrytype,
        "title": "Part",
        container: "Host",
    }


@pytest.mark.parametrize(
    ("genre", "entrytype"),
    [
        ("software", "software"),
        ("computer program", "software"),
        ("computerProgram", "software"),
        ("dataset", "dataset"),
        ("data set", "dataset"),
    ],
)
def test_mods_software_and_dataset_genres(genre: str, entrytype: str) -> None:
    record = _load_one(
        f"<mods {MODS}><titleInfo><title>Work</title></titleInfo>"
        f"<genre>{genre}</genre></mods>"
    )

    assert record == {"ID": "000001", "ENTRYTYPE": entrytype, "title": "Work"}


def test_mods_without_type_information_is_misc_and_host_editors_are_kept() -> None:
    record = _load_one(
        f"<mods {MODS}><titleInfo><title>Chapter</title></titleInfo>"
        '<relatedItem type="host"><titleInfo><title>Collection</title></titleInfo>'
        '<name><namePart type="family">Brown</namePart>'
        '<role><roleTerm type="code">edt</roleTerm></role></name>'
        "</relatedItem></mods>"
    )

    assert record == {
        "ID": "000001",
        "ENTRYTYPE": "misc",
        "title": "Chapter",
        "editor": "Brown",
        "booktitle": "Collection",
    }


def test_mods_names_with_other_roles_are_reported_as_dropped() -> None:
    text = (
        f"<mods {MODS}><titleInfo><title>Thesis</title></titleInfo>"
        '<name><namePart type="family">Advisor</namePart>'
        "<role><roleTerm>thesis advisor</roleTerm></role></name></mods>"
    )

    with pytest.warns(UserWarning, match=r"mapping: name\. Use"):
        records = loads(text, format="xml")

    assert records["000001"] == {"ID": "000001", "ENTRYTYPE": "misc", "title": "Thesis"}


def test_xml_superscripts_and_subscripts_are_kept_in_normalized_values() -> None:
    record = _load_one(
        "<PubmedArticleSet><PubmedArticle><MedlineCitation><Article>"
        "<ArticleTitle><sup>3</sup>H-thymidine and CO<sub>2</sub></ArticleTitle>"
        "</Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"
    )

    assert record["title"] == "<sup>3</sup>H-thymidine and CO<sub>2</sub>"
