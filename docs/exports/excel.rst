Write Excel
===========

Excel writing supports ``.xlsx`` files only and requires the optional ``excel``
extra:

.. code-block:: console

   python -m pip install "bibliography-io[excel]"

.. rubric:: Example worksheet

The output worksheet has a header row followed by one row per record.

.. list-table:: Example output
   :header-rows: 1

   * - ID
     - ENTRYTYPE
     - title
     - year
   * - sample2024
     - article
     - An example paper
     - 2024

.. code-block:: python

   from bibliography_io import write

   write(records, path="references.xlsx", sort_by_id=False)

The writer sizes columns to their contents. Preferred bibliography columns
come first; set ``sort_fields=False`` to preserve input field order and
``sort_by_id=False`` to preserve record order. Writing legacy ``.xls`` files is
unsupported.
