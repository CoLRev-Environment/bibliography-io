Load Markdown
=============

Markdown input is parsed as a reference list. Non-empty, non-heading lines are
sent to GROBID as citation strings. The optional Markdown extra provides the
standalone ``grobid-tei`` client:

.. code-block:: console

   python -m pip install "bibliography-io[markdown]"

Start GROBID with Docker
------------------------

With Docker installed, run the lightweight CRF image:

.. code-block:: console

   docker run --rm --init --ulimit core=0 -p 8070:8070 grobid/grobid:0.9.1-crf

The container serves GROBID at ``http://localhost:8070``. Keep it running while
loading Markdown references; stop it with ``Ctrl+C``.

.. rubric:: Example file

.. code-block:: markdown

   # References

   Doe, J. (2024). An example paper. Journal of Examples.

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.md")
   normalized = load("references.md")
   from_text = loads_raw("Doe, J. (2024). An example paper.", format="md")

Start a GROBID service separately; bibliography-io operates independently of
the workflow application that uses it and does not start, stop, or otherwise
manage the service. The service URL defaults to ``http://localhost:8070``; set
``BIBLIOGRAPHY_IO_GROBID_URL`` to use another URL. Missing dependencies raise
``OptionalBackendUnavailableError``; an unavailable service raises
``BackendExecutionError``. Parsed references receive sequential IDs
(``000001``, ``000002``, ...). See :doc:`../exports/markdown` for built-in
Markdown table output.
