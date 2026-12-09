"""JSON bibliography writers."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from typing import Any

from ..exceptions import SerializationError, UnsupportedFormatError

_CSL_TYPES = frozenset(
    {
        "article",
        "article-journal",
        "article-magazine",
        "article-newspaper",
        "bill",
        "book",
        "broadcast",
        "chapter",
        "classic",
        "collection",
        "dataset",
        "document",
        "entry",
        "entry-dictionary",
        "entry-encyclopedia",
        "event",
        "figure",
        "graphic",
        "hearing",
        "interview",
        "legal_case",
        "legislation",
        "manuscript",
        "map",
        "motion_picture",
        "musical_score",
        "pamphlet",
        "paper-conference",
        "patent",
        "performance",
        "periodical",
        "personal_communication",
        "post",
        "post-weblog",
        "regulation",
        "report",
        "review",
        "review-book",
        "software",
        "song",
        "speech",
        "standard",
        "thesis",
        "treaty",
        "webpage",
    }
)
_CSL_TYPE_ALIASES = {
    "article": "article-journal",
    "booklet": "pamphlet",
    "conference": "paper-conference",
    "electronic": "webpage",
    "inbook": "chapter",
    "incollection": "chapter",
    "inproceedings": "paper-conference",
    "manual": "book",
    "mastersthesis": "thesis",
    "misc": "document",
    "online": "webpage",
    "phdthesis": "thesis",
    "proceedings": "book",
    "techreport": "report",
    "unpublished": "manuscript",
    "www": "webpage",
}
_CSL_FIELD_ALIASES = {
    "abstract": "abstract",
    "address": "publisher-place",
    "annote": "annote",
    "archive": "archive",
    "archive_collection": "archive_collection",
    "archive_location": "archive_location",
    "archive_place": "archive-place",
    "booktitle": "container-title",
    "call_number": "call-number",
    "chapter": "chapter-number",
    "chapter_number": "chapter-number",
    "citation_key": "citation-key",
    "citation_label": "citation-label",
    "citation_number": "citation-number",
    "collection_number": "collection-number",
    "collection_title": "collection-title",
    "categories": "categories",
    "container_title": "container-title",
    "container_title_short": "container-title-short",
    "dimensions": "dimensions",
    "division": "division",
    "doi": "DOI",
    "edition": "edition",
    "event": "event-title",
    "event_date": "event-date",
    "event_place": "event-place",
    "isbn": "ISBN",
    "issn": "ISSN",
    "issue": "issue",
    "genre": "genre",
    "howpublished": "medium",
    "journal": "container-title",
    "journal_abbreviation": "journalAbbreviation",
    "keyword": "keyword",
    "keywords": "keyword",
    "language": "language",
    "location": "publisher-place",
    "medium": "medium",
    "note": "note",
    "number": "issue",
    "number_of_pages": "number-of-pages",
    "number_of_volumes": "number-of-volumes",
    "organization": "authority",
    "original_publisher": "original-publisher",
    "original_publisher_place": "original-publisher-place",
    "original_title": "original-title",
    "page_first": "page-first",
    "pages": "page",
    "part": "part",
    "part_title": "part-title",
    "pmcid": "PMCID",
    "pmid": "PMID",
    "publisher": "publisher",
    "publisher_place": "publisher-place",
    "references": "references",
    "reviewed_genre": "reviewed-genre",
    "reviewed_title": "reviewed-title",
    "scale": "scale",
    "school": "authority",
    "section": "section",
    "series": "collection-title",
    "short_title": "shortTitle",
    "source": "source",
    "status": "status",
    "supplement": "supplement",
    "title": "title",
    "title_short": "title-short",
    "type": "genre",
    "url": "URL",
    "version": "version",
    "volume": "volume",
    "volume_title": "volume-title",
    "volume_title_short": "volume-title-short",
    "year_suffix": "year-suffix",
}
_CSL_NAME_FIELDS = frozenset(
    {
        "author",
        "chair",
        "collection_editor",
        "compiler",
        "composer",
        "container_author",
        "contributor",
        "curator",
        "director",
        "editor",
        "editorial_director",
        "executive_producer",
        "guest",
        "host",
        "illustrator",
        "interviewer",
        "narrator",
        "organizer",
        "original_author",
        "performer",
        "producer",
        "recipient",
        "reviewed_author",
        "script_writer",
        "series_creator",
        "translator",
    }
)
_CSL_NAME_ALIASES = {
    "collection_editor": "collection-editor",
    "container_author": "container-author",
    "editorial_director": "editorial-director",
    "executive_producer": "executive-producer",
    "original_author": "original-author",
    "reviewed_author": "reviewed-author",
    "script_writer": "script-writer",
    "series_creator": "series-creator",
}
_CSL_DATE_FIELDS = {
    "accessed": "accessed",
    "available_date": "available-date",
    "date": "issued",
    "event_date": "event-date",
    "issued": "issued",
    "original_date": "original-date",
    "submitted": "submitted",
    "year": "issued",
}
_CSL_DATE_KEYS = frozenset({"circa", "date-parts", "literal", "raw", "season"})
_CSL_NAME_KEYS = frozenset(
    {
        "comma-suffix",
        "dropping-particle",
        "family",
        "given",
        "literal",
        "non-dropping-particle",
        "parse-names",
        "static-ordering",
        "suffix",
    }
)
_CSL_NUMERIC_FIELDS = frozenset(
    {
        "chapter-number",
        "citation-number",
        "collection-number",
        "edition",
        "first-reference-note-number",
        "issue",
        "locator",
        "number",
        "number-of-pages",
        "number-of-volumes",
        "page",
        "page-first",
        "part",
        "printing",
        "supplement",
        "volume",
    }
)
_CSL_LIST_FIELDS = frozenset({"categories"})


def _dump_json(value: Any) -> str:
    try:
        _validate_object_keys(value, seen=set())
        return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise SerializationError(f"Cannot serialize records as JSON: {exc}") from exc


def _validate_object_keys(value: Any, *, seen: set[int]) -> None:
    """Reject non-string mapping keys instead of letting json.dumps coerce them."""
    if isinstance(value, Mapping):
        identity = id(value)
        if identity in seen:
            return
        seen.add(identity)
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError("JSON object keys must be strings")
            _validate_object_keys(item, seen=seen)
    elif isinstance(value, (list, tuple)):
        identity = id(value)
        if identity in seen:
            return
        seen.add(identity)
        for item in value:
            _validate_object_keys(item, seen=seen)
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError("JSON does not support NaN or infinity")


def _record_type(record: dict[str, Any], record_id: str) -> str:
    entrytype = record.get("ENTRYTYPE", "misc")
    csl_type = _CSL_TYPE_ALIASES.get(entrytype, entrytype)
    if csl_type not in _CSL_TYPES:
        raise SerializationError(
            f"Unsupported CSL type {entrytype!r} in record {record_id!r}"
        )
    return csl_type


def _value_list(value: Any) -> list[Any]:
    if isinstance(value, set):
        return sorted(value, key=str)
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _csl_name(value: Any, *, field: str, record_id: str) -> dict[str, Any]:
    if isinstance(value, Mapping):
        name = dict(value)
        if "last" in name and "family" not in name:
            name["family"] = name.pop("last")
        if "first" in name and "given" not in name:
            name["given"] = name.pop("first")
        unsupported = set(name) - _CSL_NAME_KEYS
        if unsupported:
            raise SerializationError(
                f"Unsupported CSL name fields {sorted(unsupported)} in "
                f"record {record_id!r} field {field!r}"
            )
        invalid_name_value = any(
            not isinstance(item, (str, int, float, bool))
            if key in {"comma-suffix", "parse-names", "static-ordering"}
            else not isinstance(item, str)
            for key, item in name.items()
        )
        if not name or invalid_name_value:
            raise SerializationError(
                f"Invalid CSL name in record {record_id!r} field {field!r}"
            )
        return name
    if not isinstance(value, str):
        raise SerializationError(
            f"CSL name values must be strings or mappings in record {record_id!r} "
            f"field {field!r}"
        )
    text = value.strip()
    if not text:
        return {"literal": ""}
    if "," in text:
        family, given = (part.strip() for part in text.split(",", 1))
        name = {"family": family}
        if given:
            name["given"] = given
        return name
    words = text.split()
    if len(words) == 1:
        return {"literal": text}
    return {"given": " ".join(words[:-1]), "family": words[-1]}


def _csl_names(value: Any, *, field: str, record_id: str) -> list[dict[str, Any]]:
    output = []
    for item in _value_list(value):
        if item is None or item == "":
            continue
        if isinstance(item, str):
            output.extend(
                _csl_name(name, field=field, record_id=record_id)
                for name in re.split(r"\s+and\s+", item)
                if name.strip()
            )
        else:
            output.append(_csl_name(item, field=field, record_id=record_id))
    return output


def _csl_date(value: Any, *, field: str, record_id: str) -> dict[str, Any]:
    if isinstance(value, Mapping):
        date = dict(value)
        unsupported = set(date) - _CSL_DATE_KEYS
        if unsupported:
            raise SerializationError(
                f"Unsupported CSL date fields {sorted(unsupported)} in "
                f"record {record_id!r} field {field!r}"
            )
        parts = date.get("date-parts")
        if parts is not None and (
            not isinstance(parts, list)
            or not parts
            or len(parts) > 2
            or any(
                not isinstance(part, list)
                or not part
                or len(part) > 3
                or any(
                    not isinstance(item, (str, int)) or isinstance(item, bool)
                    for item in part
                )
                for part in parts
            )
        ):
            raise SerializationError(
                f"Invalid CSL date-parts in record {record_id!r} field {field!r}"
            )
        for key, item in date.items():
            if key in {"literal", "raw"} and not isinstance(item, str):
                raise SerializationError(
                    f"Invalid CSL date in record {record_id!r} field {field!r}"
                )
            if key == "season" and (
                not isinstance(item, (str, int, float)) or isinstance(item, bool)
            ):
                raise SerializationError(
                    f"Invalid CSL date in record {record_id!r} field {field!r}"
                )
            if key == "circa" and not isinstance(item, (str, int, float, bool)):
                raise SerializationError(
                    f"Invalid CSL date in record {record_id!r} field {field!r}"
                )
        return date
    if isinstance(value, bool):
        raise SerializationError(
            f"Invalid CSL date in record {record_id!r} field {field!r}"
        )
    if isinstance(value, int):
        return {"date-parts": [[value]]}
    if isinstance(value, (list, tuple)):
        parts = list(value)
        if parts and all(isinstance(item, (str, int)) for item in parts):
            return {"date-parts": [parts]}
        return _csl_date({"date-parts": parts}, field=field, record_id=record_id)
    if not isinstance(value, str):
        raise SerializationError(
            f"Invalid CSL date in record {record_id!r} field {field!r}"
        )
    text = value.strip()
    match = re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", text)
    if match:
        return {"date-parts": [[int(part) for part in match.groups() if part]]}
    return {"raw": text}


def _csl_scalar(value: Any, *, target: str, field: str, record_id: str) -> Any:
    if value is None or value == "":
        return None
    if target == "keyword" and isinstance(value, (list, tuple, set)):
        values = _value_list(value)
        if any(not isinstance(item, str) for item in values):
            raise SerializationError(
                f"Keyword values must be strings in record {record_id!r}"
            )
        return "; ".join(item for item in values if item)
    if target in _CSL_LIST_FIELDS:
        values = _value_list(value)
        if any(not isinstance(item, str) for item in values):
            raise SerializationError(
                f"Values for CSL field {target!r} must be strings in "
                f"record {record_id!r}"
            )
        return values
    if (
        isinstance(value, (str, int, float))
        and not isinstance(value, bool)
        and (target in _CSL_NUMERIC_FIELDS or isinstance(value, str))
    ):
        return value
    raise SerializationError(
        f"Unsupported value for CSL field {target!r} in record {record_id!r} "
        f"(from {field!r})"
    )


def _add_custom(
    custom: dict[str, Any], field: str, value: Any, *, record_id: str
) -> None:
    if field in custom and custom[field] != value:
        raise SerializationError(
            f"Conflicting CSL custom field {field!r} in record {record_id!r}"
        )
    custom[field] = value


def _write_csl_record(record_id: str, record: dict[str, Any]) -> dict[str, Any]:
    output: dict[str, Any] = {
        "id": record_id,
        "type": _record_type(record, record_id),
    }
    existing_custom = record.get("custom", {})
    if not isinstance(existing_custom, Mapping):
        raise SerializationError(
            f"CSL custom field must be a mapping in record {record_id!r}"
        )
    custom = dict(existing_custom)
    if any(not isinstance(field, str) for field in custom):
        raise SerializationError(
            f"CSL custom field names must be strings in record {record_id!r}"
        )

    for field, value in record.items():
        if field in {"ID", "ENTRYTYPE", "custom"} or value is None or value == "":
            continue
        if field in _CSL_NAME_FIELDS or field == "authors":
            target = _CSL_NAME_ALIASES.get(
                field, "author" if field == "authors" else field
            )
            converted = _csl_names(value, field=field, record_id=record_id)
            if converted:
                if target in output and output[target] != converted:
                    _add_custom(custom, field, value, record_id=record_id)
                else:
                    output[target] = converted
            continue
        if field in _CSL_DATE_FIELDS:
            target = _CSL_DATE_FIELDS[field]
            converted = _csl_date(value, field=field, record_id=record_id)
        elif field in _CSL_FIELD_ALIASES:
            target = _CSL_FIELD_ALIASES[field]
            converted = _csl_scalar(
                value, target=target, field=field, record_id=record_id
            )
            if converted is None:
                continue
        else:
            _add_custom(custom, field, value, record_id=record_id)
            continue

        if target in output and output[target] != converted:
            _add_custom(custom, field, value, record_id=record_id)
        else:
            output[target] = converted

    if custom:
        output["custom"] = custom
    return output


def write_json(records: dict[str, dict[str, Any]], *, flavor: str = "records") -> str:
    """Write records as generic JSON or as CSL JSON."""
    if flavor == "records":
        output: Any = list(records.values())
    elif flavor == "csl":
        output = [
            _write_csl_record(record_id, record)
            for record_id, record in records.items()
        ]
    else:
        raise UnsupportedFormatError(
            f"Unsupported JSON flavor {flavor!r}; expected 'records' or 'csl'"
        )
    return _dump_json(output)
