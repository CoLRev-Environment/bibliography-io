"""Tests for the BibTeX-only primary-record API."""

import warnings
from enum import Enum
from pathlib import Path

import pytest

import bibliography_io as bibio
from bibliography_io import update, write, write_primary


class _RecordState(Enum):
    MD_IMPORTED = "md_imported"
    NUMERIC_STATE = 17


def test_primary_dict_loads_index_by_id_and_reject_duplicates() -> None:
    records = bibio.loads_primary(
        """\
@article{one,
  title={First},
}
@book{two,
  title={Second},
}""",
        format="bib",
    )
    assert list(records) == ["one", "two"]
    assert records["one"]["ENTRYTYPE"] == "article"
    assert records["two"]["title"] == "Second"

    with pytest.raises(bibio.DuplicateRecordIDError):
        bibio.loads_primary(
            """\
@article{same,
  title={First},
}
@book{same,
  title={Second},
}""",
            format="bib",
        )


def test_primary_dict_header_only_skips_fields(tmp_path: Path) -> None:
    source = tmp_path / "headers.bib"
    source.write_text(
        """\
@article{one,
  title={A title},
  provenance={not-structured},
}""",
        encoding="utf-8",
    )

    records = bibio.load_primary(
        source, header_only=True, mapping_fields=["provenance"]
    )

    assert records == {"one": {"ID": "one", "ENTRYTYPE": "article"}}


def test_primary_dict_header_only_extracts_record_headers(tmp_path: Path) -> None:
    source = tmp_path / "record-headers.bib"
    source.write_text(
        """\
@article{one,
 title={A title},
 colrev_origin={source-one; source-two;},
 colrev_status={rev_included},
 file={papers/one.pdf},
 screening_criteria={include},
 colrev_masterdata_provenance={title:database;imported;},
 abstract={ignored payload}
}""",
        encoding="utf-8",
    )

    records = bibio.load_primary(
        source,
        header_only=True,
        mapping_fields=["colrev_masterdata_provenance"],
        list_fields=["colrev_origin"],
    )

    assert records == {
        "one": {
            "ID": "one",
            "ENTRYTYPE": "article",
            "colrev_origin": ["source-one", "source-two"],
            "colrev_status": "rev_included",
            "file": "papers/one.pdf",
            "screening_criteria": "include",
            "colrev_masterdata_provenance": {
                "title": {"source": "database", "note": "imported"}
            },
        }
    }


def test_primary_writer_validates_ids_and_round_trips_structured_fields(
    tmp_path: Path,
) -> None:
    records = {
        "one": {
            "ID": "one",
            "ENTRYTYPE": "article",
            "provenance": {"CURATED": {"source": "database", "note": ""}},
        }
    }
    output = tmp_path / "primary.bib"
    write_primary(records, path=output, mapping_fields=["provenance"])
    assert bibio.load_primary(output, mapping_fields=["provenance"]) == records

    with pytest.raises(bibio.MissingRecordIDError):
        write_primary({"one": {"ENTRYTYPE": "article"}}, path=output)
    with pytest.raises(bibio.DuplicateRecordIDError):
        write_primary(
            {
                "first": {"ID": "same", "ENTRYTYPE": "article"},
                "second": {"ID": "same", "ENTRYTYPE": "book"},
            },
            path=output,
        )
    with pytest.raises(bibio.UnsupportedFormatError):
        write_primary(records, path=tmp_path / "primary.ris")
    with pytest.raises(bibio.RecordValidationError, match="mapping of IDs"):
        write_primary([{"ID": "one", "ENTRYTYPE": "article"}], path=output)


def test_primary_writer_converts_enum_field_values_to_member_names(
    tmp_path: Path,
) -> None:
    records = {
        "one": {
            "ID": "one",
            "ENTRYTYPE": "article",
            "colrev_status": _RecordState.MD_IMPORTED,
            "workflow_state": _RecordState.NUMERIC_STATE,
        }
    }
    output = tmp_path / "primary.bib"

    write_primary(records, path=output)

    loaded = bibio.load_primary(output)["one"]
    assert loaded["colrev_status"] == "MD_IMPORTED"
    assert loaded["workflow_state"] == "NUMERIC_STATE"
    assert records["one"]["colrev_status"] is _RecordState.MD_IMPORTED
    assert records["one"]["workflow_state"] is _RecordState.NUMERIC_STATE


