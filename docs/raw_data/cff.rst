Load CFF (Citation File Format)
===============================

The Citation File Format (CFF) describes how to cite software or a dataset,
usually in a ``CITATION.cff`` file. CFF files use the ``.cff`` suffix (or
``format="cff"``). CFF is a read-only input format; writing is unsupported.
CFF files are YAML, so loading them requires the optional ``cff`` extra, which
installs PyYAML:

.. code-block:: console

   python -m pip install "bibliography-io[cff]"

Missing PyYAML raises ``OptionalBackendUnavailableError``.

.. rubric:: Example file

.. code-block:: yaml

   cff-version: 1.2.0
   message: "If you use this software, please cite it as below."
   title: "ExampleTool: A toolkit for example workflows"
   authors:
     - family-names: Doe
       given-names: Jane
       orcid: "https://orcid.org/0000-0000-0000-0001"
   version: 1.10
   date-released: 2024-03-15
   identifiers:
     - type: doi
       value: 10.5281/zenodo.1234567
   repository-code: "https://github.com/example/exampletool"
   preferred-citation:
     type: article
     title: "ExampleTool: Example workflows made easy"
     authors:
       - family-names: Doe
         given-names: Jane
     journal: Journal of Examples
     year: 2024

.. code-block:: python

   from bibliography_io import load, load_raw

   parsed = load_raw("CITATION.cff")
   normalized = load("CITATION.cff")

Raw record shape
----------------

A CFF file describes one work, so raw loading returns one record: the YAML
mapping with its keys as written. All values are kept as the strings written in
the file, so a version such as ``1.10`` and dates are not converted. The
preferred citation and references remain nested in the record.

.. code-block:: python

   {
       "cff-version": "1.2.0",
       "message": "If you use this software, please cite it as below.",
       "title": "ExampleTool: A toolkit for example workflows",
       "authors": [
           {
               "family-names": "Doe",
               "given-names": "Jane",
               "orcid": "https://orcid.org/0000-0000-0000-0001",
           }
       ],
       "version": "1.10",
       "date-released": "2024-03-15",
       "identifiers": [{"type": "doi", "value": "10.5281/zenodo.1234567"}],
       "repository-code": "https://github.com/example/exampletool",
       "preferred-citation": {
           "type": "article",
           "title": "ExampleTool: Example workflows made easy",
           "authors": [{"family-names": "Doe", "given-names": "Jane"}],
           "journal": "Journal of Examples",
           "year": "2024",
       },
   }

Malformed YAML, several YAML documents in one file, and YAML without a
``cff-version`` key raise ``ParseError``. Empty input returns an empty list.

Normalized loading
------------------

``load()`` and ``loads()`` return one record with the ID ``000001`` for the
work the file describes. ``ENTRYTYPE`` is ``software`` or ``dataset``
according to ``type`` (``software`` if it is missing).

.. list-table::
   :header-rows: 1

   * - Field
     - Source
   * - ``author``, ``contact``
     - ``authors``, ``contact``: persons as ``name-particle family-names,
       name-suffix, given-names`` (for example, ``van Beethoven, Jr.,
       Ludwig``), organizations by ``name``, otherwise ``alias``
   * - ``doi``, ``url``
     - ``doi``, ``url``, otherwise the first ``identifiers`` entry of type
       ``doi`` or ``url``
   * - ``year``, ``date``
     - year of ``date-released``, ``date-released`` as written
   * - ``keywords``, ``license``
     - lists joined with ``;``
   * - other text fields
     - their names with underscores, for example ``title``, ``abstract``,
       ``version``, ``commit``, and ``repository-code`` as
       ``repository_code``

``cff-version`` and ``message`` describe the file rather than the work and are
not mapped. The example file gives this record:

.. code-block:: python

   {
       "000001": {
           "ID": "000001",
           "ENTRYTYPE": "software",
           "title": "ExampleTool: A toolkit for example workflows",
           "author": "Doe, Jane",
           "doi": "10.5281/zenodo.1234567",
           "year": "2024",
           "date": "2024-03-15",
           "version": "1.10",
           "repository_code": "https://github.com/example/exampletool",
       }
   }

Data without a mapping, such as author details other than names (for example,
``orcid`` and ``affiliation``), further identifiers, the preferred citation
(``preferred-citation``), and references (``references``), is dropped. One
``UserWarning`` per load lists the paths of the dropped data. Use the raw
loaders to access it, for example to cite the preferred citation instead of
the software, or a source extension that normalizes it (see
:doc:`../source_extensions`).
