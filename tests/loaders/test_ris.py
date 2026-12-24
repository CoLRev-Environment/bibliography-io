"""Tests for loading RIS."""

import json
import re
import warnings
from pathlib import Path

import pytest

from bibliography_io import load, load_raw, loads, loads_raw

DATA = Path(__file__).parents[1] / "data" / "ris"
_EQUIVALENT_TAGS = pytest.mark.parametrize(
    ("preferred", "alternative", "field"),
    [("TI", "T1", "title"), ("AB", "N2", "abstract")],
)


def test_load_raw_ris_fixtures() -> None:
    raw_expected = json.loads(
        (DATA / "load_raw_expected.json").read_text(encoding="utf-8")
    )
    raw_records = load_raw(DATA / "load.ris")

    assert raw_records == raw_expected


def test_ris_new_type_tag_closes_unterminated_record() -> None:
    text = "TY  - JOUR\nTI  - First\nTY  - JOUR\nTI  - Second\nER  -"

    records = loads_raw(text, format="ris")

    assert len(records) == 2
    assert [record["TI"] for record in records] == ["First", "Second"]


def test_ris_untagged_lines_continue_the_previous_value() -> None:
    text = (
        "1.\nTY  - JOUR\nKW  - first\nsecond\n\nthird\nAU  - One, A.\n"
        "AU  - Two, B.\ncontinued\nER  -\n% comment between records\n"
    )

    assert loads_raw(text, format="ris") == [
        {
            "TY": "JOUR",
            "KW": "first\nsecond\nthird",
            "AU": ["One, A.", "Two, B.\ncontinued"],
        }
    ]


def test_ris_type_tag_is_preserved_in_raw_mode(tmp_path: Path) -> None:
    text = "TY  - CONF\nID  - conf-one\nTI  - Conference paper\nER  -"
    source = tmp_path / "conference.ris"
    source.write_text(text, encoding="utf-8")

    raw = load_raw(source)

    assert raw == [{"TY": "CONF", "ID": "conf-one", "TI": "Conference paper"}]
    assert "ENTRYTYPE" not in raw[0]


def test_ris_equivalent_tags_are_preserved_in_raw_mode() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        raw = load_raw(DATA / "equivalent_tags.ris")

    assert raw[1] == {"TY": "JOUR", "T1": "Title from T1", "N2": "Abstract from N2"}
    assert raw[5] == {
        "TY": "JOUR",
        "T1": "Conflicting title from T1",
        "TI": "Conflicting title from TI",
        "N2": "Conflicting abstract from N2",
        "AB": "Conflicting abstract from AB",
    }


def test_load_ris_type_tag_raw_mode() -> None:
    assert loads_raw("TY  - CONF\nTI  - Conference paper\nER  -", format="ris") == [
        {"TY": "CONF", "TI": "Conference paper"}
    ]


def test_default_ris_entrytypes() -> None:
    """Normalize known, unknown, and missing RIS reference types."""
    for ris_type, expected in (
        ("JOUR", "article"),
        ("CONF", "inproceedings"),
        ("COMP", "software"),
        ("DATA", "dataset"),
        ("UNLISTED", "misc"),
        (None, "misc"),
    ):
        type_line = f"TY  - {ris_type}\n" if ris_type is not None else ""
        records = loads(f"{type_line}ID  - test\nTI  - A title\nER  -\n", format="ris")
        record = next(iter(records.values()))
        assert record["ENTRYTYPE"] == expected
        assert record["title"] == "A title"


def test_default_ris_common_fields_and_precedence() -> None:
    """Normalize common RIS fields and prefer TI over T1 when both occur."""
    with pytest.warns(UserWarning, match="different TI and T1 values; using TI"):
        records = loads(
            "TY  - JOUR\nID  - test\nTI  - Main title\nT1  - Other title\n"
            "PY  - 2011\nAU  - Doe, Jane\nAU  - Roe, John\n"
            "JO  - Main Journal\nDO  - 10.1000/test\nSP  - 10\nEP  - 20\nER  -\n",
            format="ris",
        )
    record = records["000001"]
    assert record["title"] == "Main title"
    assert record["year"] == "2011"
    assert record["author"] == "Doe, Jane and Roe, John"
    assert record["journal"] == "Main Journal"
    assert record["doi"] == "10.1000/test"
    assert record["pages"] == "10--20"


