"""Zotero RDF bibliography loader."""

from __future__ import annotations

import re
import warnings
import xml.etree.ElementTree as ET
from typing import Any

from ..exceptions import ParseError
from .xml import _add, _add_names, _convert, _local_name, _person_name
from .xml import _Path, _RecordReader, _years

_RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
_ITEM_TYPE = "{http://www.zotero.org/namespaces/export#}itemType"
# Zotero item types that are not bibliographic records.
_CHILD_ITEM_TYPES = frozenset({"attachment", "note"})

_ENTRYTYPES = {
    "journalArticle": "article",
    "magazineArticle": "article",
    "newspaperArticle": "article",
    "book": "book",
    "bookSection": "incollection",
    "encyclopediaArticle": "incollection",
    "dictionaryEntry": "incollection",
    "conferencePaper": "inproceedings",
    "thesis": "phdthesis",
    "report": "techreport",
    "manuscript": "unpublished",
    "computerProgram": "software",
    "dataset": "dataset",
}
# Nodes an item is part of that are not its container.
_NON_CONTAINER_NODES = frozenset({"Series", "Part"})
_IDENTIFIER = re.compile(r"(DOI|ISBN|ISSN)\s+(.+)")
_IDENTIFIER_FIELDS = {"DOI": "doi", "ISBN": "isbn", "ISSN": "issn"}
# Plain-text item values mapped to fields other than their snake_case name.
_TEXT_FIELDS = {
    "dateSubmitted": "access_date",
    "description": "extra",
    "coverage": "archive_location",
}


def _item_type(node: ET.Element) -> str | None:
    """Return the Zotero item type of a node, or None if it has none."""
    item_type = node.findtext(_ITEM_TYPE)
    return item_type.strip() if item_type is not None else None


def _resolve(
    value: Any, resources: dict[str, dict[str, Any]], expanding: frozenset[str]
) -> Any:
    """Replace references to non-record nodes with the nodes, as if nested."""
    if isinstance(value, list):
        return [_resolve(item, resources, expanding) for item in value]
    if not isinstance(value, dict):
        return value
    uri = value.get("@resource")
    if len(value) == 1 and uri in resources and uri not in expanding:
        return _resolve(resources[uri], resources, expanding | {uri})
    return {key: _resolve(item, resources, expanding) for key, item in value.items()}


def load_rdf(text: str) -> list[dict[str, Any]]:
    """Load Zotero RDF items as parser-level mappings.

    Top-level nodes with a Zotero item type other than attachment or note are
    records. References to other top-level nodes that are not records, such as
    journals, attachments, and notes, are replaced by those nodes.
    """
    if not text.strip():
        return []
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ParseError(f"Could not parse RDF input: {exc}") from exc
    if root.tag != f"{_RDF}RDF":
        raise ParseError(
            f"Unsupported RDF root element {_local_name(root.tag)!r}; expected "
            "Zotero RDF ('rdf:RDF')"
        )
    nodes = list(root)
    item_types = [_item_type(node) for node in nodes]
    if nodes and all(item_type is None for item_type in item_types):
        raise ParseError("No Zotero RDF items found")
    record_nodes = []
    resources: dict[str, dict[str, Any]] = {}
    for node, item_type in zip(nodes, item_types):
        about = node.get(f"{_RDF}about")
        if item_type is not None and item_type not in _CHILD_ITEM_TYPES:
            record_nodes.append(node)
        elif about:
            resources.setdefault(
                about, {_local_name(node.tag): _convert(node, frozenset())}
            )
    return [
        _resolve(_convert(node, frozenset()), resources, frozenset())
        for node in record_nodes
    ]


def _literals(reader: _RecordReader, *path: str, base: _Path = ()) -> list[str]:
    """Return the plain-text values at ``path``, marking only those as used."""
    found = [
        (value_path, value)
        for value_path, value in reader.find(*path, base=base)
        if isinstance(value, str)
    ]
    reader.used.update(value_path for value_path, _ in found)
    return [value for _, value in found if value.strip()]


def _part_nodes(reader: _RecordReader, base: _Path) -> list[tuple[str, _Path]]:
    """Return the name and path of each node that ``base`` is part of."""
    return [
        (name, (*path, name))
        for path, value in reader.find("isPartOf", base=base)
        if isinstance(value, dict)
        for name in value
        if not name.startswith("@")
    ]


