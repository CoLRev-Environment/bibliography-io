Write CSV
=========

Use ``write()`` for a ``.csv`` file or ``to_string()`` with ``format="csv"``.
Output includes a header row and omits columns with no values.

.. rubric:: Example output

.. code-block:: text

   ID,ENTRYTYPE,title,year
   sample2024,article,An example paper,2024

.. code-block:: python

   from bibliography_io import to_string, write

   text = to_string(records, format="csv", sort_fields=False)
   write(records, path="references.csv", sort_by_id=False)

Preferred bibliography columns appear first; other columns are alphabetical by
default. ``sort_fields=False`` preserves field insertion order, and
``sort_by_id=False`` preserves record input order. CSV export needs no optional
dependencies.
