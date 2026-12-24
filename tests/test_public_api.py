"""Tests for bibliography_io's standalone public API."""

import json
import logging
import subprocess
import sys
from collections.abc import Callable
from inspect import Parameter, signature
from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import fix_bib_file, load_raw, write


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


def test_raw_and_generic_load_contracts(tmp_path: Path) -> None:
    source = tmp_path / "records.ris"
    source.write_text("TY  - JOUR\nTI  - A title\nAU  - Ada\nER  -", encoding="utf-8")

    assert bibio.load_raw(source) == [{"TY": "JOUR", "TI": "A title", "AU": "Ada"}]
    assert bibio.load(source) == {
        "000001": {
            "ENTRYTYPE": "article",
            "ID": "000001",
            "title": "A title",
            "author": "Ada",
        }
    }


def test_load_format_can_override_suffix(tmp_path: Path) -> None:
    source = tmp_path / "references.txt"
    source.write_text("TY  - JOUR\nTI  - A title\nER  -", encoding="utf-8")

    assert bibio.load(source, format="ris") == {
        "000001": {"ENTRYTYPE": "article", "ID": "000001", "title": "A title"}
    }


def test_loads_generic_text_contract() -> None:
    assert bibio.loads("TY  - JOUR\nTI  - A title\nAU  - Ada\nER  -", format="ris") == {
        "000001": {
            "ENTRYTYPE": "article",
            "ID": "000001",
            "title": "A title",
            "author": "Ada",
        }
    }


@pytest.mark.parametrize("record", [{}, {"ID": " "}])
def test_generic_normalized_loaders_reject_missing_ids(
    tmp_path: Path, record: dict[str, object]
) -> None:
    text = json.dumps([record])
    source = tmp_path / "records.json"
    source.write_text(text, encoding="utf-8")

    with pytest.raises(bibio.MissingRecordIDError):
        bibio.load(source)
    with pytest.raises(bibio.MissingRecordIDError):
        bibio.loads(text, format="json")


def test_generic_normalized_loaders_reject_duplicate_ids(tmp_path: Path) -> None:
    text = json.dumps([{"ID": "same"}, {"ID": "same"}])
    source = tmp_path / "records.json"
    source.write_text(text, encoding="utf-8")

    with pytest.raises(bibio.DuplicateRecordIDError, match="same"):
        bibio.load(source)
    with pytest.raises(bibio.DuplicateRecordIDError, match="same"):
        bibio.loads(text, format="json")


@pytest.mark.parametrize(
    ("normalized", "error"),
    [
        ({"missing": {"title": "Title"}}, bibio.MissingRecordIDError),
        (
            {"first": {"ID": "same"}, "second": {"ID": "same"}},
            bibio.DuplicateRecordIDError,
        ),
    ],
)
def test_source_normalized_loaders_require_unique_ids(
    register_entry_point: Callable[[str, str, object], None],
    normalized: dict[str, dict[str, object]],
    error: type[Exception],
) -> None:
    class Plugin:
        endpoint = "colrev.provider_x"

        @classmethod
        def normalize(
            cls,
            records: list[dict[str, object]],
            *,
            format: str,
            source_version: str | None,
        ) -> dict[str, dict[str, object]]:
            return normalized

    register_entry_point("colrev", "search_source", Plugin)

    with pytest.raises(error):
        bibio.loads(
            "TY  - JOUR\nTI  - Title\nER  -",
            format="ris",
            source="colrev.provider_x",
        )


def test_txt_assigns_sequential_ids() -> None:
    assert bibio.loads("%T A tagged title\n\n%T Another title\n", format="txt") == {
        "000001": {"ENTRYTYPE": "article", "ID": "000001", "title": "A tagged title"},
        "000002": {"ENTRYTYPE": "article", "ID": "000002", "title": "Another title"},
    }


def test_load_normalizes_json_field_values_to_strings(tmp_path: Path) -> None:
    source = tmp_path / "records.json"
    source.write_text(
        '[{"ENTRYTYPE":"ARTICLE","ID":7,"Title":42,'
        '"authors":["Ada","Grace"],"metadata":{"rank":2}}]',
        encoding="utf-8",
    )

    record = bibio.load(source)["7"]

    assert record == {
        "ENTRYTYPE": "article",
        "ID": "7",
        "title": "42",
        "author": "Ada and Grace",
        "metadata": "{'rank': 2}",
    }
    assert all(isinstance(value, str) for value in record.values())


