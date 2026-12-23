"""Citation File Format (CFF) loader."""

from __future__ import annotations

import warnings
from typing import Any

from ..exceptions import OptionalBackendUnavailableError, ParseError
from .xml import _add, _add_names, _Path, _RecordReader, _years

# Keys that describe the CFF file rather than the cited work.
_FILE_KEYS = ("cff-version", "message")
_ENTRYTYPES = {"software": "software", "dataset": "dataset"}
_IDENTIFIER_FIELDS = {"doi": "doi", "url": "url"}


def load_cff(text: str) -> list[dict[str, Any]]:
    """Load a CFF file as one parser-level mapping.

    All values are kept as the strings written in the file, so versions such
    as ``1.10`` and dates are not converted.
    """
    try:
        import yaml
    except ImportError as exc:
        raise OptionalBackendUnavailableError(
            "Reading CFF files requires PyYAML. Install it with "
            "'pip install bibliography-io[cff]'."
        ) from exc
    try:
        document = yaml.load(text, Loader=yaml.BaseLoader)
    except yaml.YAMLError as exc:
        raise ParseError(f"Could not parse CFF input: {exc}") from exc
    if document is None:
        return []
    if not isinstance(document, dict) or "cff-version" not in document:
        raise ParseError("No CFF metadata found: expected a mapping with cff-version")
    return [document]


def _name(reader: _RecordReader, path: _Path) -> str | None:
    """Return a person as ``particle family, suffix, given``, or an entity name."""
    family = " ".join(
        reader.texts("name-particle", base=path)
        + reader.texts("family-names", base=path)
    )
    suffix = " ".join(reader.texts("name-suffix", base=path))
    given = " ".join(reader.texts("given-names", base=path))
    if family or given:
        return ", ".join(part for part in (family, suffix, given) if part)
    names = reader.texts("name", base=path) or reader.texts("alias", base=path)
    return names[0] if names else None


def _names(reader: _RecordReader, key: str) -> list[str]:
    """Return the names of the persons and entities listed under ``key``."""
    names = []
    for path, value in reader.find(key):
        if isinstance(value, dict):
            name = _name(reader, path)
            if name is not None:
                names.append(name)
    return names


def _normalize_work(reader: _RecordReader) -> dict[str, Any]:
    """Map the work described by a CFF file to bibliography fields."""
    raw = reader.record
    for key in _FILE_KEYS:
        reader.take(key)
    types = reader.texts("type")
    entrytype = _ENTRYTYPES.get(types[0].strip() if types else "software", "misc")
    record: dict[str, Any] = {"ENTRYTYPE": entrytype}

    _add(record, "title", reader.texts("title"))
    _add(record, "author", _names(reader, "authors"))
    _add(record, "doi", reader.texts("doi"))
    _add(record, "url", reader.texts("url"))
    for path, identifier in reader.find("identifiers"):
        if not isinstance(identifier, dict):
            continue
        field = _IDENTIFIER_FIELDS.get(str(identifier.get("type", "")).strip())
        value = identifier.get("value")
        if field is None or not isinstance(value, str) or not value.strip():
            continue
        # Use the first identifier of a type, and repetitions of the used value.
        if field not in record or value in record[field]:
            reader.take("type", base=path)
            _add(record, field, reader.texts("value", base=path))
    dates = reader.texts("date-released")
    _add(record, "year", _years(dates)[:1])
    _add(record, "date", dates)
    _add_names(record, "contact", _names(reader, "contact"))

    used_keys = {path[0] for path in reader.used}
    for key in raw:
        if key in used_keys:
            continue
        if all(isinstance(value, str) for _, value in reader.find(key)):
            _add(record, key.replace("-", "_"), reader.texts(key))
    return record


def normalize_without_source(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map the work described by each CFF file to a record with a sequential ID.

    Data without a field mapping, such as ORCIDs, the preferred citation, and
    references, is dropped and reported in one warning.
    """
    normalized = []
    dropped: dict[str, None] = {}
    for index, raw in enumerate(records, start=1):
        reader = _RecordReader(raw)
        normalized.append({"ID": str(index).zfill(6), **_normalize_work(reader)})
        dropped.update(dict.fromkeys(reader.unused_paths()))
    if dropped:
        warnings.warn(
            "Dropped CFF data without a normalized field mapping: "
            f"{', '.join(dropped)}. Use load_raw() to access it.",
            UserWarning,
            stacklevel=2,
        )
    return normalized
