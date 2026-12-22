<div align="center">

<img src="https://raw.githubusercontent.com/CoLRev-Environment/bibliography-io/main/docs/_static/bibliography_io_logo.png" alt="bibliography-io logo" width="400">

# bibliography-io

[![PyPI - Version](https://img.shields.io/pypi/v/bibliography-io?color=blue)](https://pypi.org/project/bibliography-io/)
![PyPI - Python Version](https://img.shields.io/pypi/pyversions/bibliography-io)
[![License](https://img.shields.io/github/license/CoLRev-Environment/bibliography-io)](https://github.com/CoLRev-Environment/bibliography-io/blob/main/LICENSE)
[![GitHub Actions](https://img.shields.io/github/actions/workflow/status/CoLRev-Environment/bibliography-io/ci.yml?label=tests)](https://github.com/CoLRev-Environment/bibliography-io/actions/workflows/ci.yml)
[![Documentation](https://img.shields.io/github/actions/workflow/status/CoLRev-Environment/bibliography-io/docs.yml?label=docs)](https://github.com/CoLRev-Environment/bibliography-io/actions/workflows/docs.yml)

</div>

`bibliography-io` addresses the distinct requirements of bibliographic data management throughout literature reviews: robust ingestion of heterogeneous source data and efficient, reproducible management of primary records.

These stages have different priorities:

- **Ingestion and normalization adapt source data for processing.** `load()` parses and normalizes supported formats, with optional source-specific rules from installed source adapters.
- **Primary data management prioritizes efficiency and reproducibility.** Normalized records follow a consistent schema with unique IDs. Frequent reading and writing require efficient dictionary-based access, partial header loading, targeted updates, and deterministic serialization that avoids meaningless Git diffs.

Accordingly, `bibliography-io` distinguishes ingestion and primary-data interfaces:

- **`load()`** — Ingest and normalize source files into ID-keyed records.
- **`load_primary()` and `write_primary()`** — Read, validate, and save curated primary BibTeX records.

Unlike format-specific libraries with differing internal representations, `bibliography-io` provides a common record structure across input formats, enabling source-independent processing in subsequent literature review steps.

The package also minimizes dependencies, requiring specialized packages (e.g., for Excel or GROBID-based extraction) only when needed, facilitating integration into diverse literature review workflows.

<!--
**Guiding principle:** Forgiving at the boundaries, strict in the core, and reproducible by design.
-->

## Installation

Install the base package with:

```shell
pip install bibliography-io
```

Optional Markdown/GROBID setup is described in the [Load Markdown guide](https://colrev-environment.github.io/bibliography-io/raw_data/markdown.html).
Excel support and pandas-backed DataFrame helpers are covered in the
[Load Excel](https://colrev-environment.github.io/bibliography-io/raw_data/excel.html),
[Write Excel](https://colrev-environment.github.io/bibliography-io/exports/excel.html),
and [API reference](https://colrev-environment.github.io/bibliography-io/api.html).

## Usage

```python
from bibliography_io import load, load_primary, write, write_primary

# Raw data: ingest search results from different sources.
provider_a_records = load("provider_a.ris", format="ris")
provider_b_records = load("provider_b.txt", format="ris")
provider_c_records = load("provider_c.csv", format="csv")

# Resolve duplicate IDs before combining.
records = {
    **provider_a_records,
    **provider_b_records,
    **provider_c_records,
}
write_primary(records, path="primary.bib")

# Primary data: process records for the main review.
records = load_primary("primary.bib")
# Screen records, extract data, and update the records as needed.
write_primary(records, path="primary.bib")

# Export: create reports or files for other software.
write(records, path="review-report.xlsx")
write(records, path="references.enl")
```

Search-result files are typically ingested once. `load(..., format=...)`
normalizes supported formats into a common, ID-keyed structure. Some providers
save RIS exports with a `.txt` suffix; pass `format="ris"`, since `.txt` is
otherwise read as EndNote tagged text. The mappings should have unique IDs
across sources; dictionary unpacking uses the later
mapping's record if IDs collide. Resolve collisions before writing primary data.
After ingestion, use `load_primary()` and `write_primary()` for review, and
regular `write()` for exports. See the
[format guides](https://colrev-environment.github.io/bibliography-io/) for details.

### Format support

| Format | Read files | Write files | String APIs |
| --- | --- | --- | --- |
| BibTeX (`.bib`) | Yes | Yes | `loads_raw()` / `to_string()` |
| RIS (`.ris`) | Yes | Yes | `loads_raw()` / `to_string()` |
| ENL / EndNote (`.enl`) | Yes | Yes | `loads_raw()` / `to_string()` |
| NBIB (`.nbib`) | Yes | Yes | `loads_raw()` / `to_string()` |
| JSON (`.json`) | Yes | Yes | `loads_raw()` / `to_string()` |
| CSV (`.csv`) | Yes | Yes | `loads_raw()` / `to_string()` |
| Excel (`.xls`, `.xlsx`) | Yes | Yes | File APIs only |
| Markdown (`.md`) | Yes (`markdown` extra) | Yes (tables) | `loads_raw()` / `to_string()` |
| XML: EndNote, PubMed, MODS (`.xml`) | Yes | No | `loads_raw()` |

Markdown table writing is built into bibliography-io.
Markdown reference-list parsing requires the optional Markdown extra and a
GROBID service started by the caller. See the [Load Markdown guide](https://colrev-environment.github.io/bibliography-io/raw_data/markdown.html) for setup instructions.

JSON writing supports two flavors. The default `json_flavor="records"` writes a
JSON array of record objects. Use `json_flavor="csl"` to write CSL JSON, mapping
common bibliography fields to CSL variables and preserving fields without a
direct CSL mapping in the CSL `custom` object.

See the [documentation](https://colrev-environment.github.io/bibliography-io/)
for installation details, usage examples, and the generated API reference.

## Development

See the [development documentation](https://colrev-environment.github.io/bibliography-io/development.html)
for test, lint, and documentation build instructions.

## Related Python Libraries

The following libraries support additional bibliographic formats, conversion workflows, and reference extraction:

- [**BibtexParser**](https://github.com/sciunto-org/python-bibtexparser) — A lightweight, actively maintained library for reading, writing, and modifying `.bib` files. Supports customizable parsing, field transformations, and BibTeX writing. Best suited for general-purpose BibTeX processing.
- [**Pybtex**](https://pybtex.org/) — A bibliography processing library that supports BibTeX parsing, citation formatting, and conversion between bibliography formats. Provides extensible formatting styles and output formats such as LaTeX, HTML, and plain text. Best suited for generating formatted references.
- [**biblib**](https://pypi.org/project/biblib/) — A library for managing bibliographic databases, including merging entries, accessing metadata, and retrieving references using DOI or ISBN identifiers. Useful for building custom bibliography management workflows, although its last PyPI release was in 2018.
- [**rispy**](https://github.com/MrTango/rispy) — A lightweight Python library for reading and writing RIS files. Supports configurable tag mappings and custom parsers/writers. Best suited for standalone RIS processing.
- [**pybtexris**](https://pypi.org/project/pybtexris/) — A Pybtex plugin for reading RIS files and converting them into formats such as BibTeX. Also supports bibliography formatting through Pybtex.
- [**pybtexnbib**](https://pypi.org/project/pybtexnbib/) — A Pybtex plugin for parsing PubMed/MEDLINE (`.nbib`) files. Useful for integrating PubMed references into BibTeX and other bibliography workflows.
- [**nbib**](https://pypi.org/project/nbib/) - A parser of nbib citation formats.
- [**endnote-utils**](https://pypi.org/project/endnote-utils/) — A utility for converting EndNote XML and RIS records to CSV, JSON, and Excel formats. Also provides command-line tools for bibliographic data processing.
- [**Biopython (Bio.Medline)**](https://biopython.org/) — Provides parsers for MEDLINE-formatted records, including PubMed exports. Best suited for biomedical literature processing.
- [**pubmed-parser**](https://github.com/titipata/pubmed_parser) — A Python library for extracting structured metadata from PubMed and PubMed Central XML datasets. Particularly useful for large-scale biomedical literature analysis.

## License

This project is distributed under the [MIT License](LICENSE).
