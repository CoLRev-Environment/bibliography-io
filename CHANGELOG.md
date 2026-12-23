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
  joins untagged continuation lines to the previous value with a newline.
  ``load()`` and ``loads()`` map all documented EndNote tags to readable
  fields with sequential IDs and map ``Conference Paper`` and
  ``Conference Proceedings`` to ``inproceedings``. EndNote XML uses the same
  reference-type mapping.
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