def test_primary_writer_escapes_unbalanced_braces_and_warns(tmp_path: Path) -> None:
    records = {
        "id_0006185": {
            "ID": "id_0006185",
            "ENTRYTYPE": "article",
            "title": "The {RISK} pathway",
            "abstract": "ischaemia {remote ischaemic preconditioning RIPC)",
        }
    }
    output = tmp_path / "primary.bib"

    with pytest.warns(UserWarning, match=r"'id_0006185' \(fields: abstract\)"):
        write_primary(records, path=output)

    loaded = bibio.load_primary(output)["id_0006185"]
    assert loaded["abstract"] == r"ischaemia \{remote ischaemic preconditioning RIPC)"
    assert loaded["title"] == "The {RISK} pathway"


def test_primary_escaped_braces_round_trip_without_further_changes(
    tmp_path: Path,
) -> None:
    records = {
        "id_0006185": {
            "ID": "id_0006185",
            "ENTRYTYPE": "article",
            "abstract": "ischaemia {remote ischaemic preconditioning RIPC)",
        }
    }
    output = tmp_path / "primary.bib"
    with pytest.warns(UserWarning, match="id_0006185"):
        write_primary(records, path=output)
    first = output.read_text(encoding="utf-8")

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        write_primary(bibio.load_primary(output), path=output)

    assert output.read_text(encoding="utf-8") == first


def test_primary_round_trips_preserve_custom_and_legacy_fields(tmp_path: Path) -> None:
    source = tmp_path / "source.bib"
    source.write_text(
        """\
@article{example,
  colrev.google_scholar.uid={GS:123},
  colrev.files_dir.note={checked},
  pubmedid={PMID:456},
  metadata_source_repository_paths={repository/path},
  legacy-custom-field={kept},
  journaltitle={Journal},
}""",
        encoding="utf-8",
    )
    output = tmp_path / "primary.bib"
    records = bibio.load_primary(source)
    expected = {
        "example": {
            "ID": "example",
            "ENTRYTYPE": "article",
            "colrev.google_scholar.uid": "GS:123",
            "colrev.files_dir.note": "checked",
            "pubmedid": "PMID:456",
            "metadata_source_repository_paths": "repository/path",
            "legacy-custom-field": "kept",
            "journaltitle": "Journal",
        }
    }

    for _ in range(3):
        assert records == expected
        write_primary(records, path=output)
        records = bibio.load_primary(output)

    assert records == expected


def test_primary_load_preserves_custom_field_spelling_and_standard_alias(
    tmp_path: Path,
) -> None:
    source = tmp_path / "custom-fields.bib"
    source.write_text(
        """\
@article{example,
  legacy-custom-field={kept},
  journaltitle={Journal},
}""",
        encoding="utf-8",
    )

    expected = {
        "example": {
            "ID": "example",
            "ENTRYTYPE": "article",
            "legacy-custom-field": "kept",
            "journaltitle": "Journal",
        }
    }

    assert bibio.load_primary(source) == expected
    assert bibio.loads_primary(source.read_text(encoding="utf-8"), format="bib") == (
        expected
    )


def test_primary_writer_and_update_keep_custom_field_names(tmp_path: Path) -> None:
    records = {
        "example": {
            "ID": "example",
            "ENTRYTYPE": "article",
            "legacy-custom-field": "kept",
            "pubmedid": "PMID:456",
        }
    }
    output = tmp_path / "primary.bib"

    write_primary(records, path=output)
    assert bibio.load_primary(output) == records

    update(output, records)
    assert bibio.load_primary(output) == records


