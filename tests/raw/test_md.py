"""Tests for Markdown table output and optional reference-list parsing."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from importlib.metadata import entry_points
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from bibliography_io import load, load_raw, loads, loads_raw, to_string, write

DATA = Path(__file__).parents[1] / "data" / "md"


def test_markdown_reference_fixture_requires_optional_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _skip_if_markdown_backend_is_installed()
    monkeypatch.setitem(sys.modules, "grobid_tei", None)
    from bibliography_io import exceptions

    with pytest.raises(
        exceptions.OptionalBackendUnavailableError, match=r"\[markdown\]"
    ):
        load_raw(DATA / "load.md")


def test_markdown_string_requires_optional_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _skip_if_markdown_backend_is_installed()
    monkeypatch.setitem(sys.modules, "grobid_tei", None)
    from bibliography_io import exceptions

    with pytest.raises(
        exceptions.OptionalBackendUnavailableError, match=r"\[markdown\]"
    ):
        loads_raw("A citation", format="md")


def _install_fake_grobid(
    monkeypatch: pytest.MonkeyPatch,
    *,
    references: list[SimpleNamespace],
    calls: dict[str, object],
    failure: Exception | None = None,
) -> None:
    class FakeGrobidClient:
        def __init__(self, *, service_url: str) -> None:
            calls["service_url"] = service_url

        def process_citation_list(
            self, citations: list[str], *, consolidate_citations: bool = False
        ) -> bytes:
            calls["citations"] = citations
            calls["consolidate_citations"] = consolidate_citations
            if failure is not None:
                raise failure
            return b"<TEI/>"

    class FakeTEIDocument:
        @classmethod
        def from_bytes(cls, xml: bytes) -> FakeTEIDocument:
            calls["tei_xml"] = xml
            return cls()

        def references(self) -> list[SimpleNamespace]:
            return references

    module = ModuleType("grobid_tei")
    module.GrobidClient = FakeGrobidClient
    module.TEIDocument = FakeTEIDocument
    monkeypatch.setitem(sys.modules, "grobid_tei", module)


def _skip_if_markdown_backend_is_installed() -> None:
    if entry_points(group="bibliography_io.backends", name="markdown"):
        pytest.skip("an installed Markdown backend takes precedence over GROBID")


def test_markdown_fixture_matches_expected_records(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    grobid_tei = pytest.importorskip("grobid_tei")
    _skip_if_markdown_backend_is_installed()
    # load_grobid_tei.xml is GROBID 0.9.0's response for load.md; only the
    # service call is replaced, the TEI is parsed by the real grobid_tei package.
    tei_xml = (DATA / "load_grobid_tei.xml").read_bytes()
    citations: list[list[str]] = []

    class CapturedGrobidClient:
        def __init__(self, *, service_url: str) -> None:
            pass

        def process_citation_list(
            self, citation_list: list[str], *, consolidate_citations: bool = False
        ) -> bytes:
            citations.append(citation_list)
            return tei_xml

    monkeypatch.setattr(grobid_tei, "GrobidClient", CapturedGrobidClient)
    raw_expected = json.loads(
        (DATA / "load_raw_expected.json").read_text(encoding="utf-8")
    )
    expected = json.loads((DATA / "load_expected.json").read_text(encoding="utf-8"))

    assert load_raw(DATA / "load.md") == raw_expected
    assert load(DATA / "load.md") == expected
    assert [len(citation_list) for citation_list in citations] == [6, 6]


def test_markdown_loader_uses_registered_backend(
    tmp_path: Path, register_entry_point: Callable[[str, str, object], None]
) -> None:
    locations: list[str | Path] = []

    class FakeBackend:
        @staticmethod
        def loads(text: str, *, source: str | Path) -> list[dict[str, str]]:
            assert text == "A citation"
            locations.append(source)
            return [{"ID": "1", "ENTRYTYPE": "article", "title": "Parsed"}]

    register_entry_point("bibliography_io.backends", "markdown", FakeBackend)

    assert loads_raw("A citation", format="md") == [
        {"ID": "1", "ENTRYTYPE": "article", "title": "Parsed"}
    ]

    source = tmp_path / "references.md"
    source.write_text("A citation", encoding="utf-8")
    assert load(source) == {"1": {"ID": "1", "ENTRYTYPE": "article", "title": "Parsed"}}
    assert locations == ["<string>", source]


@pytest.mark.parametrize(
    ("environment_url", "expected_url"),
    [
        (None, "http://localhost:8070"),
        ("https://grobid.example:8071", "https://grobid.example:8071"),
    ],
)
def test_markdown_loader_uses_grobid_tei(
    monkeypatch: pytest.MonkeyPatch,
    environment_url: str | None,
    expected_url: str,
) -> None:
    _skip_if_markdown_backend_is_installed()
    if environment_url is None:
        monkeypatch.delenv("BIBLIOGRAPHY_IO_GROBID_URL", raising=False)
    else:
        monkeypatch.setenv("BIBLIOGRAPHY_IO_GROBID_URL", environment_url)

    calls: dict[str, object] = {}
    _install_fake_grobid(
        monkeypatch,
        calls=calls,
        references=[
            SimpleNamespace(
                fields={
                    "entrytype": "article",
                    "title": "First title",
                    "author": "First Author",
                },
                tei_id="b0",
            ),
            SimpleNamespace(
                fields={"entrytype": "book", "title": "Second title"},
                tei_id="b1",
            ),
        ],
    )
    text = "# References\n\nFirst citation\n  ## Notes\nSecond citation\n"

    records = loads_raw(text, format="md")

    assert calls == {
        "service_url": expected_url,
        "citations": ["First citation", "Second citation"],
        "consolidate_citations": False,
        "tei_xml": b"<TEI/>",
    }
    assert records == [
        {
            "ID": "000001",
            "ENTRYTYPE": "article",
            "title": "First title",
            "author": "First Author",
        },
        {"ID": "000002", "ENTRYTYPE": "book", "title": "Second title"},
    ]

    normalized = loads(text, format="md")
    assert list(normalized) == ["000001", "000002"]
    assert normalized["000001"]["title"] == "First title"


def test_markdown_loader_works_without_colrev_and_does_not_manage_grobid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "colrev", None)
    _skip_if_markdown_backend_is_installed()
    monkeypatch.setenv("BIBLIOGRAPHY_IO_GROBID_URL", "http://caller.example:8070")

    calls: dict[str, object] = {}
    _install_fake_grobid(
        monkeypatch,
        calls=calls,
        references=[SimpleNamespace(fields={"entrytype": "misc", "title": "Parsed"})],
    )

    assert loads_raw("A citation", format="md") == [
        {"ID": "000001", "ENTRYTYPE": "misc", "title": "Parsed"}
    ]
    assert calls["service_url"] == "http://caller.example:8070"
    assert calls["citations"] == ["A citation"]
    assert loads_raw("Another citation", format="md")[0]["title"] == "Parsed"
    assert calls["service_url"] == "http://caller.example:8070"


def test_markdown_grobid_failure_is_wrapped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bibliography_io import exceptions

    _skip_if_markdown_backend_is_installed()
    _install_fake_grobid(
        monkeypatch,
        calls={},
        references=[],
        failure=RuntimeError("service unavailable"),
    )

    with pytest.raises(
        exceptions.BackendExecutionError,
        match="GROBID service is running and reachable",
    ) as error:
        loads_raw("A citation", format="md")

    assert isinstance(error.value.__cause__, RuntimeError)


def test_markdown_table_write(tmp_path: Path) -> None:
    records = {"one": {"ID": "one", "ENTRYTYPE": "article", "title": "A | sample"}}
    text = to_string(records, format="md")
    assert r"A \| sample" in text

    output = tmp_path / "table.md"
    write(records, path=output)
    assert "| title |" in output.read_text(encoding="utf-8")


def test_markdown_writer_can_preserve_input_field_and_record_order() -> None:
    records = {
        "z": {
            "ID": "z",
            "ENTRYTYPE": "article",
            "title": "Zulu",
            "zeta": "Z",
            "alpha": "A",
        },
        "a": {
            "ID": "a",
            "ENTRYTYPE": "article",
            "title": "Alpha",
            "alpha": "a",
            "zeta": "z",
        },
    }

    text = to_string(records, format="md", sort_fields=False, sort_by_id=False)

    assert text.splitlines() == [
        "| ID | ENTRYTYPE | title | zeta | alpha |",
        "| --- | --- | --- | --- | --- |",
        "| z | article | Zulu | Z | A |",
        "| a | article | Alpha | z | a |",
    ]
