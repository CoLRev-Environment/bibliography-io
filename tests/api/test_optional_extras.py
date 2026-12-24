"""Tests for errors raised when optional extras are not installed."""

import sys
from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import OptionalBackendUnavailableError, load_raw, loads_raw, write

DATA = Path(__file__).parents[1] / "data" / "loaders"


@pytest.mark.usefixtures("no_markdown_backend")
def test_markdown_reference_fixture_requires_optional_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "grobid_tei", None)
    from bibliography_io import exceptions

    with pytest.raises(
        exceptions.OptionalBackendUnavailableError, match=r"\[markdown\]"
    ):
        load_raw(DATA / "md" / "load.md")


@pytest.mark.usefixtures("no_markdown_backend")
def test_markdown_string_requires_optional_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "grobid_tei", None)
    from bibliography_io import exceptions

    with pytest.raises(
        exceptions.OptionalBackendUnavailableError, match=r"\[markdown\]"
    ):
        loads_raw("A citation", format="md")


def test_cff_requires_pyyaml(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "yaml", None)

    with pytest.raises(OptionalBackendUnavailableError, match=r"\[cff\]"):
        load_raw(DATA / "cff" / "software.cff")


def test_dataframe_apis_report_missing_optional_extra(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "pandas", None)
    source = tmp_path / "records.bib"
    source.write_text(
        """\
@article{one,
  title={One},
}""",
        encoding="utf-8",
    )

    for loader in (bibio.load_df, bibio.load_primary_df):
        with pytest.raises(bibio.OptionalBackendUnavailableError, match=r"\[excel\]"):
            loader(source)


def test_excel_write_reports_missing_optional_extra(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "pandas", None)

    with pytest.raises(bibio.OptionalBackendUnavailableError, match=r"\[excel\]"):
        write(
            {"one": {"ID": "one", "ENTRYTYPE": "article"}},
            path=tmp_path / "out.xlsx",
        )
