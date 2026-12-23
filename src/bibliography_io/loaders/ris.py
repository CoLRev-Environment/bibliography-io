"""RIS bibliography loader."""

from __future__ import annotations

import re
import warnings
from typing import Any

from ..exceptions import ParseError
from ..normalization import _records_from_un_normalized_list

RIS_MAP = {
    "TI": "title",
    "T1": "title",
    "AU": "author",
    "A1": "author",
    "PY": "year",
    "Y1": "year",
    "DA": "year",
    "JO": "journal",
    "JF": "journal",
    "T2": "journal",
    "BT": "booktitle",
    "VL": "volume",
    "IS": "number",
    "SP": "startpage",
    "EP": "endpage",
    "DO": "doi",
    "UR": "url",
    "AB": "abstract",
    "PB": "publisher",
    "SN": "issn",
    "KW": "keywords",
    "PMID": "pubmed_id",
}
RIS_FIELD_ALIASES = {tag.lower(): field for tag, field in RIS_MAP.items()}
RIS_FIELD_ALIASES.update({"vo": "volume", "ja": "journal_abbreviation"})
RIS_TYPE = {
    "JOUR": "article",
    "CONF": "inproceedings",
    "CPAPER": "inproceedings",
    "BOOK": "book",
    "CHAP": "inbook",
    "THES": "phdthesis",
    "RPRT": "techreport",
    "COMP": "software",
    "DATA": "dataset",
}
_RIS_NO_SOURCE_TYPES = {
    **RIS_TYPE,
    "JFULL": "article",
    "ABST": "article",
    "INPR": "article",
    "NEWS": "misc",
    "BLOG": "misc",
}
# Equivalent tags: a non-empty value wins; if both are non-empty, the first wins.
_EQUIVALENT_TAGS = (("TI", "T1"), ("AB", "N2"), ("VL", "VO"))
# Date tags in order of precedence for the ``year`` and the ``date`` fields.
_YEAR_TAGS = ("PY", "Y1", "DA")
_DATE_TAGS = ("DA", "Y1", "PY")
_YEAR = re.compile(r"(?<!\d)(\d{4})(?!\d)")


def _is_blank(value: Any) -> bool:
    if isinstance(value, list):
        return all(_is_blank(item) for item in value)
    return value is None or not str(value).strip()


def _resolve_equivalent_tags(record: dict[str, Any], record_id: str) -> None:
    """Keep one value per equivalent tag pair, warning about conflicting values."""
    for preferred, alternative in _EQUIVALENT_TAGS:
        if preferred not in record or alternative not in record:
            continue
        preferred_value = record[preferred]
        alternative_value = record.pop(alternative)
        if _is_blank(alternative_value):
            continue
        if _is_blank(preferred_value):
            record[preferred] = alternative_value
        elif preferred_value != alternative_value:
            warnings.warn(
                f"RIS record {record_id!r} has different {preferred} and "
                f"{alternative} values; using {preferred}",
                UserWarning,
                stacklevel=2,
            )


def _resolve_dates(record: dict[str, Any], record_id: str) -> None:
    """Map PY, Y1, and DA to the four-digit ``year`` and the full ``date``."""
    values = {}
    for tag in _YEAR_TAGS:
        value = record.pop(tag, None)
        if not _is_blank(value):
            items = value if isinstance(value, list) else [value]
            values[tag] = "; ".join(
                str(item).strip() for item in items if not _is_blank(item)
            )
    if not values:
        return
    years = {
        tag: match.group(1)
        for tag, value in values.items()
        if (match := _YEAR.search(value))
    }
    year_tag = next(iter(values))
    record["year"] = years.get(year_tag, values[year_tag])
    for tag, year in years.items():
        if tag != year_tag and year != record["year"]:
            warnings.warn(
                f"RIS record {record_id!r} has different {year_tag} and {tag} "
                f"years; using {year_tag}",
                UserWarning,
                stacklevel=2,
            )
    # A value says more than the year unless it is the year, optionally
    # followed by the empty month and day parts of the RIS ``YYYY///`` format.
    date_tags = [
        tag
        for tag in _DATE_TAGS
        if tag in years and values[tag].strip().rstrip("/") != years[tag]
    ]
    if date_tags:
        record["date"] = values[date_tags[0]]
        for tag in date_tags[1:]:
            if values[tag] != record["date"]:
                warnings.warn(
                    f"RIS record {record_id!r} has different {date_tags[0]} and "
                    f"{tag} dates; using {date_tags[0]}",
                    UserWarning,
                    stacklevel=2,
                )


