"""Tests for the names and signatures of the public API."""

import subprocess
import sys
from inspect import Parameter, signature
from pathlib import Path

import bibliography_io as bibio
from bibliography_io import fix_bib_file


def test_strict_public_api_is_exposed() -> None:
    assert set(bibio.__all__) == {
        "BackendExecutionError",
        "BibliographyIOError",
        "DuplicateRecordIDError",
        "MissingRecordIDError",
        "OptionalBackendUnavailableError",
        "ParseError",
        "RecordValidationError",
        "SerializationError",
        "UnsupportedFormatError",
        "UnsupportedPrimaryFormatError",
        "fix_bib_file",
        "get_nr_records",
        "load",
        "load_df",
        "load_primary",
        "load_primary_df",
        "load_raw",
        "loads",
        "loads_primary",
        "loads_raw",
        "resolve_crossref",
        "to_string",
        "update",
        "write",
        "write_primary",
    }
    assert all(callable(getattr(bibio, name)) for name in bibio.__all__)
    for function in (fix_bib_file, bibio.resolve_crossref):
        assert signature(function).parameters["logger"].kind is Parameter.KEYWORD_ONLY
        assert signature(function).parameters["logger"].default is None
    assert "normalize" not in signature(bibio.load_raw).parameters
    assert "normalize" not in signature(bibio.loads_raw).parameters
    assert "normalize" not in signature(bibio.load).parameters
    assert "format" in signature(bibio.load).parameters
    assert "format" in signature(bibio.load_df).parameters


def test_package_import_does_not_load_optional_backends() -> None:
    source_path = Path(__file__).parents[1] / "src"
    script = """
import sys
sys.path.insert(0, sys.argv[1])
import bibliography_io
records = bibliography_io.loads_raw(
    '''\
@article{sample,
  title={Standalone},
}''', format="bib"
)
assert records[0]["title"] == "Standalone"
loaded = {"grobid_tei", "openpyxl", "pandas", "xlrd", "yaml"} & set(sys.modules)
assert not loaded, sorted(loaded)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(source_path)],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr


def test_removed_compatibility_aliases_are_not_exposed() -> None:
    for name in ("write_file", "load_raw_df", "dumps"):
        assert not hasattr(bibio, name)
