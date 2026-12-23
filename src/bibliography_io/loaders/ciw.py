"""Web of Science field-tagged (CIW) loader."""

from __future__ import annotations

import re
from typing import Any

from ..exceptions import ParseError

# A tag is two characters at the start of a line, followed by whitespace or the
# end of the line. Continuation lines are indented.
_TAG_LINE = re.compile(r"([A-Z][A-Z0-9])(?:\s+(.*))?")
# File name and version header tags, which are not part of any record.
_FILE_TAGS = frozenset({"FN", "VR"})
# End of record and end of file.
_END_TAGS = frozenset({"ER", "EF"})

# Tags whose lines hold one name each.
_NAME_TAGS = frozenset({"AU", "AF", "BA", "BF", "BE", "CA", "GP"})
# Tags whose lines hold one abstract paragraph, address, or cited reference
# each, kept one per line.
_LINE_TAGS = frozenset({"AB", "C1", "CR"})
# Ending pages that mark articles continued on non-consecutive pages.
_CONTINUED_PAGE_MARKERS = frozenset({"+", "&"})
# Abbreviated name tags and the full-name tags they stand in for when missing.
_FULL_NAME_TAGS = {"AU": "AF", "BA": "BF"}

# Web of Science Core Collection tags. The publication type (``PT``), source
# (``SO``), and page range (``BP``, ``EP``) are mapped in
# normalize_without_source().
_CIW_FIELDS = {
    "AF": "author",
    "AU": "author_abbreviated",
    "BF": "book_author",
    "BA": "book_author_abbreviated",
    "CA": "group_author",
    "GP": "book_group_author",
    "BE": "editor",
    "TI": "title",
    "SE": "series",
    "BS": "series_subtitle",
    "LA": "language",
    "DT": "document_type",
    "CT": "conference_title",
    "CY": "conference_date",
    "CL": "conference_location",
    "SP": "conference_sponsors",
    "HO": "conference_host",
    "DE": "keywords",
    "ID": "keywords_plus",
    "AB": "abstract",
    "C1": "author_address",
    "C3": "affiliations",
    "RP": "reprint_address",
    "EM": "email",
    "RI": "researcher_id",
    "OI": "orcid",
    "FU": "funding",
    "FP": "funding_name_preferred",
    "FX": "funding_text",
    "CR": "cited_references",
    "NR": "cited_reference_count",
    "TC": "times_cited",
    "Z9": "times_cited_all_databases",
    "U1": "usage_count_180_days",
    "U2": "usage_count_since_2013",
    "PU": "publisher",
    "PI": "address",
    "PA": "publisher_address",
    "SN": "issn",
    "EI": "eissn",
    "BN": "isbn",
    "J9": "journal_abbreviation",
    "JI": "journal_iso_abbreviation",
    "PD": "publication_date",
    "PY": "year",
    "VL": "volume",
    "IS": "number",
    "SI": "special_issue",
    "PN": "part_number",
    "SU": "supplement",
    "MA": "meeting_abstract",
    "AR": "article_number",
    "PG": "page_count",
    "P2": "chapter_count",
    "DI": "doi",
    "DL": "doi_link",
    "D2": "book_doi",
    "UR": "url",
    "UT": "accession_number",
    "PM": "pmid",
    "EA": "early_access_date",
    "EY": "early_access_year",
    "WC": "wos_categories",
    "WE": "wos_index",
    "SC": "research_areas",
    "GA": "document_delivery_number",
    "OA": "open_access",
    "HP": "esi_hot_paper",
    "HC": "esi_highly_cited_paper",
    "DA": "export_date",
}
# Name lists other than ``author``, which generic normalization joins.
_NAME_FIELDS = (
    "author_abbreviated",
    "book_author",
    "book_author_abbreviated",
    "group_author",
    "book_group_author",
    "editor",
)


def load_ciw(text: str) -> list[dict[str, Any]]:
    """Load Web of Science records, preserving tags and repeated values.

    ``ER``, ``EF``, and blank lines end records; the ``FN`` and ``VR`` file
    header is skipped. Indented lines continue the previous value and are
    joined to it with a newline.
    """
    records: list[dict[str, Any]] = []
    current: dict[str, Any] = {}
    previous_tag: str | None = None
    for line in text.removeprefix("\ufeff").splitlines():
        match = _TAG_LINE.fullmatch(line)
        tag = match.group(1) if match else None
        if not line.strip() or tag in _END_TAGS:
            if current:
                records.append(current)
                current = {}
            previous_tag = None
            continue
        if tag in _FILE_TAGS:
            previous_tag = None
            continue
        if match:
            value = match.group(2) or ""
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
            line = line.strip()
            previous = current[previous_tag]
            if isinstance(previous, list):
                previous[-1] = f"{previous[-1]}\n{line}" if previous[-1] else line
            else:
                current[previous_tag] = f"{previous}\n{line}" if previous else line
    if current:
        records.append(current)
    if text.strip() and not records:
        raise ParseError("No CIW records found")
    return records


def _values(tag: str, value: Any) -> list[str]:
    """Split name lines, keep line items, and join wrapped lines of text."""
    items = value if isinstance(value, list) else [value]
    if tag in _NAME_TAGS:
        return [line.strip() for item in items for line in item.splitlines()]
    if tag in _LINE_TAGS:
        return items
    return [
        " ".join(line.strip() for line in item.splitlines() if line.strip())
        for item in items
    ]


def _entrytype(raw: dict[str, Any]) -> str:
    """Map the publication type (``PT``) and document type (``DT``)."""
    publication_types = _values("PT", raw.get("PT", []))
    publication_type = publication_types[0].strip().upper() if publication_types else ""
    document_types = {
        document_type.strip().lower()
        for value in _values("DT", raw.get("DT", []))
        for document_type in value.split(";")
    }
    if publication_type == "J":
        return "article"
    if publication_type == "C" or "proceedings paper" in document_types:
        return "inproceedings"
    if "book chapter" in document_types:
        return "incollection"
    if "book" in document_types:
        return "book"
    return "misc"


def _pages(raw: dict[str, Any]) -> str:
    """Join beginning and ending pages, writing continued articles as ``BP+``."""
    start = _values("BP", raw["BP"])[0].strip() if "BP" in raw else ""
    end = _values("EP", raw["EP"])[0].strip() if "EP" in raw else ""
    if start and end in _CONTINUED_PAGE_MARKERS:
        return f"{start}+"
    return "--".join(page for page in (start, end) if page)


def normalize_without_source(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map Web of Science tags to readable fields and assign sequential IDs."""
    normalized = []
    for index, raw in enumerate(records, start=1):
        entrytype = _entrytype(raw)
        fields = {
            **_CIW_FIELDS,
            "SO": "journal" if entrytype == "article" else "booktitle",
        }
        record: dict[str, Any] = {"ID": str(index).zfill(6), "ENTRYTYPE": entrytype}
        for tag, value in raw.items():
            if tag == "PT" or (tag == "EP" and "BP" in raw):
                continue
            if tag in {"BP", "EP"}:
                record["pages"] = _pages(raw)
                continue
            values = _values(tag, value)
            record.setdefault(fields.get(tag, tag), []).extend(values)
            full_name_tag = _FULL_NAME_TAGS.get(tag)
            if full_name_tag is not None and full_name_tag not in raw:
                record.setdefault(fields[full_name_tag], []).extend(values)
        for field in _NAME_FIELDS:
            names = [name for name in record.get(field, []) if name.strip()]
            if names:
                record[field] = " and ".join(dict.fromkeys(names))
        normalized.append(record)
    return normalized
