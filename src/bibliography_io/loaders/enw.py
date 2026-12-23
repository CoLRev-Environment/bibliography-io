"""EndNote tagged import (ENW) loader."""

from __future__ import annotations

import re
from typing import Any

from ..exceptions import ParseError

# A tag is ``%`` and one non-space character, followed by whitespace or the
# end of the line, so text such as ``%50 of`` continues the previous value.
_TAG_LINE = re.compile(r"%(\S)(?:\s+(.*))?")

_ENW_ENTRYTYPE_MAP = {
    "Book": "book",
    "Book Section": "incollection",
    "Conference Paper": "inproceedings",
    # EndNote's current name is singular; older versions and exports use plural.
    "Conference Proceeding": "inproceedings",
    "Conference Proceedings": "inproceedings",
    "Edited Book": "book",
    "Electronic Article": "article",
    "Electronic Book": "book",
    "Electronic Book Section": "incollection",
    "Journal Article": "article",
    "Magazine Article": "article",
    "Manuscript": "unpublished",
    "Newspaper Article": "article",
    "Report": "techreport",
    "Thesis": "phdthesis",
    "Unpublished Work": "unpublished",
    "Computer Program": "software",
    "Dataset": "dataset",
}

# EndNote's documented tags. The reference type (``%0``), secondary title
# (``%B``), and ISBN/ISSN (``%@``) depend on the reference type and are mapped
# in normalize_without_source().
_ENW_FIELDS = {
    "1": "custom1",
    "2": "custom2",
    "3": "custom3",
    "4": "custom4",
    "#": "custom5",
    "$": "custom6",
    "]": "custom7",
    "6": "number_of_volumes",
    "7": "edition",
    "8": "date",
    "9": "type_of_work",
    "?": "subsidiary_author",
    "!": "short_title",
    "&": "section",
    "(": "original_publication",
    ")": "reprint_edition",
    "*": "reviewed_item",
    "+": "author_address",
    "^": "caption",
    ">": "file_attachments",
    "<": "research_notes",
    "[": "access_date",
    "=": "last_modified_date",
    "~": "database_name",
    "A": "author",
    "C": "address",
    "D": "year",
    "E": "editor",
    "F": "label",
    "G": "language",
    "H": "translated_author",
    "I": "publisher",
    "J": "journal",
    "K": "keywords",
    "L": "call_number",
    "M": "accession_number",
    "N": "number",
    "P": "pages",
    "Q": "translated_title",
    "R": "doi",
    "S": "series",
    "T": "title",
    "U": "url",
    "V": "volume",
    "W": "database_provider",
    "X": "abstract",
    "Y": "tertiary_author",
    "Z": "note",
}
# Name lists other than ``author``, which generic normalization joins.
_NAME_FIELDS = ("editor", "subsidiary_author", "tertiary_author", "translated_author")


def load_enw(text: str) -> list[dict[str, Any]]:
    """Load EndNote tagged import records, preserving tags and repeated values.

    Blank lines separate records. A second ``%0`` starts a new record when the
    current record began with ``%0``; otherwise the record boundary is unclear.
    Untagged lines continue the previous value and are joined to it with a
    newline.
    """
    records: list[dict[str, Any]] = []
    current: dict[str, Any] = {}
    previous_tag: str | None = None
    start, first_tag = 0, ""
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            if current:
                records.append(current)
                current = {}
            previous_tag = None
            continue
        match = _TAG_LINE.fullmatch(line)
        if match:
            tag, value = match.group(1), match.group(2) or ""
            if tag == "0" and "0" in current:
                if first_tag != "0":
                    raise ParseError(
                        f"ENW line {number} starts a second reference type (%0) in "
                        f"the record that begins on line {start}; separate records "
                        "with a blank line"
                    )
                records.append(current)
                current = {}
            if not current:
                start, first_tag = number, tag
            if tag in current:
                previous = current[tag]
                current[tag] = (
                    [*previous, value]
                    if isinstance(previous, list)
                    else [previous, value]
                )
            else:
                current[tag] = value
            previous_tag = tag
        elif previous_tag is not None:
            previous = current[previous_tag]
            if isinstance(previous, list):
                previous[-1] = f"{previous[-1]}\n{line}" if previous[-1] else line
            else:
                current[previous_tag] = f"{previous}\n{line}" if previous else line
    if current:
        records.append(current)
    if text.strip() and not records:
        raise ParseError("No ENW records found")
    return records


def _years(values: list[str]) -> list[str]:
    """Return the four-digit year in each value, or the value itself."""
    years = []
    for value in values:
        match = re.search(r"(?<!\d)(\d{4})(?!\d)", value)
        years.append(match.group(1) if match else value)
    return years


def normalize_without_source(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map EndNote tags to readable fields and assign sequential IDs."""
    normalized = []
    for index, raw in enumerate(records, start=1):
        reference_types = raw.get("0", [])
        if isinstance(reference_types, str):
            reference_types = [reference_types]
        entrytype = (
            _ENW_ENTRYTYPE_MAP.get(reference_types[0].strip(), "misc")
            if reference_types
            else "misc"
        )
        fields = {
            **_ENW_FIELDS,
            "B": {"article": "journal", "book": "series"}.get(entrytype, "booktitle"),
            "@": "issn" if entrytype == "article" else "isbn",
        }
        record: dict[str, Any] = {"ID": str(index).zfill(6), "ENTRYTYPE": entrytype}
        for tag, value in raw.items():
            if tag == "0":
                continue
            values = value if isinstance(value, list) else [value]
            if tag == "K":
                values = [
                    keyword.strip()
                    for item in values
                    for keyword in item.splitlines()
                    if keyword.strip()
                ]
            elif tag == "D":
                values = _years(values)
            record.setdefault(fields.get(tag, tag), []).extend(values)
        for field in _NAME_FIELDS:
            names = [name for name in record.get(field, []) if name.strip()]
            if names:
                record[field] = " and ".join(dict.fromkeys(names))
        normalized.append(record)
    return normalized
