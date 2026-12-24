# Changelog

Notable changes to bibliography-io are documented here.

## Unreleased

### Added

- Add loading of EndNote XML, PubMed XML, and MODS (``format="xml"``,
  ``.xml`` suffix). The XML variant is detected from the root element.
  ``load_raw()`` and ``loads_raw()`` return the complete record structure,
  keeping superscripts and subscripts as ``<sup>``/``<sub>`` markup.
  ``load()`` and ``loads()`` map each variant to bibliography fields with
  sequential IDs; data without a mapping is dropped and listed in a
  ``UserWarning``.
- Add loading of EndNote import files (``format="enw"``, ``.enw`` suffix).
  Raw loading keeps every tag, including punctuation tags such as ``%@``, and
  joins untagged continuation lines to the previous value with a newline. A
  second ``%0`` starts a new record when the record began with ``%0``;
  otherwise ``ParseError`` names the line and asks for a blank line between
  records. ``load()`` and ``loads()`` map all documented EndNote tags to
  readable fields with sequential IDs and map ``Conference Paper``,
  ``Conference Proceeding``, and ``Conference Proceedings`` to
  ``inproceedings``. EndNote XML uses the same reference-type mapping.
- Add loading of Web of Science field-tagged exports (``format="ciw"``,
  ``.ciw`` suffix; pass ``format="ciw"`` for plain-text ``.txt`` exports).
  Raw loading keeps every record tag and joins indented continuation lines to
  the previous value with a newline. ``load()`` and ``loads()`` map the
  publication and document types to ``ENTRYTYPE`` and all Web of Science Core
  Collection tags to readable fields with sequential IDs; ``UT`` maps to
  ``accession_number``.
- Add loading of Zotero RDF exports (``format="rdf"``, ``.rdf`` suffix). Raw
  loading returns each Zotero item except attachments and notes, with
  references to journals, attachments, and notes replaced by those nodes.
  ``load()`` and ``loads()`` map item types to ``ENTRYTYPE`` and item fields
  to bibliography fields with sequential IDs; Zotero's Extra field maps to
  ``extra``. Attachments, notes, and related items are dropped and listed in
  a ``UserWarning``.
- Add loading of tab-separated values (``format="tsv"``, ``.tsv`` suffix).
  Rows are read like CSV with tab separators, including quoted cells, and
  ``load()`` and ``loads()`` apply the CSV field aliases and normalization.
- Add loading of Citation File Format files (``format="cff"``, ``.cff``
  suffix, such as ``CITATION.cff``), which requires the new optional ``cff``
  extra (PyYAML). Raw loading returns the file as one record with values kept
  as written. ``load()`` and ``loads()`` map the described software or dataset
  to one record with ``ENTRYTYPE`` ``software`` or ``dataset``. Author details
  other than names, further identifiers, the preferred citation, and
  references are dropped and listed in a ``UserWarning``.
- Expose ``resolve_crossref()`` in the public API. It resolves BibTeX
  ``crossref`` fields in ID-keyed records in place: records inherit the
  missing fields of the record they reference, and referenced records are
  removed.

### Changed

- ``load()`` and ``loads()`` assign sequential IDs (``000001``, ``000002``,
  ...) to NBIB and EndNote tagged-text (``.txt``) records instead of raising
  ``MissingRecordIDError``.
- ENL and Markdown records receive zero-padded IDs (``000001``, ``000002``,
  ...) instead of ``1``, ``2``, ..., matching RIS, CSV, Excel, and XML. Code
  that looks up these records by ID must use the new IDs.
- ``load()`` and ``loads()`` map the RIS types ``COMP`` and ``DATA`` and the
  ENL reference types ``Computer Program`` and ``Dataset`` to ``ENTRYTYPE``
  ``software`` and ``dataset`` instead of ``misc``. The RIS and ENL writers
  write these entry types as ``COMP``/``DATA`` and
  ``Computer Program``/``Dataset`` instead of ``GEN``/``Generic``.
