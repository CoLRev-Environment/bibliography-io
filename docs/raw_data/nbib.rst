Load NBIB (PubMed)
==================

NBIB files use PubMed's tag-value syntax and usually have the ``.nbib`` suffix.
Raw records preserve tags and repeated values and receive no ``ID`` or
``ENTRYTYPE``. Indented continuation lines are joined to the preceding value.

.. rubric:: Example file

.. code-block:: text

   PMID- 12345678
   TI  - An example paper
   AU  - Doe, Jane
   AU  - Smith, John
   DP  - 2024
   AID - 10.1234/example [doi]
   ER  -

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.nbib")
   normalized = load("references.nbib")
   from_text = loads_raw("PMID- 12345678\nTI  - Example\nER  -", format="nbib")

Repeated tags such as ``AU``, ``OT``, and ``PT`` appear as lists in raw
records. Normalized loading maps known PubMed tags to bibliography fields,
assigns ``ENTRYTYPE`` ``article`` and sequential IDs (``000001``, ``000002``,
...); the PMID is kept in the ``pmid`` field. ``AID`` values qualified with ``[doi]`` or without a qualifier
map to ``doi``; other article identifiers, such as ``[pii]``, keep the ``AID``
tag and their qualifier. ``DP`` is reduced to its four-digit ``year``; when it
holds more, such as ``2018 Jul``, the full value is kept as ``date``. See
:doc:`../exports/nbib` for serialization and field support.
