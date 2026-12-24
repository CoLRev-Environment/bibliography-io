BibTeX
======

Primary records are curated records with unique, non-empty string IDs,
non-empty string ``ENTRYTYPE`` values, and string values for ordinary fields.
Unlike raw loading, primary loading validates rather than normalizes these
values. Entry types are open: there is no fixed list of allowed types.

Primary-data loading and writing are supported only for BibTeX. Other
recognized formats raise ``UnsupportedPrimaryFormatError``. Use
``load_primary()`` for files, ``loads_primary()`` for text, and
``write_primary()`` to save primary records:

.. code-block:: python

   from bibliography_io import load_primary, loads_primary, write_primary

   records = load_primary("primary.bib")
   from_text = loads_primary(
       "@article{sample, title={An example}}", format="bib"
   )
   write_primary(records, path="primary.bib")

``loads_primary()`` also loads versioned primary data supplied as text, such as
the file's content at a particular Git revision.

Missing and duplicate IDs raise ``MissingRecordIDError`` and
``DuplicateRecordIDError``. The primary-data API does not generate IDs or
silently overwrite duplicate records; IDs are assigned during ingestion. See
:ref:`record-shape` for the field-value contract.

Pass ``header_only=True`` to ``load_primary()`` to read only primary header
fields, which is faster when complete records are not needed. Declare
provenance mappings and string lists with ``mapping_fields`` and
``list_fields``; see :ref:`structured-bibtex-fields`. The same value contract
applies when writing with ``write_primary()``. See the
:doc:`../raw_data/bibtex` guide for BibTeX syntax.

Primary loading is strict. Apart from complete entries, a file may contain
only whitespace, ``%`` comment lines, ``@comment``, and ``@preamble``, and
each entry may contain a field only once. Unclosed entries or values, other
text outside entries, ``@string`` macros, and ``#`` concatenation raise
``ParseError`` with the line number instead of loading records that differ
from the file. Text that looks like an entry inside a field value remains part
of the value. ``load_raw()`` and ``load()`` remain lenient.

Primary writes validate records and sort them by ID. Records that BibTeX
loading could not read back raise ``RecordValidationError``: IDs containing
whitespace or any of ``"#%'(),={}``, ``ENTRYTYPE`` values with characters
other than letters, digits, underscores, and hyphens, field names with
characters other than letters, digits, and ``_.+:-``, and field names that
differ only in case. Structured values that the delimited format cannot hold
raise ``SerializationError``; see :ref:`structured-bibtex-fields`.

``write_primary()`` and ``update()`` write records in the canonical form that
``load_primary()`` returns: field names and ``ENTRYTYPE`` are lowercase,
values, list items, and provenance sources and notes have no surrounding
whitespace, values use ``\n`` line breaks, values that are empty after
stripping are omitted, unbalanced braces are escaped with a backslash
(``write_primary()`` warns), enum values become their member names,
``colrev_origin`` items are sorted and deduplicated, and provenance notes are
sorted. Records in canonical form load unchanged, and writing loaded records
again reproduces the file, so saving unchanged records does not change it.
``update()`` replaces entries in place and inserts new records before the first
entry with a greater ID, so it leaves a file written by ``write_primary()`` as
``write_primary()`` would write the updated records.

The legacy ``write(..., primary=True)`` option is deprecated and emits
``FutureWarning``; use ``write_primary()`` instead. For BibTeX output options,
see :doc:`../exports/bibtex`.

.. _structured-bibtex-fields:

Structured fields
-----------------

The BibTeX loading and writing interfaces support ``mapping_fields`` and
``list_fields``. These field-name iterables declare BibTeX fields whose Python
values are dictionaries or lists. Declared fields are matched case-insensitively
against BibTeX field names. Values must have the declared top-level type. Fields
cannot be declared as both mappings and lists. Mappings are specifically for
provenance in the shape ``{field: {"source": str, "note": str}}``; arbitrary
nested mappings are not supported. Lists contain strings. Dots are accepted in
BibTeX field keys and preserved by BibTeX loading and writing.

The existing ``colrev_origin`` convention stores references to contributing raw
records as a list in the record data and writes them in BibTeX as a
semicolon-delimited value. For example, a primary record produced by
deduplicating records loaded with ``load()`` may contain:

.. code-block:: python

   record = {
       "ID": "merged-1",
       "ENTRYTYPE": "article",
       "title": "An example",
       "colrev_origin": [
           "CROSSREF.bib/001792",
           "DBLP.bib/001703",
       ],
   }

The corresponding BibTeX representation is:

.. code-block:: bibtex

   @article{merged-1,
     title = {An example},
   colrev_origin = {CROSSREF.bib/001792;
                    DBLP.bib/001703;},
   }

Each locator identifies an individual raw record that contributed to the
deduplicated primary record. This is an example of the existing ``colrev_origin``
convention, not a requirement for a particular ``colrev_*`` provenance field.
Provenance mappings use the legacy ``field:source;note;`` representation, one
entry per line. An empty note therefore yields ``field:source;;``. List values
use one semicolon-terminated item per line. Both are wrapped in ordinary
BibTeX braces, and each emitted BibTeX field ends with a comma, including the
last field in an entry. Semicolons, braces, and newlines are reserved delimiters
and are rejected inside source, note, and list-item values. When exporting
with ``write()``, ``colrev_origin`` and the ``colrev_*_provenance`` fields keep
their legacy formatting, which replaces these characters and ``=`` in
provenance with underscores; primary writes reject them instead. Empty mappings
and lists are omitted. The loader parses these forms back into Python
dictionaries and lists when the corresponding fields are declared.

BibTeX field names are padded to a fixed width of 28 characters before the two
spaces preceding ``=``. This width matches ``colrev_masterdata_provenance``;
longer field names extend past the aligned column. Fixed-width padding keeps
unrelated field lines stable when fields are added or renamed, helping preserve
useful Git history diffs.

Only fields explicitly declared with ``mapping_fields`` or ``list_fields`` may
contain mapping/list values when writing BibTeX. Undeclared mappings, lists,
tuples, and sets raise ``SerializationError``. Values that cannot be represented
with the provenance delimiters raise ``SerializationError``.

.. _primary-dataframes:

pandas DataFrames
-----------------

``load_primary_df()`` loads primary records into a pandas DataFrame, for
example to summarize screening decisions or compare fields across records. The
DataFrame is a view of the primary data: records remain stored in BibTeX and
are changed with ``load_primary()`` and ``write_primary()``.

pandas is provided by the optional ``excel`` extra:

.. code-block:: console

   python -m pip install "bibliography-io[excel]"

Without pandas, ``load_primary_df()`` raises
``OptionalBackendUnavailableError``.

.. code-block:: python

   from bibliography_io import load_primary_df

   df = load_primary_df("primary.bib", list_fields=["colrev_origin"])
   df["ENTRYTYPE"].value_counts()

Rows are indexed by record ID, and each field becomes a column, including
``ID`` and ``ENTRYTYPE``. ``load_primary_df()`` accepts the same options as
``load_primary()``, including ``header_only``. Fields declared with
``mapping_fields`` or ``list_fields`` keep their dictionary or list values in
the DataFrame cells; see :ref:`structured-bibtex-fields`.

Fields that a record does not contain are ``NaN`` in the DataFrame. Because
``write_primary()`` requires string values for ordinary fields, do not pass
DataFrame rows back for writing; load and save records with ``load_primary()``
and ``write_primary()`` instead.
