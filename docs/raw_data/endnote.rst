Load ENL/ENW (EndNote)
======================

EndNote tagged format uses percent-prefixed field codes. The ENL, ENW, and TXT
variants are parsed separately and have different normalized field mappings.

ENL (``.enl``)
--------------

ENL files usually use the ``.enl`` suffix. Raw loading preserves tags and
repeated values.

.. rubric:: Example file

.. code-block:: text

   %0 Journal Article
   %T An example paper
   %A Doe, Jane
   %A Smith, John
   %B Journal of Examples
   %D 2024

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.enl")
   normalized = load("references.enl")
   from_text = loads_raw("%0 Journal Article\n%T Example", format="enl")

Blank lines separate records. When records are joined without a blank line, a
second ``%0`` in a record that began with ``%0`` starts a new record. If the
record began with another tag, the record boundary is unclear, and loading
raises ``ParseError`` naming the line. A tag without a value, such as a bare
``%0``, is read as an empty value. A line without a tag continues the previous
value and is joined to it with a newline; lines before the first tag of a
record are ignored. A tag is ``%`` and one letter or digit followed by
whitespace or the end of the line, so text such as ``%50 of`` continues the
previous value.

Repeated tags such as ``%A`` appear as lists in raw records. Raw records receive
no ``ID`` or ``ENTRYTYPE``. Normalized loading maps known field codes and
assigns sequential IDs (``000001``, ``000002``, ...). Reference types map to
``ENTRYTYPE`` as for ENW (see the table below), ignoring surrounding
whitespace; ``Inproceedings``, which earlier versions of the ENL writer wrote,
maps to ``inproceedings``. Records with an unknown, empty, or missing reference
type (``%0``) are ``misc``. ``%K`` values are split into keywords at line
breaks.

EndNote import (``.enw``)
-------------------------

ENW is EndNote's tagged import format, offered as "EndNote" export by Google
Scholar, the ACM Digital Library, many publishers, and EndNote itself. It is a
read-only input format; writing is unsupported.

.. rubric:: Example file

.. code-block:: text

   %0 Journal Article
   %T An example paper
   %A Doe, Jane
   %A Smith, John
   %J Journal of Examples
   %@ 1234-5678
   %D 2024
   %K first keyword
   second keyword

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.enw")
   normalized = load("references.enw")
   from_text = loads_raw("%0 Journal Article\n%T Example", format="enw")

Raw loading keeps every tag, including punctuation tags such as ``%@``, as
written. Repeated tags become lists. Blank lines separate records. When records
are joined without a blank line, a second ``%0`` in a record that began with
``%0`` starts a new record; if the record began with another tag, loading
raises ``ParseError`` naming the line. A line without a tag continues the
previous value and is joined to it with a newline; lines before the first tag
of a record are ignored. A tag is ``%`` and one
character followed by whitespace or the end of the line, so text such as
``%50 of`` continues the previous value. Raw records receive no ``ID`` or
``ENTRYTYPE``.

Normalized loading assigns sequential IDs (``000001``, ``000002``, ...) and
maps the reference type (``%0``) to ``ENTRYTYPE``:

.. list-table::
   :header-rows: 1

   * - Reference type
     - ``ENTRYTYPE``
   * - Journal Article, Electronic Article, Magazine Article, Newspaper Article
     - ``article``
   * - Book, Edited Book, Electronic Book
     - ``book``
   * - Book Section, Electronic Book Section
     - ``incollection``
   * - Conference Paper, Conference Proceeding, Conference Proceedings
     - ``inproceedings``
   * - Thesis
     - ``phdthesis``
   * - Report
     - ``techreport``
   * - Manuscript, Unpublished Work
     - ``unpublished``
   * - Computer Program
     - ``software``
   * - Dataset
     - ``dataset``
   * - other or missing types
     - ``misc``

EndNote's documented tags map to these fields:

.. list-table::
   :header-rows: 1

   * - Tags
     - Fields
   * - ``%T``, ``%A``, ``%E``, ``%D``, ``%8``
     - ``title``, ``author``, ``editor``, ``year``, ``date``
   * - ``%J``, ``%S``
     - ``journal``, ``series``
   * - ``%B``
     - ``journal`` for articles, ``series`` for books, otherwise ``booktitle``
   * - ``%V``, ``%N``, ``%P``, ``%7``, ``%&``, ``%6``
     - ``volume``, ``number``, ``pages``, ``edition``, ``section``,
       ``number_of_volumes``
   * - ``%I``, ``%C``
     - ``publisher``, ``address``
   * - ``%@``
     - ``issn`` for articles, otherwise ``isbn``
   * - ``%R``, ``%U``, ``%>``
     - ``doi``, ``url``, ``file_attachments``
   * - ``%X``, ``%K``, ``%G``, ``%Z``
     - ``abstract``, ``keywords``, ``language``, ``note``
   * - ``%H``, ``%Y``, ``%?``
     - ``translated_author``, ``tertiary_author``, ``subsidiary_author``
   * - ``%Q``, ``%!``, ``%9``
     - ``translated_title``, ``short_title``, ``type_of_work``
   * - ``%+``, ``%F``, ``%L``, ``%M``
     - ``author_address``, ``label``, ``call_number``, ``accession_number``
   * - ``%W``, ``%~``
     - ``database_provider``, ``database_name``
   * - ``%(``, ``%)``, ``%*``, ``%^``, ``%<``
     - ``original_publication``, ``reprint_edition``, ``reviewed_item``,
       ``caption``, ``research_notes``
   * - ``%[``, ``%=``
     - ``access_date``, ``last_modified_date``
   * - ``%1``–``%4``, ``%#``, ``%$``, ``%]``
     - ``custom1``–``custom7``

Name lists are joined with ``and``, ``%K`` values are split into keywords at
line breaks, and ``%D`` is reduced to its four-digit year when it contains
one. Undocumented tags keep their tag as the field name.

EndNote tagged text (``.txt``)
------------------------------

EndNote tagged text uses the ``.txt`` suffix. It is a read-only input format
with normalization rules distinct from ENL.

.. rubric:: Example file

.. code-block:: text

   %0 Journal Article
   %T An example paper
   %A Doe, Jane
   %D 2024
   %8 May 1, 2024

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.txt")
   normalized = load("references.txt")
   from_text = loads_raw("%0 Journal Article\n%T Example", format="txt")

Normalized loading maps ``%T`` and ``%A`` to bibliography fields and assigns
sequential IDs (``000001``, ``000002``, ...). The ``%0``
reference type is retained as a normalized ``type`` field and ``%8`` maps to
``date``. Writing is unsupported; for ENL output, see :doc:`../exports/enl`.
