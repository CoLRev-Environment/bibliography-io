"""Format-independent bibliography record and field normalization."""

from __future__ import annotations

import re
from collections import OrderedDict
from collections.abc import Mapping
from typing import Any

from .exceptions import DuplicateRecordIDError
from .exceptions import ParseError
from .exceptions import RecordValidationError
from .exceptions import UnsupportedFormatError

READ_FORMATS = {
    "bib",
    "ris",
    "csv",
    "tsv",
    "xls",
    "xlsx",
    "enl",
    "enw",
    "ciw",
    "txt",
    "nbib",
    "json",
    "md",
    "xml",
    "rdf",
    "cff",
}
ALIASES = {"bibtex": "bib", "markdown": "md", "excel": "xlsx", "endnote": "enl"}

_TABLE_FORMATS = {"csv", "tsv", "xlsx", "xls"}

STANDARD_FIELDS = {
    "ID",
    "ENTRYTYPE",
    "abstract",
    "address",
    "author",
    "booktitle",
    "chapter",
    "container_title",
    "colrev.dblp.dblp_key",
    "colrev.semantic_scholar.id",
    "colrev.web_of_science.unique-id",
    "colrev_data_provenance",
    "colrev_masterdata_provenance",
    "colrev_origin",
    "colrev_pdf_id",
    "colrev_status",
    "date",
    "doi",
    "edition",
    "editor",
    "fulltext",
    "file",
    "grobid-version",
    "howpublished",
    "institution",
    "isbn",
    "issn",
    "journal",
    "key",
    "keywords",
    "language",
    "location",
    "month",
    "note",
    "number",
    "organization",
    "pages",
    "pmid",
    "pubmed_id",
    "publisher",
    "prescreen_exclusion",
    "school",
    "series",
    "screening_criteria",
    "title",
    "type",
    "url",
    "volume",
    "year",
}


def normalize_field_name(
    value: str,
    *,
    field_aliases: Mapping[str, str] | None = None,
    preserve_dots: bool = False,
    preserve_dashes: bool = False,
    preserve_plus_colon: bool = False,
) -> str:
    """Normalize labels, optionally preserving punctuation and applying aliases."""
    allowed_characters = "a-z0-9"
    if preserve_dots:
        allowed_characters += "."
    if preserve_plus_colon:
        allowed_characters += "+:"
    if preserve_dashes:
        allowed_characters += "-"
    pattern = rf"[^{allowed_characters}]+"
    name = re.sub(pattern, "_", value.strip().lower()).strip("_")
    name = re.sub(r"_+", "_", name)
    return field_aliases.get(name, name) if field_aliases is not None else name


def normalize_source_record(
    record: dict[str, Any],
    *,
    format: str | None = None,
    field_aliases: Mapping[str, str] | None = None,
    generic_normalization: bool = False,
) -> dict[str, Any]:
    """Normalize fields and combine duplicates.

    Generic normalization canonicalizes recognized fields while retaining the
    original names of unrecognized fields and leaves ``journal_book`` intact.
    """
    normalized: dict[str, Any] = {}
    raw_entrytype = record.get("ENTRYTYPE")
    for field, value in record.items():
        if field in {"ID", "ENTRYTYPE"}:
            normalized[field] = value
            continue
        if str(field).lower() == "entrytype":
            normalized["ENTRYTYPE"] = value
            continue
        if generic_normalization:
            normalized_field = normalize_field_name(
                str(field),
                preserve_dots=format == "bib" or str(field).startswith("colrev."),
                preserve_dashes=str(field).startswith("colrev."),
                preserve_plus_colon=format == "bib",
            )
            if field_aliases is not None and normalized_field in field_aliases:
                key = field_aliases[normalized_field]
            elif (
                normalized_field in STANDARD_FIELDS
                or str(field).lower() in STANDARD_FIELDS
            ):
                key = normalized_field
            else:
                key = str(field)
        else:
            key = normalize_field_name(
                str(field),
                field_aliases=field_aliases,
                # CoLRev extension fields are namespaced regardless of the source
                # format (e.g. CSV columns can be ``colrev.pubmed.pubmedid``).
                preserve_dots=format == "bib" or str(field).startswith("colrev."),
                preserve_dashes=str(field).startswith("colrev."),
                preserve_plus_colon=format == "bib",
            )
        if key == "id" and format in _TABLE_FORMATS:
            normalized[key] = value
            continue
        if key == "journal_book" and not generic_normalization:
            if format in _TABLE_FORMATS:
                if record.get("journal"):
                    key = "container_title"
                elif record.get("booktitle"):
                    key = "booktitle"
                elif value:
                    key = "journal"
                else:
                    key = "booktitle"
            elif raw_entrytype == "inproceedings" or record.get("booktitle"):
                key = "booktitle"
            elif raw_entrytype == "article":
                key = "journal"
            else:
                key = "booktitle"
        if key not in normalized or normalized[key] in (None, ""):
            normalized[key] = value
            continue
        previous = normalized[key]
        if key in {"journal", "volume", "number", "year"} and isinstance(
            previous, list
        ):
            previous.append(value)
        elif key in {"journal", "volume", "number", "year"} and previous != value:
            normalized[key] = [previous, value]
        elif isinstance(previous, list):
            previous.append(value)
        elif previous != value:
            normalized[key] = [previous, value]
    return normalized


