"""EndNote XML, PubMed XML, and MODS bibliography loader."""

from __future__ import annotations

import re
import warnings
import xml.etree.ElementTree as ET
from typing import Any

from ..exceptions import ParseError
from .enw import _ENW_ENTRYTYPE_MAP

# Presentation markup that is flattened into the text of its parent element.
_ENDNOTE_INLINE_TAGS = frozenset({"style"})
_PUBMED_INLINE_TAGS = frozenset({"b", "i", "u", "sup", "sub"})
_PUBMED_RECORD_TAGS = frozenset({"PubmedArticle", "PubmedBookArticle"})
_SCRIPT_TAGS = frozenset({"sup", "sub"})

_ENDNOTE_KEYS = frozenset({"ref-type", "rec-number", "titles", "contributors"})
_MODS_GENRE_TYPES = {
    "article": "article",
    "journalarticle": "article",
    "magazinearticle": "article",
    "newspaperarticle": "article",
    "book": "book",
    "bookchapter": "incollection",
    "booksection": "incollection",
    "chapter": "incollection",
    "conferencepaper": "inproceedings",
    "conferencepublication": "inproceedings",
    "report": "techreport",
    "technicalreport": "techreport",
    "thesis": "phdthesis",
    "software": "software",
    "computerprogram": "software",
    "dataset": "dataset",
}
_MODS_SERIAL_GENRES = frozenset(
    {"academicjournal", "journal", "magazine", "newspaper", "periodical"}
)
_MODS_AUTHOR_ROLES = frozenset({"author", "aut", "creator", "cre"})
_MODS_EDITOR_ROLES = frozenset({"editor", "edt"})

_Path = tuple[Any, ...]


def _local_name(tag: str) -> str:
    """Return a tag or attribute name without its namespace URI."""
    return tag.rsplit("}", 1)[-1]


def _script_tag(element: ET.Element) -> str | None:
    """Return ``sup`` or ``sub`` when an inline element marks a script run."""
    name = _local_name(element.tag)
    if name == "style":
        face = element.get("face", "")
        if "superscript" in face:
            return "sup"
        if "subscript" in face:
            return "sub"
        return None
    return name if name in _SCRIPT_TAGS else None


def _inline_element(element: ET.Element) -> str:
    """Return an inline element as text, keeping sup/sub runs as markup."""
    content = _inline_content(element)
    tag = _script_tag(element)
    return f"<{tag}>{content}</{tag}>" if tag else content


def _inline_content(element: ET.Element) -> str:
    """Return an element's text with inline children rendered as text."""
    return (element.text or "") + "".join(
        _inline_element(child) + (child.tail or "") for child in element
    )


def _has_mixed_content(element: ET.Element) -> bool:
    """Return whether non-whitespace text appears alongside child elements."""
    return bool((element.text or "").strip()) or any(
        (child.tail or "").strip() for child in element
    )


def _convert(element: ET.Element, inline_tags: frozenset[str]) -> Any:
    """Convert an element to a string or a mapping of attributes and children."""
    attributes = {
        f"@{_local_name(key)}": value for key, value in element.attrib.items()
    }
    children = list(element)
    if children and _has_mixed_content(element):
        text = _inline_content(element)
    elif children and all(_local_name(child.tag) in inline_tags for child in children):
        text = "".join(_inline_element(child) for child in children)
    elif children:
        content: dict[str, Any] = dict(attributes)
        for child in children:
            key = _local_name(child.tag)
            value = _convert(child, inline_tags)
            if key in content:
                previous = content[key]
                content[key] = (
                    [*previous, value]
                    if isinstance(previous, list)
                    else [previous, value]
                )
            else:
                content[key] = value
        return content
    else:
        text = element.text if (element.text or "").strip() else ""
    if not attributes:
        return text
    return {**attributes, "#text": text} if text else attributes


