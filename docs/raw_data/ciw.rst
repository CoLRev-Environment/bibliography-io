Load CIW (Web of Science)
=========================

CIW is Web of Science's field-tagged export format. The "EndNote Desktop"
export saves it with the ``.ciw`` suffix; the "Plain text file" export saves
the same format as ``savedrecs.txt``. It is a read-only input format; writing
is unsupported.

.. rubric:: Example file

.. code-block:: text

   FN Clarivate Analytics Web of Science
   VR 1.0
   PT J
   AU Doe, J
      Smith, JA
   AF Doe, Jane
      Smith, John A
   TI An example paper with a title that Web of Science wraps
      onto a continuation line
   SO JOURNAL OF EXAMPLES
   DT Article
   DE first keyword; second keyword
   PY 2024
   BP 100
   EP 120
   UT WOS:000123456700001
   ER

   EF

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("savedrecs.ciw")
   normalized = load("savedrecs.ciw")
   plain_text = load("savedrecs.txt", format="ciw")
   from_text = loads_raw("PT J\nTI Example\nER", format="ciw")

The ``.txt`` suffix is read as EndNote tagged text by default, so pass
``format="ciw"`` for plain-text exports.

Raw loading keeps every tag as written. A tag is two characters at the start
of a line, followed by whitespace or the end of the line. Repeated tags become
lists. Indented lines continue the previous value; the indentation is removed
and the line is joined to the value with a newline. ``ER``, ``EF``, and blank
lines end records, and the ``FN`` and ``VR`` file header is skipped. Raw
records receive no ``ENTRYTYPE``; the ``ID`` key of a raw record is the Keywords
Plus tag, not a record ID.

Normalized loading assigns sequential IDs (``000001``, ``000002``, ...) and
maps the publication type (``PT``) and document type (``DT``) to
``ENTRYTYPE``. The first matching rule applies:

.. list-table::
   :header-rows: 1

   * - Publication type and document type
     - ``ENTRYTYPE``
   * - ``PT J`` (journal), including proceedings papers published in journals
     - ``article``
   * - ``PT C`` (conference), or a ``Proceedings Paper`` document type
     - ``inproceedings``
   * - ``Book Chapter`` document type
     - ``incollection``
   * - ``Book`` document type
     - ``book``
   * - other or missing types, such as patents (``PT P``)
     - ``misc``

Web of Science Core Collection tags map to these fields:

.. list-table::
   :header-rows: 1

   * - Tags
     - Fields
   * - ``AF``, ``AU``
     - ``author``, ``author_abbreviated``
   * - ``BF``, ``BA``
     - ``book_author``, ``book_author_abbreviated``
   * - ``CA``, ``GP``, ``BE``
     - ``group_author``, ``book_group_author``, ``editor``
   * - ``TI``, ``SO``
     - ``title``; ``journal`` for articles, otherwise ``booktitle``
   * - ``SE``, ``BS``
     - ``series``, ``series_subtitle``
   * - ``PY``, ``PD``, ``EA``, ``EY``
     - ``year``, ``publication_date``, ``early_access_date``,
       ``early_access_year``
   * - ``VL``, ``IS``, ``PN``, ``SU``, ``SI``, ``MA``
     - ``volume``, ``number``, ``part_number``, ``supplement``,
       ``special_issue``, ``meeting_abstract``
   * - ``BP`` and ``EP``, ``AR``, ``PG``, ``P2``
     - ``pages`` (``BP--EP``, or ``BP+`` when ``EP`` is ``+`` or ``&``),
       ``article_number``, ``page_count``, ``chapter_count``
   * - ``DI``, ``DL``, ``D2``, ``UR``
     - ``doi``, ``doi_link``, ``book_doi``, ``url``
   * - ``UT``, ``PM``, ``GA``
     - ``accession_number``, ``pmid``, ``document_delivery_number``
   * - ``SN``, ``EI``, ``BN``
     - ``issn``, ``eissn``, ``isbn``
   * - ``J9``, ``JI``
     - ``journal_abbreviation``, ``journal_iso_abbreviation``
   * - ``PU``, ``PI``, ``PA``
     - ``publisher``, ``address``, ``publisher_address``
   * - ``AB``, ``DE``, ``ID``, ``LA``, ``DT``
     - ``abstract``, ``keywords``, ``keywords_plus``, ``language``,
       ``document_type``
   * - ``CT``, ``CY``, ``CL``, ``SP``, ``HO``
     - ``conference_title``, ``conference_date``, ``conference_location``,
       ``conference_sponsors``, ``conference_host``
   * - ``C1``, ``C3``, ``RP``, ``EM``
     - ``author_address``, ``affiliations``, ``reprint_address``, ``email``
   * - ``RI``, ``OI``
     - ``researcher_id``, ``orcid``
   * - ``FU``, ``FP``, ``FX``
     - ``funding``, ``funding_name_preferred``, ``funding_text``
   * - ``CR``, ``NR``
     - ``cited_references``, ``cited_reference_count``
   * - ``TC``, ``Z9``, ``U1``, ``U2``
     - ``times_cited``, ``times_cited_all_databases``,
       ``usage_count_180_days``, ``usage_count_since_2013``
   * - ``WC``, ``WE``, ``SC``
     - ``wos_categories``, ``wos_index``, ``research_areas``
   * - ``OA``, ``HP``, ``HC``, ``DA``
     - ``open_access``, ``esi_hot_paper``, ``esi_highly_cited_paper``,
       ``export_date``

Name lists have one name per line and are joined with ``and``. When ``AF`` or
``BF`` is missing, ``author`` or ``book_author`` takes the abbreviated names.
``AB`` abstract paragraphs, ``C1`` addresses, and ``CR`` cited references
keep one item per line. Wrapped lines of other values, such as titles and
keywords, are joined with a space. An ending page of ``+`` or ``&`` marks an
article continued on non-consecutive pages, so ``BP 26`` with ``EP +`` becomes
``pages = "26+"``.
Undocumented tags keep their tag as the field name.