- ``load()`` and ``loads()`` map ENL reference types like ENW, so types such
  as ``Conference Paper``, ``Electronic Article``, ``Edited Book``, and
  ``Unpublished Work`` no longer become ``misc``. In ENL,
  ``Conference Proceedings`` and ``Conference Proceeding`` map to
  ``inproceedings`` instead of ``proceedings``; ``Inproceedings`` still maps
  to ``inproceedings``.
- The ENL writer writes ``inproceedings`` as ``Conference Paper`` and
  ``proceedings`` as ``Conference Proceeding``, EndNote's reference types,
  instead of ``Inproceedings`` and ``Conference Proceedings``. Written
  ``proceedings`` records load as ``inproceedings``.
- ``load()`` and ``loads()`` keep RIS dates that hold more than the year in a
  ``date`` field: the first of ``DA``, ``Y1``, and ``PY`` with more than the
  year, such as ``4-8 Aug. 2020``. ``year`` remains the four-digit year of the
  first of ``PY``, ``Y1``, and ``DA``. A ``UserWarning`` names the record when
  these tags hold different years or dates.
- ``load()`` and ``loads()`` map the RIS tag ``JA`` to
  ``journal_abbreviation`` instead of using it as a fallback for ``journal``,
  and treat ``VO`` as an alternative to ``VL`` for ``volume``: ``VL`` takes
  precedence, and a ``UserWarning`` names the record when the values differ.
- ``load()`` and ``loads()`` reduce the NBIB ``DP`` tag to its four-digit
  ``year`` and keep a fuller value, such as ``2018 Jul``, in ``date``.
- ENL records without a reference type (``%0``) have ``ENTRYTYPE`` ``misc``
  instead of ``article`` or ``inproceedings``, matching ENW. ``load_raw()``
  and ``loads_raw()`` no longer add ``ENTRYTYPE`` to ENL records.
- ``load_raw()`` and ``loads_raw()`` no longer add ``ENTRYTYPE`` to NBIB
  records; ``load()`` and ``loads()`` still assign ``article``.
