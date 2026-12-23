Load XML (EndNote, PubMed, MODS)
================================

XML files use the ``.xml`` suffix (or ``format="xml"``). Three XML variants
are supported. The loader detects which one it is reading from the file's
root element:

.. list-table::
   :header-rows: 1

   * - Variant
     - Root element
     - Records
   * - EndNote XML
     - ``xml``
     - each ``records/record``
   * - PubMed XML
     - ``PubmedArticleSet``
     - each ``PubmedArticle`` and ``PubmedBookArticle``
   * - MODS
     - ``modsCollection`` or ``mods``
     - each ``mods`` (a ``mods`` root is a single record)

Other root elements and malformed XML raise ``ParseError``. Empty input and
collections without records return an empty list. PubMed ``DeleteCitation``
elements are not bibliographic records and are skipped.

``load_raw()`` and ``loads_raw()`` return the complete record structure.
``load()`` and ``loads()`` map each variant to bibliography fields (see
`Normalized loading`_). Writing XML is unsupported.

Raw record shape
----------------

Every record element becomes a dictionary using the same rules for all three
variants:

- Child elements become keys. Repeated child elements become lists; a single
  occurrence stays a scalar value.
- Elements containing only text become strings. Whitespace between elements
  is ignored.
- Attributes become keys prefixed with ``@``. When an element has both
  attributes and text, the text is stored under ``#text``.
- Namespace URIs are removed from element and attribute names. For example,
  MODS ``titleInfo`` stays ``titleInfo`` and ``xlink:href`` becomes ``@href``.
- Inline formatting is flattened to text: EndNote ``style`` runs, PubMed
  ``i``, ``b``, ``u``, ``sup`` and ``sub``, and any element mixing text with
  child elements. Superscripts and subscripts are kept as ``<sup>`` and
  ``<sub>`` markup, so ``10<sup>3</sup>`` and EndNote runs with a
  ``superscript`` face both become ``"10<sup>3</sup>"``. Other formatting is
  dropped.

Records receive no ``ID`` or ``ENTRYTYPE``.

.. code-block:: python

   from bibliography_io import load, load_raw, loads_raw

   parsed = load_raw("references.xml")
   normalized = load("references.xml")
   from_text = loads_raw(
       '<mods xmlns="http://www.loc.gov/mods/v3">'
       "<titleInfo><title>Example</title></titleInfo></mods>",
       format="xml",
   )

Normalized loading
------------------

``load()`` and ``loads()`` assign sequential IDs (``000001``, ``000002``, ...)
in source order and map the fields listed below. Repeated values follow the
generic rules: author and editor names are separated by ``and``, keywords by
semicolons. Superscript and subscript markup is kept in field values.

Data without a mapping is dropped. One ``UserWarning`` per load lists the
paths of the dropped elements and attributes, for example
``MedlineCitation/MeshHeadingList`` or ``name/@type``. Use the raw loaders to
access that data.

EndNote XML
-----------

.. rubric:: Example file

.. code-block:: xml

   <?xml version="1.0" encoding="UTF-8" ?>
   <xml><records><record>
     <ref-type name="Journal Article">17</ref-type>
     <contributors><authors>
       <author><style face="normal" font="default" size="100%">Doe, Jane</style></author>
       <author><style face="normal" font="default" size="100%">Smith, John</style></author>
     </authors></contributors>
     <titles><title><style face="normal" font="default" size="100%">An example paper</style></title></titles>
   </record></records></xml>

.. rubric:: Raw record

.. code-block:: python

   {
       "ref-type": {"@name": "Journal Article", "#text": "17"},
       "contributors": {"authors": {"author": ["Doe, Jane", "Smith, John"]}},
       "titles": {"title": "An example paper"},
   }

.. rubric:: Normalized fields

