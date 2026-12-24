# Project guidance

## Python imports

- Keep imports from the same module on a single line when practical, including
  when importing multiple names.
- Use a parenthesized, multiline import only when a single imported name would
  make the import line too long.
- Do not expand a short import into a multiline list just to put each imported
  name on its own line. For example, prefer:

  ```python
  from .normalization import normalize_format
  from .normalization import normalize_records
  ```

  over a parenthesized multiline import.
- This preference applies to formatting only; preserve the project's existing
  import ordering and grouping conventions.

## Design principles

- Keep the package free of mandatory runtime dependencies. Import optional
  backends (for example, pandas or grobid-tei) lazily, and raise
  `OptionalBackendUnavailableError` when they are not installed.
- Public functions accept no undocumented options. Document format-specific
  loading and writing options on the page for the relevant format.
- Metadata preparation (for example, of author and language fields) and lookup
  searches are responsibilities of downstream packages, not bibliography-io.
- The design is inspired in part by Pandoc's approach of working across formats
  through a common interface.

## Round-trip behavior

- Round-trips are guaranteed only for primary data. `write_primary()` and
  `update()` either raise or write records in the canonical form that
  `load_primary()` and `loads_primary()` read back: lowercase field names and
  `ENTRYTYPE`, values without surrounding whitespace and with `\n` line
  breaks, no empty values or list items, backslash-escaped unbalanced braces,
  enum values as member names, sorted and deduplicated `colrev_origin` items,
  and sorted provenance notes. Records in canonical form must load unchanged,
  and writing loaded records again must reproduce the file byte for byte, also
  after the first write of records that were not in canonical form. `update()`
  must leave a file written by `write_primary()` as `write_primary()` would
  write the updated records.
- Raw data does not round-trip. `load()` and `loads()` normalize field names
  and values, and `load_raw()` and `loads_raw()` parse source syntax into
  parser-level records (for example, lowercasing BibTeX field names). Writing
  these records with `write()` and loading them again is not expected to
  reproduce the input, within a format or across formats.
- Write round-trip tests only for primary data. Test loaders against expected
  records and writers against expected output.

## Tests

- Test only through the public API: names in `bibliography_io.__all__`,
  exceptions in `bibliography_io.exceptions`, and registered entry points. Do
  not import internal modules or patch internals. Simulate a missing optional
  extra with `monkeypatch.setitem(sys.modules, name, None)`, and register test
  plugins with the `register_entry_point` fixture.
- Put each test in `tests/loaders/`, `tests/writers/`, `tests/primary/`, or
  `tests/api/`, by what it tests.
- Add loader and writer fixtures to `tests/data/loaders/<format>/` and
  `tests/data/writers/<format>/`, named as described in
  `docs/development.rst`. The fixture tests find them by file name and fail on
  files that do not belong to a case.