def test_primary_round_trip_preserves_plus_and_colon_field_names(
    tmp_path: Path,
) -> None:
    records = {
        "example": {
            "ID": "example",
            "ENTRYTYPE": "article",
            "author+an:orcid": "0000-0000-0000-0000",
            "legacy++field::part": "custom value",
        }
    }
    output = tmp_path / "annotated-fields.bib"

    write_primary(records, path=output)
    assert bibio.load_primary(output) == records

    update(output, records)
    assert bibio.load_primary(output) == records


def test_primary_round_trip_preserves_multiline_indentation(tmp_path: Path) -> None:
    records = {
        "example": {
            "ID": "example",
            "ENTRYTYPE": "article",
            "abstract": "A first line\n   indented line\n      deeper line",
        }
    }
    output = tmp_path / "multiline.bib"

    write_primary(records, path=output)
    assert bibio.load_primary(output) == records

    update(output, records)
    assert bibio.load_primary(output) == records


def test_primary_writer_and_update_reject_whitespace_in_field_names(
    tmp_path: Path,
) -> None:
    records = {"one": {"ID": "one", "ENTRYTYPE": "article", "key words": "x"}}
    output = tmp_path / "primary.bib"
    message = "primary record 'one' field name 'key words' must not contain whitespace"

    with pytest.raises(bibio.RecordValidationError, match=message):
        write_primary(records, path=output)
    with pytest.raises(bibio.RecordValidationError, match=message):
        update(output, records)
    assert not output.exists()


def test_primary_writer_sorts_ids_by_default(tmp_path: Path) -> None:
    records = {
        "z-last": {"ID": "z-last", "ENTRYTYPE": "article", "title": "Last"},
        "a-first": {"ID": "a-first", "ENTRYTYPE": "article", "title": "First"},
    }
    output = tmp_path / "primary.bib"

    write_primary(records, path=output)

    assert list(bibio.load_primary(output)) == ["a-first", "z-last"]


def test_deprecated_primary_write_sorts_mapping_by_id_when_sorting_is_disabled(
    tmp_path: Path,
) -> None:
    records = {
        "z-last": {"ID": "z-last", "ENTRYTYPE": "article", "title": "Last"},
        "a-first": {"ID": "a-first", "ENTRYTYPE": "article", "title": "First"},
    }
    output = tmp_path / "primary-sorted.bib"

    with pytest.warns(FutureWarning, match="write_primary"):
        write(records, path=output, primary=True, sort_by_id=False)

    assert [record["ID"] for record in bibio.load_primary(output).values()] == [
        "a-first",
        "z-last",
    ]


def test_load_primary_empty_and_missing_files(tmp_path: Path) -> None:
    assert bibio.loads_primary("", format="bib") == {}
    assert bibio.load_primary(tmp_path / "missing.bib") == {}


def test_primary_writer_rejects_undeclared_non_string_values(tmp_path: Path) -> None:
    records = {
        "one": {
            "ID": "one",
            "ENTRYTYPE": "article",
            "title": 42,
        }
    }

    with pytest.raises(
        bibio.RecordValidationError,
        match="primary record 'one' field 'title' must be a string",
    ):
        write_primary(records, path=tmp_path / "primary.bib")


