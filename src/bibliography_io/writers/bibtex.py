"""BibTeX bibliography writer."""

from __future__ import annotations

import warnings
from typing import Any

from ..exceptions import SerializationError
from ..normalization import normalize_field_name

_DEFAULT_FIELD_ORDER = (
    "colrev_origin",
    "colrev_status",
    "colrev_masterdata_provenance",
    "colrev_data_provenance",
    "colrev_pdf_id",
    "screening_criteria",
    "file",
    "prescreen_exclusion",
    "doi",
    "grobid-version",
    "colrev.dblp.dblp_key",
    "colrev.semantic_scholar.id",
    "colrev.web_of_science.unique-id",
    "author",
    "booktitle",
    "journal",
    "title",
    "year",
    "volume",
    "number",
    "pages",
    "editor",
    "publisher",
    "url",
    "abstract",
)


def _sanitize_provenance_text(value: str) -> str:
    return value.replace(";", "_").replace("=", "_").replace("{", "_").replace("}", "_")


def _legacy_provenance_values(value: dict[str, Any], field: str) -> list[str]:
    """Serialize legacy CoLRev provenance mappings as delimited entries."""
    entries = []
    for name, provenance in value.items():
        if not isinstance(provenance, dict):
            continue
        source = provenance.get("source")
        note = provenance.get("note")
        if not isinstance(source, str) or not isinstance(note, str):
            raise SerializationError(
                f"BibTeX provenance field {field!r} entries require string "
                "'source' and 'note' values"
            )
        formatted_note = ",".join(
            sorted(item for item in note.split(",") if item != "")
        )
        entries.append(
            f"{name}:{_sanitize_provenance_text(source)};"
            f"{_sanitize_provenance_text(formatted_note)};"
        )
    return entries


def _primary_provenance_values(value: dict[str, Any], field: str) -> list[str]:
    """Serialize legacy provenance with sorted notes, rejecting lossy values."""
    _encode_mapping(value, field)
    entries = []
    for name, provenance in value.items():
        items = (item.strip() for item in provenance.get("note", "").split(","))
        note = ",".join(sorted(item for item in items if item))
        entries.append(f"{name}:{provenance['source'].strip()};{note};")
    return entries


def _legacy_list_value(value: list[Any], field: str) -> str:
    if any(not isinstance(item, str) for item in value):
        raise SerializationError(
            f"BibTeX structured field {field!r} must contain only strings"
        )
    return ("\n" + " " * 36).join(item.rstrip() for item in value)


def _origin_values(value: list[Any]) -> list[str]:
    if any(not isinstance(item, str) for item in value):
        raise SerializationError("BibTeX field 'colrev_origin' must contain strings")
    origins = []
    for origin in sorted(set(value)):
        origins.append(origin if origin.endswith(";") else f"{origin};")
    return origins


def _escape_unbalanced_braces(text: str) -> tuple[str, int]:
    """Backslash-escape braces without a partner; balanced groups are kept."""
    open_positions: list[int] = []
    stray_positions: set[int] = set()
    escaped = False
    for position, char in enumerate(text):
        if not escaped:
            if char == "{":
                open_positions.append(position)
            elif char == "}":
                if open_positions:
                    open_positions.pop()
                else:
                    stray_positions.add(position)
        escaped = char == "\\" and not escaped
    stray_positions.update(open_positions)
    if not stray_positions:
        return text, 0
    escaped_text = "".join(
        "\\" + char if position in stray_positions else char
        for position, char in enumerate(text)
    )
    return escaped_text, len(stray_positions)


def _brace_scalar(value: Any) -> tuple[str, int]:
    """Wrap a scalar in braces, returning the number of escaped stray braces."""
    if isinstance(value, (dict, list, tuple, set)):
        raise SerializationError(f"Cannot write non-scalar BibTeX value: {value!r}")
    text, escaped_count = _escape_unbalanced_braces(str(value))
    if (len(text) - len(text.rstrip("\\"))) % 2:
        # An unpaired trailing backslash would escape the closing brace.
        # Loading strips the separating space again.
        text += " "
    return "{" + text + "}", escaped_count


def _validate_delimited_text(value: Any, *, field: str) -> str:
    if not isinstance(value, str):
        raise SerializationError(
            f"BibTeX structured field {field!r} must contain only strings"
        )
    if any(char in value for char in ";{}\n\r"):
        raise SerializationError(
            f"BibTeX structured field {field!r} values contain reserved delimiters"
        )
    return value


def _encode_mapping(
    value: dict[str, Any], field: str, *, strip: bool = False
) -> list[str]:
    """Serialize provenance as ``field:source;note;`` entries.

    ``strip=True`` strips sources and notes, as loading does.
    """
    entries = []
    for name, provenance in value.items():
        if (
            not isinstance(name, str)
            or not name
            or any(char in name for char in ":;{}")
            or any(char.isspace() for char in name)
        ):
            raise SerializationError(
                f"BibTeX provenance field {field!r} has an invalid key: {name!r}"
            )
        if not isinstance(provenance, dict):
            raise SerializationError(
                f"BibTeX provenance field {field!r} values must be mappings"
            )
        if set(provenance) - {"source", "note"}:
            raise SerializationError(
                f"BibTeX provenance field {field!r} supports only 'source' and 'note'"
            )
        source = _validate_delimited_text(provenance.get("source"), field=field)
        note = _validate_delimited_text(provenance.get("note", ""), field=field)
        if strip:
            source, note = source.strip(), note.strip()
        entries.append(f"{name}:{source};{note};")
    return entries