def normalize_without_source(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map recognized RIS tags while preserving unknown tags."""
    field_map = {
        "TI": "title",
        "T1": "title",
        "AU": "author",
        "A1": "author",
        "JO": "journal",
        "JF": "journal",
        "JA": "journal_abbreviation",
        "DO": "doi",
        "VL": "volume",
        "VO": "volume",
        "IS": "number",
        "UR": "url",
        "SN": "issn",
        "AB": "abstract",
        "N2": "abstract",
        "KW": "keywords",
        "PB": "publisher",
    }
    for index, record in enumerate(records, start=1):
        record_id = str(index).zfill(6)
        raw_type = str(record.pop("TY", "")).strip().upper()
        record.setdefault("ENTRYTYPE", _RIS_NO_SOURCE_TYPES.get(raw_type, "misc"))
        _resolve_equivalent_tags(record, record_id)
        _resolve_dates(record, record_id)
        for tag, target in field_map.items():
            if target not in record and tag in record:
                record[target] = record[tag]
            if target in record:
                record.pop(tag, None)
        container_field = (
            "booktitle" if record.get("ENTRYTYPE") == "inproceedings" else "journal"
        )
        container_tags = (
            ("T2",) if container_field == "booktitle" else ("JO", "JF", "T2")
        )
        if container_field not in record:
            for tag in container_tags:
                if tag in record and str(record[tag]).strip():
                    record[container_field] = record[tag]
                    break
        if container_field in record:
            for tag in container_tags:
                record.pop(tag, None)
        keywords = record.get("keywords")
        if keywords is not None:
            items = keywords if isinstance(keywords, list) else [keywords]
            record["keywords"] = ", ".join(
                keyword.strip()
                for item in items
                for keyword in str(item).splitlines()
                if keyword.strip()
            )
        if "pages" not in record and "SP" in record:
            record["pages"] = str(record.pop("SP")) + (
                f"--{record.pop('EP')}" if "EP" in record else ""
            )
        if "pages" in record:
            record.pop("SP", None)
            record.pop("EP", None)
        for source, target in (("fulltext", "fulltext"), ("PMID", "pubmed_id")):
            if source in record and target not in record:
                record[target] = record.pop(source)
        for key in ("C1", "T3", "AD", "CY", "M3", "ER", "Y2", "DB"):
            record.pop(key, None)
        record["ID"] = record_id
    return records


def load_ris(
    text: str, *, normalize: bool = True
) -> list[dict[str, Any]] | dict[str, dict[str, Any]]:
    """Load RIS records, optionally mapping tags to bibliography fields."""
    parsed = []
    record: dict[str, Any] = {}
    previous_tag: str | None = None
    for line in text.splitlines() + ["ER  - "]:
        match = re.match(r"^\s*([A-Z0-9]{2,4})\s+-\s?(.*)$", line)
        if not match:
            # An untagged line inside a record continues the previous value.
            if record and previous_tag is not None and line.strip():
                previous = record[previous_tag]
                if isinstance(previous, list):
                    previous[-1] = f"{previous[-1]}\n{line}" if previous[-1] else line
                else:
                    record[previous_tag] = f"{previous}\n{line}" if previous else line
            continue
        tag, value = match.groups()
        previous_tag = tag
        if tag == "TY":
            if record:
                parsed.append(record)
            record = {"TY": value}
        elif tag == "ER":
            if record:
                parsed.append(record)
            record = {}
            previous_tag = None
        elif tag == "ID":
            record["ID"] = value
        else:
            key = tag
            if key in record:
                record[key] = (
                    [*record[key], value]
                    if isinstance(record[key], list)
                    else [record[key], value]
                )
            else:
                record[key] = value
    if text.strip() and not parsed:
        raise ParseError("No RIS records found")
    if normalize:
        from .. import _normalize_without_source

        return _normalize_without_source(parsed, format_name="ris")
    return _records_from_un_normalized_list(parsed)
