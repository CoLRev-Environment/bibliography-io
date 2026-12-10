Write JSON
==========

JSON output uses a ``.json`` path or ``to_string(..., format="json")``. Select
one of two flavors with ``json_flavor``.

Records flavor
--------------

The default ``json_flavor="records"`` writes an array of record objects and
preserves JSON-compatible field values.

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

   from bibliography_io import to_string, write

   text = to_string(records, format="json")
   write(records, path="references.json", sort_by_id=False)

Records sort by ID by default; use ``sort_by_id=False`` to preserve input order.

CSL JSON flavor
---------------

Pass ``json_flavor="csl"`` to map common bibliography fields to CSL variables.
The output is an array of CSL items with required ``id`` and ``type`` values.
Fields without a direct CSL mapping are preserved in the CSL ``custom`` object.
Unsupported CSL item types or invalid name/date values raise
``SerializationError``.

.. code-block:: json

   [
     {
       "id": "sample2024",
       "type": "article-journal",
       "author": [{"family": "Doe", "given": "Jane"}],
       "title": "An example paper",
       "container-title": "Journal of Examples",
       "issued": {"date-parts": [[2024]]},
       "custom": {"colrev_origin": ["source/123"]}
     }
   ]

.. code-block:: python

   from bibliography_io import to_string, write

   csl_text = to_string(records, format="json", json_flavor="csl")
   write(records, path="references-csl.json", json_flavor="csl")

The CSL output follows the `CSL JSON input schema
<https://resource.citationstyles.org/schema/v1.0/input/json/csl-data.json>`_.
