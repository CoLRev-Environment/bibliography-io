Write ENL (EndNote)
=================================

Use ``write()`` for an ``.enl`` file or ``to_string()`` with ``format="enl"``.
The writer emits supported EndNote tags.

.. rubric:: Example output

.. code-block:: text

   %0 Journal Article
   %T An example paper
   %A Doe, Jane
   %D 2024

.. code-block:: python

   from bibliography_io import to_string, write

   text = to_string(records, format="enl")
   write(records, path="references.enl")

Entry types are written as EndNote reference types, for example
``inproceedings`` as ``Conference Paper`` and ``proceedings`` as
``Conference Proceeding``. Entry types without a matching reference type, such
as ``misc``, are written as ``Generic``.
Repeated authors and keywords are written as repeated tags. Unknown fields are
skipped with a warning. Records are sorted by ID by default; use
``sort_by_id=False`` to preserve input order. EndNote import (``.enw``) and
tagged text (``.txt``) are read-only; see :doc:`../raw_data/endnote`.
