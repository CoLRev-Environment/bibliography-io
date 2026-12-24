"""Tests for the record contract that load() and loads() share across formats."""

import json
from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import get_nr_records, load_df, loads


def test_generic_normalization_preserves_unknown_names_and_skips_inference() -> None:
    text = (
        '[{"ID": "a", "Custom Field": "value", "authors": "Ada", "journal_book": "V"}]'
    )

    assert loads(text, format="json") == {
        "a": {
            "ID": "a",
            "ENTRYTYPE": "misc",
            "Custom Field": "value",
            "author": "Ada",
            "journal_book": "V",
        }
    }


def test_loaders_apply_their_own_field_aliases() -> None:
    bibtex = loads(
        """\
@article{sample,
  journaltitle={Journal},
}""",
        format="bib",
    )
    ris = loads("TY  - JOUR\nT1  - Title\nER  -", format="ris")
    json_records = loads(
        '[{"ID": "sample", "journaltitle": "Journal", "T1": "Title"}]', format="json"
    )

    assert bibtex["sample"]["journal"] == "Journal"
    assert ris["000001"]["title"] == "Title"
    assert json_records == {
        "sample": {
            "ID": "sample",
            "ENTRYTYPE": "misc",
            "journaltitle": "Journal",
            "T1": "Title",
        }
    }


def test_load_df_preserves_normalized_record_order(tmp_path: Path) -> None:
    pytest.importorskip("pandas")

    source = tmp_path / "records.bib"
    source.write_text(
        """\
@article{second,
  title={Second},
}
@book{first,
  title={First},
}""",
        encoding="utf-8",
    )

    records = load_df(source)

    assert records.index.tolist() == ["second", "first"]
    assert records["ID"].tolist() == ["second", "first"]
    assert records["title"].tolist() == ["Second", "First"]
    assert get_nr_records(source) == 2


def test_raw_and_generic_load_contracts(tmp_path: Path) -> None:
    source = tmp_path / "records.ris"
    source.write_text("TY  - JOUR\nTI  - A title\nAU  - Ada\nER  -", encoding="utf-8")

    assert bibio.load_raw(source) == [{"TY": "JOUR", "TI": "A title", "AU": "Ada"}]
    assert bibio.load(source) == {
        "000001": {
            "ENTRYTYPE": "article",
            "ID": "000001",
            "title": "A title",
            "author": "Ada",
        }
    }


def test_loads_generic_text_contract() -> None:
    assert bibio.loads("TY  - JOUR\nTI  - A title\nAU  - Ada\nER  -", format="ris") == {
        "000001": {
            "ENTRYTYPE": "article",
            "ID": "000001",
            "title": "A title",
            "author": "Ada",
        }
    }


@pytest.mark.parametrize("record", [{}, {"ID": " "}])
def test_generic_normalized_loaders_reject_missing_ids(
    tmp_path: Path, record: dict[str, object]
) -> None:
    text = json.dumps([record])
    source = tmp_path / "records.json"
    source.write_text(text, encoding="utf-8")

    with pytest.raises(bibio.MissingRecordIDError):
        bibio.load(source)
    with pytest.raises(bibio.MissingRecordIDError):
        bibio.loads(text, format="json")


def test_generic_normalized_loaders_reject_duplicate_ids(tmp_path: Path) -> None:
    text = json.dumps([{"ID": "same"}, {"ID": "same"}])
    source = tmp_path / "records.json"
    source.write_text(text, encoding="utf-8")

    with pytest.raises(bibio.DuplicateRecordIDError, match="same"):
        bibio.load(source)
    with pytest.raises(bibio.DuplicateRecordIDError, match="same"):
        bibio.loads(text, format="json")
