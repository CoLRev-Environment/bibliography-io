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

Repeated tags, such as authors, appear as lists in raw records. A line without
a tag inside a record continues the previous value and is joined to it with a
newline; lines outside records, such as record numbers, are ignored. Use the
raw APIs when source tags and repeated values need to be inspected directly.

Normalized loading reduces the first of ``PY``, ``Y1``, and ``DA`` to its
four-digit ``year`` when it contains one. When ``DA``, ``Y1``, or ``PY`` holds
more than the year, such as ``4-8 Aug. 2020``, the first of them in that order
is kept as ``date``. ``JA`` maps to ``journal_abbreviation``, and ``VO`` is an
alternative to ``VL`` for ``volume``. ``KW`` values are split into keywords at
line breaks. When equivalent tags (``TI`` and ``T1``, ``AB`` and ``N2``, ``VL``
and ``VO``) or the date tags hold different values, the preferred tag is kept
and a ``UserWarning`` names the record.
