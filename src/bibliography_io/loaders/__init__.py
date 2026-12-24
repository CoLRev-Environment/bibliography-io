"""Format-specific loaders that convert input strings to bibliography records."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..exceptions import BackendExecutionError
from ..exceptions import DuplicateRecordIDError
from ..exceptions import MissingRecordIDError
from ..exceptions import OptionalBackendUnavailableError
from ..exceptions import ParseError
from ..exceptions import UnsupportedFormatError


def load_string(
    string: str,
    format: str,
    *,
    normalize: bool = True,
    mapping_fields: frozenset[str] = frozenset(),
    list_fields: frozenset[str] = frozenset(),
    location: str | Path = "<string>",
    header_only: bool = False,
    strict: bool = False,
) -> list[dict[str, Any]] | dict[str, dict[str, Any]]:
    """Load text through a format loader, using location for Markdown context.

    ``strict`` selects strict BibTeX parsing for primary data.
    """
    try:
        if format == "bib":
            from .bibtex import load_bibtex

            result = load_bibtex(
                string,
                mapping_fields=mapping_fields,
                list_fields=list_fields,
                normalize=False,
                header_only=header_only,
                strict=strict,
            )
        elif format == "ris":
            from .ris import load_ris

            result = load_ris(string, normalize=False)
        elif format == "enl":
            from .enl import load_enl

            result = load_enl(string, normalize=False)
        elif format == "enw":
            from .enw import load_enw

            result = load_enw(string)
        elif format == "ciw":
            from .ciw import load_ciw

            result = load_ciw(string)
        elif format == "nbib":
            from .nbib import load_nbib

            result = load_nbib(string, normalize=False)
        elif format == "txt":
            from .txt import load_txt

            result = load_txt(string, normalize=False)
        elif format == "csv":
            from .tabular import load_csv

            result = load_csv(string, normalize=False)
        elif format == "tsv":
            from .tabular import load_tsv

            result = load_tsv(string)
        elif format == "json":
            from .json import load_json

            result = load_json(string, normalize=False)
        elif format == "md":
            from .markdown import load_markdown

            result = load_markdown(string, location=location, normalize=False)
        elif format == "xml":
            from .xml import load_xml

            result = load_xml(string)
        elif format == "rdf":
            from .rdf import load_rdf

            result = load_rdf(string)
        elif format == "cff":
            from .cff import load_cff

            result = load_cff(string)
        else:
            raise UnsupportedFormatError(f"Reading {format} is unsupported")
        if not normalize:
            return result
        from .. import _normalize_without_source

        return _normalize_without_source(
            result,
            format_name=format,
            mapping_fields=mapping_fields,
            list_fields=list_fields,
        )
    except (
        BackendExecutionError,
        DuplicateRecordIDError,
        MissingRecordIDError,
        OptionalBackendUnavailableError,
        ParseError,
        UnsupportedFormatError,
    ):
        raise
    except Exception as exc:
        raise ParseError(f"Could not load {format} input: {exc}") from exc
    raise UnsupportedFormatError(f"Reading {format} is unsupported")