def normalize_format(value: str) -> str:
    """Normalize a format name or alias and validate that it is supported."""
    name = value.lower().lstrip(".")
    name = ALIASES.get(name, name)
    if name not in READ_FORMATS:
        raise UnsupportedFormatError(f"Unsupported bibliography format: {value}")
    return name


def normalize_records(
    records: Any,
    *,
    field_aliases: Mapping[str, str] | None = None,
    format: str | None = None,
) -> OrderedDict[str, dict[str, Any]]:
    """Validate output records and key them by unique IDs.

    ``field_aliases`` is opt-in so source-specific names are not inferred for
    records that have no known source format.
    """
    if isinstance(records, list):
        output: OrderedDict[str, dict[str, Any]] = OrderedDict()
        for index, raw in enumerate(records, start=1):
            if not isinstance(raw, dict):
                raise RecordValidationError(
                    f"record at position {index} must be a mapping"
                )
            record = normalize_source_record(
                dict(raw), format=format, field_aliases=field_aliases
            )
            record_id = record.get("ID")
            if record_id is None or str(record_id).strip() == "":
                record_id = str(index)
                record["ID"] = record_id
            record_id = str(record_id)
            record.setdefault("ENTRYTYPE", "misc")
            if (
                not isinstance(record["ENTRYTYPE"], str)
                or not record["ENTRYTYPE"].strip()
            ):
                raise RecordValidationError(
                    f"record {record_id!r} has an invalid ENTRYTYPE"
                )
            record["ENTRYTYPE"] = record["ENTRYTYPE"].lower()
            key, suffix = record_id, 2
            while key in output:
                key = f"{record_id}#{suffix}"
                suffix += 1
            output[key] = record
        return output
    if not hasattr(records, "items"):
        raise RecordValidationError("records must be a mapping of IDs to records")
    output = OrderedDict()
    used: set[str] = set()
    for mapping_id, raw in records.items():
        if not isinstance(raw, dict):
            raise RecordValidationError(f"record {mapping_id!r} must be a mapping")
        record = normalize_source_record(
            dict(raw), format=format, field_aliases=field_aliases
        )
        record_id = record.get("ID", mapping_id)
        if record_id is None or str(record_id).strip() == "":
            candidate = 1
            while str(candidate) in used:
                candidate += 1
            record_id = str(candidate)
        record_id = str(record_id)
        if record_id in used:
            raise DuplicateRecordIDError(f"Duplicate record ID: {record_id}")
        record["ID"] = record_id
        entrytype = record.get("ENTRYTYPE", "misc")
        if not isinstance(entrytype, str) or not entrytype.strip():
            raise RecordValidationError(
                f"record {record_id!r} has an invalid ENTRYTYPE"
            )
        record["ENTRYTYPE"] = entrytype.lower()
        used.add(record_id)
        output[record_id] = record
    return output