.. list-table::
   :header-rows: 1

   * - Field
     - Source
   * - ``ENTRYTYPE``
     - ``ref-type/@name``, using the ENW reference-type mapping (see
       :doc:`endnote`); unknown types become ``misc``
   * - ``title``
     - ``titles/title``
   * - ``author``, ``editor``
     - ``contributors/authors/author``, ``contributors/secondary-authors/author``
   * - ``journal``, ``series``, or ``booktitle``
     - ``periodical/full-title`` and ``titles/secondary-title``: ``journal``
       for articles, ``series`` for books, otherwise ``booktitle``
   * - ``year``, ``date``
     - ``dates/year``, ``dates/pub-dates/date``
   * - ``volume``, ``number``, ``pages``, ``edition``, ``publisher``
     - elements of the same name
   * - ``address``
     - ``pub-location``
   * - ``issn`` or ``isbn``
     - ``isbn``: ``issn`` for articles, otherwise ``isbn``
   * - ``doi``, ``url``
     - ``electronic-resource-num``, ``urls/related-urls/url``
   * - ``abstract``, ``keywords``, ``language``
     - ``abstract``, ``keywords/keyword``, ``language``

PubMed XML
----------

.. rubric:: Example file

.. code-block:: xml

   <PubmedArticleSet><PubmedArticle>
     <MedlineCitation Status="MEDLINE" Owner="NLM">
       <PMID Version="1">12345678</PMID>
       <Article><ArticleTitle>Effects of <i>E. coli</i>.</ArticleTitle></Article>
     </MedlineCitation>
     <PubmedData><ArticleIdList>
       <ArticleId IdType="pubmed">12345678</ArticleId>
       <ArticleId IdType="doi">10.1234/example</ArticleId>
     </ArticleIdList></PubmedData>
   </PubmedArticle></PubmedArticleSet>

.. rubric:: Raw record

.. code-block:: python

   {
       "MedlineCitation": {
           "@Status": "MEDLINE",
           "@Owner": "NLM",
           "PMID": {"@Version": "1", "#text": "12345678"},
           "Article": {"ArticleTitle": "Effects of E. coli."},
       },
       "PubmedData": {
           "ArticleIdList": {
               "ArticleId": [
                   {"@IdType": "pubmed", "#text": "12345678"},
                   {"@IdType": "doi", "#text": "10.1234/example"},
               ]
           }
       },
   }

.. rubric:: Normalized fields

``PubmedArticle`` records become ``article`` entries. ``PubmedBookArticle``
records become ``incollection`` entries when they have an ``ArticleTitle``
(a chapter) and ``book`` entries otherwise. Paths for articles are relative
to ``MedlineCitation/Article``, and paths for books are relative to
``BookDocument``, unless stated otherwise.

.. list-table::
   :header-rows: 1

   * - Field
     - Articles
     - Books and chapters
   * - ``pmid``
     - ``MedlineCitation/PMID``
     - ``PMID``
   * - ``title``
     - ``ArticleTitle``
     - ``ArticleTitle``, or ``Book/BookTitle`` for books
   * - ``booktitle``
     - —
     - ``Book/BookTitle`` for chapters
   * - ``author``
     - ``AuthorList/Author`` as ``LastName, ForeName`` (``Initials`` without
       a fore name); ``CollectiveName`` as written
     - ``AuthorList`` without ``Type="editors"``; for books, also the
       ``Book/AuthorList``
   * - ``editor``
     - —
     - ``AuthorList`` and ``Book/AuthorList`` with ``Type="editors"``
   * - ``journal``, ``issn``
     - ``Journal/Title``, ``Journal/ISSN``
     - —
   * - ``volume``, ``number``
     - ``Journal/JournalIssue/Volume``, ``Journal/JournalIssue/Issue``
     - —
   * - ``year``
     - year in ``Journal/JournalIssue/PubDate`` (``Year`` or ``MedlineDate``)
     - year in ``Book/PubDate``
   * - ``pages``
     - ``Pagination/MedlinePgn``, otherwise ``StartPage--EndPage``
     - —
   * - ``publisher``, ``address``, ``isbn``
     - —
     - ``Book/Publisher/PublisherName``, ``Book/Publisher/PublisherLocation``,
       ``Book/Isbn``
   * - ``doi``
     - ``ArticleId`` with ``IdType="doi"`` in ``PubmedData/ArticleIdList``
       and ``ELocationID`` with ``EIdType="doi"``
     - ``ArticleId`` with ``IdType="doi"`` in ``ArticleIdList`` and
       ``PubmedBookData/ArticleIdList``
   * - ``abstract``
     - ``Abstract/AbstractText`` sections, joined as ``LABEL: text``
     - same
   * - ``keywords``, ``language``
     - ``MedlineCitation/KeywordList/Keyword``, ``Language``
     - ``KeywordList/Keyword``, ``Language``

