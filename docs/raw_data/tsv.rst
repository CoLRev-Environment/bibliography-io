Load TSV
========

TSV files use ``.tsv`` (or ``format="tsv"``). They are read like CSV files
with tab separators: the first row contains column names, and each following
row is a record. Cells containing tabs, line breaks, or double quotes can be
enclosed in double quotes, as spreadsheet programs write them. Raw loading
preserves the source headers and string values. Writing is unsupported.

.. rubric:: Example file (columns separated by tabs)

.. code-block:: text

   ID          ENTRYTYPE   title              author                      year
   sample2024  article     An example paper   Doe, Jane and Smith, John   2024

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.tsv")
   normalized = load("references.tsv")
   from_text = loads_raw("ID\ttitle\nsample2024\tExample\n", format="tsv")

``load()`` applies the same tabular field aliases and normalization as for
CSV (see :doc:`csv`). It assigns sequential IDs when the input has no ID
column.

Files are read as UTF-8. Save UTF-16 files, such as older Web of Science
"Tab-delimited (Win)" exports, as UTF-8 before loading them.

Web of Science tab-delimited exports (``savedrecs.txt``, loaded with
``format="tsv"``) use field tags as column names, including ``ID`` for
Keywords Plus, which ``load()`` takes as the record ID. Their field tags are
not mapped; normalize them with a source extension (see
:doc:`../source_extensions`), or use the field-tagged export instead (see
:doc:`ciw`).
