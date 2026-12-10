Load JSON
=========

JSON bibliography input is an array of record objects in a ``.json`` file. Raw
loading preserves JSON values such as arrays, objects, numbers, booleans, and
``null``.

.. rubric:: Example file

.. code-block:: json

   [
     {
       "ID": "sample2024",
       "ENTRYTYPE": "article",
       "title": "An example paper",
       "metadata": {"rank": 1}
     }
   ]

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.json")
   normalized = load("references.json")
   from_text = loads_raw(
       '[{"ID":"sample2024","title":"Example"}]', format="json"
   )

JSON field aliases and generic normalization are applied by ``load()``. For
generic-record and CSL JSON output, see :doc:`../exports/json`.