def _snake_case(name: str) -> str:
    """Return a Zotero field name such as ``shortTitle`` as ``short_title``."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _creator_field(name: str) -> str:
    """Return the field for a creator list such as ``seriesEditors``."""
    return _snake_case(name.removesuffix("s"))


def _normalize_item(reader: _RecordReader) -> dict[str, Any]:
    """Map a Zotero RDF item to bibliography fields."""
    raw = reader.record
    item_types = reader.texts("itemType")
    entrytype = _ENTRYTYPES.get(item_types[0] if item_types else "", "misc")
    reader.take("@about")
    record: dict[str, Any] = {"ENTRYTYPE": entrytype}

    parts = _part_nodes(reader, ())
    for section in [path for name, path in parts if name == "Part"]:
        parts += _part_nodes(reader, section)
    containers = [path for name, path in parts if name not in _NON_CONTAINER_NODES]
    container = containers[0] if containers else None
    scopes: list[_Path] = [()]
    if container is not None:
        parts += _part_nodes(reader, container)
        scopes.append(container)
    for _, path in parts:
        reader.take("@about", base=path)

    titles = reader.texts("title")
    _add(record, "title", titles[:1])
    for key in raw:
        creators = reader.find(key, "Seq", "li", "Person")
        if not creators:
            continue
        names = []
        for path, _ in creators:
            name = _person_name(
                reader.texts("surname", base=path),
                reader.texts("givenName", base=path)
                + reader.texts("givenname", base=path),
            )
            if name is not None:
                names.append(name)
        if key == "authors":
            _add(record, "author", names)
        else:
            _add_names(record, _creator_field(key), names)

    container_titles = (
        reader.texts("title", base=container) if container is not None else []
    )
    _add(
        record,
        "journal" if entrytype == "article" else "booktitle",
        container_titles or titles[1:],
    )
    for scope in scopes:
        _add(record, "journal_abbreviation", reader.texts("alternative", base=scope))
    for field in ("volume", "number"):
        for scope in scopes:
            _add(record, field, reader.texts(field, base=scope))
    for scope in scopes:
        for identifier in _literals(reader, "identifier", base=scope):
            match = _IDENTIFIER.fullmatch(identifier.strip())
            if match:
                _add(record, _IDENTIFIER_FIELDS[match.group(1)], [match.group(2)])
            else:
                _add(record, "accession_number", [identifier])
        _add(record, "url", reader.texts("identifier", "URI", "value", base=scope))

    dates = reader.texts("date")
    _add(record, "year", _years(dates)[:1])
    _add(record, "date", dates)
    _add(
        record,
        "keywords",
        _literals(reader, "subject") + reader.texts("subject", "AutomaticTag", "value"),
    )
    _add(record, "call_number", reader.texts("subject", "LCC", "value"))

    publisher_field = {"techreport": "institution", "phdthesis": "school"}.get(
        entrytype, "publisher"
    )
    _add(record, publisher_field, reader.texts("publisher", "Organization", "name"))
    _add(
        record,
        "address",
        reader.texts("publisher", "Organization", "adr", "Address", "locality"),
    )
    for name, path in parts:
        if name == "Series":
            _add(record, "series", reader.texts("title", base=path))
            _add(record, "series_title", reader.texts("alternative", base=path))
            _add(record, "series_text", reader.texts("description", base=path))
            _add(record, "series_number", reader.texts("identifier", base=path))
        elif name == "Part":
            _add(record, "section", reader.texts("title", base=path))
    _add(
        record,
        "conference_name",
        reader.texts("presentedAt", "Conference", "title"),
    )

    used_keys = {path[0] for path in reader.used}
    for key in raw:
        if key in used_keys or key.startswith("@"):
            continue
        if all(isinstance(value, str) for _, value in reader.find(key)):
            field = _TEXT_FIELDS.get(key, _snake_case(key))
            _add(record, field, reader.texts(key))
    return record


def normalize_without_source(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map Zotero RDF items to bibliography fields with sequential IDs.

    Data without a field mapping, such as attachments, notes, and related
    items, is dropped and reported in one warning.
    """
    normalized = []
    dropped: dict[str, None] = {}
    for index, raw in enumerate(records, start=1):
        reader = _RecordReader(raw)
        normalized.append({"ID": str(index).zfill(6), **_normalize_item(reader)})
        dropped.update(dict.fromkeys(reader.unused_paths()))
    if dropped:
        warnings.warn(
            "Dropped Zotero RDF data without a normalized field mapping: "
            f"{', '.join(dropped)}. Use load_raw() to access it.",
            UserWarning,
            stacklevel=2,
        )
    return normalized
