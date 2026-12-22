Load ENL (EndNote)
==================

EndNote tagged format uses percent-prefixed field codes. The ENL and TXT
variants are parsed separately and have different normalized field mappings.

ENL (``.enl``)
--------------

ENL files usually use the ``.enl`` suffix. Raw loading preserves tags and
repeated values.

.. rubric:: Example file

.. code-block:: text

   %0 Journal Article
   %T An example paper
   %A Doe, Jane
   %A Smith, John
   %B Journal of Examples
   %D 2024

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.enl")
   normalized = load("references.enl")
   from_text = loads_raw("%0 Journal Article\n%T Example", format="enl")

Repeated tags such as ``%A`` appear as lists in raw records. Normalized loading
maps known reference types and field codes and assigns sequential IDs
(``000001``, ``000002``, ...).

EndNote tagged text (``.txt``)
------------------------------

EndNote tagged text uses the ``.txt`` suffix. It is a read-only input format
with normalization rules distinct from ENL.

.. rubric:: Example file

.. code-block:: text

   %0 Journal Article
   %T An example paper
   %A Doe, Jane
   %D 2024
   %8 May 1, 2024

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.txt")
   normalized = load("references.txt")
   from_text = loads_raw("%0 Journal Article\n%T Example", format="txt")

Normalized loading maps ``%T`` and ``%A`` to bibliography fields and assigns
sequential IDs (``000001``, ``000002``, ...). The ``%0``
reference type is retained as a normalized ``type`` field and ``%8`` maps to
``date``. Writing is unsupported; for ENL output, see :doc:`../exports/enl`.
