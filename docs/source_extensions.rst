Source extensions
=================

Search systems export bibliographic data with their own conventions. Source
extensions adapt ``load()`` and ``loads()`` to these conventions, for example by
repairing a provider's BibTeX export or mapping its document types to entry
types. Extensions are optional: without a selected source, bibliography-io
applies generic normalization and does not require CoLRev.

Using source extensions
-----------------------

Select an extension by passing its endpoint as ``source``:

.. code-block:: python

   from bibliography_io import load

   records = load("scopus.bib", source="colrev.scopus")

The ``colrev.scopus`` extension repairs Scopus BibTeX exports before parsing and
maps Scopus document types, such as ``Conference Paper``, to entry types, such
as ``inproceedings``. The optional ``source_version`` argument labels the
provider's export version and is passed to the extension; it defaults to
``None``.

Extensions are provided by CoLRev search-source packages. Install CoLRev and the
package for the source:

.. code-block:: console

   python -m pip install colrev
   colrev install colrev.scopus

The endpoint is the package name, such as ``colrev.scopus`` or
``colrev.web_of_science``. The `CoLRev package overview
<https://colrev-environment.github.io/colrev/manual/packages.html>`_ lists the
available search-source packages.

With ``source``, the extension's preprocessing and normalization replace the
generic normalization. ``loads()`` also accepts ``source`` for text input; Excel
files require ``load()`` with a path. The raw APIs, ``load_raw()`` and
``loads_raw()``, do not apply extensions and return parser-level records.

If no installed package provides the requested endpoint,
``OptionalBackendUnavailableError`` is raised. If several installed packages
declare the same endpoint, ``BackendExecutionError`` is raised.

Developing source extensions
----------------------------

An extension is a class with a unique ``endpoint`` and hooks that
bibliography-io calls on the class, so the hooks are class methods.
``normalize()`` is required; ``preprocess()`` and ``preprocess_file()`` are
optional. CoLRev search-source packages subclass CoLRev's
``SearchSourcePackageBaseClass``, which provides default hooks: preprocessing
returns the input unchanged, and normalization assigns IDs where needed, ensures
they are unique, and indexes the records.

The following extension subclasses the CoLRev base class and overrides
``normalize()``:

.. code-block:: python

   from colrev.package_manager.package_base_classes import (
       SearchSourcePackageBaseClass,
   )


   class ExampleSearchSource(SearchSourcePackageBaseClass):
       endpoint = "example.source"

       @classmethod
       def normalize(
           cls,
           records: list[dict],
           *,
           format: str,
           source_version: str | None,
       ) -> dict[str, dict]:
           for record in records:
               if record.get("document_type") == "Conference Paper":
                   record["ENTRYTYPE"] = "inproceedings"
           return super().normalize(
               records, format=format, source_version=source_version
           )

A complete CoLRev package also implements the base class's other methods, such
as ``search()``; bibliography-io does not call them, so they are omitted here.

A plain class without CoLRev also works. It defines ``endpoint`` and the hooks
itself, including assigning record IDs in ``normalize()``.

Registration
~~~~~~~~~~~~

Register the class in the ``colrev`` entry-point group under the
``search_source`` name in the package's ``pyproject.toml``:

.. code-block:: toml

   [project.entry-points.colrev]
   search_source = "example_package.source:ExampleSearchSource"

Entry points exist only for installed packages. During development, install the
package, for example with ``python -m pip install -e .``, before calling
``load(..., source="example.source")``.

Bibliography-io selects the class by its ``endpoint``. CoLRev's
``source_identifier`` describes a source record's unique-ID field and is not
used by bibliography-io to choose a package.

Loading pipeline
~~~~~~~~~~~~~~~~

Bibliography-io owns the loading pipeline; extensions only supply the hooks.
With ``source``, ``load()`` and ``loads()``:

1. Resolve the format and discover the class for the requested endpoint.
2. Apply ``preprocess()`` to text input or ``preprocess_file()`` to file-based
   input.
3. Parse raw records using the format parser.
4. Apply ``normalize()`` and return the records as an ID-indexed mapping.

Each hook receives ``format`` and the optional ``source_version``. The format
identifies the input representation, while the source version identifies
provider-specific export conventions.

Hooks
~~~~~

Text input uses ``preprocess()`` before parsing:

.. code-block:: python

   @classmethod
   def preprocess(
       cls, text: str, *, format: str, source_version: str | None
   ) -> str:
       return text

Its default implementation returns the input text unchanged. This hook applies
to text formats such as BibTeX, RIS, CSV, and NBIB.

File-based input uses ``preprocess_file()`` before parsing:

.. code-block:: python

   @classmethod
   def preprocess_file(
       cls,
       path: Path,
       *,
       format: str,
       source_version: str | None,
       output_dir: Path,
   ) -> Path:
       return path

Its default implementation returns the original path. It is currently used for
Excel formats, whose binary workbooks are parsed from a path rather than text.
If a package transforms a file, it must leave the original unchanged, write the
transformed file under ``output_dir``, and return that file's path. The returned
path must exist and be either the original file or inside ``output_dir``.
Bibliography-io parses it before cleaning up the temporary directory, including
when parsing or a later hook raises an error.

After parsing, bibliography-io calls ``normalize()``:

.. code-block:: python

   @classmethod
   def normalize(
       cls,
       records: list[dict],
       *,
       format: str,
       source_version: str | None,
   ) -> dict[str, dict]:
       ...

The hook receives parser-level records and returns a mapping keyed by record
ID. Each key must be a non-empty string matching that record's ``ID`` field.
Bibliography-io validates and returns this ID-indexed mapping from ``load()`` or
``loads()``. Source-specific field mapping and value transformation belong in
this hook. The hook must normalize field names; before return, bibliography-io
converts every non-string field value to a string, so callers can rely on
normalized string-valued fields from ``load()`` and ``loads()`` regardless of
the hook's intermediate value types. A class without ``normalize()`` raises
``UnsupportedFormatError``.

For the public function signatures and return types, see :doc:`api`. For an
end-to-end search-import and review example, see :doc:`index`.
