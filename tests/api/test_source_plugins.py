"""Tests for loading through source plugins."""

from collections.abc import Callable
from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import load

DATA = Path(__file__).parents[1] / "data" / "loaders" / "xlsx"
ORIGINAL_DUPLICATE_FIXTURE = DATA / "duplicate_ids.xlsx"


def test_xlsx_source_normalization_uses_parsed_rows(
    register_entry_point: Callable[[str, str, object], None],
) -> None:
    pytest.importorskip("pandas")
    calls: list[tuple[str, str | None, int]] = []
    processed_paths: list[Path] = []
    file_hook_calls: list[tuple[Path, str, str | None, Path]] = []

    class SearchSource:
        endpoint = "colrev.test_xlsx"

        @classmethod
        def preprocess(
            cls, text: str, *, format: str, source_version: str | None
        ) -> str:
            raise AssertionError("binary Excel input must not be preprocessed as text")

        @classmethod
        def preprocess_file(
            cls,
            path: Path,
            *,
            format: str,
            source_version: str | None,
            output_dir: Path,
        ) -> Path:
            import pandas as pd

            file_hook_calls.append((path, format, source_version, output_dir))
            processed_path = output_dir / path.name
            frame = pd.read_excel(path)
            frame["Title"] = "Preprocessed title"
            frame.to_excel(processed_path, index=False)
            processed_paths.append(processed_path)
            return processed_path

        @classmethod
        def normalize(
            cls,
            records: list[dict[str, object]],
            *,
            format: str,
            source_version: str | None,
        ) -> dict[str, dict[str, object]]:
            calls.append((format, source_version, len(records)))
            return {
                str(index): {"ID": str(index), "title": record["Title"]}
                for index, record in enumerate(records, start=1)
            }

    register_entry_point("colrev", "search_source", SearchSource)

    records = load(
        ORIGINAL_DUPLICATE_FIXTURE,
        source="colrev.test_xlsx",
        source_version="2026",
    )

    assert len(records) == 3
    assert records["1"]["title"] == "Preprocessed title"
    assert calls == [("xlsx", "2026", 3)]
    assert file_hook_calls == [
        (ORIGINAL_DUPLICATE_FIXTURE, "xlsx", "2026", processed_paths[0].parent)
    ]
    assert len(processed_paths) == 1
    assert not processed_paths[0].exists()
    assert ORIGINAL_DUPLICATE_FIXTURE.is_file()


def test_xlsx_file_hook_failure_cleans_up_temporary_output(
    register_entry_point: Callable[[str, str, object], None],
) -> None:
    partial_paths: list[Path] = []

    class SearchSource:
        endpoint = "colrev.test_xlsx"

        @classmethod
        def preprocess_file(
            cls,
            path: Path,
            *,
            format: str,
            source_version: str | None,
            output_dir: Path,
        ) -> Path:
            partial_path = output_dir / path.name
            partial_path.write_bytes(path.read_bytes())
            partial_paths.append(partial_path)
            raise RuntimeError("preprocessing failed")

    register_entry_point("colrev", "search_source", SearchSource)

    with pytest.raises(bibio.BackendExecutionError, match="preprocess xlsx file"):
        load(ORIGINAL_DUPLICATE_FIXTURE, source="colrev.test_xlsx")

    assert len(partial_paths) == 1
    assert not partial_paths[0].exists()
    assert ORIGINAL_DUPLICATE_FIXTURE.is_file()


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