def _encode_list(value: list[Any], field: str) -> list[str]:
    """Serialize list items using the semicolon-delimited BibTeX convention."""
    return [f"{_validate_delimited_text(item, field=field)};" for item in value]


def write_bibtex(
    records: dict[str, dict[str, Any]],
    *,
    mapping_fields: frozenset[str] = frozenset(),
    list_fields: frozenset[str] = frozenset(),
    field_order: tuple[str, ...] | None = None,
    sort_fields: bool = True,
    strict: bool = False,
) -> str:
    """Write normalized records as BibTeX.

    ``strict=True`` writes primary data: values that BibTeX loading would not
    read back raise :class:`SerializationError` instead of being sanitized or
    dropped. Records are written in the canonical form that loading returns, so
    loading and writing them again reproduces the output: ``ENTRYTYPE`` and
    field names are lowercase, values, list items, and provenance sources and
    notes are stripped, line breaks are ``\\n``, and values that are empty after
    stripping and empty list items are omitted.
    """
    preferred_fields = (
        field_order
        if field_order is not None
        else tuple(
            normalize_field_name(
                field,
                preserve_dots=True,
                preserve_dashes=field.startswith("colrev."),
                preserve_plus_colon=True,
            )
            for field in _DEFAULT_FIELD_ORDER
        )
    )
    field_positions = {field: index for index, field in enumerate(preferred_fields)}
    entries = []
    for record in records.values():
        fields = []
        escaped_fields = []
        ordered_fields = record.items()
        if sort_fields:
            ordered_fields = sorted(
                ordered_fields,
                key=lambda item: (
                    field_positions.get(
                        normalize_field_name(
                            item[0],
                            preserve_dots=True,
                            preserve_dashes=item[0].startswith("colrev."),
                            preserve_plus_colon=True,
                        ),
                        len(field_positions),
                    ),
                    normalize_field_name(
                        item[0],
                        preserve_dots=True,
                        preserve_dashes=item[0].startswith("colrev."),
                        preserve_plus_colon=True,
                    ),
                ),
            )
        for key, value in ordered_fields:
            if key in {"ID", "ENTRYTYPE"}:
                continue
            if strict and isinstance(value, list):
                value = [
                    item.strip() if isinstance(item, str) else item for item in value
                ]
                value = [item for item in value if item != ""]
            if strict and isinstance(value, str):
                value = value.replace("\r\n", "\n").replace("\r", "\n").strip()
            if (
                isinstance(value, str)
                and value == ""
                or isinstance(value, dict)
                and not value
                or isinstance(value, list)
                and not value
            ):
                continue

            field_name = key.lower()
            if field_name == "colrev_origin" and isinstance(value, list):
                if strict:
                    for item in value:
                        _validate_delimited_text(item, field=key)
                values = _origin_values(value)
                value = "{" + ("\n" + " " * 36).join(values) + "}"
            elif field_name in {
                "colrev_masterdata_provenance",
                "colrev_data_provenance",
            } and isinstance(value, dict):
                values = (
                    _primary_provenance_values(value, key)
                    if strict
                    else _legacy_provenance_values(value, key)
                )
                value = "{" + ("\n" + " " * 36).join(values) + "}"
            elif (
                not strict
                and field_name
                in {
                    "colrev_masterdata_provenance",
                    "colrev_data_provenance",
                }
                and isinstance(value, list)
            ):
                value = "{" + _legacy_list_value(value, key) + "}"
            elif field_name in mapping_fields | list_fields:
                expected_type = dict if field_name in mapping_fields else list
                expected_label = "mapping" if expected_type is dict else "list"
                if not isinstance(value, expected_type):
                    raise SerializationError(
                        f"BibTeX field {key!r} was declared as a {expected_label} "
                        f"field but has value {value!r}"
                    )
                values = (
                    _encode_mapping(value, key, strip=strict)
                    if expected_type is dict
                    else _encode_list(value, key)
                )
                value = "{" + ("\n" + " " * 36).join(values) + "}"
            else:
                value, escaped_count = _brace_scalar(value)
                if escaped_count:
                    escaped_fields.append(key)
            name = field_name if strict else key
            padding = " " * max(0, 28 - len(name))
            fields.append(f",\n   {name} {padding} = {value}")
        if escaped_fields:
            warnings.warn(
                f"Escaped unbalanced braces in BibTeX record {record['ID']!r} "
                f"(fields: {', '.join(escaped_fields)})",
                UserWarning,
                stacklevel=2,
            )
        entrytype = record["ENTRYTYPE"].lower() if strict else record["ENTRYTYPE"]
        entries.append(f"@{entrytype}{{{record['ID']}" + "".join(fields) + ",\n}")
    return "\n\n".join(entries)
