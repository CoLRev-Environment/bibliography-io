Load RIS
========

RIS files usually use ``.ris``. Raw records preserve RIS tags, repeated tags,
and source order. Normalized loading maps recognized tags to bibliography
fields and assigns sequential IDs when records do not supply IDs.

.. rubric:: Example file

.. code-block:: text

   TY  - JOUR
   TI  - An example paper
   AU  - Doe, Jane
   AU  - Smith, John
   JO  - Journal of Examples
   PY  - 2024
   ER  -

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.ris")
   normalized = load("references.ris")
   from_text = loads_raw("TY  - JOUR\nTI  - Example\nER  -", format="ris")

Repeated tags, such as authors, appear as lists in raw records. Use the raw
APIs when source tags and repeated values need to be inspected directly.
