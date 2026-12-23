Load RDF (Zotero)
=================

Zotero RDF is the RDF/XML format of Zotero's "Zotero RDF" export and uses the
``.rdf`` suffix (or ``format="rdf"``). It is a read-only input format; writing
is unsupported.

.. rubric:: Example file

.. code-block:: xml

   <rdf:RDF
    xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
    xmlns:z="http://www.zotero.org/namespaces/export#"
    xmlns:dcterms="http://purl.org/dc/terms/"
    xmlns:bib="http://purl.org/net/biblio#"
    xmlns:foaf="http://xmlns.com/foaf/0.1/"
    xmlns:dc="http://purl.org/dc/elements/1.1/"
    xmlns:prism="http://prismstandard.org/namespaces/1.2/basic/">
       <bib:Article rdf:about="https://doi.org/10.1234/example">
           <z:itemType>journalArticle</z:itemType>
           <dcterms:isPartOf rdf:resource="urn:issn:1234-5678"/>
           <bib:authors>
               <rdf:Seq>
                   <rdf:li>
                       <foaf:Person>
                           <foaf:surname>Doe</foaf:surname>
                           <foaf:givenName>Jane</foaf:givenName>
                       </foaf:Person>
                   </rdf:li>
               </rdf:Seq>
           </bib:authors>
           <dc:title>An example paper</dc:title>
           <dc:date>2024-03-15</dc:date>
       </bib:Article>
       <bib:Journal rdf:about="urn:issn:1234-5678">
           <dc:title>Journal of Examples</dc:title>
           <prism:volume>12</prism:volume>
           <dc:identifier>DOI 10.1234/example</dc:identifier>
       </bib:Journal>
   </rdf:RDF>

.. code-block:: python

   from bibliography_io import load, load_raw

   parsed = load_raw("references.rdf")
   normalized = load("references.rdf")

Raw record shape
----------------

Each top-level node with a Zotero item type (``z:itemType``) is a record,
except attachments and notes. Journals and other top-level nodes, as well as
collections, are not records. Records follow the raw shape rules of
:doc:`xml`: namespace prefixes are removed (``dc:title`` becomes ``title``),
attributes are prefixed with ``@`` (``rdf:about`` becomes ``@about``), and
repeated elements become lists.

References to other top-level nodes (``rdf:resource``) are replaced by those
nodes, so a journal given by reference has the same shape as a journal nested
in the item, plus its ``@about``. Attachments (``link``) and notes
(``isReferencedBy``) are included the same way. References to other records,
such as related items (``relation``), and references that would repeat a node
already being expanded remain ``{"@resource": ...}``.

The example file gives this raw record:

.. code-block:: python

   {
       "@about": "https://doi.org/10.1234/example",
       "itemType": "journalArticle",
       "isPartOf": {
           "Journal": {
               "@about": "urn:issn:1234-5678",
               "title": "Journal of Examples",
               "volume": "12",
               "identifier": "DOI 10.1234/example",
           }
       },
       "authors": {
           "Seq": {"li": {"Person": {"surname": "Doe", "givenName": "Jane"}}}
       },
       "title": "An example paper",
       "date": "2024-03-15",
   }

Malformed XML, other root elements than ``rdf:RDF``, and RDF without Zotero
items raise ``ParseError``. Empty input returns an empty list.

Normalized loading
------------------

``load()`` and ``loads()`` assign sequential IDs (``000001``, ``000002``, ...)
and map the item type to ``ENTRYTYPE``:

.. list-table::
   :header-rows: 1

   * - Item type
     - ``ENTRYTYPE``
   * - ``journalArticle``, ``magazineArticle``, ``newspaperArticle``
     - ``article``
   * - ``book``
     - ``book``
   * - ``bookSection``, ``encyclopediaArticle``, ``dictionaryEntry``
     - ``incollection``
   * - ``conferencePaper``
     - ``inproceedings``
   * - ``thesis``
     - ``phdthesis``
   * - ``report``
     - ``techreport``
   * - ``manuscript``
     - ``unpublished``
   * - ``computerProgram``
     - ``software``
   * - ``dataset``
     - ``dataset``
   * - other item types
     - ``misc``

The container is the first ``isPartOf`` node that is not a ``Series`` or a
``Part`` (section), such as the ``Journal`` of an article or the ``Book`` of
a book section. Paths are relative to the item.

.. list-table::
   :header-rows: 1

   * - Field
     - Source
   * - ``title``
     - first ``title``
   * - ``journal`` or ``booktitle``
     - container ``title``: ``journal`` for articles, otherwise ``booktitle``;
       without a container title, further item titles (older exports)
   * - ``author``, ``editor``
     - ``authors`` and ``editors`` as ``surname, givenName`` (or
       ``givenname``)
   * - other creators
     - other creator lists in their singular snake_case name, for example
       ``seriesEditors`` as ``series_editor``
   * - ``journal_abbreviation``, ``volume``, ``number``
     - ``alternative``, ``volume``, ``number`` of the item or container
   * - ``doi``, ``isbn``, ``issn``
     - ``identifier`` values starting with ``DOI``, ``ISBN``, or ``ISSN``, in
       the item or container
   * - ``accession_number``, ``url``
     - other ``identifier`` values, ``identifier/URI/value``
   * - ``year``, ``date``
     - year of ``date``, ``date`` as written
   * - ``keywords``, ``call_number``
     - ``subject`` text and ``subject/AutomaticTag/value``,
       ``subject/LCC/value``
   * - ``publisher``, ``institution``, or ``school``
     - ``publisher/Organization/name``: ``institution`` for reports,
       ``school`` for theses, otherwise ``publisher``
   * - ``address``
     - ``publisher/Organization/adr/Address/locality``
   * - ``series``, ``series_title``, ``series_text``, ``series_number``
     - ``title``, ``alternative``, ``description``, and ``identifier`` of the
       ``Series`` of the item or container
   * - ``section``, ``conference_name``
     - ``Part`` title, ``presentedAt/Conference/title``
   * - ``extra``, ``access_date``, ``archive_location``
     - ``description`` (Zotero's Extra field), ``dateSubmitted``, ``coverage``
   * - other text fields
     - their snake_case name, for example ``shortTitle`` as ``short_title``,
       ``libraryCatalog`` as ``library_catalog``, and ``citationKey`` as
       ``citation_key``

Data without a mapping, such as attachments (``link``), notes
(``isReferencedBy``), and related items (``relation``), is dropped. One
``UserWarning`` per load lists the paths of the dropped data. Use the raw
loaders to access it, or a source extension that normalizes it (see
:doc:`../source_extensions`).
