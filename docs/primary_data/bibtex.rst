BibTeX
======

Primary records are curated records with unique, non-empty string IDs,
non-empty string ``ENTRYTYPE`` values, and string values for ordinary fields.
Unlike raw loading, primary loading validates rather than normalizes these
values.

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

Pass ``header_only=True`` to ``load_primary()`` to read only primary header
fields. Declare provenance mappings and string lists with ``mapping_fields`` and
``list_fields``; arbitrary nested mappings are not supported. The same value
contract applies when writing with ``write_primary()``. See the
:doc:`../raw_data/bibtex` guide for BibTeX syntax and
:doc:`../exports/bibtex` for primary writing and structured-field examples.

Primary writes sort records by ID. ``load_primary_df()`` provides the same
primary records as a DataFrame indexed by record ID; it requires the optional
``excel`` extra. For primary writing, see :doc:`../exports/bibtex`.