For PubMed's tagged MEDLINE format, see :doc:`nbib`.

MODS
----

.. rubric:: Example file

.. code-block:: xml

   <modsCollection xmlns="http://www.loc.gov/mods/v3">
     <mods ID="doe2024">
       <titleInfo><title>An example paper</title></titleInfo>
       <name type="personal">
         <namePart type="given">Jane</namePart>
         <namePart type="family">Doe</namePart>
       </name>
       <identifier type="doi">10.1234/example</identifier>
     </mods>
   </modsCollection>

.. rubric:: Raw record

.. code-block:: python

   {
       "@ID": "doe2024",
       "titleInfo": {"title": "An example paper"},
       "name": {
           "@type": "personal",
           "namePart": [
               {"@type": "given", "#text": "Jane"},
               {"@type": "family", "#text": "Doe"},
           ],
       },
       "identifier": {"@type": "doi", "#text": "10.1234/example"},
   }

.. rubric:: Normalized fields

The host item is the ``relatedItem`` with ``type="host"``, such as the
journal of an article or the book of a chapter. ``ENTRYTYPE`` is taken from
the first record-level ``genre`` that matches a known value, in MARC or
Zotero spelling, for example ``journal article`` or ``journalArticle``
(``article``), ``book``, ``book chapter`` or ``bookSection``
(``incollection``), ``conference publication`` (``inproceedings``),
``thesis`` (``phdthesis``), ``report`` (``techreport``), ``software`` or
``computer program`` (``software``), and ``dataset`` (``dataset``).
Otherwise the host item decides: a conference publication gives
``inproceedings``; a periodical or academic journal genre, or
``continuing``/``serial`` issuance, gives ``article``; a book genre or
monographic issuance gives ``incollection``. Records without type
information become ``misc``.

.. list-table::
   :header-rows: 1

   * - Field
     - Source
   * - ``title``
     - ``titleInfo`` without ``type``, as ``nonSort title: subTitle``
   * - ``author``
     - ``name`` with an ``author``/``aut`` or ``creator``/``cre`` role, or
       without a role, as ``family, given`` name parts (untyped name parts
       otherwise)
   * - ``editor``
     - ``name`` with an ``editor``/``edt`` role, in the record or host item
   * - ``journal`` or ``booktitle``
     - host item title: ``journal`` for articles, otherwise ``booktitle``
   * - ``volume``, ``number``, ``pages``
     - host item ``part/detail`` with ``type`` ``volume`` or
       ``issue``/``number``, and ``part/extent`` as ``start--end`` or ``list``
   * - ``year``
     - year of the first of ``originInfo/dateIssued``, host ``part/date``, and
       host ``originInfo/dateIssued``
   * - ``publisher``, ``address``
     - ``originInfo/publisher``, ``originInfo/place/placeTerm`` (text), in the
       record or host item
   * - ``edition``
     - ``originInfo/edition``
   * - ``doi``, ``isbn``, ``issn``
     - ``identifier`` with the matching ``type``, in the record or host item
   * - ``url``, ``abstract``
     - ``location/url``, ``abstract``
   * - ``keywords``, ``language``
     - ``subject/topic``, ``language/languageTerm``
   * - ``series``
     - title of the ``relatedItem`` with ``type="series"``
