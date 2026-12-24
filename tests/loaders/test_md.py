"""Tests for loading Markdown reference lists."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from bibliography_io import load, loads, loads_raw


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
@pytest.mark.usefixtures("no_markdown_backend")
def test_markdown_loader_uses_grobid_tei(
    monkeypatch: pytest.MonkeyPatch,
    environment_url: str | None,
    expected_url: str,
) -> None:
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


@pytest.mark.usefixtures("no_markdown_backend")
def test_markdown_loader_works_without_colrev_and_does_not_manage_grobid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "colrev", None)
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


@pytest.mark.usefixtures("no_markdown_backend")
def test_markdown_grobid_failure_is_wrapped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bibliography_io import exceptions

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
