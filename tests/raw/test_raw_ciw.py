"""Tests for raw Web of Science field-tagged (CIW) loading."""

import json
from pathlib import Path

import pytest

from bibliography_io import ParseError, UnsupportedFormatError
from bibliography_io import load_raw, loads_raw, to_string

DATA = Path(__file__).parents[1] / "data" / "ciw"
FIXTURES = ("journal_article", "proceedings_paper", "book_chapter")


@pytest.mark.parametrize("name", FIXTURES)
def test_ciw_fixtures_load_raw(name: str) -> None:
    source = DATA / f"{name}.ciw"
    expected = json.loads(
        (DATA / f"{name}_raw_expected.json").read_text(encoding="utf-8")
    )

    assert load_raw(source) == expected
    assert loads_raw(source.read_text(encoding="utf-8"), format="ciw") == expected


def test_ciw_raw_records_keep_tags_without_file_tags_or_entrytype() -> None:
    records = load_raw(DATA / "journal_article.ciw")

    assert records[0]["PT"] == "J"
    assert records[0]["UT"] == "WOS:000123456700001"
    assert not {"FN", "VR", "ER", "EF", "ENTRYTYPE"} & set(records[0])


def test_ciw_raw_id_is_the_keywords_plus_tag() -> None:
    records = load_raw(DATA / "journal_article.ciw")

    assert records[0]["ID"] == "SYSTEMATIC REVIEWS; QUALITY"


def test_ciw_continuation_lines_are_joined_with_newlines() -> None:
    records = loads_raw(
        "PT J\nAU Doe, J\n   Smith, JA\nTI A wrapped\n   title\nER\n", format="ciw"
    )

    assert records == [{"PT": "J", "AU": "Doe, J\nSmith, JA", "TI": "A wrapped\ntitle"}]


def test_ciw_continuation_after_repeated_tag_extends_last_value() -> None:
    records = loads_raw("PT J\nDE first\nDE second\n   third\nER\n", format="ciw")

    assert records == [{"PT": "J", "DE": ["first", "second\nthird"]}]


def test_ciw_tag_without_value_takes_following_line() -> None:
    records = loads_raw("PT J\nAB\n   Abstract text\nER\n", format="ciw")

    assert records == [{"PT": "J", "AB": "Abstract text"}]


def test_ciw_records_end_at_er_blank_lines_and_end_of_input() -> None:
    text = "PT J\nTI First\nER\nPT J\nTI Second\n\nPT J\nTI Third"

    assert loads_raw(text, format="ciw") == [
        {"PT": "J", "TI": "First"},
        {"PT": "J", "TI": "Second"},
        {"PT": "J", "TI": "Third"},
    ]


def test_ciw_crlf_and_byte_order_mark_are_accepted() -> None:
    text = (
        "\ufeffFN Clarivate Analytics Web of Science\r\nVR 1.0\r\n"
        "PT J\r\nTI Title\r\nER\r\n\r\nEF\r\n"
    )

    assert loads_raw(text, format="ciw") == [{"PT": "J", "TI": "Title"}]


def test_ciw_empty_input_returns_no_records() -> None:
    assert loads_raw("", format="ciw") == []
    assert loads_raw(" \n\n", format="ciw") == []


def test_ciw_text_without_tags_raises_parse_error() -> None:
    with pytest.raises(ParseError, match="No CIW records found"):
        loads_raw("not a Web of Science file\n", format="ciw")


def test_ciw_writing_is_unsupported() -> None:
    with pytest.raises(UnsupportedFormatError):
        to_string({"a": {"ID": "a", "ENTRYTYPE": "misc"}}, format="ciw")
