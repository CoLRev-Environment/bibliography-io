"""PubMed NBIB bibliography loader."""

from __future__ import annotations

import re
from typing import Any

from ..exceptions import ParseError
from ..normalization import _records_from_un_normalized_list
from ..normalization import normalize_field_name

_NBIB_FIELD_MAP = {
    "TI": "title",
    "AU": "author",
    "OWN": "own",
    "JT": "journal",
    "SO": "so",
    "OID": "oid",
    "LID": "lid",
    "LA": "la",
    "VI": "volume",
    "IP": "number",
    "AB": "abstract",
    "DO": "doi",
    "PG": "pages",
    "OT": "keywords",
}


_ID_QUALIFIER = re.compile(r"\s*\[(\w+)\]$")
_YEAR = re.compile(r"(?<!\d)(\d{4})(?!\d)")


def _split_article_ids(value: Any) -> tuple[list[str], list[str]]:
    """Split AID values into DOIs, without ``[doi]``, and other identifiers."""
    dois, others = [], []
    for item in value if isinstance(value, list) else [value]:
        item = str(item)
        match = _ID_QUALIFIER.search(item)
        if match is None:
            dois.append(item)
        elif match.group(1).lower() == "doi":
            dois.append(item[: match.start()])
        else:
            others.append(item)
    return dois, others


def _append_normalized_value(record: dict[str, Any], key: str, value: Any) -> None:
    """Append repeated values while normalizing NBIB records."""
    if key not in record:
        record[key] = value
        return
    previous = record[key]
    values = previous if isinstance(previous, list) else [previous]
    new_values = value if isinstance(value, list) else [value]
    record[key] = [*values, *new_values]


def normalize_without_source(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map PubMed tags while preserving unrecognized tags."""
    for index, record in enumerate(records, start=1):
        for tag in list(record):
            value = record.pop(tag)
            if tag == "AID":
                # Other article IDs, such as [pii], keep their tag and qualifier.
                for target, items in zip(("doi", "AID"), _split_article_ids(value)):
                    if items:
                        _append_normalized_value(
                            record, target, items[0] if len(items) == 1 else items
                        )
                continue
            if tag == "DP":
                for item in value if isinstance(value, list) else [value]:
                    year = _YEAR.search(str(item))
                    _append_normalized_value(
                        record, "year", year.group(1) if year else item
                    )
                    if year and str(item).strip() != year.group(1):
                        _append_normalized_value(record, "date", item)
                continue
            if tag == "PMID":
                target = "pmid"
            elif tag == "PT":
                target = "type"
                value = (
                    [normalize_field_name(str(item)) for item in value]
                    if isinstance(value, list)
                    else normalize_field_name(str(value))
                )
            else:
                target = _NBIB_FIELD_MAP.get(tag, tag)
            _append_normalized_value(record, target, value)
        record.setdefault("ENTRYTYPE", "article")
        record.setdefault("ID", str(index).zfill(6))
    return records


def load_nbib(
    text: str, *, normalize: bool = True
) -> list[dict[str, Any]] | dict[str, dict[str, Any]]:
    """Load NBIB records using PubMed's tag and record-boundary syntax."""
    parsed = []
    current: dict[str, Any] = {}
    previous_tag: str | None = None
    for line in text.splitlines() + ["ER  -"]:
        match = re.match(r"^([A-Z0-9]{2,4})\s*-\s+(.*)$", line)
        if not line.strip():
            if current:
                parsed.append(current)
                current = {}
            previous_tag = None
            continue
        if not match:
            if current and previous_tag is not None and line.startswith("      "):
                continuation = line.strip()
                if continuation:
                    previous_value = current[previous_tag]
                    if isinstance(previous_value, list):
                        previous_value[-1] = f"{previous_value[-1]} {continuation}"
                    else:
                        current[previous_tag] = f"{previous_value} {continuation}"
            continue
        tag, value = match.groups()
        if tag == "ER":
            if current:
                parsed.append(current)
                current = {}
            previous_tag = None
        elif tag in current:
            previous = current[tag]
            current[tag] = (
                [*previous, value] if isinstance(previous, list) else [previous, value]
            )
            previous_tag = tag
        else:
            current[tag] = value
            previous_tag = tag
    if current:
        parsed.append(current)
    if text.strip() and not parsed:
        raise ParseError("No NBIB records found")
    if normalize:
        from .. import _normalize_without_source

        return _normalize_without_source(parsed, format_name="nbib")
    return _records_from_un_normalized_list(parsed)
