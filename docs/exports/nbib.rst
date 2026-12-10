Write NBIB (PubMed)
===================

Use ``write()`` for a ``.nbib`` file or ``to_string()`` with
``format="nbib"``. Supported bibliography fields map to PubMed tags.

.. rubric:: Example output

.. code-block:: text

   PMID- 12345678
   TI  - An example paper
   AU  - Doe, Jane
   DP  - 2024
   AID - 10.1234/example [doi]
   ER  -

.. code-block:: python

   from bibliography_io import to_string, write

   text = to_string(records, format="nbib")
   write(records, path="references.nbib")

Authors, keywords, and publication types use repeated tags. DOI values are
written as ``AID`` tags with the ``[doi]`` qualifier, and long values are folded
onto continuation lines. Unsupported fields raise ``SerializationError``.
Records are sorted by ID by default; set ``sort_by_id=False`` to preserve input
order.
