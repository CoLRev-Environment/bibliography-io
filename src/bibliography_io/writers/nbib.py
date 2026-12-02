"""PubMed NBIB bibliography writer."""

from __future__ import annotations

import re
import textwrap
from typing import Any

from ..exceptions import SerializationError

_FIELD_TAGS = {
    "pmid": "PMID",
    "own": "OWN",
    "title": "TI",
    "ti": "TI",
    "author": "AU",
    "au": "AU",
    "keywords": "OT",
    "ot": "OT",
    "type": "PT",
    "pt": "PT",
    "journal": "JT",
    "jt": "JT",
    "so": "SO",
    "doi": "AID",
    "aid": "AID",
    "do": "AID",
    "oid": "OID",
    "volume": "VI",
    "vi": "VI",
    "number": "IP",
    "ip": "IP",
    "pages": "PG",
    "pg": "PG",
    "year": "DP",
    "dp": "DP",
    "lid": "LID",
    "abstract": "AB",
    "ab": "AB",
    "issn": "ISSN",
    "la": "LA",
}
_FIELD_ORDER = (
    "PMID",
    "OWN",
    "TI",
    "AU",
    "PT",
    "OT",
    "JT",
    "SO",
    "AID",
    "OID",
    "VI",
    "IP",
    "PG",
    "DP",
    "LID",
    "AB",
    "ISSN",
    "LA",
)
_SUPPORTED_FIELDS = frozenset(_FIELD_TAGS) | {"ID", "ENTRYTYPE"}


def _field_values(field: str, value: Any) -> list[str]:
    """Return non-empty NBIB values, splitting normalized multi-value fields."""
    values = value if isinstance(value, (list, tuple, set)) else [value]
    if isinstance(values, set):
        values = sorted(values)

    output = []
    for item in values:
        if item is None:
            continue
        text = " ".join(str(item).split())
        if not text:
            continue
        if field in {"author", "au"}:
            output.extend(
                author.strip()
                for author in re.split(r"\s+and\s+", text)
                if author.strip()
            )
        elif field in {"keywords", "ot", "type", "pt"}:
            output.extend(value.strip() for value in text.split(";") if value.strip())
        else:
            output.append(text)
    return output


def _format_value(tag: str, value: str) -> list[str]:
    """Write one tag/value pair, folding long values onto NBIB continuation lines."""
    prefix = f"{tag:<4}- "
    return textwrap.wrap(
        value,
        width=80,
        initial_indent=prefix,
        subsequent_indent="      ",
        break_long_words=False,
        break_on_hyphens=False,
    )


def _add_doi_qualifier(value: str) -> str:
    if re.search(r"\s+\[doi\]$", value, flags=re.IGNORECASE):
        return value
    return f"{value} [doi]"


def write_nbib(records: dict[str, dict[str, Any]]) -> str:
    """Write supported normalized or parser-level fields as NBIB records."""
    entries = []
    for record_id, record in records.items():
        for field in record:
            normalized_field = field if field in {"ID", "ENTRYTYPE"} else field.lower()
            if normalized_field not in _SUPPORTED_FIELDS:
                raise SerializationError(
                    f"Unsupported NBIB field {field!r} in record {record_id!r}"
                )

        values_by_tag: dict[str, list[tuple[str, str]]] = {}
        for field, value in record.items():
            normalized_field = field if field in {"ID", "ENTRYTYPE"} else field.lower()
            tag = _FIELD_TAGS.get(normalized_field)
            if tag is None:
                continue
            values_by_tag.setdefault(tag, []).extend(
                (normalized_field, item)
                for item in _field_values(normalized_field, value)
            )

        lines = []
        for tag in _FIELD_ORDER:
            for field, value in values_by_tag.get(tag, []):
                if tag == "AID" and field == "doi":
                    value = _add_doi_qualifier(value)
                lines.extend(_format_value(tag, value))
        if not lines:
            raise SerializationError(
                f"NBIB record {record_id!r} has no serializable fields"
            )
        entries.append("\n".join(lines))
    return "\n\n".join(entries)
