.. figure:: _static/bibliography_io_logo.png
   :width: 300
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

``bibliography-io`` loads and writes bibliographic records for literature
reviews. It ingests search results from heterogeneous formats into a common,
ID-keyed record structure, then manages the resulting primary records in a
controlled format with efficient, deterministic reading and writing. The base
installation has zero dependencies.

Installation
------------

Install the base bibliography-io package with:

.. code-block:: console

   python -m pip install bibliography-io

Additional instructions are available for :doc:`Markdown <raw_data/markdown>`,
:doc:`Excel <raw_data/excel>`, and :doc:`CFF <raw_data/cff>`.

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

See the navigation for details on loading raw data, handling primary data, and
writing exports.

Design philosophy
-----------------

The design builds on the C5-DM Framework for data management in literature
reviews (`Wagner et al., 2026 <https://doi.org/10.1017/rsm.2026.10091>`__), in
particular its distinction between raw and primary data and its recommendation
to link primary records to their raw sources through identifiers.

Literature searches return bibliographic records in many raw formats, which
must be ingested before the review can proceed. These raw data are
heterogeneous even within the same file type or extension, as search systems
use different field tags, syntax versions, and conventions. Separate libraries
exist for individual formats, but each produces a slightly different record
structure and adds its own dependency.

``bibliography-io`` aims to support as many bibliographic formats as possible
in a single package with zero mandatory dependencies, normalizing all of them
into the common record structure used for primary data. Formats that need
specialized backends, such as Excel, are available as optional extras.

- **Robust ingestion (raw data):** ``load()`` handles variation across search
  systems and normalizes records into the common record structure. Source
  extensions can adapt preprocessing and normalization to
  specific search systems; see :doc:`source_extensions`.
- **Strict processing (primary data):** Primary data starts once ingestion is
  complete, when normalized records have unique IDs and are saved with
  ``write_primary()``. It is the curated dataset of a literature review,
  maintained through deduplication, screening, data extraction, and synthesis.
  ``load_primary()`` and ``write_primary()`` are optimized for frequent reads
  and writes, enforce unique IDs and a controlled format, and serialize
  deterministically to avoid meaningless Git diffs.
- **Interoperable export:** ``write()`` produces files in formats that other
  software can import.

Origins connect primary records to the raw records they were created from.
``load()`` gives each record an ID that identifies it within its raw file, so
the file name and ID form an origin locator, such as
``provider_a.ris/000001``. Primary records store these locators in a list
field; a record merged from duplicates lists the origins of all contributing
raw records. Every primary record can therefore be traced back to the search
results it came from; see :ref:`structured-bibtex-fields`.

.. toctree::
   :hidden:
   :maxdepth: 1
   :caption: Raw Data

   raw_data/bibtex
   raw_data/ris
   raw_data/csv
   raw_data/tsv
   raw_data/excel
   raw_data/endnote
   raw_data/nbib
   raw_data/ciw
   raw_data/json
   raw_data/xml
   raw_data/rdf
   raw_data/cff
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
   development