def sort_records_by_id(
    records: OrderedDict[str, dict[str, Any]],
) -> OrderedDict[str, dict[str, Any]]:
    """Return records in record-ID order without changing the input mapping."""
    return OrderedDict(sorted(records.items(), key=lambda item: item[1]["ID"]))


def _records_from_loaded_list(
    items: list[dict[str, Any]],
    *,
    field_aliases: Mapping[str, str] | None = None,
    format: str | None = None,
    generic_normalization: bool = False,
) -> list[dict[str, Any]]:
    """Validate parsed records without altering IDs or collapsing duplicates."""
    output = []
    for raw in items:
        if not isinstance(raw, dict):
            raise ParseError("Each record must be a mapping")
        record = normalize_source_record(
            dict(raw),
            format=format,
            field_aliases=field_aliases,
            generic_normalization=generic_normalization,
        )
        entrytype = record.get("ENTRYTYPE", "misc")
        if not isinstance(entrytype, str) or not entrytype.strip():
            raise RecordValidationError(
                f"record {record.get('ID')!r} has an invalid ENTRYTYPE"
            )
        record["ENTRYTYPE"] = entrytype.lower()
        output.append(record)
    return output


def _records_from_un_normalized_list(items: Any) -> list[dict[str, Any]]:
    """Validate parsed mappings without changing their source-level values."""
    if not isinstance(items, list):
        raise ParseError("Expected a list of record objects")
    output = []
    for raw in items:
        if not isinstance(raw, dict):
            raise ParseError("Each record must be a mapping")
        output.append(dict(raw))
    return output


def normalize_loaded_records(
    records: list[dict[str, Any]],
    *,
    field_aliases: Mapping[str, str] | None = None,
    mapping_fields: frozenset[str] = frozenset(),
    list_fields: frozenset[str] = frozenset(),
    format: str | None = None,
    generic_normalization: bool = False,
) -> list[dict[str, Any]]:
    """Return normalized records with strings except declared structures."""
    output = []
    for raw in records:
        record = normalize_source_record(
            dict(raw),
            format=format,
            field_aliases=field_aliases,
            generic_normalization=generic_normalization,
        )
        normalize_loaded_record_values(
            record, mapping_fields=mapping_fields, list_fields=list_fields
        )
        output.append(record)
    return output


def normalize_loaded_record_values(
    record: dict[str, Any],
    *,
    mapping_fields: frozenset[str] = frozenset(),
    list_fields: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    """Convert ordinary field values to strings, preserving declared structures."""
    for field, value in list(record.items()):
        if field == "ID":
            record[field] = str(value)
            continue
        if field == "ENTRYTYPE":
            record[field] = str(value).lower()
            continue
        if field in mapping_fields or field in list_fields:
            continue
        if isinstance(value, Mapping):
            values = [value]
        elif isinstance(value, (list, tuple, set)):
            values = value if not isinstance(value, set) else sorted(value)
        else:
            values = [value]
        unique = []
        for item in values:
            if item is None or str(item).strip() == "":
                continue
            text = str(item)
            if text not in unique:
                unique.append(text)
        if field == "author":
            record[field] = " and ".join(unique)
        elif field in {"keywords", "keyword"}:
            record[field] = "; ".join(unique)
        elif len(unique) > 1:
            # Conflicting scalar values are retained, in source order, as
            # a readable string rather than changing the field's type.
            record[field] = "; ".join(unique)
        elif unique:
            record[field] = unique[0]
        else:
            del record[field]
    return record


def _records_from_list(
    items: Any, *, field_aliases: Mapping[str, str] | None = None
) -> list[dict[str, Any]]:
    """Validate a parsed JSON list before normalizing its records."""
    if not isinstance(items, list):
        raise ParseError("Expected a list of record objects")
    return _records_from_loaded_list(items, field_aliases=field_aliases)