def test_primary_dataframe_is_indexed_by_record_id(tmp_path: Path) -> None:
    pytest.importorskip("pandas")
    source = tmp_path / "records.bib"
    source.write_text(
        """\
@article{second,
  title={Second},
}
@book{first,
  title={First},
}""",
        encoding="utf-8",
    )

    records = bibio.load_primary_df(source)

    assert records.index.tolist() == ["second", "first"]
    assert records.loc["first", "title"] == "First"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (
            "@article{a,\n  title={A},\n\n@article{b,\n  title={B},\n}\n",
            "entry 'a' on line 1 is not closed",
        ),
        (
            "@article{a,\n  title={A}\n@article{b,\n  title={B}}\n",
            "entry 'a' on line 1 is not closed",
        ),
        ("@article{a,\n  title={A},\n", "entry 'a' on line 1 is not closed"),
        (
            "@article{a,\n  title={A,\n  year={2020}\n",
            "field 'title' in BibTeX entry 'a' on line 2 is not closed",
        ),
        (
            "@article{a,\n  title={A},\n  Title={B},\n}\n",
            "Duplicate field 'title' in BibTeX entry 'a' on line 3",
        ),
        ('@article{a,\n  title="A" # "B",\n}\n', "Unexpected text in BibTeX entry 'a'"),
        ('@string{j = "Journal"}\n', "@string macros are not supported"),
        (
            "@article{a,\n}\n  title={Orphan},\n",
            "Unexpected text outside BibTeX entries on line 3",
        ),
    ],
    ids=[
        "unclosed-before-next-entry",
        "unclosed-without-comma",
        "unclosed-at-end",
        "unclosed-value",
        "duplicate-field",
        "concatenation",
        "string-macro",
        "text-outside-entries",
    ],
)
def test_primary_loading_rejects_malformed_bibtex(
    tmp_path: Path, text: str, message: str
) -> None:
    source = tmp_path / "primary.bib"
    source.write_text(text, encoding="utf-8")

    with pytest.raises(bibio.ParseError, match=message):
        bibio.loads_primary(text, format="bib")
    with pytest.raises(bibio.ParseError, match=message):
        bibio.load_primary(source)
    with pytest.raises(bibio.ParseError, match=message):
        bibio.load_primary(source, header_only=True)


def test_primary_loading_accepts_comments_and_entry_like_values() -> None:
    records = bibio.loads_primary(
        """\
% Encoding: UTF-8
@comment{jabref-meta: databaseType:bibtex;}
@preamble{"\\newcommand{\\noop}[1]{}"}
@article(one,
  title = "A {"quoted"} title",
  year = 2020,
  note = {See @misc{ghost, title={Ghost}}
@article{ghost,
  title={Ghost}}},
)
@misc{two}
""",
        format="bib",
    )

    assert records == {
        "one": {
            "ID": "one",
            "ENTRYTYPE": "article",
            "title": 'A {"quoted"} title',
            "year": "2020",
            "note": "See @misc{ghost, title={Ghost}}\n@article{ghost,\n  title={Ghost}}",
        },
        "two": {"ID": "two", "ENTRYTYPE": "misc"},
    }


@pytest.mark.parametrize(
    "record_id", ["a b", "a,b", "a{b", "a}b", 'a"b', "a#b", "a%b", "a'b", "a(b", "a=b"]
)
def test_primary_writers_reject_ids_that_bibtex_cannot_load(
    tmp_path: Path, record_id: str
) -> None:
    records = {record_id: {"ID": record_id, "ENTRYTYPE": "article"}}
    output = tmp_path / "primary.bib"

    with pytest.raises(bibio.RecordValidationError, match="must not contain"):
        write_primary(records, path=output)
    with pytest.raises(bibio.RecordValidationError, match="must not contain"):
        update(output, records)
    assert not output.exists()


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"ENTRYTYPE": "journal-article!"}, "ENTRYTYPE 'journal-article!' must"),
        ({"ENTRYTYPE": "article", "a=b": "x"}, "field name 'a=b' must"),
        ({"ENTRYTYPE": "article", "a,b": "x"}, "field name 'a,b' must"),
        (
            {"ENTRYTYPE": "article", "Title": "A", "title": "B"},
            "field names 'Title' and 'title' differ only in case",
        ),
    ],
)
def test_primary_writers_reject_names_that_bibtex_cannot_load(
    tmp_path: Path, fields: dict[str, str], message: str
) -> None:
    records = {"one": {"ID": "one", **fields}}
    output = tmp_path / "primary.bib"

    with pytest.raises(bibio.RecordValidationError, match=message):
        write_primary(records, path=output)
    with pytest.raises(bibio.RecordValidationError, match=message):
        update(output, records)
    assert not output.exists()


