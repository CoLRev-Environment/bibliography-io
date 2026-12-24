"""Tests for updating primary BibTeX files in place."""

from enum import Enum
from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import load_raw, update
from bibliography_io.exceptions import RecordValidationError


class _RecordState(Enum):
    MD_IMPORTED = "md_imported"
    NUMERIC_STATE = 17


def test_update_replaces_matching_records_and_preserves_other_bytes(
    tmp_path: Path,
) -> None:
    path = tmp_path / "records.bib"
    untouched = b"""\
@misc{keep,
   title = {Keep exactly},
}

"""
    path.write_bytes(
        b"% bibliography header\n"
        + b"""\
@article{replace,
   title = {Old},
}

"""
        + untouched
    )

    update(
        path,
        {
            "replace": {
                "ID": "replace",
                "ENTRYTYPE": "article",
                "title": "A much longer replacement",
            }
        },
    )

    content = path.read_bytes()
    assert content.startswith(b"% bibliography header\n")
    assert b"title                         = {A much longer replacement}" in content
    assert content.endswith(untouched)


def test_update_appends_records_missing_from_file(tmp_path: Path) -> None:
    path = tmp_path / "records.bib"
    path.write_text(
        """\
@misc{existing,
}
""",
        encoding="utf-8",
    )

    update(
        path,
        {"new": {"ID": "new", "ENTRYTYPE": "article", "title": "New"}},
    )

    content = path.read_text(encoding="utf-8")
    assert "@misc{existing," in content
    assert "@article{new," in content


def _article(record_id: str, title: str) -> dict[str, str]:
    return {"ID": record_id, "ENTRYTYPE": "article", "title": title}


def _entry(record_id: str, title: str) -> bytes:
    return f"@article{{{record_id},\n   title{' ' * 25}= {{{title}}},\n}}".encode()


def test_update_inserts_records_in_id_order_and_keeps_bytes_around_entries(
    tmp_path: Path,
) -> None:
    path = tmp_path / "records.bib"
    path.write_bytes(
        b"% header\n\n"
        b"@article{b,\n  title = {B},\n}\n\n\n"
        b"@article{d,\n  title = {D},\n}\n"
    )

    update(
        path,
        {
            "e": _article("e", "E"),
            "b": _article("b", "Changed"),
            "c": _article("c", "C"),
            "a": _article("a", "A"),
        },
    )

    assert path.read_bytes() == (
        b"% header\n\n"
        + _entry("a", "A")
        + b"\n\n"
        + _entry("b", "Changed")
        + b"\n\n\n"
        + _entry("c", "C")
        + b"\n\n"
        + b"@article{d,\n  title = {D},\n}"
        + b"\n\n"
        + _entry("e", "E")
        + b"\n"
    )


def test_update_leaves_files_as_write_primary_writes_them(tmp_path: Path) -> None:
    existing = {"b": _article("b", "B"), "d": _article("d", "D")}
    changes = {
        "a": _article("a", "A"),
        "b": _article("b", "Changed"),
        "c": _article("c", "C"),
        "e": _article("e", "E"),
    }
    updated = tmp_path / "updated.bib"
    expected = tmp_path / "expected.bib"
    bibio.write_primary(existing, path=updated)

    update(updated, changes)
    bibio.write_primary({**existing, **changes}, path=expected)

    assert updated.read_bytes() == expected.read_bytes()


def test_update_handles_shorter_replacement(tmp_path: Path) -> None:
    path = tmp_path / "records.bib"
    path.write_text(
        """\
@article{replace,
   title = {A very long old value},
}

@misc{keep,
   title = {Keep},
}""",
        encoding="utf-8",
    )

    update(
        path,
        {"replace": {"ID": "replace", "ENTRYTYPE": "article", "title": "Short"}},
    )

    content = path.read_text(encoding="utf-8")
    assert "title                         = {Short}" in content
    assert content.endswith("@misc{keep,\n   title = {Keep},\n}")


def test_update_creates_file_and_serializes_structured_fields(tmp_path: Path) -> None:
    path = tmp_path / "new.bib"
    update(
        path,
        {
            "new": {
                "ID": "new",
                "ENTRYTYPE": "article",
                "colrev_origin": ["source"],
                "colrev_masterdata_provenance": {
                    "title": {"source": "source", "note": ""}
                },
            }
        },
        mapping_fields={"colrev_masterdata_provenance"},
        list_fields={"colrev_origin"},
    )

    record = load_raw(
        path,
        mapping_fields={"colrev_masterdata_provenance"},
        list_fields={"colrev_origin"},
    )[0]
    assert record["colrev_origin"] == ["source"]
    assert record["colrev_masterdata_provenance"]["title"]["source"] == "source"


def test_update_requires_mapping_keys_to_match_record_ids(tmp_path: Path) -> None:
    with pytest.raises(RecordValidationError, match="does not match its ID"):
        update(
            tmp_path / "records.bib",
            {"mapping-key": {"ID": "record-id", "ENTRYTYPE": "article"}},
        )


def test_update_escapes_unbalanced_braces(tmp_path: Path) -> None:
    output = tmp_path / "records.bib"
    records = {
        "id_0006185": {
            "ID": "id_0006185",
            "ENTRYTYPE": "article",
            "abstract": "but not RIPost {33.2+/-6% with RIPC+wort",
        }
    }

    with pytest.warns(UserWarning, match=r"'id_0006185' \(fields: abstract\)"):
        update(output, records)

    assert load_raw(output)[0]["abstract"] == (
        r"but not RIPost \{33.2+/-6% with RIPC+wort"
    )


def test_primary_update_converts_enum_field_values(tmp_path: Path) -> None:
    records = {
        "one": {
            "ID": "one",
            "ENTRYTYPE": "article",
            "review_state": _RecordState.NUMERIC_STATE,
        }
    }
    output = tmp_path / "primary.bib"

    update(output, records)

    assert bibio.load_primary(output)["one"]["review_state"] == "NUMERIC_STATE"
    assert records["one"]["review_state"] is _RecordState.NUMERIC_STATE


def test_primary_update_rejects_undeclared_non_string_values(tmp_path: Path) -> None:
    records = {"one": {"ID": "one", "ENTRYTYPE": "article", "title": 42}}

    with pytest.raises(
        bibio.RecordValidationError,
        match="primary record 'one' field 'title' must be a string",
    ):
        bibio.update(tmp_path / "primary.bib", records)