def test_loads_rejects_excel_formats() -> None:
    for format_name in ("xls", "xlsx"):
        with pytest.raises(bibio.UnsupportedFormatError, match="from text"):
            bibio.loads("not an excel file", format=format_name)


def test_load_df_forwards_format_override(tmp_path: Path) -> None:
    pytest.importorskip("pandas")
    source = tmp_path / "references.txt"
    source.write_text("TY  - JOUR\nTI  - A title\nER  -", encoding="utf-8")

    records = bibio.load_df(source, format="ris")

    assert records.loc["000001", "ENTRYTYPE"] == "article"
    assert records.loc["000001", "title"] == "A title"


def test_load_df_applies_source_options(
    tmp_path: Path, register_entry_point: Callable[[str, str, object], None]
) -> None:
    pytest.importorskip("pandas")
    calls: list[tuple[str, str | None]] = []

    class Plugin:
        endpoint = "colrev.provider_x"

        @classmethod
        def normalize(
            cls,
            records: list[dict[str, object]],
            *,
            format: str,
            source_version: str | None,
        ) -> dict[str, dict[str, object]]:
            calls.append((format, source_version))
            return {"one": {"ID": "one", "title": records[0]["TI"]}}

    register_entry_point("colrev", "search_source", Plugin)
    source = tmp_path / "references.data"
    source.write_text("TY  - JOUR\nTI  - Title\nER  -", encoding="utf-8")

    records = bibio.load_df(
        source,
        source="colrev.provider_x",
        source_version="2026",
        format="ris",
    )

    assert calls == [("ris", "2026")]
    assert records.loc["one", "title"] == "Title"


def test_source_plugin_load_pipeline(
    tmp_path: Path, register_entry_point: Callable[[str, str, object], None]
) -> None:
    source = tmp_path / "records.ris"
    source.write_text("TY  - JOUR\nTI  - A title\nER  -", encoding="utf-8")
    calls: list[tuple[str, str, str | None]] = []

    class Plugin:
        endpoint = "colrev.provider_x"

        @classmethod
        def preprocess(
            cls, text: str, *, format: str, source_version: str | None
        ) -> str:
            calls.append(("preprocess", format, source_version))
            return text.replace("A title", "Prepared title")

        @classmethod
        def normalize(
            cls,
            records: list[dict[str, object]],
            *,
            format: str,
            source_version: str | None,
        ) -> dict[str, dict[str, object]]:
            calls.append(("normalize", format, source_version))
            record = {
                "ID": "provider-id",
                "ENTRYTYPE": "ARTICLE",
                "title": records[0]["TI"],
                "count": 3,
                "authors": ["Ada", "Grace"],
                "metadata": {"rank": 2},
                "custom-field": "kept",
            }
            return {"provider-id": record}

    register_entry_point("colrev", "search_source", Plugin)

    records = bibio.load(source, source="colrev.provider_x", source_version="2026")

    expected_source_record = {
        "ID": "provider-id",
        "ENTRYTYPE": "article",
        "title": "Prepared title",
        "count": "3",
        "authors": "Ada; Grace",
        "metadata": "{'rank': 2}",
        "custom-field": "kept",
    }
    assert records == {"provider-id": expected_source_record}
    assert all(isinstance(value, str) for value in records["provider-id"].values())
    string_records = bibio.loads(
        "TY  - JOUR\nTI  - A title\nER  -",
        format="ris",
        source="colrev.provider_x",
        source_version="2026",
    )
    assert string_records == {"provider-id": expected_source_record}
    assert calls == [
        ("preprocess", "ris", "2026"),
        ("normalize", "ris", "2026"),
        ("preprocess", "ris", "2026"),
        ("normalize", "ris", "2026"),
    ]


def test_missing_source_plugin_raises_optional_backend_error(tmp_path: Path) -> None:
    source = tmp_path / "records.bib"
    source.write_text(
        """\
@article{one,
  title={Title},
}""",
        encoding="utf-8",
    )

    with pytest.raises(
        bibio.OptionalBackendUnavailableError, match="colrev.provider_x"
    ):
        bibio.load(source, source="colrev.provider_x")


