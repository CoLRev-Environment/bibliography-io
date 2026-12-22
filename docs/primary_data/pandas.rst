pandas
======

``load_primary_df()`` loads primary BibTeX records into a pandas DataFrame, for
example to summarize screening decisions or compare fields across records. The
DataFrame is a view of the primary data: records remain stored in BibTeX and
are changed with ``load_primary()`` and ``write_primary()``.

pandas is provided by the optional ``excel`` extra:

.. code-block:: console

   python -m pip install "bibliography-io[excel]"

Without pandas, ``load_primary_df()`` raises
``OptionalBackendUnavailableError``.

.. code-block:: python

   from bibliography_io import load_primary_df

   df = load_primary_df("primary.bib", list_fields=["colrev_origin"])
   df["ENTRYTYPE"].value_counts()

Rows are indexed by record ID, and each field becomes a column, including
``ID`` and ``ENTRYTYPE``. ``load_primary_df()`` accepts the same options as
``load_primary()``: ``header_only=True`` reads only primary header fields, and
fields declared with ``mapping_fields`` or ``list_fields`` keep their
dictionary or list values in the DataFrame cells. Like other primary-data
loading, it supports BibTeX only.

Fields that a record does not contain are ``NaN`` in the DataFrame. Because
``write_primary()`` requires string values for ordinary fields, do not pass
DataFrame rows back for writing; load and save records with ``load_primary()``
and ``write_primary()`` instead. See :doc:`bibtex` for the primary-data
contract.