def _record_elements(root: ET.Element) -> tuple[list[ET.Element], frozenset[str]]:
    """Detect the XML flavor from the root and return its record elements."""
    root_name = _local_name(root.tag)
    if root_name == "xml":
        records = [
            record
            for container in root
            if _local_name(container.tag) == "records"
            for record in container
            if _local_name(record.tag) == "record"
        ]
        return records, _ENDNOTE_INLINE_TAGS
    if root_name == "PubmedArticleSet":
        records = [
            child for child in root if _local_name(child.tag) in _PUBMED_RECORD_TAGS
        ]
        return records, _PUBMED_INLINE_TAGS
    if root_name == "modsCollection":
        records = [child for child in root if _local_name(child.tag) == "mods"]
        return records, frozenset()
    if root_name == "mods":
        return [root], frozenset()
    raise ParseError(
        f"Unsupported XML root element {root_name!r}; expected EndNote XML "
        "('xml'), PubMed XML ('PubmedArticleSet'), or MODS ('modsCollection' "
        "or 'mods')"
    )


def load_xml(text: str) -> list[dict[str, Any]]:
    """Load EndNote XML, PubMed XML, or MODS records as parser-level mappings."""
    if not text.strip():
        return []
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ParseError(f"Could not parse XML input: {exc}") from exc
    elements, inline_tags = _record_elements(root)
    records = []
    for element in elements:
        record = _convert(element, inline_tags)
        if isinstance(record, str):
            record = {"#text": record} if record else {}
        records.append(record)
    return records


class _RecordReader:
    """Read values from a raw XML record while tracking which data was used."""

    def __init__(self, record: dict[str, Any]) -> None:
        self.record = record
        self.used: set[_Path] = set()

    def find(
        self,
        *path: str,
        base: _Path = (),
        attribute: str | None = None,
        values: tuple[str | None, ...] = (),
    ) -> list[tuple[_Path, Any]]:
        """Return ``(path, value)`` pairs at ``path`` below ``base``.

        Lists are descended at every level. With ``attribute``, only values
        whose attribute is in ``values`` are returned (``None`` matches an
        absent attribute), and the matched attribute is marked as used.
        """
        node: Any = self.record
        for key in base:
            if isinstance(node, dict) and key in node:
                node = node[key]
            elif isinstance(node, list) and isinstance(key, int):
                node = node[key]
            else:
                return []
        found: list[tuple[_Path, Any]] = []

        def visit(value: Any, value_path: _Path, remaining: tuple[str, ...]) -> None:
            if isinstance(value, list):
                for index, item in enumerate(value):
                    visit(item, (*value_path, index), remaining)
            elif remaining:
                if isinstance(value, dict) and remaining[0] in value:
                    visit(
                        value[remaining[0]],
                        (*value_path, remaining[0]),
                        remaining[1:],
                    )
            elif attribute is None:
                found.append((value_path, value))
            else:
                key = f"@{attribute}"
                actual = value.get(key) if isinstance(value, dict) else None
                if actual in values:
                    if actual is not None:
                        self.used.add((*value_path, key))
                    found.append((value_path, value))

        visit(node, tuple(base), path)
        return found

    def take(
        self,
        *path: str,
        base: _Path = (),
        attribute: str | None = None,
        values: tuple[str | None, ...] = (),
    ) -> list[Any]:
        """Return the values at ``path`` and mark them, with attributes, as used."""
        found = self.find(*path, base=base, attribute=attribute, values=values)
        self.used.update(value_path for value_path, _ in found)
        return [value for _, value in found]

    def texts(
        self,
        *path: str,
        base: _Path = (),
        attribute: str | None = None,
        values: tuple[str | None, ...] = (),
    ) -> list[str]:
        """Return the non-empty element texts at ``path`` and mark them as used."""
        texts = []
        for value in self.take(*path, base=base, attribute=attribute, values=values):
            text = _text(value)
            if text is not None:
                texts.append(text)
        return texts

    def unused_paths(self) -> list[str]:
        """Return the paths of data that was not used, without list indexes."""
        touched = {
            used_path[:length]
            for used_path in self.used
            for length in range(len(used_path) + 1)
        }
        unused: list[str] = []

        def visit(value: Any, value_path: _Path) -> None:
            if value_path in self.used or value in ("", {}, []):
                return
            if value_path not in touched:
                unused.append(
                    "/".join(
                        key
                        for key in value_path
                        if isinstance(key, str) and key != "#text"
                    )
                )
            elif isinstance(value, dict):
                for key, item in value.items():
                    visit(item, (*value_path, key))
            elif isinstance(value, list):
                for index, item in enumerate(value):
                    visit(item, (*value_path, index))

        for key, value in self.record.items():
            visit(value, (key,))
        return unused


