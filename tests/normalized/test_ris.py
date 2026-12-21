"""Tests for normalized RIS loading."""

import re
import warnings
from pathlib import Path

import pytest

from bibliography_io import load, load_raw, loads, write
from bibliography_io.loaders.ris import load_ris

DATA = Path(__file__).parents[1] / "data" / "ris"


def test_default_ris_entrytypes() -> None:
    """Normalize known, unknown, and missing RIS reference types."""
    for ris_type, expected in (
        ("JOUR", "article"),
        ("CONF", "inproceedings"),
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


_EQUIVALENT_TAGS = pytest.mark.parametrize(
    ("preferred", "alternative", "field"),
    [("TI", "T1", "title"), ("AB", "N2", "abstract")],
)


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
    records = load(DATA / "load.ris")
    assert list(records) == ["000001", "000002"]
    assert records["000001"]["ENTRYTYPE"] == "inproceedings"
    assert records["000001"]["booktitle"].startswith("Secondary Title")
    assert records["000001"]["author"].count(" and ") == 4
    assert records["000002"]["journal"].startswith("Secondary Title")


def test_ris_type_tag_normalizes_to_bibtex_entry_type() -> None:
    text = "TY  - CONF\nID  - conf-one\nTI  - Conference paper\nER  -"

    assert loads(text, format="ris") == {
        "000001": {
            "ENTRYTYPE": "inproceedings",
            "ID": "000001",
            "title": "Conference paper",
        }
    }
    assert load_ris("TY  - CONF\nTI  - Conference paper\nER  -", normalize=True) == {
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


def test_ris_load_write_round_trip(tmp_path: Path) -> None:
    records = load_raw(DATA / "write_expected.bib")
    output = tmp_path / "roundtrip.ris"
    write(records, path=output)

    expected = load(DATA / "write_expected.ris")
    assert load(output) == expected


def test_ris_writer_preserves_all_fixture_records(tmp_path: Path) -> None:
    records = load(DATA / "load.ris")
    output = tmp_path / "fixture-roundtrip.ris"
    write(records, path=output)
    written = load(output)

    assert len(written) == len(records) == 2
    for actual, wanted in zip(written.values(), records.values()):
        for field in ("ID", "ENTRYTYPE", "title", "author"):
            assert actual[field] == wanted[field]
