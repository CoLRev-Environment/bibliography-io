Load BibTeX
===========

BibTeX input files use ``.bib``. Raw loading returns parser-level field names
and values in source order. Entries include ``ID`` and ``ENTRYTYPE``; unknown
fields are retained. Namespaced field names may contain dots, plus signs, and
colons. Field names are lowercased, and whitespace inside a field name is
replaced with an underscore, so ``key words`` loads as ``key_words``.

.. rubric:: Example file

.. code-block:: bibtex

   @article{sample2024,
     title  = {An example paper},
     author = {Doe, Jane and Smith, John},
     journal = {Journal of Examples},
     year   = {2024},
   }

Load the file or a text string with ``load_raw()`` and ``loads_raw()``:

.. code-block:: python

   from bibliography_io import load_raw, loads_raw

   records = load_raw("references.bib")
   parsed = loads_raw(
       "@article{sample2024, title={An example paper}}", format="bib"
   )

Use ``load()`` for generic normalization and an ID-indexed mapping. For
structured provenance fields, declare ``mapping_fields`` and ``list_fields``
on the raw or normalized loaders. See :doc:`../primary_data/bibtex` for
controlled primary loading and :doc:`../exports/bibtex` for BibTeX output.