def test_default_ris_maps_n2_to_abstract() -> None:
    records = loads("TY  - JOUR\nTI  - A title\nN2  - From N2\nER  -\n", format="ris")

    assert records["000001"] == {
        "ENTRYTYPE": "article",
        "ID": "000001",
        "title": "A title",
        "abstract": "From N2",
    }


@_EQUIVALENT_TAGS
@pytest.mark.parametrize(
    ("preferred_value", "alternative_value", "expected"),
    [
        ("Preferred text", "", "Preferred text"),
        ("", "Alternative text", "Alternative text"),
        ("   ", "Alternative text", "Alternative text"),
        ("Same text", "Same text", "Same text"),
        ("", "", None),
    ],
)
def test_default_ris_equivalent_tags_prefer_non_empty_value(
    preferred: str,
    alternative: str,
    field: str,
    preferred_value: str,
    alternative_value: str,
    expected: str | None,
) -> None:
    text = (
        f"TY  - JOUR\n{preferred}  - {preferred_value}\n"
        f"{alternative}  - {alternative_value}\nER  -\n"
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        record = loads(text, format="ris")["000001"]

    assert record.get(field) == expected
    assert preferred not in record
    assert alternative not in record


@_EQUIVALENT_TAGS
def test_default_ris_conflicting_equivalent_tags_keep_first_and_warn(
    preferred: str, alternative: str, field: str
) -> None:
    # The alternative tag comes first in the file: precedence is by tag.
    text = (
        f"TY  - JOUR\n{alternative}  - Alternative text\n"
        f"{preferred}  - Preferred text\nER  -\n"
    )
    message = (
        f"RIS record '000001' has different {preferred} and {alternative} "
        f"values; using {preferred}"
    )

    with pytest.warns(UserWarning, match=re.escape(message)):
        record = loads(text, format="ris")["000001"]

    assert record[field] == "Preferred text"
    assert alternative not in record


def test_default_ris_keywords_split_at_line_breaks() -> None:
    records = loads(
        "TY  - JOUR\nKW  - first\nsecond\nKW  - third\nER  -\n", format="ris"
    )

    assert records["000001"]["keywords"] == "first, second, third"


def test_default_ris_maps_journal_abbreviation() -> None:
    records = loads(
        "TY  - JOUR\nJO  - Journal of Examples\nJA  - J. Ex.\nER  -\n", format="ris"
    )

    assert records["000001"]["journal"] == "Journal of Examples"
    assert records["000001"]["journal_abbreviation"] == "J. Ex."
    assert "JA" not in records["000001"]


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ("VL  - 12\n", "12"),
        ("VO  - 12\n", "12"),
        ("VL  - 12\nVO  - 12\n", "12"),
        ("VL  -\nVO  - 12\n", "12"),
    ],
)
def test_default_ris_vo_is_an_alternative_to_vl(tags: str, expected: str) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        record = loads(f"TY  - JOUR\n{tags}ER  -\n", format="ris")["000001"]

    assert record["volume"] == expected
    assert not {"VL", "VO"} & set(record)


def test_default_ris_conflicting_vo_warns_and_keeps_vl() -> None:
    with pytest.warns(UserWarning, match="different VL and VO values; using VL"):
        record = loads("TY  - JOUR\nVO  - 13\nVL  - 12\nER  -\n", format="ris")[
            "000001"
        ]

    assert record["volume"] == "12"


