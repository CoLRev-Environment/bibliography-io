"""Tests that load every fixture in tests/data/loaders and compare exact results.

Fixtures are grouped in one folder per format, named after the format. Each case
consists of these files:

- ``<case>.<format>``: the input.
- ``<case>_raw_expected.json``: the records of ``load_raw()`` and
  ``loads_raw()``, which must not warn. Required.
- ``<case>_expected.json``: the records of ``load()`` and ``loads()``. Absent
  for raw-only inputs, which ``load()`` must reject with a
  ``RecordValidationError``.
- ``<case>_warnings.json``: the exact warning messages of ``load()`` and
  ``loads()``. Absent when they must not warn.
- ``<case>_grobid_tei.xml``: GROBID's response for a Markdown input. Required
  for Markdown inputs.
"""

import json
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bibliography_io import load, load_raw, loads, loads_raw
from bibliography_io.exceptions import RecordValidationError

DATA = Path(__file__).parents[1] / "data" / "loaders"
# "_raw_expected.json" precedes "_expected.json", which it ends with.
SIDECARS = ("_raw_expected.json", "_expected.json", "_warnings.json", "_grobid_tei.xml")
REQUIRED_MODULES = {"cff": ("yaml",), "md": ("grobid_tei",), "xlsx": ("pandas",)}
BINARY_FORMATS = {"xlsx"}


def _inputs() -> list[Path]:
    return sorted(path for path in DATA.glob("*/*") if not path.name.endswith(SIDECARS))


CASES = [
    pytest.param(source, mode, id=f"{source.parent.name}/{source.stem}-{mode}")
    for source in _inputs()
    for mode in (
        ("path",) if source.parent.name in BINARY_FORMATS else ("path", "string")
    )
]


def _sidecar(source: Path, suffix: str) -> Path:
    return source.with_name(source.stem + suffix)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load(
    from_path: Callable[..., Any],
    from_string: Callable[..., Any],
    source: Path,
    mode: str,
) -> tuple[Any, list[str]]:
    """Load the source from its path or text, and return the warning messages."""
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        if mode == "path":
            records = from_path(source)
        else:
            text = source.read_text(encoding="utf-8")
            records = from_string(text, format=source.parent.name)
    return records, [str(warning.message) for warning in captured]


def _mock_grobid(monkeypatch: pytest.MonkeyPatch, source: Path) -> None:
    """Answer GROBID requests with the case's recorded response.

    Only the service call is replaced; the TEI is parsed by the real grobid_tei
    package. load_grobid_tei.xml is GROBID 0.9.0's response for load.md.
    """
    grobid_tei = pytest.importorskip("grobid_tei")
    tei_xml = _sidecar(source, "_grobid_tei.xml").read_bytes()
    citation_count = len(_read_json(_sidecar(source, "_raw_expected.json")))

    class FixtureGrobidClient:
        def __init__(self, *, service_url: str) -> None:
            pass

        def process_citation_list(
            self, citation_list: list[str], *, consolidate_citations: bool = False
        ) -> bytes:
            # GROBID returns one record per citation, so the recorded response
            # only matches requests that contain every reference.
            assert len(citation_list) == citation_count, citation_list
            return tei_xml

    monkeypatch.setattr(grobid_tei, "GrobidClient", FixtureGrobidClient)


@pytest.fixture
def source(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Path:
    path: Path = request.param
    for module in REQUIRED_MODULES.get(path.parent.name, ()):
        pytest.importorskip(module)
    if path.parent.name == "md":
        request.getfixturevalue("no_markdown_backend")
        _mock_grobid(monkeypatch, path)
    return path


def test_every_fixture_file_belongs_to_a_case() -> None:
    problems = []
    for path in sorted(DATA.glob("*/*")):
        name, format_name = path.relative_to(DATA), path.parent.name
        suffix = next((suffix for suffix in SIDECARS if path.name.endswith(suffix)), "")
        if not suffix:
            if path.suffix != f".{format_name}":
                problems.append(
                    f"{name}: not a .{format_name} input or a known sidecar"
                )
            if not _sidecar(path, "_raw_expected.json").exists():
                problems.append(f"{name}: missing {path.stem}_raw_expected.json")
            if format_name == "md" and not _sidecar(path, "_grobid_tei.xml").exists():
                problems.append(f"{name}: missing {path.stem}_grobid_tei.xml")
            continue
        case = path.name.removesuffix(suffix)
        if not (path.parent / f"{case}.{format_name}").exists():
            problems.append(f"{name}: missing input {case}.{format_name}")
        if (
            suffix == "_warnings.json"
            and not (path.parent / f"{case}_expected.json").exists()
        ):
            problems.append(f"{name}: unused without {case}_expected.json")
        if suffix == "_grobid_tei.xml" and format_name != "md":
            problems.append(f"{name}: GROBID responses are only used for Markdown")

    assert problems == []


@pytest.mark.parametrize(("source", "mode"), CASES, indirect=["source"])
def test_load_raw_matches_expected_records(source: Path, mode: str) -> None:
    records, messages = _load(load_raw, loads_raw, source, mode)

    assert records == _read_json(_sidecar(source, "_raw_expected.json"))
    assert messages == []


@pytest.mark.parametrize(("source", "mode"), CASES, indirect=["source"])
def test_load_matches_expected_records_and_warnings(source: Path, mode: str) -> None:
    expected = _sidecar(source, "_expected.json")
    if not expected.exists():
        with pytest.raises(RecordValidationError):
            _load(load, loads, source, mode)
        return
    warnings_path = _sidecar(source, "_warnings.json")

    records, messages = _load(load, loads, source, mode)

    assert records == _read_json(expected)
    assert messages == (_read_json(warnings_path) if warnings_path.exists() else [])
