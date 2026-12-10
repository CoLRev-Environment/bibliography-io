Write Markdown
==============

Markdown table writing is built in and does not require the Markdown extra.
Use ``write()`` for a ``.md`` file or ``to_string()`` with ``format="md"``.

.. rubric:: Example output

.. code-block:: markdown

   | ID | title | year |
   | --- | --- | --- |
   | sample2024 | An example paper | 2024 |

.. code-block:: python

   from bibliography_io import to_string, write

   text = to_string(records, format="md")
   write(records, path="references.md")

Preferred bibliography columns appear first; other columns are alphabetical by
default. Vertical bars are escaped and embedded newlines become spaces.
``sort_fields=False`` preserves field order, and ``sort_by_id=False`` preserves
record order. Markdown reference-list parsing is separate and documented under
:doc:`../raw_data/markdown`.
