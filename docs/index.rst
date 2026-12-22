.. figure:: _static/bibliography_io_logo.png
   :width: 400
   :align: center
   :alt: bibliography-io logo

bibliography-io
===============

.. image:: https://img.shields.io/pypi/v/bibliography-io?color=blue
   :target: https://pypi.org/project/bibliography-io/
   :alt: PyPI - Version

.. image:: https://img.shields.io/pypi/pyversions/bibliography-io
   :alt: PyPI - Python Version

.. image:: https://img.shields.io/github/license/CoLRev-Environment/bibliography-io
   :target: https://github.com/CoLRev-Environment/bibliography-io/blob/main/LICENSE
   :alt: License

.. image:: https://img.shields.io/github/actions/workflow/status/CoLRev-Environment/bibliography-io/ci.yml?label=tests
   :target: https://github.com/CoLRev-Environment/bibliography-io/actions/workflows/ci.yml
   :alt: Tests

.. image:: https://img.shields.io/github/actions/workflow/status/CoLRev-Environment/bibliography-io/docs.yml?label=docs
   :target: https://github.com/CoLRev-Environment/bibliography-io/actions/workflows/docs.yml
   :alt: Documentation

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
normalizes them along with a CSV export into ID-keyed records. Some providers
save RIS exports with a ``.txt`` suffix; pass ``format="ris"``, since ``.txt``
is otherwise read as EndNote tagged text. The example
loads each source into its own mapping, combines them, saves the primary
BibTeX file, reviews it, and exports the results.

.. code-block:: python

   from bibliography_io import load, load_primary, write, write_primary

   # Raw data: ingest search results from different sources.
   provider_a_records = load("provider_a.ris", format="ris")
   provider_b_records = load("provider_b.txt", format="ris")
   provider_c_records = load("provider_c.csv", format="csv")

   # Resolve duplicate IDs before combining.
   records = {
       **provider_a_records,
       **provider_b_records,
       **provider_c_records,
   }
   write_primary(records, path="primary.bib")

   # Primary data: process records for the main review.
   records = load_primary("primary.bib")
   # Screen records, extract data, and update the records as needed.
   write_primary(records, path="primary.bib")

   # Export: create reports or files for other software.
   write(records, path="review-report.xlsx")
   write(records, path="references.enl")

See :doc:`raw_data/ris` and :doc:`raw_data/csv` for format-specific loading
details, :doc:`primary_data/bibtex` for the primary-data contract, and
:doc:`exports/excel` and :doc:`exports/enl` for output details.

Search-result files are typically ingested once: ``load(..., format=...)``
normalizes supported formats into a common, ID-keyed record structure. After
ingestion, use ``load_primary()`` and ``write_primary()`` for the review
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
   raw_data/xml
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