def _text(value: Any) -> str | None:
    """Return the non-empty text of a raw element value."""
    if isinstance(value, dict):
        value = value.get("#text")
    if isinstance(value, str) and value.strip():
        return value
    return None


def _attribute(value: Any, name: str) -> str | None:
    """Return an attribute of a raw element value."""
    return value.get(f"@{name}") if isinstance(value, dict) else None


def _years(texts: list[str]) -> list[str]:
    """Return the four-digit year in each date text, or the text itself."""
    years = []
    for text in texts:
        match = re.search(r"(?<!\d)(\d{4})(?!\d)", text)
        years.append(match.group(1) if match else text)
    return years


def _person_name(family: list[str], given: list[str]) -> str | None:
    """Return a ``Family, Given`` name from its parts."""
    family_name = " ".join(family)
    given_name = " ".join(given)
    if family_name and given_name:
        return f"{family_name}, {given_name}"
    return family_name or given_name or None


def _add(record: dict[str, Any], field: str, values: list[str]) -> None:
    """Append values to a normalized field, skipping empty value lists."""
    if values:
        record.setdefault(field, []).extend(values)


def _add_names(record: dict[str, Any], field: str, names: list[str]) -> None:
    """Add a name list as one ``and``-separated value."""
    if names:
        record[field] = " and ".join(dict.fromkeys(names))


def _normalize_endnote(reader: _RecordReader) -> dict[str, Any]:
    """Map an EndNote XML record to bibliography fields."""
    type_names = [_attribute(value, "name") for value in reader.take("ref-type")]
    entrytype = _ENW_ENTRYTYPE_MAP.get(type_names[0] if type_names else None, "misc")
    record: dict[str, Any] = {"ENTRYTYPE": entrytype}
    container = {"article": "journal", "book": "series"}.get(entrytype, "booktitle")
    _add(record, "title", reader.texts("titles", "title"))
    _add(record, "author", reader.texts("contributors", "authors", "author"))
    _add_names(
        record, "editor", reader.texts("contributors", "secondary-authors", "author")
    )
    _add(
        record,
        container,
        reader.texts("periodical", "full-title")
        + reader.texts("titles", "secondary-title"),
    )
    _add(record, "year", _years(reader.texts("dates", "year")))
    _add(record, "date", reader.texts("dates", "pub-dates", "date"))
    for field in ("volume", "number", "pages", "edition", "publisher"):
        _add(record, field, reader.texts(field))
    _add(record, "address", reader.texts("pub-location"))
    _add(record, "issn" if entrytype == "article" else "isbn", reader.texts("isbn"))
    _add(record, "doi", reader.texts("electronic-resource-num"))
    _add(record, "url", reader.texts("urls", "related-urls", "url"))
    _add(record, "abstract", reader.texts("abstract"))
    _add(record, "keywords", reader.texts("keywords", "keyword"))
    _add(record, "language", reader.texts("language"))
    return record


