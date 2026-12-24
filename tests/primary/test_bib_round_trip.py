"""Randomized round-trip tests for primary BibTeX data.

Each seed generates a fixed set of records, so failures are reproducible.
"""

import random
import string
import warnings
from pathlib import Path

import pytest

from bibliography_io import load_primary, loads_primary, update, write_primary

SEEDS = range(50)
MAPPING_FIELDS = ("colrev_masterdata_provenance", "provenance")
LIST_FIELDS = ("colrev_origin", "tags")
OPTIONS = {"mapping_fields": MAPPING_FIELDS, "list_fields": LIST_FIELDS}
HEADER_FIELDS = {
    "ID",
    "ENTRYTYPE",
    "colrev_origin",
    "colrev_status",
    "file",
    "screening_criteria",
    "colrev_masterdata_provenance",
}

ENTRYTYPES = ("article", "book", "inproceedings", "misc", "online", "custom_type-2")
FIELD_NAMES = (
    "title",
    "author",
    "abstract",
    "note",
    "year",
    "colrev_status",
    "file",
    "screening_criteria",
    "custom-field",
    "colrev.source.id",
    "author+an:orcid",
    "ünïcode",
)
PROVENANCE_KEYS = ("title", "author", "year", "colrev.source.id", "custom-field")
NOTE_ITEMS = ("missing", "disagreement", "quality_defect", "not missing")
# IDs must not contain whitespace or any of "#%'(),={}.
ID_CHARACTERS = string.ascii_letters + string.digits + "_-.:/+@;\\[]~^$!?&*<>|äé"
# Fragments that stress BibTeX syntax. Each backslash escapes the next
# character within its fragment, so concatenated fragments keep braces
# balanced.
VALUE_FRAGMENTS = (
    "a",
    "Z",
    "0",
    "ü",
    "漢",
    " ",
    "\t",
    "\n",
    "\n   ",
    "{x}",
    "{}",
    "{{nested} text}",
    "\\\\",
    "\\{",
    "\\}",
    '\\"o',
    '"',
    "@",
    "\n@article{ghost, title = {y}}",
    "@misc{x, title={y}}",
    "=",
    ",",
    "#",
    "%",
    "\n% x",
    ";",
    ":",
    "~",
    "$x^2$",
    "'",
    "(",
    ")",
    "&",
)
# Fragments that load_primary() does not return unchanged.
NONCANONICAL_FRAGMENTS = ("{", "}", "\\", "\r", "\r\n", "   ")
# List items and provenance texts must not contain ;{} or line breaks.
ITEM_FRAGMENTS = ("a", "B", "0", "ü", "/", ".", "-", "@", "=", "?", ",", "#", "%")
ITEM_FRAGMENTS += ("(", ")", "\\", " ", ":")


def _text(rng: random.Random, fragments: tuple[str, ...], size: int) -> str:
    return "".join(rng.choice(fragments) for _ in range(rng.randint(1, size)))


def _value(rng: random.Random, *, canonical: bool) -> str:
    if canonical:
        return _text(rng, VALUE_FRAGMENTS, 8).strip() or "a"
    return _text(rng, VALUE_FRAGMENTS + NONCANONICAL_FRAGMENTS, 8)


def _item(rng: random.Random, *, canonical: bool) -> str:
    item = _text(rng, ITEM_FRAGMENTS, 6).strip() or "a"
    if canonical:
        return item
    return rng.choice(("", " ")) + item + rng.choice(("", "  "))


def _provenance(rng: random.Random, *, canonical: bool) -> dict[str, dict[str, str]]:
    provenance = {}
    for key in rng.sample(PROVENANCE_KEYS, rng.randint(1, 3)):
        notes = rng.sample(NOTE_ITEMS, rng.randint(0, 3))
        source = _item(rng, canonical=canonical)
        if canonical:
            note = ",".join(sorted(notes))
        else:
            note = ", ".join(notes)
        provenance[key] = {"source": source, "note": note}
    return provenance


def _random_case(rng: random.Random, text: str) -> str:
    return "".join(char.upper() if rng.random() < 0.5 else char for char in text)


