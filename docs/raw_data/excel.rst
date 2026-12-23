Load Excel
==========

Excel workbooks with ``.xls`` and ``.xlsx`` suffixes can be loaded from files.
The first worksheet row supplies field names and each later row is a record.
Excel loading requires the optional ``excel`` extra:

.. code-block:: console

   python -m pip install "bibliography-io[excel]"

.. rubric:: Example worksheet

.. list-table::
   :header-rows: 1

   * - ID
     - ENTRYTYPE
     - title
     - year
   * - sample2024
     - article
     - An example paper
     - 2024

Excel is file-only; ``loads_raw()`` does not accept workbook contents as text.
Raw records preserve worksheet order. Each value keeps its cell's type, so an
integer stays an integer even when other cells in its column are blank; blank
cells are empty strings.

.. code-block:: python

   from bibliography_io import load, load_raw

   parsed = load_raw("references.xlsx")
   normalized = load("references.xlsx")

Missing Excel dependencies raise ``OptionalBackendUnavailableError``. See
:doc:`../exports/excel` for ``.xlsx`` writing.
