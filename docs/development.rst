Development
===========

Install the package with its test extra and run the test suite. The tests
use the package API and do not require CoLRev:

.. code-block:: console

   python -m pip install -e ".[test]"
   pytest

This runs the core suite, which needs no optional dependencies. Tests for
Excel, CFF, Markdown reference-list parsing, and the DataFrame helpers are
skipped and listed in the test summary. To run the complete suite, as CI does,
install all extras:

.. code-block:: console

   python -m pip install -e ".[test,all]"
   pytest

Markdown reference-list parsing is tested with mocked GROBID responses, so no
GROBID service is needed.

Test layout
-----------

Tests use only the public API: the names in ``bibliography_io.__all__``, the
exceptions in ``bibliography_io.exceptions``, and plugins registered as entry
points (``search_source`` in the ``colrev`` group and the
``bibliography_io.backends`` group). The tests are grouped by what they test:

- ``tests/loaders/``: one module per format for ``load_raw()``,
  ``loads_raw()``, ``load()``, and ``loads()``, and ``test_contract.py`` for the
  record contract shared by all formats.
- ``tests/writers/``: one module per writable format, and ``test_options.py``
  for options and contracts shared by all formats.
- ``tests/primary/``: the primary BibTeX API, including ``update()``.
- ``tests/api/``: the rest of the public API, such as format inference, optional
  extras, source plugins, ``fix_bib_file()``, and ``resolve_crossref()``.

Fixtures
--------

``tests/loaders/test_fixtures.py`` and ``tests/writers/test_fixtures.py`` find
fixtures by file name, so adding a fixture adds its tests. Fixtures are stored in
one folder per format, named after the format. A file that does not belong to a
case fails the tests.

A loader case in ``tests/data/loaders/<format>/`` consists of these files:

``<case>.<format>``
   The input.
``<case>_raw_expected.json``
   The records returned by ``load_raw()`` and ``loads_raw()``, which must not
   warn. Required.
``<case>_expected.json``
   The records returned by ``load()`` and ``loads()``. Omit it for an input that
   ``load()`` rejects, such as a file with duplicate IDs. The tests then expect
   a ``RecordValidationError``.
``<case>_warnings.json``
   The exact warning messages of ``load()`` and ``loads()``, if they warn.
``<case>_grobid_tei.xml``
   GROBID's response for the references in a Markdown input. Required for
   Markdown inputs.

A writer case in ``tests/data/writers/<format>/`` consists of these files:

``<case>_records.json``
   The records to write.
``<case>_expected.<format>``
   The exact output of ``write()`` and ``to_string()``. Excel output is compared
   by cell values and column widths.
``<case>_warnings.json``
   The exact warning messages of writing, if it warns.

When you create an expected file from the current output, check its content
yourself. The tests only detect changes, not whether an expectation is correct.

Lint and formatting checks run through pre-commit:

.. code-block:: console

   python -m pip install pre-commit
   pre-commit install
   pre-commit run --all-files

Build the documentation locally with:

.. code-block:: console

   python -m pip install -e ".[docs]"
   python -m sphinx -W --keep-going -b html docs docs/_build/html

See `RELEASING.md <https://github.com/CoLRev-Environment/bibliography-io/blob/main/RELEASING.md>`_
for the package build and publication process.