def _pubmed_names(reader: _RecordReader, base: _Path, *, editors: bool) -> list[str]:
    """Return author or editor names from PubMed author lists below ``base``."""
    types = ("editors",) if editors else (None, "authors")
    names = []
    for list_path, _ in reader.find(
        "AuthorList", base=base, attribute="Type", values=types
    ):
        for author_path, _ in reader.find("Author", base=list_path):
            names.extend(reader.texts("CollectiveName", base=author_path))
            fore_names = reader.texts("ForeName", base=author_path)
            initials = reader.texts("Initials", base=author_path)
            name = _person_name(
                reader.texts("LastName", base=author_path), fore_names or initials
            )
            if name is not None:
                names.append(name)
    return names


def _pubmed_abstract(reader: _RecordReader, base: _Path) -> list[str]:
    """Return abstract sections joined as ``LABEL: text`` paragraphs."""
    sections = []
    for value in reader.take("Abstract", "AbstractText", base=base):
        text = _text(value)
        if text is None:
            continue
        label = _attribute(value, "Label")
        sections.append(f"{label}: {text}" if label else text)
    return [" ".join(sections)] if sections else []


def _pubmed_dois(reader: _RecordReader, *paths: _Path) -> list[str]:
    """Return DOI article identifiers from the given ArticleIdList paths."""
    return [
        doi
        for path in paths
        for doi in reader.texts(
            *path, "ArticleIdList", "ArticleId", attribute="IdType", values=("doi",)
        )
    ]


def _pubmed_years(reader: _RecordReader, base: _Path) -> list[str]:
    """Return the publication year of a PubMed PubDate element."""
    return _years(
        reader.texts("PubDate", "Year", base=base)
        + reader.texts("PubDate", "MedlineDate", base=base)
    )


def _normalize_pubmed_article(reader: _RecordReader) -> dict[str, Any]:
    """Map a PubmedArticle record to bibliography fields."""
    citation = ("MedlineCitation",)
    article = (*citation, "Article")
    journal = (*article, "Journal")
    pagination = (*article, "Pagination")
    record: dict[str, Any] = {"ENTRYTYPE": "article"}
    _add(record, "pmid", reader.texts("PMID", base=citation))
    _add(record, "title", reader.texts("ArticleTitle", base=article))
    _add(record, "author", _pubmed_names(reader, article, editors=False))
    _add(record, "journal", reader.texts("Title", base=journal))
    _add(record, "issn", reader.texts("ISSN", base=journal))
    _add(record, "volume", reader.texts("JournalIssue", "Volume", base=journal))
    _add(record, "number", reader.texts("JournalIssue", "Issue", base=journal))
    _add(record, "year", _pubmed_years(reader, (*journal, "JournalIssue")))
    medline_pages = reader.texts("MedlinePgn", base=pagination)
    start_pages = reader.texts("StartPage", base=pagination)
    end_pages = reader.texts("EndPage", base=pagination)
    if medline_pages:
        _add(record, "pages", medline_pages)
    elif start_pages:
        _add(record, "pages", ["--".join([start_pages[0], *end_pages[:1]])])
    _add(
        record,
        "doi",
        _pubmed_dois(reader, ("PubmedData",))
        + reader.texts(
            "ELocationID", base=article, attribute="EIdType", values=("doi",)
        ),
    )
    _add(record, "abstract", _pubmed_abstract(reader, article))
    _add(record, "keywords", reader.texts("KeywordList", "Keyword", base=citation))
    _add(record, "language", reader.texts("Language", base=article))
    return record