def test_duplicate_source_endpoints_raise_backend_error(
    tmp_path: Path, register_entry_point: Callable[[str, str, object], None]
) -> None:
    source = tmp_path / "records.bib"
    source.write_text(
        """\
@article{one,
  title={Title},
}""",
        encoding="utf-8",
    )

    class Plugin:
        endpoint = "colrev.provider_x"

    register_entry_point("colrev", "search_source", Plugin)
    register_entry_point("colrev", "search_source", Plugin)

    with pytest.raises(bibio.BackendExecutionError, match="Multiple CoLRev"):
        bibio.load(source, source="colrev.provider_x")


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


@pytest.mark.parametrize("as_string", [False, True])
def test_public_fix_bib_file_repairs_file_and_uses_default_logger(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, as_string: bool
) -> None:
    caplog.set_level(logging.INFO, logger="bibliography_io")
    path = tmp_path / "malformed.bib"
    path.write_text(
        """\
@article{first;key,
  author name = {Example, Alex},
}
@article{second key,
  title={Another entry},
}
@article{same,
  title={First duplicate},
}
@article{same,
  title={Second duplicate},
}
""",
        encoding="utf-8",
    )

    filename = str(path) if as_string else path
    assert fix_bib_file(filename) is None

    repaired = path.read_text(encoding="utf-8")
    assert "@article{first_key," in repaired
    assert "author_name = {Example, Alex}," in repaired
    assert "@article{second_key," in repaired
    assert "@article{same," in repaired
    assert "@article{samea," in repaired
    assert "Fix invalid key" in caplog.text
    assert "Fix duplicate ID: same >> samea" in caplog.text
    assert any(record.name == "bibliography_io" for record in caplog.records)


def test_serializers_sort_list_records_by_id_by_default(tmp_path: Path) -> None:
    records = [
        {"ID": "z-last", "ENTRYTYPE": "article", "title": "Last"},
        {"ID": "a-first", "ENTRYTYPE": "article", "title": "First"},
    ]
    original = [record.copy() for record in records]

    text = bibio.to_string(records, format="bib")
    output = tmp_path / "sorted.bib"
    write(records, path=output)

    assert [record["ID"] for record in bibio.loads_raw(text, format="bib")] == [
        "a-first",
        "z-last",
    ]
    assert [record["ID"] for record in load_raw(output)] == ["a-first", "z-last"]
    assert records == original


def test_serializers_can_preserve_list_input_order(tmp_path: Path) -> None:
    records = [
        {"ID": "z-last", "ENTRYTYPE": "article", "title": "Last"},
        {"ID": "a-first", "ENTRYTYPE": "article", "title": "First"},
    ]

    text = bibio.to_string(records, format="bib", sort_by_id=False)
    output = tmp_path / "input-order.bib"
    write(records, path=output, sort_by_id=False)

    assert [record["ID"] for record in bibio.loads_raw(text, format="bib")] == [
        "z-last",
        "a-first",
    ]
    assert [record["ID"] for record in load_raw(output)] == ["z-last", "a-first"]


@pytest.mark.parametrize("sort_by_id", [True, False])
def test_mapping_input_always_preserves_insertion_order(
    tmp_path: Path, sort_by_id: bool
) -> None:
    records = {
        "z-last": {"ID": "z-last", "ENTRYTYPE": "article", "title": "Last"},
        "a-first": {"ID": "a-first", "ENTRYTYPE": "article", "title": "First"},
    }

    text = bibio.to_string(records, format="bib", sort_by_id=sort_by_id)
    output = tmp_path / f"mapping-{sort_by_id}.bib"
    write(records, path=output, sort_by_id=sort_by_id)

    expected_ids = ["a-first", "z-last"] if sort_by_id else ["z-last", "a-first"]
    assert [record["ID"] for record in bibio.loads_raw(text, format="bib")] == (
        expected_ids
    )
    assert [record["ID"] for record in load_raw(output)] == expected_ids


def test_missing_file_helpers_return_empty_results(tmp_path: Path) -> None:
    missing = tmp_path / "missing.bib"

    assert bibio.get_nr_records(missing) == 0


def test_removed_compatibility_aliases_are_not_exposed() -> None:
    for name in ("write_file", "load_raw_df", "dumps"):
        assert not hasattr(bibio, name)


def test_write_requires_keyword_path(tmp_path: Path) -> None:
    records = {"example": {"ID": "example", "ENTRYTYPE": "article"}}
    output = tmp_path / "example.bib"

    write(records, path=output)
    assert output.is_file()

    with pytest.raises(TypeError):
        write(records, output)
