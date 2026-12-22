API reference
=============

The strict standalone public API is:

File operations infer formats from filename suffixes unless an explicit
``format`` is provided. String operations require ``format``. See
:doc:`raw_data/bibtex` for a loading example, :doc:`primary_data/bibtex` for
primary data, and :doc:`exports/bibtex` for a writing example. The
format-specific guides are listed under Raw Data and Exports in the sidebar.

Loading API
-----------

Raw loaders return an ordered list of record dictionaries with parser-level
field names and values (for example, strings, lists, or mappings). They do not
apply normalization. Markdown loading assigns sequential IDs (``000001``,
``000002``, ...) to parsed GROBID references so they remain identifiable as
records.

.. py:function:: bibliography_io.load_raw(path, *, format=None, mapping_fields=(), list_fields=(), missing_ok=False)

.. py:function:: bibliography_io.loads_raw(string, *, format, mapping_fields=(), list_fields=())

``mapping_fields`` and ``list_fields`` declare structured BibTeX fields.
File operations infer ``format`` from the suffix unless supplied explicitly;
string operations require it. ``load_raw()`` and ``load()`` raise
``FileNotFoundError`` for a missing path by default. Pass ``missing_ok=True``
to return ``[]`` from ``load_raw()`` or ``{}`` from ``load()`` instead. This
option only applies to missing paths: errors for existing non-file paths and
parsing errors are still raised. ``loads()`` and ``loads_raw()`` accept text
and do not take ``missing_ok``. ``load_primary()`` returns ``{}`` for a missing
BibTeX path; other formats raise ``UnsupportedPrimaryFormatError``.

BibTeX repair API
-----------------

.. autofunction:: bibliography_io.fix_bib_file

The repair operates on the supplied file in place and does not create a backup.
It replaces semicolons and whitespace in citation keys with underscores,
appends alphabetic suffixes to duplicate citation keys, and replaces whitespace
in field names with underscores. The optional ``logger`` argument defaults to
the ``bibliography_io`` package logger.

The convenience loaders apply generic normalization when ``source`` is omitted.
If ``source`` is supplied, they select an installed CoLRev search-source package
by its unique endpoint identifier (for example, ``colrev.crossref``).
``source_version`` is an optional export-version label. Both normalized loaders
return a dictionary keyed by unique, non-empty record IDs; invalid or duplicate
IDs raise ``MissingRecordIDError`` or ``DuplicateRecordIDError``. This mapping
supports processing imports as primary records, including merging and processing
them, while retaining IDs for back-tracing. File suffixes are used to infer the
format unless ``format`` is supplied; pass ``format`` when the suffix is
ambiguous or does not match the file's actual format. Use the raw loading APIs
for parser-level values.

For the return-value contracts of the raw, normalized, and primary loaders, see
the :ref:`record-shape` section below.

.. py:function:: bibliography_io.load(path, *, source=None, source_version=None, format=None, missing_ok=False)

It returns an ID-indexed dictionary of record dictionaries, preserving source
order. CoLRev search-source packages register ``search_source`` entry points in
the ``colrev`` entry-point group; bibliography-io selects the package whose
``endpoint`` matches ``source``. Source-specific hook behavior and package
registration are described in :doc:`source_extensions`. A missing package raises
``OptionalBackendUnavailableError``.

.. py:function:: bibliography_io.loads(text, *, format, source=None, source_version=None)

It returns the same ID-indexed mapping contract as ``load()`` for text input.

.. _record-shape:

Record shape
------------

``load_raw()`` and ``loads_raw()`` return ordered lists of parser-level record
dictionaries. Values may be strings, lists, mappings, or other format-native
values; raw loading does not normalize field names or values.

``load()`` and ``loads()`` return ID-indexed mappings with normalized field
names and string values. IDs must be non-empty and unique. ``load_primary()``
and ``loads_primary()`` return ID-indexed mappings of curated BibTeX records;
ordinary field values must be strings, with declared mapping and list fields
handled according to the primary-data contract.

DataFrame helpers
-----------------

``load_df()`` returns normalized records from ``load()`` as DataFrame rows in
source order. ``load_primary_df()`` returns primary records indexed by ID. These
helpers require pandas, provided by the optional ``excel`` extra; see
:doc:`raw_data/excel` for installation instructions. ``get_nr_records()``
returns the number of raw records in a file.

.. autofunction:: bibliography_io.load_primary

.. autofunction:: bibliography_io.loads_primary

.. autofunction:: bibliography_io.write

.. autofunction:: bibliography_io.write_primary

.. autofunction:: bibliography_io.to_string

.. autofunction:: bibliography_io.load_df

.. autofunction:: bibliography_io.load_primary_df

.. autofunction:: bibliography_io.get_nr_records
