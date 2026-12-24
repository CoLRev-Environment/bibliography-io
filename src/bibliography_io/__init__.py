"""Standalone bibliographic record input and output."""

from __future__ import annotations

import logging
import re
import warnings
from collections import deque
from collections.abc import Iterable, Mapping
from enum import Enum
from importlib.metadata import entry_points
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .exceptions import BackendExecutionError
from .exceptions import BibliographyIOError
from .exceptions import DuplicateRecordIDError
from .exceptions import MissingRecordIDError
from .exceptions import OptionalBackendUnavailableError
from .exceptions import ParseError
from .exceptions import RecordValidationError
from .exceptions import SerializationError
from .exceptions import UnsupportedFormatError
from .exceptions import UnsupportedPrimaryFormatError
from .normalization import normalize_field_name
from .normalization import normalize_format
from .normalization import normalize_loaded_record_values
from .normalization import normalize_records
from .normalization import sort_records_by_id


def fix_bib_file(filename: str | Path, *, logger: logging.Logger | None = None) -> None:
    """Repair malformed BibTeX entries by modifying the file in place.

    The file is updated directly without creating a backup. Repairs replace
    semicolons and whitespace in citation keys with underscores, append
    alphabetic suffixes to duplicate citation keys, and replace whitespace in
    field names with underscores.

    Args:
        filename: String or :class:`pathlib.Path` filename of the BibTeX file.
        logger: Optional logger used to report corrections. Defaults to the
            ``bibliography_io`` package logger.

    Returns:
        None
    """
    from .loaders.bibtex import run_fix_bib_file

    if logger is None:
        logger = logging.getLogger(__name__)
    run_fix_bib_file(Path(filename), logger=logger)


def resolve_crossref(
    records: dict[str, dict[str, Any]], *, logger: logging.Logger | None = None
) -> None:
    """Resolve BibTeX ``crossref`` fields by modifying the records in place.

    Each record whose ``crossref`` field names the ID of another record
    receives the fields of that record that it does not have, and loses its
    ``crossref`` field. Records referenced this way are removed. A record whose
    ``crossref`` names no record is kept unchanged, and the missing ID is
    logged as an error.

    Args:
        records: ID-keyed records, for example as returned by :func:`load` or
            :func:`load_primary`.
        logger: Optional logger used to report missing referenced records.
            Defaults to the ``bibliography_io`` package logger.

    Returns:
        None
    """
    from .loaders.bibtex import run_resolve_crossref

    if logger is None:
        logger = logging.getLogger(__name__)
    run_resolve_crossref(records, logger=logger)


def write_string(
    records: Any,
    format: str,
    *,
    mapping_fields: frozenset[str] = frozenset(),
    list_fields: frozenset[str] = frozenset(),
    field_order: Any = None,
    sort_fields: bool = True,
    sort_by_id: bool = True,
    json_flavor: str | None = None,
) -> str:
    """Write records to a formatted string using the format-specific writer.

    ``json_flavor`` selects the JSON output schema and is available only when
    ``format="json"``. It defaults to ``"records"``; ``"csl"`` writes CSL JSON.
    """
    if not isinstance(sort_fields, bool):
        raise TypeError("sort_fields must be a bool")
    if not isinstance(sort_by_id, bool):
        raise TypeError("sort_by_id must be a bool")
    from .writers import write_string as dispatch

    return dispatch(
        records,
        format,
        mapping_fields=mapping_fields,
        list_fields=list_fields,
        field_order=_normalize_field_order(normalize_format(format), field_order),
        sort_fields=sort_fields,
        sort_by_id=sort_by_id,
        json_flavor=json_flavor,
    )


def _format_from_path(path: str | Path, format: str | None) -> str:
    if format is not None:
        return normalize_format(format)
    suffix = Path(path).suffix
    if not suffix:
        raise UnsupportedFormatError(
            f"Cannot infer bibliography format from path: {path}"
        )
    return normalize_format(suffix)


def _structured_fields(
    format: str,
    mapping_fields: Any,
    list_fields: Any,
) -> tuple[frozenset[str], frozenset[str]]:
    """Validate and normalize explicitly-declared structured field names."""
    if format != "bib":
        try:
            has_fields = bool(mapping_fields) or bool(list_fields)
        except (TypeError, ValueError) as exc:
            raise RecordValidationError(
                "mapping_fields and list_fields must be iterables of field names"
            ) from exc
        if has_fields:
            raise UnsupportedFormatError(
                "mapping_fields and list_fields are only supported for BibTeX"
            )
        return frozenset(), frozenset()
    try:
        mappings = frozenset(mapping_fields)
        lists = frozenset(list_fields)
    except TypeError as exc:
        raise RecordValidationError(
            "mapping_fields and list_fields must be iterables of field names"
        ) from exc
    if any(not isinstance(field, str) or not field for field in mappings | lists):
        raise RecordValidationError(
            "mapping_fields and list_fields must contain non-empty strings"
        )
    overlap = mappings & lists
    if overlap:
        raise RecordValidationError(
            f"Fields cannot be declared as both mappings and lists: {sorted(overlap)}"
        )
    return mappings, lists


