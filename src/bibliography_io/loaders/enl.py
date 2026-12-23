"""EndNote tagged-format loader."""

from __future__ import annotations

import re
from typing import Any

from ..exceptions import ParseError
from ..normalization import _records_from_un_normalized_list
from .enw import _ENW_ENTRYTYPE_MAP

# A tag is ``%`` and one letter or digit, followed by whitespace and the value
# or by the end of the line.
_TAG_LINE = re.compile(r"%([A-Z0-9])(?:\s+(.*))?")
_ENL_FIELD_MAP = {
    "T": "title",
    "A": "author",
    "C": "address",
    "D": "year",
    "B": "journal",
    "E": "editor",
    "I": "publisher",
    "K": "keywords",
    "V": "volume",
    "N": "number",
    "P": "pages",
    "R": "doi",
    "X": "abstract",
    "U": "url",
    "8": "date",
}
# EndNote reference types as for ENW, plus ``Inproceedings``, which earlier
# versions of the ENL writer wrote. Unknown types, such as ``Generic``, are misc.
_ENL_ENTRYTYPE_MAP = {**_ENW_ENTRYTYPE_MAP, "Inproceedings": "inproceedings"}


def normalize_without_source(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map EndNote tags and reference types to bibliography fields."""
    for index, record in enumerate(records, start=1):
        raw_type = record.pop("0", "")
        record["ENTRYTYPE"] = _ENL_ENTRYTYPE_MAP.get(raw_type.strip(), "misc")
        if "K" in record:
            values = record["K"] if isinstance(record["K"], list) else [record["K"]]
            record["K"] = [
                keyword.strip()
                for value in values
                for keyword in value.splitlines()
                if keyword.strip()
            ]
        for source, target in _ENL_FIELD_MAP.items():
            if source in record:
                record[target] = record.pop(source)
        record.pop("type", None)
        record.setdefault("ID", str(index).zfill(6))
    return records


def load_enl(
    text: str, *, normalize: bool = True
) -> list[dict[str, Any]] | dict[str, dict[str, Any]]:
    """Load EndNote tagged records, optionally normalizing their field codes.

    Blank lines separate records. A second ``%0`` starts a new record when the
    current record began with ``%0``; otherwise the record boundary is unclear.
    Untagged lines continue the previous value and are joined to it with a
    newline.
    """
    parsed = []
    current: dict[str, Any] = {}
    previous_tag: str | None = None
    start, first_tag = 0, ""
    for number, line in enumerate(text.splitlines() + [""], start=1):
        match = _TAG_LINE.fullmatch(line)
        if match:
            tag, value = match.group(1), match.group(2) or ""
            if tag == "0" and "0" in current:
                if first_tag != "0":
                    raise ParseError(
                        f"ENL line {number} starts a second reference type (%0) in "
                        f"the record that begins on line {start}; separate records "
                        "with a blank line"
                    )
                parsed.append(current)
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
        elif not line.strip():
            if current:
                parsed.append(current)
                current = {}
            previous_tag = None
        elif previous_tag is not None:
            previous = current[previous_tag]
            if isinstance(previous, list):
                previous[-1] = f"{previous[-1]}\n{line}" if previous[-1] else line
            else:
                current[previous_tag] = f"{previous}\n{line}" if previous else line
    if text.strip() and not parsed:
        raise ParseError("No ENL records found")
    if normalize:
        from .. import _normalize_without_source

        return _normalize_without_source(parsed, format_name="enl")
    return _records_from_un_normalized_list(parsed)
