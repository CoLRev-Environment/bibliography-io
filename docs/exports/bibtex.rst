Write BibTeX
============

``write()`` infers BibTeX from a ``.bib`` path; ``to_string()`` needs
``format="bib"``. Output uses the CoLRev-oriented field order followed by
alphabetized remaining fields.

.. rubric:: Example output

.. code-block:: bibtex

   @article{sample2024,
     author = {Doe, Jane and Smith, John},
     title  = {An example paper},
     year   = {2024},
   }

.. code-block:: python

   from bibliography_io import to_string, write

   text = to_string(records, format="bib", field_order=["author", "title", "year"])
   write(records, path="references.bib", field_order=["author", "title", "year"])

``field_order`` chooses preferred fields. ``sort_fields=False`` preserves field
insertion order; ``sort_by_id=False`` preserves record order. The default field
order puts CoLRev metadata, provenance, screening, file, exclusion fields, DOI
and identifiers first, followed by core bibliographic fields. Field names use a
fixed 28-character padded column.

Braces without a matching partner, such as a ``{`` typed instead of ``(``, are
escaped as ``\{`` or ``\}`` so the output remains valid BibTeX. Balanced brace
groups like ``{DNA}`` and already escaped braces are left unchanged. Each
affected record triggers a ``UserWarning`` naming the record ID and fields.

Use ``mapping_fields`` and ``list_fields`` for declared structured fields. See
:ref:`structured-bibtex-fields` in :doc:`../design` for accepted value shapes
and delimiters. For primary data, use ``write_primary()``; see
:doc:`../primary_data/bibtex` for validation requirements.