@pytest.mark.parametrize(
    ("tags", "year", "date"),
    [
        ("PY  - 2020\n", "2020", None),
        ("PY  - 2020\nY1  - 4-8 Aug. 2020\n", "2020", "4-8 Aug. 2020"),
        ("PY  - 2011\nY1  - 2011\nDA  - 2011-01-01\n", "2011", "2011-01-01"),
        ("Y1  - 2019/05/01/Spring issue\n", "2019", "2019/05/01/Spring issue"),
        ("Y1  - 2019///\n", "2019", None),
        ("DA  - 2018/03/01\n", "2018", "2018/03/01"),
        ("PY  - In press\n", "In press", None),
    ],
)
def test_default_ris_dates_map_to_year_and_date(
    tags: str, year: str, date: str | None
) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        record = loads(f"TY  - JOUR\n{tags}ER  -\n", format="ris")["000001"]

    assert record["year"] == year
    assert record.get("date") == date
    assert not {"PY", "Y1", "DA"} & set(record)


def test_default_ris_conflicting_dates_warn_and_keep_preferred_tag() -> None:
    text = "TY  - JOUR\nPY  - 2020\nY1  - 2021/01/02\nDA  - 2020/12/31\nER  -\n"

    with pytest.warns(UserWarning) as caught:
        record = loads(text, format="ris")["000001"]

    assert record["year"] == "2020"
    assert record["date"] == "2020/12/31"
    assert [str(warning.message) for warning in caught] == [
        "RIS record '000001' has different PY and Y1 years; using PY",
        "RIS record '000001' has different DA and Y1 dates; using DA",
    ]


def test_load_ris_equivalent_tags_fixture() -> None:
    with pytest.warns(UserWarning) as caught:
        records = load(DATA / "equivalent_tags.ris")

    assert {
        record_id: (record.get("title"), record.get("abstract"))
        for record_id, record in records.items()
    } == {
        "000001": ("Title from TI", "Abstract from AB"),
        "000002": ("Title from T1", "Abstract from N2"),
        "000003": (
            "Title from T1 when TI is empty",
            "Abstract from N2 when AB is empty",
        ),
        "000004": (
            "Title from TI when T1 is empty",
            "Abstract from AB when N2 is empty",
        ),
        "000005": ("Identical title", "Identical abstract"),
        "000006": ("Conflicting title from TI", "Conflicting abstract from AB"),
    }
    assert [str(warning.message) for warning in caught] == [
        "RIS record '000006' has different TI and T1 values; using TI",
        "RIS record '000006' has different AB and N2 values; using AB",
    ]
    for record in records.values():
        assert not {"TI", "T1", "AB", "N2"} & set(record)


def test_load_ris_fixtures() -> None:
    source = DATA / "load.ris"
    expected = json.loads((DATA / "load_expected.json").read_text(encoding="utf-8"))

    assert load(source) == expected
    assert loads(source.read_text(encoding="utf-8"), format="ris") == expected


def test_ris_type_tag_normalizes_to_bibtex_entry_type() -> None:
    text = "TY  - CONF\nID  - conf-one\nTI  - Conference paper\nER  -"

    assert loads(text, format="ris") == {
        "000001": {
            "ENTRYTYPE": "inproceedings",
            "ID": "000001",
            "title": "Conference paper",
        }
    }
    assert loads("TY  - CONF\nTI  - Conference paper\nER  -", format="ris") == {
        "000001": {
            "ENTRYTYPE": "inproceedings",
            "ID": "000001",
            "title": "Conference paper",
        }
    }


def test_numbered_ris_fixture_is_normalized() -> None:
    records = load(DATA / "nestedknowledge_numbered_records.ris")

    assert len(records) == 3
    assert "Activation of peroxisome-proliferator-receptor alpha" in str(
        records["000001"]["title"]
    )
    assert records["000003"]["author"].startswith("M., Aban")
    assert records["000001"]["year"] == "2011"
    assert records["000001"]["doi"] == "10.1258/ebm.2010.011f01"
    assert records["000003"]["abstract"].startswith("PURPOSE:")


def test_loads_ris_text_returns_normalized_records() -> None:
    assert loads("TY  - JOUR\nTI  - A title\nER  -", format="ris") == {
        "000001": {"ENTRYTYPE": "article", "ID": "000001", "title": "A title"}
    }