def _normalize_pubmed_book(reader: _RecordReader) -> dict[str, Any]:
    """Map a PubmedBookArticle record to bibliography fields."""
    document = ("BookDocument",)
    book = (*document, "Book")
    chapter_titles = reader.texts("ArticleTitle", base=document)
    book_titles = reader.texts("BookTitle", base=book)
    authors = _pubmed_names(reader, document, editors=False)
    if not chapter_titles:
        authors += _pubmed_names(reader, book, editors=False)
    record: dict[str, Any] = {"ENTRYTYPE": "incollection" if chapter_titles else "book"}
    _add(record, "pmid", reader.texts("PMID", base=document))
    _add(record, "title", chapter_titles or book_titles)
    if chapter_titles:
        _add(record, "booktitle", book_titles)
    _add(record, "author", authors)
    _add_names(
        record,
        "editor",
        _pubmed_names(reader, document, editors=True)
        + _pubmed_names(reader, book, editors=True),
    )
    _add(record, "year", _pubmed_years(reader, book))
    _add(record, "publisher", reader.texts("Publisher", "PublisherName", base=book))
    _add(record, "address", reader.texts("Publisher", "PublisherLocation", base=book))
    _add(record, "isbn", reader.texts("Isbn", base=book))
    _add(record, "doi", _pubmed_dois(reader, ("PubmedBookData",), document))
    _add(record, "abstract", _pubmed_abstract(reader, document))
    _add(record, "keywords", reader.texts("KeywordList", "Keyword", base=document))
    _add(record, "language", reader.texts("Language", base=document))
    return record


def _genre_key(text: str) -> str:
    """Return a MODS genre value for case- and space-insensitive matching."""
    return re.sub(r"\s+", "", text.lower())


def _mods_entrytype(reader: _RecordReader, hosts: list[_Path]) -> str:
    """Infer the entry type from MODS genres and host items."""
    genres = [_genre_key(text) for text in reader.texts("genre")]
    host_genres = {
        _genre_key(text) for host in hosts for text in reader.texts("genre", base=host)
    }
    host_issuance = {
        text.strip().lower()
        for host in hosts
        for text in reader.texts("originInfo", "issuance", base=host)
    }
    for genre in genres:
        if genre in _MODS_GENRE_TYPES:
            return _MODS_GENRE_TYPES[genre]
    if "conferencepublication" in host_genres:
        return "inproceedings"
    if host_genres & _MODS_SERIAL_GENRES or host_issuance & {"continuing", "serial"}:
        return "article"
    if "book" in host_genres or host_issuance & {
        "monographic",
        "single unit",
        "multipart monograph",
    }:
        return "incollection"
    return "misc"


def _mods_titles(reader: _RecordReader, base: _Path) -> list[str]:
    """Return titles from untyped MODS titleInfo elements below ``base``."""
    titles = []
    for path, _ in reader.find(
        "titleInfo", base=base, attribute="type", values=(None,)
    ):
        non_sort = "".join(reader.texts("nonSort", base=path))
        title = " ".join(reader.texts("title", base=path))
        subtitle = " ".join(reader.texts("subTitle", base=path))
        if non_sort and title:
            title = (
                non_sort + title
                if non_sort.endswith((" ", "'", "\u2019"))
                else f"{non_sort} {title}"
            )
        if subtitle:
            title = f"{title}: {subtitle}" if title else subtitle
        if title:
            titles.append(title)
    return titles


def _mods_people(
    reader: _RecordReader, base: _Path, *, include_authors: bool = True
) -> tuple[list[str], list[str]]:
    """Return author and editor names from MODS name elements below ``base``."""
    authors: list[str] = []
    editors: list[str] = []
    for path, _ in reader.find("name", base=base):
        roles = {
            (_text(value) or "").strip().lower()
            for _, value in reader.find("role", "roleTerm", base=path)
        } - {""}
        if include_authors and (not roles or roles & _MODS_AUTHOR_ROLES):
            target = authors
        elif roles & _MODS_EDITOR_ROLES:
            target = editors
        else:
            continue
        reader.take("role", base=path)
        name = _person_name(
            reader.texts("namePart", base=path, attribute="type", values=("family",)),
            reader.texts("namePart", base=path, attribute="type", values=("given",)),
        ) or " ".join(
            reader.texts("namePart", base=path, attribute="type", values=(None,))
        )
        if name:
            target.append(name)
    return authors, editors


