Load CSV
========

CSV files use ``.csv``. The first row contains column names; each following row
is a record. Raw loading preserves the source headers and string values.

.. rubric:: Example file

.. code-block:: text

   ID,ENTRYTYPE,title,author,year
   sample2024,article,An example paper,"Doe, Jane and Smith, John",2024

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.csv")
   normalized = load("references.csv")
   from_text = loads_raw("ID,title\nsample2024,Example\n", format="csv")

``load()`` applies tabular field aliases and normalization. It may assign
sequential IDs when the input has no ID column.