@pytest.mark.parametrize(
    "fields",
    [
        {"colrev_origin": ["a.bib/1;b.bib/2"]},
        {"colrev_masterdata_provenance": {"title": {"source": "db;x", "note": ""}}},
        {"colrev_masterdata_provenance": {"title": {"source": "{db}", "note": ""}}},
        {"colrev_masterdata_provenance": {"title": "not a mapping"}},
    ],
    ids=["delimiter-in-origin", "semicolon-in-source", "braces-in-source", "entry"],
)
def test_primary_writers_reject_structured_values_that_bibtex_cannot_load(
    tmp_path: Path, fields: dict[str, object]
) -> None:
    records = {"one": {"ID": "one", "ENTRYTYPE": "article", **fields}}
    options = {
        "mapping_fields": ["colrev_masterdata_provenance"],
        "list_fields": ["colrev_origin"],
    }
    output = tmp_path / "primary.bib"

    with pytest.raises(bibio.SerializationError):
        write_primary(records, path=output, **options)
    with pytest.raises(bibio.SerializationError):
        update(output, records, **options)
    assert not output.exists()


def test_primary_writes_load_in_canonical_form(tmp_path: Path) -> None:
    records = {
        "one": {
            "ID": "one",
            "ENTRYTYPE": "Article",
            "Title": "  Padded\r\ntitle  ",
            "note": "   ",
            "file": "C:\\papers\\",
            "colrev_origin": ["b.bib/2 ", "a.bib/1", "b.bib/2", ""],
            "colrev_masterdata_provenance": {
                "url": {"source": "https://example.org/?q=1", "note": "z, a"}
            },
        }
    }
    options = {
        "mapping_fields": ["colrev_masterdata_provenance"],
        "list_fields": ["colrev_origin"],
    }
    output = tmp_path / "primary.bib"

    write_primary(records, path=output, **options)

    assert bibio.load_primary(output, **options) == {
        "one": {
            "ID": "one",
            "ENTRYTYPE": "article",
            "title": "Padded\ntitle",
            "file": "C:\\papers\\",
            "colrev_origin": ["a.bib/1", "b.bib/2"],
            "colrev_masterdata_provenance": {
                "url": {"source": "https://example.org/?q=1", "note": "a,z"}
            },
        }
    }


def test_primary_writers_write_canonical_form(tmp_path: Path) -> None:
    records = {
        "one": {
            "ID": "one",
            "ENTRYTYPE": "Article",
            "Title": "\xa0 Padded\r\ntitle\rend\t",
            "colrev_masterdata_provenance": {
                "url": {"source": " https://example.org ", "note": " z, a "}
            },
            "provenance": {"title": {"source": " database ", "note": " checked "}},
        }
    }
    options = {"mapping_fields": ["colrev_masterdata_provenance", "provenance"]}
    expected = (
        "@article{one,\n"
        "   colrev_masterdata_provenance  = {url:https://example.org;a,z;},\n"
        "   title                         = {Padded\ntitle\nend},\n"
        "   provenance                    = {title:database;checked;},\n"
        "}"
    ).encode("utf-8")
    written = tmp_path / "written.bib"
    updated = tmp_path / "updated.bib"

    write_primary(records, path=written, **options)
    update(updated, records, **options)

    assert written.read_bytes() == expected
    assert updated.read_bytes() == expected + b"\n"


def test_primary_writer_omits_empty_mappings_and_sorts_ids(tmp_path: Path) -> None:
    records = {
        "z-last": {
            "ID": "z-last",
            "ENTRYTYPE": "article",
            "title": "Last",
            "empty_provenance": {},
            "provenance": {"CURATED": {"source": "database", "note": ""}},
        },
        "a-first": {"ID": "a-first", "ENTRYTYPE": "article", "title": "First"},
    }
    output = tmp_path / "primary.bib"

    write_primary(
        records,
        path=output,
        mapping_fields=["empty_provenance", "provenance"],
    )

    text = output.read_text(encoding="utf-8")
    assert "empty_provenance" not in text
    assert "   provenance" in text
    assert list(bibio.load_primary(output)) == ["a-first", "z-last"]
