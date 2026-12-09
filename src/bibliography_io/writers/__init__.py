"""Format-specific bibliography writers."""

from __future__ import annotations

from typing import Any

from ..exceptions import UnsupportedFormatError
from ..normalization import normalize_format, normalize_records, sort_records_by_id

WRITE_FORMATS = {"bib", "ris", "enl", "csv", "xlsx", "md", "nbib", "json"}


def write_string(
    records: Any,
    format: str,
    *,
    mapping_fields: frozenset[str] = frozenset(),
    list_fields: frozenset[str] = frozenset(),
    field_order: tuple[str, ...] | None = None,
    sort_fields: bool = True,
    sort_by_id: bool = True,
    json_flavor: str | None = None,
) -> str:
    """Normalize records and dispatch writing to a format-specific writer."""
    if not isinstance(sort_fields, bool):
        raise TypeError("sort_fields must be a bool")
    if not isinstance(sort_by_id, bool):
        raise TypeError("sort_by_id must be a bool")
    format_name = normalize_format(format)
    if format_name not in WRITE_FORMATS:
        raise UnsupportedFormatError(f"Writing {format_name} is unsupported")
    if json_flavor is not None and format_name != "json":
        raise UnsupportedFormatError("json_flavor is only supported for JSON output")
    data = normalize_records(records, format="bib" if format_name == "bib" else None)
    if sort_by_id:
        data = sort_records_by_id(data)
    if format_name == "bib":
        from .bibtex import write_bibtex

        return write_bibtex(
            data,
            mapping_fields=mapping_fields,
            list_fields=list_fields,
            field_order=field_order,
            sort_fields=sort_fields,
        )
    if format_name == "ris":
        from .ris import write_ris

        return write_ris(data)
    if format_name == "enl":
        from .enl import write_enl

        return write_enl(data)
    if format_name == "csv":
        from .csv import write_csv

        return write_csv(data, sort_fields=sort_fields, sort_by_id=sort_by_id)
    if format_name == "md":
        from .markdown_table import write_markdown

        return write_markdown(data, sort_fields=sort_fields, sort_by_id=sort_by_id)
    if format_name == "nbib":
        from .nbib import write_nbib

        return write_nbib(data)
    if format_name == "json":
        from .json import write_json

        return write_json(
            data, flavor="records" if json_flavor is None else json_flavor
        )
    raise UnsupportedFormatError(f"Writing {format_name} is unsupported")
