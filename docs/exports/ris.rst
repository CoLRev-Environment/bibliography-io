Write RIS
=========

Use ``write()`` for a ``.ris`` file or ``to_string()`` with
``format="ris"``. The writer emits supported fields in a fixed tag order.

.. rubric:: Example output

.. code-block:: text

   TY  - JOUR
   TI  - An example paper
   AU  - Doe, Jane
   PY  - 2024
   ID  - sample2024
   ER  -

.. code-block:: python

   from bibliography_io import to_string, write

   text = to_string(records, format="ris")
   write(records, path="references.ris")

Authors are emitted as repeated ``AU`` lines. Page ranges are split into
``SP`` and ``EP`` where possible. Unsupported fields are skipped with a warning.
RIS output always uses ID order; it has no option for changing the tag order.
