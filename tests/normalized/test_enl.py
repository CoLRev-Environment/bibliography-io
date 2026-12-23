"""Tests for normalized ENL loading."""

from pathlib import Path

import pytest

from bibliography_io import load, loads
from bibliography_io import load_raw

DATA = Path(__file__).parents[1] / "data" / "enl"


@pytest.mark.parametrize(
    ("reference_type", "entrytype"),
    [
        ("Journal Article", "article"),
        ("Computer Program", "software"),
        ("Dataset", "dataset"),
        ("Web Page", "misc"),
    ],
)
def test_enl_reference_types(reference_type: str, entrytype: str) -> None:
    records = loads(f"%0 {reference_type}\n%T Title\n", format="enl")

    assert records["000001"]["ENTRYTYPE"] == entrytype


def test_load_enl_fixture() -> None:
    records = load(DATA / "load.enl")
    expected = load_raw(DATA / "load_expected.bib")

    assert len(records) == 3
    assert len(expected) == 1
    actual_first = next(
        record
        for record in records.values()
        if record["title"].startswith("How Trust Leads")
    )
    expected_first = next(
        record for record in expected if record["title"].startswith("How Trust Leads")
    )
    assert actual_first["ENTRYTYPE"] == "article"
    assert actual_first["author"] == expected_first["author"]
    assert actual_first["title"] == expected_first["title"]
    assert actual_first["ID"] == "000001"

    assert records["000002"]["title"].startswith("Microsourcing - Using Information")
    assert records["000002"]["author"] == "Obal, Lorie"
    assert records["000002"]["year"] == "2009"
    assert records["000002"]["volume"] == "24"
    assert records["000002"]["number"] == "1"
    assert records["000002"]["abstract"].startswith(
        "Offshore outsourcing has increased"
    )

    assert records["000003"]["title"] == "MISQ Volume 45, Issue 3 Table of Contents"
    assert records["000003"]["year"] == "2021"
    assert records["000003"]["volume"] == "45"
    assert records["000003"]["number"] == "3"
    assert records["000003"]["pages"] == "i-ii"
