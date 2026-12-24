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