def _load_path_raw(
    path: Path,
    format_name: str,
    *,
    mappings: frozenset[str],
    lists: frozenset[str],
    text: str | None = None,
) -> list[dict[str, Any]]:
    """Parse a file into raw records, using path-based parsing for Excel."""
    if format_name in {"xls", "xlsx"}:
        from .loaders.tabular import load_excel

        return load_excel(path, format=format_name)

    if text is None:
        text = path.read_text(encoding="utf-8-sig")
    from .loaders import load_string

    return load_string(
        text,
        format_name,
        normalize=False,
        mapping_fields=mappings,
        list_fields=lists,
        location=path,
    )


def _normalize_without_source(
    records: list[dict[str, Any]],
    *,
    format_name: str,
    mapping_fields: frozenset[str] = frozenset(),
    list_fields: frozenset[str] = frozenset(),
) -> dict[str, dict[str, Any]]:
    """Dispatch no-source normalization to the format-specific loader."""
    if format_name == "ris":
        from .loaders.ris import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "bib":
        from .loaders.bibtex import normalize_without_source as format_normalizer

        records = format_normalizer(
            records, mapping_fields=mapping_fields, list_fields=list_fields
        )

    elif format_name in {"csv", "tsv", "xls", "xlsx"}:
        from .loaders.tabular import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "enl":
        from .loaders.enl import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "enw":
        from .loaders.enw import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "ciw":
        from .loaders.ciw import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "nbib":
        from .loaders.nbib import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "txt":
        from .loaders.txt import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "json":
        from .loaders.json import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "md":
        from .loaders.markdown import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "xml":
        from .loaders.xml import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "rdf":
        from .loaders.rdf import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    elif format_name == "cff":
        from .loaders.cff import normalize_without_source as format_normalizer

        records = format_normalizer(records)

    else:
        raise UnsupportedFormatError(
            f"No no-source normalizer is available for {format_name}"
        )

    from .normalization import _records_from_loaded_list, normalize_loaded_records

    normalized = _records_from_loaded_list(
        records,
        format=format_name,
        generic_normalization=True,
    )
    normalized_records = normalize_loaded_records(
        normalized,
        mapping_fields=mapping_fields,
        list_fields=list_fields,
        format=format_name,
        generic_normalization=True,
    )
    # TODO: Decide whether generic normalization should generate stable artificial IDs
    # (and resolve collisions) instead of rejecting records with invalid IDs.
    return _index_loaded_records(normalized_records)