- ``load_primary()`` and ``loads_primary()`` parse BibTeX strictly. Unclosed
  entries or values, duplicate fields, ``@string`` macros, ``#``
  concatenation, and text outside entries other than ``%`` comment lines,
  ``@comment``, and ``@preamble`` raise ``ParseError`` with the line number.
  Previously, an entry missing its closing brace took the fields of the
  following entry, and text such as ``@misc{key,`` inside a field value
  loaded as an additional record. Primary loading is also about ten times
  faster on large files.
- ``write_primary()`` and ``update()`` raise ``RecordValidationError`` for IDs
  containing whitespace or any of ``"#%'(),={}``, for ``ENTRYTYPE`` values and
  field names with characters that BibTeX loading does not read back, and for
  field names that differ only in case. Previously, such records were written
  to files that failed to load or loaded different records.
- ``write_primary()`` and ``update()`` raise ``SerializationError`` for
  ``colrev_origin`` items and ``colrev_*_provenance`` entries that contain
  semicolons, braces, or line breaks, and for provenance entries that are not
  mappings, instead of splitting items, replacing characters with
  underscores, or dropping entries. ``=`` in provenance is kept instead of
  being replaced. Values that are empty after stripping and empty list items
  are omitted, as loading would omit them.
- ``write_primary()`` and ``update()`` write records in canonical form:
  ``ENTRYTYPE`` and field names in lowercase, values without surrounding
  whitespace and with ``\n`` line breaks, and provenance sources and notes
  without surrounding whitespace. Previously, they wrote these as given and
  ``load_primary()`` converted them, so saving the loaded records again
  changed the file.
- ``update()`` inserts records that are not in the file before the first
  entry with a greater ID instead of appending them, keeps the blank line
  after a replaced entry, and separates new entries with a blank line without
  adding a trailing newline. A file written by ``write_primary()`` thus
  becomes the file that ``write_primary()`` would write for the updated
  records. Previously, the next ``write_primary()`` call moved appended
  records and restored the blank lines.
- BibTeX loading replaces whitespace in field names with underscores, so
  ``key words`` loads as ``key_words``. ``write_primary()`` and ``update()``
  raise ``RecordValidationError`` for field names containing whitespace.

### Fixed

- BibTeX writing adds a space after a value that ends with an unpaired
  backslash, which would otherwise escape the closing brace and corrupt the
  file. Loading removes the space again.
- RIS lines without a tag inside a record continue the previous value instead
  of being dropped; ``load()`` and ``loads()`` split ``KW`` values into
  keywords at line breaks.
- BibTeX field names containing whitespace no longer lose their first words
  (``key words`` loaded as ``words``).
- ``load()`` and ``loads()`` map only NBIB ``AID`` values qualified with
  ``[doi]`` or without a qualifier to ``doi``. Other article identifiers, such
  as ``[pii]``, keep the ``AID`` tag instead of being added to ``doi``.
- ENL records joined without a blank line no longer fail with an unrelated
  ``ParseError``. A second ``%0`` starts a new record when the record began
  with ``%0``; otherwise ``ParseError`` names the line and asks for a blank
  line between records.
- ENL lines without a tag continue the previous value, joined with a newline,
  instead of being dropped, so multi-line keywords and abstracts are kept.
  ``load()`` and ``loads()`` split ``%K`` values into keywords at line breaks.
- ENL tags without a value, such as a bare ``%0``, are read as empty values
  instead of being dropped, and ``load()`` and ``loads()`` ignore whitespace
  around ENL reference types, so ``Journal Article`` followed by spaces maps
  to ``article`` instead of ``misc``.
- Excel loading keeps integers as integers in columns with blank cells instead
  of turning them into floats, which ``load()`` and ``loads()`` rendered as
  ``12.0``.

## 0.6.0 — 2026-12-21

### Added

- Add ``write_primary()`` to validate and write ID-keyed primary records as
  BibTeX.
- Add JSON writing with generic record and CSL JSON flavors.
- Map the RIS ``N2`` tag to ``abstract`` when loading with ``load()`` and
  ``loads()``.

### Changed

- When a RIS record contains both ``TI`` and ``T1`` or both ``AB`` and ``N2``,
  ``load()`` and ``loads()`` keep the non-empty value. If both are non-empty,
  ``TI`` and ``AB`` take precedence, and a ``UserWarning`` names the record
  when the values differ.
- Escape unbalanced braces in BibTeX field values and emit a ``UserWarning``
  naming the affected records and fields, instead of raising
  ``SerializationError``.

### Deprecated

- ``write(..., primary=True)`` emits a ``FutureWarning``; use
  ``write_primary()`` instead.

## 0.5.0 — 2026-12-02

### Added

- Add EndNote tagged-format (ENL) and EndNote TXT loading, plus ENL writing.
- Add NBIB serialization with PubMed tag mapping, repeated-value fields, and
  folded continuation lines.
- Add ``UnsupportedPrimaryFormatError`` and restrict primary-data loading and
  writing to BibTeX.

### Improved

- Preserve plus signs and colons in BibTeX field names.

## 0.4.0 — 2026-11-08

### Added

- Add an opt-in `missing_ok` option to `load_raw()` and `load()` for
  treating missing paths as empty results while preserving strict behavior by
  default.
- Document missing-path behavior across the raw, normalized, and primary
  loading APIs.

## 0.3.0 — 2026-11-08

### Added

- Add optional Markdown reference-list parsing through `grobid-tei`.
- Configure the GROBID service URL with `BIBLIOGRAPHY_IO_GROBID_URL`,
  defaulting to `http://localhost:8070`.
- Expose `fix_bib_file()` in the public API to repair malformed BibTeX files.

## 0.2.0 — 2026-10-31

### Added

- Separate raw and normalized loading APIs, including ID-indexed mappings for
  normalized records.
- BibTeX repair and cross-reference helpers, with support for primary-record
  loading and writing.
- Configurable field ordering and record sorting during serialization.

### Improved

- Preserve unknown and namespaced fields, repeated NBIB publication-type tags,
  and raw RIS type tags more consistently.
- Improve normalization and validation behavior across supported formats.
- Expand standalone API and installed-wheel coverage.