def _mods_pages(reader: _RecordReader, host: _Path) -> list[str]:
    """Return page ranges from a MODS host item's extent elements."""
    pages = []
    for path, _ in reader.find(
        "part",
        "extent",
        base=host,
        attribute="unit",
        values=("pages", "page", "pp", None),
    ):
        listed = reader.texts("list", base=path)
        start = reader.texts("start", base=path)
        end = reader.texts("end", base=path)
        if listed:
            pages.extend(listed)
        elif start:
            pages.append("--".join([start[0], *end[:1]]))
    return pages


def _normalize_mods(reader: _RecordReader) -> dict[str, Any]:
    """Map a MODS record to bibliography fields."""
    hosts = [
        path
        for path, _ in reader.find("relatedItem", attribute="type", values=("host",))
    ]
    entrytype = _mods_entrytype(reader, hosts)
    scopes: list[_Path] = [(), *hosts]
    record: dict[str, Any] = {"ENTRYTYPE": entrytype}
    _add(record, "title", _mods_titles(reader, ()))
    authors, editors = _mods_people(reader, ())
    for host in hosts:
        editors += _mods_people(reader, host, include_authors=False)[1]
    _add(record, "author", authors)
    _add_names(record, "editor", editors)
    _add(
        record,
        "journal" if entrytype == "article" else "booktitle",
        [title for host in hosts for title in _mods_titles(reader, host)],
    )
    for host in hosts:
        for path, _ in reader.find(
            "part", "detail", base=host, attribute="type", values=("volume",)
        ):
            _add(record, "volume", reader.texts("number", base=path))
        for path, _ in reader.find(
            "part", "detail", base=host, attribute="type", values=("issue", "number")
        ):
            _add(record, "number", reader.texts("number", base=path))
        _add(record, "pages", _mods_pages(reader, host))
    dates = reader.texts("originInfo", "dateIssued")
    for host in hosts:
        dates += reader.texts("part", "date", base=host)
        dates += reader.texts("originInfo", "dateIssued", base=host)
    _add(record, "year", _years(dates)[:1])
    for scope in scopes:
        _add(record, "publisher", reader.texts("originInfo", "publisher", base=scope))
        _add(
            record,
            "address",
            reader.texts(
                "originInfo",
                "place",
                "placeTerm",
                base=scope,
                attribute="type",
                values=("text", None),
            ),
        )
    _add(record, "edition", reader.texts("originInfo", "edition"))
    for field in ("doi", "isbn", "issn"):
        for scope in scopes:
            _add(
                record,
                field,
                reader.texts(
                    "identifier", base=scope, attribute="type", values=(field,)
                ),
            )
    _add(record, "url", reader.texts("location", "url"))
    _add(record, "abstract", reader.texts("abstract"))
    _add(record, "keywords", reader.texts("subject", "topic"))
    _add(record, "language", reader.texts("language", "languageTerm"))
    for path, _ in reader.find("relatedItem", attribute="type", values=("series",)):
        _add(record, "series", _mods_titles(reader, path))
    return record


def normalize_without_source(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map raw XML records to bibliography fields with sequential IDs.

    Data without a field mapping is dropped and reported in one warning.
    """
    normalized = []
    dropped: dict[str, None] = {}
    for index, raw in enumerate(records, start=1):
        reader = _RecordReader(raw)
        if "MedlineCitation" in raw:
            record = _normalize_pubmed_article(reader)
        elif "BookDocument" in raw:
            record = _normalize_pubmed_book(reader)
        elif _ENDNOTE_KEYS & raw.keys():
            record = _normalize_endnote(reader)
        else:
            record = _normalize_mods(reader)
        normalized.append({"ID": str(index).zfill(6), **record})
        dropped.update(dict.fromkeys(reader.unused_paths()))
    if dropped:
        warnings.warn(
            "Dropped XML data without a normalized field mapping: "
            f"{', '.join(dropped)}. Use load_raw() to access it.",
            UserWarning,
            stacklevel=2,
        )
    return normalized