def _index_loaded_records(
    records: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Validate record IDs and return records indexed by ID."""
    indexed: dict[str, dict[str, Any]] = {}
    for record in records:
        record_id = record.get("ID")
        if not isinstance(record_id, str) or not record_id.strip():
            raise MissingRecordIDError("Loaded records require a non-empty string ID")
        if record_id in indexed:
            raise DuplicateRecordIDError(f"Duplicate record ID: {record_id}")
        indexed[record_id] = record
    return indexed


def _normalize_field_order(format: str, field_order: Any) -> tuple[str, ...] | None:
    """Validate and normalize an optional output field order."""
    if field_order is None:
        return None
    if format != "bib":
        raise UnsupportedFormatError("field_order is only supported for BibTeX")
    if isinstance(field_order, (str, bytes)) or not isinstance(field_order, Iterable):
        raise RecordValidationError("field_order must be an iterable of field names")
    fields = tuple(field_order)
    if any(not isinstance(field, str) or not field.strip() for field in fields):
        raise RecordValidationError(
            "field_order must contain non-empty string field names"
        )
    normalized = tuple(
        normalize_field_name(
            field, preserve_dots=True, preserve_plus_colon=format == "bib"
        )
        for field in fields
    )
    if len(set(normalized)) != len(normalized):
        raise RecordValidationError("field_order must not contain duplicate fields")
    return normalized


def loads_raw(
    text: str,
    *,
    format: str,
    mapping_fields: Any = (),
    list_fields: Any = (),
) -> list[dict[str, Any]]:
    """Load parser-level records from a string, preserving source order.

    For BibTeX, ``mapping_fields`` and ``list_fields`` declare provenance
    mappings and semicolon-delimited list fields. Supplying either option for
    other formats raises
    :class:`UnsupportedFormatError`. Declared field names match the lowercased
    BibTeX names.
    """
    if not isinstance(text, str):
        raise TypeError("input must be a string")
    format_name = normalize_format(format)
    mappings, lists = _structured_fields(format_name, mapping_fields, list_fields)
    from .loaders import load_string

    return load_string(
        text,
        format_name,
        normalize=False,
        mapping_fields=mappings,
        list_fields=lists,
        location="<string>",
    )


def load_raw(
    path: str | Path,
    *,
    format: str | None = None,
    mapping_fields: Any = (),
    list_fields: Any = (),
    missing_ok: bool = False,
) -> list[dict[str, Any]]:
    """Load parser-level records as an ordered list.

    The format is inferred from the suffix by default. A missing path raises
    :class:`FileNotFoundError` unless ``missing_ok=True``, in which case an
    empty list is returned. Existing non-file paths still raise
    :class:`FileNotFoundError`. For BibTeX, callers may
    declare structured fields with ``mapping_fields`` and ``list_fields``;
    these options are unsupported for other formats.
    """
    if not isinstance(missing_ok, bool):
        raise TypeError("missing_ok must be a bool")
    source = Path(path)
    format_name = _format_from_path(source, format)
    mappings, lists = _structured_fields(format_name, mapping_fields, list_fields)
    if not source.is_file():
        if missing_ok and not source.exists():
            return []
        raise FileNotFoundError(source)
    return _load_path_raw(source, format_name, mappings=mappings, lists=lists)


def _source_plugin(source: str) -> Any:
    """Load a CoLRev search-source class by its endpoint identifier."""
    points = entry_points()
    candidates = (
        points.select(group="colrev", name="search_source")
        if hasattr(points, "select")
        else [
            point for point in points.get("colrev", []) if point.name == "search_source"
        ]
    )
    matches = []
    for point in candidates:
        try:
            endpoint_class = point.load()
        except Exception:
            # A broken or unavailable unrelated source package should not
            # prevent discovery of the requested endpoint.
            continue
        if getattr(endpoint_class, "endpoint", None) == source:
            matches.append(endpoint_class)

    if not matches:
        raise OptionalBackendUnavailableError(
            f"CoLRev search-source package {source!r} is not installed or could "
            "not be loaded. Install the package providing that endpoint."
        )
    if len(matches) > 1:
        raise BackendExecutionError(
            f"Multiple CoLRev search-source packages declare endpoint {source!r}"
        )
    return matches[0]


def _normalize_source_records(
    records: list[dict[str, Any]],
    *,
    plugin: Any,
    source: str,
    format_name: str,
    source_version: str | None,
) -> dict[str, dict[str, Any]]:
    """Apply and validate a search-source plugin's normalization hook."""
    normalize_hook = getattr(plugin, "normalize", None)
    if normalize_hook is None:
        raise UnsupportedFormatError(
            f"Source plugin {source!r} does not provide a normalize hook"
        )
    try:
        normalized = normalize_hook(
            records, format=format_name, source_version=source_version
        )
    except (OptionalBackendUnavailableError, UnsupportedFormatError):
        raise
    except Exception as exc:
        raise BackendExecutionError(
            f"Source plugin {source!r} failed to normalize {format_name} records"
        ) from exc
    if not isinstance(normalized, Mapping):
        raise RecordValidationError(
            "Search-source normalize() must return a mapping keyed by each "
            "record's non-empty ID"
        )
    records = []
    seen_ids: set[str] = set()
    for record in normalized.values():
        if not isinstance(record, dict):
            raise RecordValidationError(
                "Search-source normalize() returned a non-mapping record"
            )
        actual_id = record.get("ID")
        if not isinstance(actual_id, str) or not actual_id.strip():
            raise MissingRecordIDError("Loaded records require a non-empty string ID")
        if actual_id in seen_ids:
            raise DuplicateRecordIDError(f"Duplicate record ID: {actual_id}")
        seen_ids.add(actual_id)
        records.append(record)
    for record_id, record in normalized.items():
        if not isinstance(record_id, str) or record_id != record["ID"]:
            raise RecordValidationError(
                "Search-source normalize() must return a mapping keyed by each "
                "record's ID"
            )
    for record in records:
        entrytype = record.get("ENTRYTYPE", "misc")
        if not isinstance(entrytype, str) or not entrytype.strip():
            raise RecordValidationError(
                f"record {record['ID']!r} has an invalid ENTRYTYPE"
            )
        record["ENTRYTYPE"] = entrytype.lower()
        normalize_loaded_record_values(record)
    return dict(normalized)


def _preprocess_source_file(
    plugin: Any,
    path: Path,
    *,
    format_name: str,
    source: str,
    source_version: str | None,
    output_dir: Path,
) -> Path:
    """Run a source file hook and validate its returned input path."""
    preprocess_file = getattr(plugin, "preprocess_file", None)
    if preprocess_file is None:
        return path
    try:
        preprocessed_path = preprocess_file(
            path,
            format=format_name,
            source_version=source_version,
            output_dir=output_dir,
        )
    except (OptionalBackendUnavailableError, UnsupportedFormatError):
        raise
    except Exception as exc:
        raise BackendExecutionError(
            f"Source plugin {source!r} failed to preprocess {format_name} file"
        ) from exc

    if not isinstance(preprocessed_path, (str, Path)):
        raise RecordValidationError(
            "Search-source preprocess_file() must return a file path"
        )
    preprocessed_path = Path(preprocessed_path)
    if not preprocessed_path.is_file():
        raise RecordValidationError(
            "Search-source preprocess_file() must return an existing file path"
        )
    original_path = path.resolve()
    returned_path = preprocessed_path.resolve()
    temporary_root = output_dir.resolve()
    if returned_path != original_path and not returned_path.is_relative_to(
        temporary_root
    ):
        raise RecordValidationError(
            "Search-source preprocess_file() must return the original path or a "
            "file under output_dir"
        )
    return preprocessed_path


def _load_text(
    text: str,
    *,
    format_name: str,
    source: str | None,
    source_version: str | None,
    location: str | Path,
) -> dict[str, dict[str, Any]]:
    """Load text through built-in format or source-plugin normalization."""
    if not isinstance(text, str):
        raise TypeError("input must be a string")
    if source is not None and (not isinstance(source, str) or not source.strip()):
        raise RecordValidationError("source must be a non-empty string when supplied")
    if source_version is not None and not isinstance(source_version, str):
        raise RecordValidationError("source_version must be a string or None")
    mappings, lists = _structured_fields(format_name, (), ())
    from .loaders import load_string

    if source is None:
        return load_string(
            text,
            format_name,
            normalize=True,
            mapping_fields=mappings,
            list_fields=lists,
            location=location,
        )

    plugin = _source_plugin(source)
    preprocess = getattr(plugin, "preprocess", None)
    if preprocess is not None:
        try:
            text = preprocess(text, format=format_name, source_version=source_version)
        except (OptionalBackendUnavailableError, UnsupportedFormatError):
            raise
        except Exception as exc:
            raise BackendExecutionError(
                f"Source plugin {source!r} failed to preprocess {format_name} input"
            ) from exc
        if not isinstance(text, str):
            raise RecordValidationError("Search-source preprocess() must return text")
    records = load_string(
        text,
        format_name,
        normalize=False,
        mapping_fields=mappings,
        list_fields=lists,
        location=location,
    )
    return _normalize_source_records(
        records,
        plugin=plugin,
        source=source,
        format_name=format_name,
        source_version=source_version,
    )


def loads(
    text: str,
    *,
    format: str,
    source: str | None = None,
    source_version: str | None = None,
) -> dict[str, dict[str, Any]]:
    """Load text as an ID-indexed mapping using generic or source-plugin rules.

    ``format`` is required because the input has no file suffix. ``xls`` and
    ``xlsx`` are not supported because they require file-based input.
    """
    format_name = normalize_format(format)
    if format_name in {"xls", "xlsx"}:
        raise UnsupportedFormatError(f"Loading {format_name} from text is unsupported")
    return _load_text(
        text,
        format_name=format_name,
        source=source,
        source_version=source_version,
        location="<string>",
    )


def load(
    path: str | Path,
    *,
    source: str | None = None,
    source_version: str | None = None,
    format: str | None = None,
    missing_ok: bool = False,
) -> dict[str, dict[str, Any]]:
    """Load normalized records as a mapping keyed by unique record ID.

    The format is inferred from the file suffix unless ``format`` is supplied.
    Use ``format`` when the suffix is ambiguous or does not match the file's
    actual format. When ``source`` is supplied, it selects the CoLRev
    search-source package with the matching endpoint identifier and applies its
    preprocessing and normalization hooks. Otherwise, format-specific
    no-source normalization is applied. Both paths return string values for
    every field; repeated values are combined, and native non-string values
    are converted to strings. Both generic and source-specific normalization
    require every record to have a non-empty, unique ID. The ID-indexed mapping
    supports further processing as primary records, including merging and
    processing records while retaining the IDs needed to trace them back to
    their imported records. Use
    :func:`loads` for text input, or :func:`load_raw` and :func:`loads_raw` for
    parser-level records. A missing path raises :class:`FileNotFoundError`
    unless ``missing_ok=True``, in which case an empty mapping is returned.
    Existing non-file paths and errors while parsing existing files are not
    suppressed.
    """
    if not isinstance(missing_ok, bool):
        raise TypeError("missing_ok must be a bool")
    if source is not None and (not isinstance(source, str) or not source.strip()):
        raise RecordValidationError("source must be a non-empty string when supplied")
    if source_version is not None and not isinstance(source_version, str):
        raise RecordValidationError("source_version must be a string or None")
    source_path = Path(path)
    format_name = _format_from_path(source_path, format)
    if not source_path.is_file():
        if missing_ok and not source_path.exists():
            return {}
        raise FileNotFoundError(source_path)
    if source is None:
        if format_name in {"xls", "xlsx"}:
            mappings, lists = _structured_fields(format_name, (), ())
            records = _load_path_raw(
                source_path, format_name, mappings=mappings, lists=lists
            )
            return _normalize_without_source(
                records,
                format_name=format_name,
                mapping_fields=mappings,
                list_fields=lists,
            )
        string = source_path.read_text(encoding="utf-8-sig")
        return _load_text(
            string,
            format_name=format_name,
            source=None,
            source_version=source_version,
            location=source_path,
        )

    if format_name in {"xls", "xlsx"}:
        if not isinstance(source, str) or not source.strip():
            raise RecordValidationError(
                "source must be a non-empty string when supplied"
            )
        mappings, lists = _structured_fields(format_name, (), ())
        plugin = _source_plugin(source)
        with TemporaryDirectory(prefix="bibliography-io-") as temporary_directory:
            output_dir = Path(temporary_directory)
            preprocessed_path = _preprocess_source_file(
                plugin,
                source_path,
                format_name=format_name,
                source=source,
                source_version=source_version,
                output_dir=output_dir,
            )
            records = _load_path_raw(
                preprocessed_path, format_name, mappings=mappings, lists=lists
            )
            return _normalize_source_records(
                records,
                plugin=plugin,
                source=source,
                format_name=format_name,
                source_version=source_version,
            )
    string = source_path.read_text(encoding="utf-8-sig")
    return _load_text(
        string,
        format_name=format_name,
        source=source,
        source_version=source_version,
        location=source_path,
    )


def _index_primary_records(
    records: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Validate primary record headers and index records by their IDs."""
    indexed: dict[str, dict[str, Any]] = {}
    for record in records:
        record_id = record.get("ID")
        if not isinstance(record_id, str) or not record_id.strip():
            raise MissingRecordIDError("Primary records require a non-empty string ID")
        if record_id in indexed:
            raise DuplicateRecordIDError(f"Duplicate record ID: {record_id}")
        entrytype = record.get("ENTRYTYPE")
        if not isinstance(entrytype, str) or not entrytype.strip():
            raise RecordValidationError(
                f"record {record_id!r} has an invalid ENTRYTYPE"
            )
        indexed[record_id] = record
    return indexed


_PRIMARY_LOAD_FORMATS = frozenset({"bib"})


def _validate_primary_load_format(format_name: str) -> None:
    """Validate that a format is supported by primary-data loading."""
    if format_name not in _PRIMARY_LOAD_FORMATS:
        raise UnsupportedPrimaryFormatError(
            f"Format {format_name!r} is not supported for primary-data loading"
        )


def _validate_primary_record_values(
    records: list[dict[str, Any]],
    *,
    mapping_fields: frozenset[str],
    list_fields: frozenset[str],
) -> None:
    """Require BibTeX field names and string values outside declared structures."""
    structured_fields = mapping_fields | list_fields
    for record in records:
        record_id = record.get("ID")
        for field, value in record.items():
            if any(char.isspace() for char in str(field)):
                raise RecordValidationError(
                    f"primary record {record_id!r} field name {field!r} must not "
                    "contain whitespace"
                )
            if field in {"ID", "ENTRYTYPE"} or field in structured_fields:
                continue
            if not isinstance(value, str):
                raise RecordValidationError(
                    f"primary record {record_id!r} field {field!r} must be a string, "
                    f"not {type(value).__name__}"
                )


_PRIMARY_ID = re.compile(r"[^\s\"#%'(),={}]+")
_PRIMARY_ENTRYTYPE = re.compile(r"[\w-]+")
_PRIMARY_FIELD_NAME = re.compile(r"[\w.+:-]+")


def _validate_primary_names(records: list[dict[str, Any]]) -> None:
    """Require IDs, entry types, and field names that BibTeX loading reads back."""
    for record in records:
        record_id = record["ID"]
        if not _PRIMARY_ID.fullmatch(record_id):
            raise RecordValidationError(
                f"primary record ID {record_id!r} must not contain whitespace or "
                "any of \"#%'(),={}"
            )
        if not _PRIMARY_ENTRYTYPE.fullmatch(record["ENTRYTYPE"]):
            raise RecordValidationError(
                f"primary record {record_id!r} ENTRYTYPE {record['ENTRYTYPE']!r} "
                "must contain only letters, digits, underscores, and hyphens"
            )
        lowercase_fields: dict[str, str] = {}
        for field in record:
            if field in {"ID", "ENTRYTYPE"}:
                continue
            if not isinstance(field, str) or not _PRIMARY_FIELD_NAME.fullmatch(field):
                raise RecordValidationError(
                    f"primary record {record_id!r} field name {field!r} must "
                    "contain only letters, digits, and the characters _.+:-"
                )
            if field.lower() in lowercase_fields:
                raise RecordValidationError(
                    f"primary record {record_id!r} field names "
                    f"{lowercase_fields[field.lower()]!r} and {field!r} differ "
                    "only in case"
                )
            lowercase_fields[field.lower()] = field


def _normalize_primary_record(record: Mapping[str, Any]) -> dict[str, Any]:
    """Copy a primary record, converting enum field values to member names."""
    return {
        field: value.name if isinstance(value, Enum) else value
        for field, value in record.items()
    }


def loads_primary(
    text: str,
    *,
    format: str,
    mapping_fields: Any = (),
    list_fields: Any = (),
) -> dict[str, dict[str, Any]]:
    """Load controlled primary records as an ID-indexed dictionary.

    Primary records must have unique, non-empty string IDs, non-empty string
    ``ENTRYTYPE`` values, and string values for ordinary fields. Declare fields
    through
    ``mapping_fields`` or ``list_fields`` to retain their structured values.
    Values are validated rather than normalized. Primary-data loading supports
    BibTeX only and parses it strictly: malformed entries raise
    :class:`ParseError` instead of being skipped or merged.
    """
    format_name = normalize_format(format)
    _validate_primary_load_format(format_name)
    mappings, lists = _structured_fields(format_name, mapping_fields, list_fields)
    from .loaders import load_string

    records = load_string(
        text,
        format_name,
        normalize=False,
        mapping_fields=mappings,
        list_fields=lists,
        location="<string>",
        strict=True,
    )
    _validate_primary_record_values(records, mapping_fields=mappings, list_fields=lists)
    return _index_primary_records(records)


def load_primary(
    path: str | Path,
    *,
    format: str | None = None,
    header_only: bool = False,
    mapping_fields: Any = (),
    list_fields: Any = (),
) -> dict[str, dict[str, Any]]:
    """Load primary records as an ID-indexed dictionary.

    A missing path in a supported primary format returns an empty dictionary.

    For BibTeX, ``header_only=True`` extracts ``ID``, ``ENTRYTYPE``,
    ``colrev_origin``, ``colrev_status``, ``file``, ``screening_criteria``,
    and ``colrev_masterdata_provenance`` while skipping other fields.
    Primary records are assumed to be controlled: IDs are unique, ``ENTRYTYPE``
    values are non-empty strings, and ordinary field values are strings. Declare
    fields through ``mapping_fields`` or ``list_fields`` to decode their BibTeX
    values into dictionaries or lists. Other value types raise
    ``RecordValidationError`` rather than being converted or combined.
    Primary-data loading supports BibTeX only and parses it strictly:
    malformed entries raise :class:`ParseError` instead of being skipped or
    merged.
    """
    if not isinstance(header_only, bool):
        raise TypeError("header_only must be a bool")
    source = Path(path)
    format_name = _format_from_path(source, format)
    _validate_primary_load_format(format_name)
    if not source.is_file():
        return {}
    mappings, lists = _structured_fields(format_name, mapping_fields, list_fields)
    if header_only and format_name != "bib":
        raise UnsupportedFormatError("header_only is only supported for BibTeX")
    if header_only:
        string = source.read_text(encoding="utf-8-sig")
        from .loaders import load_string

        records = load_string(
            string,
            format_name,
            normalize=False,
            mapping_fields=mappings,
            list_fields=lists,
            location=source,
            header_only=True,
            strict=True,
        )
        _validate_primary_record_values(
            records, mapping_fields=mappings, list_fields=lists
        )
    else:
        if format_name in {"xls", "xlsx"}:
            records = _load_path_raw(
                source, format_name, mappings=mappings, lists=lists
            )
            _validate_primary_record_values(
                records, mapping_fields=mappings, list_fields=lists
            )
            return _index_primary_records(records)
        string = source.read_text(encoding="utf-8-sig")
        from .loaders import load_string

        records = load_string(
            string,
            format_name,
            normalize=False,
            mapping_fields=mappings,
            list_fields=lists,
            location=source,
            strict=True,
        )
        _validate_primary_record_values(
            records, mapping_fields=mappings, list_fields=lists
        )
    return _index_primary_records(records)


def _load_pandas() -> Any:
    """Import the optional DataFrame backend."""
    try:
        import pandas as pd
    except ImportError as exc:
        raise OptionalBackendUnavailableError(
            "Loading records as DataFrames requires pandas. Install it with "
            "'pip install bibliography-io[excel]'."
        ) from exc
    return pd


def load_df(
    path: str | Path,
    *,
    source: str | None = None,
    source_version: str | None = None,
    format: str | None = None,
) -> Any:
    """Load normalized records into a DataFrame.

    ``format`` overrides suffix inference when a file suffix is ambiguous or
    does not match the file's actual format. Source-specific normalization can
    be selected with ``source`` and ``source_version``.
    """
    records = load(path, source=source, source_version=source_version, format=format)
    pd = _load_pandas()
    return pd.DataFrame.from_dict(records, orient="index")


def load_primary_df(
    path: str | Path,
    *,
    format: str | None = None,
    header_only: bool = False,
    mapping_fields: Any = (),
    list_fields: Any = (),
) -> Any:
    """Load BibTeX primary records into a DataFrame indexed by record ID."""
    records = load_primary(
        path,
        format=format,
        header_only=header_only,
        mapping_fields=mapping_fields,
        list_fields=list_fields,
    )
    pd = _load_pandas()
    return pd.DataFrame.from_dict(records, orient="index")


def get_nr_records(filename: str | Path) -> int:
    """Return the number of raw records in a file."""
    if not Path(filename).is_file():
        return 0
    return len(load_raw(filename))


def to_string(
    records: Any,
    *,
    format: str,
    mapping_fields: Any = (),
    list_fields: Any = (),
    field_order: Any = None,
    sort_fields: bool = True,
    sort_by_id: bool = True,
    json_flavor: str | None = None,
) -> str:
    """Return records written as a formatted string.

    For BibTeX, ``mapping_fields`` and ``list_fields`` declare provenance
    mappings and semicolon-delimited list fields. Supplying either option for
    other formats raises
    :class:`UnsupportedFormatError`. The declared names match the record field
    names (matching is case-insensitive, as BibTeX field names are).
    By default, ``field_order`` (or the CoLRev-oriented order when omitted) is
    followed by remaining fields alphabetically. Set ``sort_fields=False`` to
    preserve the input field order without sorting.
    Inputs are sorted by record ID by default. CSV, Markdown, Excel, and RIS
    output always uses ID order; ``sort_by_id=False`` preserves input order only
    for formats that support it. For JSON, ``json_flavor`` selects ``"records"``
    (the default) or ``"csl"``.
    """
    if not isinstance(sort_by_id, bool):
        raise TypeError("sort_by_id must be a bool")
    if not isinstance(sort_fields, bool):
        raise TypeError("sort_fields must be a bool")
    format_name = normalize_format(format)
    mappings, lists = _structured_fields(format_name, mapping_fields, list_fields)
    if format_name in {"xlsx", "xls"}:
        raise UnsupportedFormatError(
            "Excel is a file format and cannot be written as a string"
        )
    if json_flavor is not None and format_name != "json":
        raise UnsupportedFormatError("json_flavor is only supported for JSON output")
    return write_string(
        records,
        format_name,
        mapping_fields=mappings,
        list_fields=lists,
        field_order=_normalize_field_order(format_name, field_order),
        sort_fields=sort_fields,
        sort_by_id=sort_by_id,
        json_flavor=json_flavor,
    )


def _write_records(
    records: Any,
    *,
    path: str | Path,
    format: str | None = None,
    mapping_fields: Any = (),
    list_fields: Any = (),
    field_order: Any = None,
    sort_fields: bool = True,
    primary: bool = False,
    sort_by_id: bool = True,
    json_flavor: str | None = None,
) -> None:
    """Implement ordinary and primary record writing."""
    if not isinstance(primary, bool):
        raise TypeError("primary must be a bool")
    if not isinstance(sort_by_id, bool):
        raise TypeError("sort_by_id must be a bool")
    if not isinstance(sort_fields, bool):
        raise TypeError("sort_fields must be a bool")
    destination = Path(path)
    format_name = _format_from_path(destination, format)
    if json_flavor is not None and format_name != "json":
        raise UnsupportedFormatError("json_flavor is only supported for JSON output")
    if primary:
        if format_name != "bib":
            raise UnsupportedPrimaryFormatError(
                f"Format {format_name!r} is not supported for primary-data writing; "
                "only BibTeX is supported"
            )
        if not isinstance(records, Mapping):
            raise RecordValidationError(
                "primary records must be a mapping of IDs to records"
            )
        values = list(records.values())
        if any(not isinstance(record, dict) for record in values):
            raise RecordValidationError("each primary record must be a mapping")
        values = [_normalize_primary_record(record) for record in values]
    mappings, lists = _structured_fields(format_name, mapping_fields, list_fields)
    if primary:
        _index_primary_records(values)
        _validate_primary_record_values(
            values, mapping_fields=mappings, list_fields=lists
        )
        _validate_primary_names(values)
    ordered_fields = _normalize_field_order(format_name, field_order)
    normalized = (
        {record["ID"]: record for record in values}
        if primary
        else normalize_records(records, format="bib" if format_name == "bib" else None)
    )
    if primary and mappings:
        normalized = {
            record_id: {
                key: value
                for key, value in record.items()
                if not (
                    key.lower() in mappings and isinstance(value, dict) and not value
                )
            }
            for record_id, record in normalized.items()
        }
    if sort_by_id and not primary:
        normalized = sort_records_by_id(normalized)
    if primary:
        normalized = dict(sorted(normalized.items(), key=lambda item: item[1]["ID"]))
    if format_name == "xlsx":
        from .writers.excel import write_excel

        write_excel(
            normalized,
            destination,
            sort_fields=sort_fields,
            sort_by_id=sort_by_id,
        )
        return
    if primary:
        from .writers.bibtex import write_bibtex

        output = write_bibtex(
            normalized,
            mapping_fields=mappings,
            list_fields=lists,
            field_order=ordered_fields,
            sort_fields=sort_fields,
            strict=True,
        )
    else:
        output = write_string(
            normalized,
            format_name,
            mapping_fields=mappings,
            list_fields=lists,
            field_order=ordered_fields,
            sort_fields=sort_fields,
            sort_by_id=False,
            json_flavor=json_flavor,
        )
    destination.write_text(output, encoding="utf-8")


def write(
    records: Any,
    *,
    path: str | Path,
    format: str | None = None,
    mapping_fields: Any = (),
    list_fields: Any = (),
    field_order: Any = None,
    sort_fields: bool = True,
    primary: bool = False,
    sort_by_id: bool = True,
    json_flavor: str | None = None,
) -> None:
    """Write records, replacing existing contents.

    For BibTeX, ``mapping_fields`` and ``list_fields`` declare provenance
    mappings and semicolon-delimited list fields. Supplying either option for
    other formats raises :class:`UnsupportedFormatError`. The
    ``primary=True`` option is deprecated; use :func:`write_primary` to validate
    and write primary BibTeX records.

    By default, ``field_order`` (or the CoLRev-oriented order when omitted) is
    followed by remaining fields alphabetically. Set ``sort_fields=False`` to
    preserve input field order without sorting. Inputs are sorted by record ID
    by default. CSV, Markdown, Excel, and RIS output always uses ID order;
    ``sort_by_id=False`` preserves input order only for formats that support it.
    For JSON output, ``json_flavor`` selects ``"records"`` (the default) or
    ``"csl"``; it is unsupported for other formats.
    """
    if primary is True:
        warnings.warn(
            "write(..., primary=True) is deprecated; use write_primary() instead.",
            FutureWarning,
            stacklevel=2,
        )
    _write_records(
        records,
        path=path,
        format=format,
        mapping_fields=mapping_fields,
        list_fields=list_fields,
        field_order=field_order,
        sort_fields=sort_fields,
        primary=primary,
        sort_by_id=sort_by_id,
        json_flavor=json_flavor,
    )


def write_primary(
    records: Mapping[str, dict[str, Any]],
    *,
    path: str | Path,
    mapping_fields: Any = (),
    list_fields: Any = (),
    field_order: Any = None,
    sort_fields: bool = True,
) -> None:
    """Validate and write ID-keyed primary records as BibTeX.

    IDs must be unique and non-empty, ``ENTRYTYPE`` values must be non-empty
    strings, and ordinary field values must be strings. Declare structured
    mapping and list fields with ``mapping_fields`` and ``list_fields``.
    Primary records are always sorted by ID. Records that BibTeX loading could
    not read back raise :class:`RecordValidationError` or
    :class:`SerializationError`; otherwise they are written in the canonical
    form that :func:`load_primary` returns, for example with lowercase field
    names and stripped values, so writing the loaded records again reproduces
    the file.
    """
    _write_records(
        records,
        path=path,
        mapping_fields=mapping_fields,
        list_fields=list_fields,
        field_order=field_order,
        sort_fields=sort_fields,
        primary=True,
        sort_by_id=True,
    )


def update(
    path: str | Path,
    records: Mapping[str, Mapping[str, Any]],
    *,
    mapping_fields: Any = (),
    list_fields: Any = (),
    field_order: Any = None,
    sort_fields: bool = True,
) -> None:
    """Update primary BibTeX records in place, inserting records not present.

    Existing entries with IDs in ``records`` are replaced, keeping the blank
    lines after them; entries with other IDs are left untouched. Records not in
    the file are inserted before the first entry with a greater ID, separated
    by blank lines. A file written by :func:`write_primary` therefore becomes
    the file that :func:`write_primary` would write for the updated records.
    Records are supplied as an ID-keyed mapping. This
    byte-scanning update assumes entry headers are on their own lines and that
    field text does not contain ``@`` at the start of a line. IDs must be
    unique, ``ENTRYTYPE`` values must be non-empty strings, and values outside declared
    mapping and list fields must be strings. Records are validated and written
    as with :func:`write_primary`.
    """
    if not isinstance(records, Mapping):
        raise RecordValidationError(
            "primary records must be a mapping of IDs to records"
        )
    if not isinstance(sort_fields, bool):
        raise TypeError("sort_fields must be a bool")
    input_values = list(records.values())
    if any(not isinstance(record, dict) for record in input_values):
        raise RecordValidationError("each primary record must be a mapping")
    normalized_records = {
        record_id: _normalize_primary_record(record)
        for record_id, record in records.items()
    }
    values = list(normalized_records.values())
    _index_primary_records(values)
    for record_id, record in records.items():
        if record_id != record["ID"]:
            raise RecordValidationError(
                f"primary record mapping key {record_id!r} does not match its ID"
            )

    mappings, lists = _structured_fields("bib", mapping_fields, list_fields)
    _validate_primary_record_values(values, mapping_fields=mappings, list_fields=lists)
    _validate_primary_names(values)
    ordered_fields = _normalize_field_order("bib", field_order)
    from .writers.bibtex import write_bibtex

    normalized = normalized_records
    if mappings:
        normalized = {
            record_id: {
                key: value
                for key, value in record.items()
                if not (
                    key.lower() in mappings and isinstance(value, dict) and not value
                )
            }
            for record_id, record in normalized.items()
        }
    serialized = {
        record_id: write_bibtex(
            {record_id: record},
            mapping_fields=mappings,
            list_fields=lists,
            field_order=ordered_fields,
            sort_fields=sort_fields,
            strict=True,
        ).encode("utf-8")
        for record_id, record in normalized.items()
    }

    destination = Path(path)
    if not serialized and not destination.is_file():
        return
    content = destination.read_bytes() if destination.is_file() else b""
    starts: list[tuple[int, str]] = []
    offset = 0
    for line in content.splitlines(keepends=True):
        if b"@" in line[:3]:
            opening = line.find(b"{")
            comma = line.find(b",", opening + 1)
            if opening < 0 or comma < 0:
                raise RecordValidationError("invalid BibTeX entry header")
            try:
                record_id = line[opening + 1 : comma].decode("utf-8")
            except UnicodeDecodeError as exc:
                raise RecordValidationError(
                    "BibTeX entry IDs must be valid UTF-8"
                ) from exc
            starts.append((offset, record_id))
        offset += len(line)

    # Records not in the file go before the first entry with a greater ID, so
    # a file sorted by ID, as write_primary() writes it, stays sorted.
    new_ids = deque(sorted(set(serialized) - {record_id for _, record_id in starts}))
    updated = bytearray()
    cursor = 0
    for index, (start, record_id) in enumerate(starts):
        end = starts[index + 1][0] if index + 1 < len(starts) else len(content)
        inserted = []
        while new_ids and new_ids[0] < record_id:
            inserted.append(serialized[new_ids.popleft()] + b"\n\n")
        if not inserted and record_id not in serialized:
            continue
        updated.extend(content[cursor:start])
        updated.extend(b"".join(inserted))
        segment = content[start:end]
        if record_id in serialized:
            # Keep the blank lines that separate the entry from the next one.
            entry_length = len(segment.rstrip())
            segment = serialized.pop(record_id) + segment[entry_length:]
        updated.extend(segment)
        cursor = end
    updated.extend(content[cursor:])
    if new_ids:
        # Append the remaining records after a blank line, keeping the file's
        # trailing whitespace at its end.
        text = bytes(updated)
        body = text.rstrip()
        appended = b"\n\n".join(serialized[record_id] for record_id in new_ids)
        updated = bytearray(
            body + (b"\n\n" if body else b"") + appended + text[len(body) :]
        )
    destination.write_bytes(updated)


__all__ = [
    "BackendExecutionError",
    "BibliographyIOError",
    "DuplicateRecordIDError",
    "MissingRecordIDError",
    "OptionalBackendUnavailableError",
    "ParseError",
    "RecordValidationError",
    "SerializationError",
    "UnsupportedFormatError",
    "UnsupportedPrimaryFormatError",
    "fix_bib_file",
    "get_nr_records",
    "load",
    "load_df",
    "load_primary",
    "load_primary_df",
    "load_raw",
    "loads",
    "loads_primary",
    "loads_raw",
    "resolve_crossref",
    "to_string",
    "update",
    "write",
    "write_primary",
]