def _records(rng: random.Random, *, canonical: bool) -> dict[str, dict[str, object]]:
    """Generate records; non-canonical ones vary case, whitespace, and order."""
    records: dict[str, dict[str, object]] = {}
    for index in range(rng.randint(1, 6)):
        record_id = f"{index:03d}{_text(rng, ID_CHARACTERS, 6)}"
        entrytype = rng.choice(ENTRYTYPES)
        record: dict[str, object] = {
            "ID": record_id,
            "ENTRYTYPE": entrytype if canonical else _random_case(rng, entrytype),
        }
        for field in rng.sample(FIELD_NAMES, rng.randint(0, 5)):
            name = field if canonical else _random_case(rng, field)
            record[name] = _value(rng, canonical=canonical)
        if rng.random() < 0.6:
            origins = [
                _item(rng, canonical=canonical) for _ in range(rng.randint(1, 4))
            ]
            if canonical:
                origins = sorted(set(origins))
            else:
                origins += [rng.choice(origins), ""]
                rng.shuffle(origins)
            record["colrev_origin"] = origins
        if rng.random() < 0.5:
            tags = [_item(rng, canonical=canonical) for _ in range(rng.randint(1, 4))]
            record["tags"] = tags if canonical else [*tags, " "]
        for field in MAPPING_FIELDS:
            if rng.random() < 0.5:
                record[field] = _provenance(rng, canonical=canonical)
        records[record_id] = record
    return records


@pytest.mark.parametrize("seed", SEEDS)
def test_canonical_records_round_trip_exactly(seed: int, tmp_path: Path) -> None:
    records = _records(random.Random(seed), canonical=True)
    written = tmp_path / "written.bib"
    updated = tmp_path / "updated.bib"

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        write_primary(records, path=written, **OPTIONS)
        update(updated, records, **OPTIONS)

    assert load_primary(written, **OPTIONS) == records
    assert load_primary(updated, **OPTIONS) == records
    text = written.read_text(encoding="utf-8")
    assert loads_primary(text, format="bib", **OPTIONS) == records
    assert load_primary(written, header_only=True, **OPTIONS) == {
        record_id: {
            field: value for field, value in record.items() if field in HEADER_FIELDS
        }
        for record_id, record in records.items()
    }


@pytest.mark.parametrize("seed", SEEDS)
def test_writing_loaded_records_reproduces_the_file(seed: int, tmp_path: Path) -> None:
    records = _records(random.Random(seed), canonical=False)
    written = tmp_path / "written.bib"
    rewritten = tmp_path / "rewritten.bib"
    updated = tmp_path / "updated.bib"
    reupdated = tmp_path / "reupdated.bib"

    with warnings.catch_warnings():
        # Unbalanced braces are escaped with a warning on the first write.
        warnings.simplefilter("ignore", UserWarning)
        write_primary(records, path=written, **OPTIONS)
        update(updated, records, **OPTIONS)
    loaded = load_primary(written, **OPTIONS)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        write_primary(loaded, path=rewritten, **OPTIONS)
        update(reupdated, load_primary(updated, **OPTIONS), **OPTIONS)

    assert sorted(loaded) == sorted(records)
    assert load_primary(updated, **OPTIONS) == loaded
    assert rewritten.read_bytes() == written.read_bytes()
    assert reupdated.read_bytes() == updated.read_bytes()


@pytest.mark.parametrize("seed", SEEDS)
def test_update_leaves_files_as_write_primary_writes_them(
    seed: int, tmp_path: Path
) -> None:
    rng = random.Random(seed)
    # update() finds entries by scanning lines, so no line of a value may
    # start with "@".
    records = {
        record_id: {
            field: value.replace("@", "at")
            if field not in {"ID", "ENTRYTYPE"} and isinstance(value, str)
            else value
            for field, value in record.items()
        }
        for record_id, record in _records(rng, canonical=True).items()
    }
    existing = {
        record_id: record for record_id, record in records.items() if rng.random() < 0.5
    }
    changes = {
        record_id: record if record_id not in existing else {**record, "note": "New"}
        for record_id, record in records.items()
        if record_id not in existing or rng.random() < 0.5
    }
    updated = tmp_path / "updated.bib"
    expected = tmp_path / "expected.bib"
    write_primary(existing, path=updated, **OPTIONS)

    update(updated, changes, **OPTIONS)
    write_primary({**existing, **changes}, path=expected, **OPTIONS)

    assert updated.read_bytes() == expected.read_bytes()
