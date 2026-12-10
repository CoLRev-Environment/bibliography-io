bibliography-io
===============

``bibliography-io`` provides standalone APIs for loading and writing
bibliographic records. Using the base installation does not require CoLRev or
GROBID.

Installation
------------

Install the base bibliography-io package with:

.. code-block:: console

   python -m pip install bibliography-io

Optional Markdown/GROBID instructions: :doc:`raw_data/markdown`. Excel and
pandas instructions: :doc:`raw_data/excel`, :doc:`exports/excel`, and
:doc:`api`.

Quick example
-------------

Search-result files are typically ingested once. Two RIS sources may use
different field conventions, such as ``TI``/``AU`` or ``T1``/``A1``; ``load()``
normalizes them along with a CSV export into ID-keyed records. The example
combines the source records, saves the primary BibTeX file, reviews it, and
exports the results. The source files are assumed to have IDs that are unique
across the inputs; direct merging retains the existing IDs.

.. code-block:: python

   from bibliography_io import load, load_primary, write

   # Raw data: ingest search results from different sources.
   records = {}
   records.update(load("provider_a.ris", format="ris"))
   records.update(load("provider_b.ris", format="ris"))
   records.update(load("provider_c.csv", format="csv"))
   write(records, path="primary.bib", primary=True)

   # Primary data: process records for the main review.
   records = load_primary("primary.bib")
   # Screen records, extract data, and update the records as needed.
   write(records, path="primary.bib", primary=True)

   # Export: create reports or files for other software.
   write(records, path="review-report.xlsx")
   write(records, path="references.enl")

See :doc:`raw_data/ris` and :doc:`raw_data/csv` for format-specific loading
details, :doc:`primary_data/bibtex` for the primary-data contract, and
:doc:`exports/excel` and :doc:`exports/enl` for output details.

Search-result files are typically ingested once: ``load(..., format=...)``
normalizes supported formats into a common, ID-keyed record structure. After
ingestion, use ``load_primary()`` and ``write(..., primary=True)`` for the review
workflow; use regular ``write()`` for exports.

.. toctree::
   :hidden:
   :maxdepth: 1
   :caption: Raw Data

   raw_data/bibtex
   raw_data/ris
   raw_data/csv
   raw_data/excel
   raw_data/endnote
   raw_data/nbib
   raw_data/json
   raw_data/markdown

.. toctree::
   :hidden:
   :maxdepth: 1
   :caption: Primary Data

   primary_data/bibtex

.. toctree::
   :hidden:
   :maxdepth: 1
   :caption: Exports

   exports/bibtex
   exports/ris
   exports/csv
   exports/excel
   exports/enl
   exports/nbib
   exports/json
   exports/markdown

.. toctree::
   :hidden:
   :maxdepth: 2
   :caption: Reference

   api
   source_extensions
   design
   development
