"""Tests for writing BibTeX."""

import warnings
from pathlib import Path

import pytest

from bibliography_io import load_raw, loads_raw, to_string, write
from bibliography_io.exceptions import RecordValidationError, SerializationError

DATA = Path(__file__).parents[1] / "data" / "bib"


def test_writer_matches_expected_bibtex(tmp_path: Path) -> None:
    records = {
        "example2024": {
            "ID": "example2024",
            "ENTRYTYPE": "article",
            "title": "An Example",
            "author": "Example, Alex",
            "journal": "Example Journal",
            "year": "2024",
            "doi": "10.1234/example",
            "abstract": (
                "A first line\n   followed by an indented line\n      and a deeper one."
            ),
        }
    }
    expected = (DATA / "write_expected.bib").read_text(encoding="utf-8")
    output = tmp_path / "written.bib"

    write(records, path=output)

    assert output.read_text(encoding="utf-8") == expected
    assert to_string(records, format="bib") == expected


def test_bibtex_writer_aligns_fields_per_entry() -> None:
    records = {
        "first": {
            "ENTRYTYPE": "article",
            "author": "Example, Alex",
            "colrev_status": "md_prepared",
            "ID": "first",
        },
        "second": {
            "ENTRYTYPE": "misc",
            "title": "Standalone",
            "ID": "second",
        },
    }

    text = to_string(records, format="bib")

    assert text == (
        "@article{first,\n"
        "   colrev_status                 = {md_prepared},\n"
        "   author                        = {Example, Alex},\n"
        "}\n\n"
        "@misc{second,\n"
        "   title                         = {Standalone},\n"
        "}"
    )


def test_bibtex_writer_uses_fixed_field_width_for_long_field_names() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "misc",
            "title": "Title",
            "colrev.vendor.identifier_that_exceeds_padding": "value",
        }
    }

    text = to_string(records, format="bib")

    assert "   title                         = {Title}," in text
    assert "   colrev.vendor.identifier_that_exceeds_padding  = {value}," in text


def test_bibtex_writer_preserves_dashes_in_colrev_extension_fields() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "article",
            "ID": "example",
            "colrev.web_of_science.unique-id": "WOS:123",
            "colrev.web_of_science.article-number": "6756",
            "article-number": "ordinary field",
        }
    }

    text = to_string(records, format="bib")

    assert "colrev.web_of_science.unique-id" in text
    assert "colrev.web_of_science.article-number" in text
    assert "article_number" in text
    assert loads_raw(text, format="bib")[0]["colrev.web_of_science.unique-id"] == (
        "WOS:123"
    )


@pytest.mark.parametrize(
    "value",
    [
        "The Journal for {CAPITALLETTER} easy writing",
        "The Journal for {CAPITAL {NESTED} GROUP} easy writing",
    ],
)
def test_bibtex_writer_preserves_nested_braces(value: str) -> None:
    records = {"example": {"ENTRYTYPE": "article", "journal": value}}

    text = to_string(records, format="bib")

    assert f"{{{value}}}" in text
    assert r"\}" not in text
    assert loads_raw(text, format="bib")[0]["journal"] == value


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("unmatched {", r"unmatched \{"),
        ("unmatched }", r"unmatched \}"),
        ("} closing before opening {", r"\} closing before opening \{"),
        # Typos from id_0006185 (ldd-full-benchmark/cardiac), where "{" was
        # typed instead of "(".
        (
            "prior to myocardial ischaemia {remote ischaemic preconditioning "
            "RIPC) or after the onset",
            r"prior to myocardial ischaemia \{remote ischaemic preconditioning "
            "RIPC) or after the onset",
        ),
        (
            "effects of RIPC but not RIPost {33.2+/-6% with RIPC+wort. "
            "18.0+/-3.4% with RIPost+wort",
            r"effects of RIPC but not RIPost \{33.2+/-6% with RIPC+wort. "
            "18.0+/-3.4% with RIPost+wort",
        ),
        ("{stray before {DNA} group", r"\{stray before {DNA} group"),
        ("{DNA} group then stray} and {RNA}", r"{DNA} group then stray\} and {RNA}"),
        ("{{nested} group missing a close", r"\{{nested} group missing a close"),
        (r"escaped \{ kept, stray { escaped", r"escaped \{ kept, stray \{ escaped"),
        (r"line break \\{ stray", r"line break \\\{ stray"),
    ],
)
def test_bibtex_writer_escapes_unbalanced_braces(value: str, expected: str) -> None:
    records = {"id_0006185": {"ENTRYTYPE": "article", "abstract": value}}

    with pytest.warns(UserWarning, match=r"'id_0006185' \(fields: abstract\)"):
        text = to_string(records, format="bib")

    assert f"{{{expected}}}" in text
    assert loads_raw(text, format="bib")[0]["abstract"] == expected


@pytest.mark.parametrize(
    "value",
    [
        "No braces at all",
        "The {RISK} pathway and {PI3K-Akt} signalling",
        "The Journal for {CAPITAL {NESTED} GROUP} easy writing",
        r"Already escaped \{literal\} braces",
    ],
)
def test_bibtex_writer_does_not_warn_without_unbalanced_braces(value: str) -> None:
    records = {"example": {"ENTRYTYPE": "article", "title": value}}

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        text = to_string(records, format="bib")

    assert f"{{{value}}}" in text


def test_bibtex_writer_warns_once_per_record_listing_escaped_fields() -> None:
    records = {
        "a": {
            "ENTRYTYPE": "article",
            "title": "Title {typo",
            "abstract": "Abstract typo}",
        },
        "b": {"ENTRYTYPE": "article", "title": "Balanced {DNA}"},
        "c": {"ENTRYTYPE": "article", "abstract": "Another {typo"},
    }

    with pytest.warns(UserWarning) as caught:
        to_string(records, format="bib")

    assert [str(warning.message) for warning in caught] == [
        "Escaped unbalanced braces in BibTeX record 'a' (fields: title, abstract)",
        "Escaped unbalanced braces in BibTeX record 'c' (fields: abstract)",
    ]
    assert records["a"]["title"] == "Title {typo"


def test_bibtex_writer_uses_default_colrev_field_order() -> None:
    fields = [
        "colrev_origin",
        "colrev_status",
        "colrev_masterdata_provenance",
        "colrev_data_provenance",
        "colrev_pdf_id",
        "screening_criteria",
        "file",
        "prescreen_exclusion",
        "doi",
        "grobid-version",
        "colrev.dblp.dblp_key",
        "colrev.semantic_scholar.id",
        "colrev.web_of_science.unique-id",
        "author",
        "booktitle",
        "journal",
        "title",
        "year",
        "volume",
        "number",
        "pages",
        "editor",
        "publisher",
        "url",
        "abstract",
    ]
    records = {
        "example": {
            "ENTRYTYPE": "article",
            "ID": "example",
            **{field: field for field in reversed(fields)},
        }
    }

    text = to_string(records, format="bib")

    expected_order = [
        "colrev_origin",
        "colrev_status",
        "colrev_masterdata_provenance",
        "colrev_data_provenance",
        "colrev_pdf_id",
        "screening_criteria",
        "file",
        "prescreen_exclusion",
        "doi",
        "grobid_version",
        "colrev.dblp.dblp_key",
        "colrev.semantic_scholar.id",
        "colrev.web_of_science.unique-id",
        "author",
        "booktitle",
        "journal",
        "title",
        "year",
        "volume",
        "number",
        "pages",
        "editor",
        "publisher",
        "url",
        "abstract",
    ]
    actual_order = [
        line.split(" = ", 1)[0].strip() for line in text.splitlines() if " = " in line
    ]
    assert actual_order == expected_order


def test_bibtex_writer_sorts_unlisted_fields_alphabetically() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "article",
            "custom_second": "second",
            "title": "Title",
            "doi": "10.1234/example",
            "custom_first": "first",
            "ID": "example",
        }
    }

    text = to_string(records, format="bib", field_order=["doi", "title"])

    actual_order = [
        line.split(" = ", 1)[0].strip() for line in text.splitlines() if " = " in line
    ]
    assert actual_order == ["doi", "title", "custom_first", "custom_second"]


def test_bibtex_default_order_sorts_extra_fields_after_colrev_fields() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "article",
            "custom_z": "last alphabetically",
            "title": "Title",
            "custom_a": "first alphabetically",
            "author": "Author",
        }
    }

    text = to_string(records, format="bib")

    actual_order = [
        line.split(" = ", 1)[0].strip() for line in text.splitlines() if " = " in line
    ]
    assert actual_order == ["author", "title", "custom_a", "custom_z"]


def test_bibtex_writer_can_preserve_all_field_input_order() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "article",
            "custom_z": "last alphabetically",
            "title": "Title",
            "custom_a": "first alphabetically",
            "doi": "10.1234/example",
            "ID": "example",
        }
    }

    text = to_string(records, format="bib", sort_fields=False)

    actual_order = [
        line.split(" = ", 1)[0].strip() for line in text.splitlines() if " = " in line
    ]
    assert actual_order == ["custom_z", "title", "custom_a", "doi"]


def test_bibtex_writer_custom_order_and_sort_opt_out() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "article",
            "custom_z": "last alphabetically",
            "title": "Title",
            "custom_a": "first alphabetically",
            "doi": "10.1234/example",
            "ID": "example",
        }
    }

    sorted_text = to_string(records, format="bib", field_order=["doi", "title"])
    preserved_text = to_string(
        records, format="bib", field_order=["doi", "title"], sort_fields=False
    )

    def field_names(text: str) -> list[str]:
        return [
            line.split(" = ", 1)[0].strip()
            for line in text.splitlines()
            if " = " in line
        ]

    assert field_names(sorted_text) == ["doi", "title", "custom_a", "custom_z"]
    assert field_names(preserved_text) == ["custom_z", "title", "custom_a", "doi"]


def test_file_writer_accepts_custom_field_order(tmp_path: Path) -> None:
    output = tmp_path / "ordered.bib"
    write(
        {
            "example": {
                "ENTRYTYPE": "article",
                "title": "Title",
                "author": "Author",
            }
        },
        path=output,
        field_order=["title", "author"],
    )

    text = output.read_text(encoding="utf-8")
    actual_order = [
        line.split(" = ", 1)[0].strip() for line in text.splitlines() if " = " in line
    ]
    assert actual_order == ["title", "author"]


def test_file_writer_can_preserve_field_input_order(tmp_path: Path) -> None:
    output = tmp_path / "input-order.bib"
    write(
        {
            "example": {
                "ENTRYTYPE": "article",
                "custom_z": "last alphabetically",
                "title": "Title",
                "custom_a": "first alphabetically",
            }
        },
        path=output,
        sort_fields=False,
    )

    actual_order = [
        line.split(" = ", 1)[0].strip()
        for line in output.read_text(encoding="utf-8").splitlines()
        if " = " in line
    ]
    assert actual_order == ["custom_z", "title", "custom_a"]


def test_bibtex_dotted_field_names_are_preserved_when_writing(tmp_path: Path) -> None:
    records = {
        "example": {
            "ID": "example",
            "ENTRYTYPE": "article",
            "colrev.vendor.identifier": "abc123",
        }
    }

    text = to_string(records, format="bib", field_order=["colrev.vendor.identifier"])
    output = tmp_path / "dotted.bib"
    write(records, path=output, field_order=["colrev.vendor.identifier"])

    assert "colrev.vendor.identifier" in text
    assert "colrev.vendor.identifier" in output.read_text(encoding="utf-8")


def test_declared_provenance_mapping_uses_legacy_format() -> None:
    provenance = {
        "author": {"source": "ebsco_bib.bib/11111111111111111", "note": ""},
        "title": {"source": "manual.bib/entry1", "note": "checked"},
    }
    records = {
        "example": {"ENTRYTYPE": "article", "colrev_masterdata_provenance": provenance}
    }

    text = to_string(
        records,
        format="bib",
        mapping_fields=["colrev_masterdata_provenance"],
    )

    assert (
        "   colrev_masterdata_provenance  = {author:ebsco_bib.bib/11111111111111111;;\n"
        "                                    title:manual.bib/entry1;checked;}," in text
    )


def test_declared_lists_use_semicolon_format() -> None:
    value = ["CROSSREF.bib/001792", "DBLP.bib/001703"]
    records = {"example": {"ENTRYTYPE": "misc", "custom_list": value}}
    text = to_string(records, format="bib", list_fields=["custom_list"])

    assert (
        f"   {'custom_list':<28}  = {{CROSSREF.bib/001792;\n"
        "                                    DBLP.bib/001703;}," in text
    )


def test_empty_declared_mapping_and_list_are_omitted() -> None:
    records = {"example": {"ENTRYTYPE": "misc", "provenance": {}, "origins": []}}
    text = to_string(
        records,
        format="bib",
        mapping_fields=["provenance"],
        list_fields=["origins"],
    )

    parsed = loads_raw(
        text,
        format="bib",
        mapping_fields=["provenance"],
        list_fields=["origins"],
    )
    assert "provenance" not in parsed[0]
    assert "origins" not in parsed[0]


def test_bibtex_writer_skips_only_exact_empty_string_dict_and_list() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "misc",
            "empty_string": "",
            "empty_mapping": {},
            "empty_list": [],
            "none_value": None,
            "whitespace": " ",
            "nan_value": float("nan"),
        }
    }

    text = to_string(records, format="bib")

    assert "empty_string" not in text
    assert "empty_mapping" not in text
    assert "empty_list" not in text
    assert "none_value" in text and "{None}" in text
    assert "whitespace" in text and "{ }" in text
    assert "nan_value" in text and "{nan}" in text


def test_bibtex_writer_formats_legacy_provenance_fields() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "article",
            "colrev_origin": ["B", "A;", "A"],
            "colrev_masterdata_provenance": {
                "title": {"source": "db;={value}", "note": "z,a,,b"}
            },
        }
    }

    text = to_string(records, format="bib")

    assert "colrev_origin" in text
    assert (
        "{A;\n                                    A;\n                                    B;}"
        in text
    )
    assert "colrev_masterdata_provenance  = {title:db___value_;a,b,z;}" in text


def test_undeclared_structures_keep_writing_error() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "misc",
            "mapping": {"nested": []},
            "items": [1, {"nested": "value"}],
        }
    }

    with pytest.raises(SerializationError, match="non-scalar"):
        to_string(records, format="bib")


def test_provenance_mapping_rejects_arbitrary_nested_values() -> None:
    records = {
        "example": {
            "ENTRYTYPE": "misc",
            "provenance": {
                "author": {"source": "db", "note": "", "nested": {"x": "y"}}
            },
        }
    }
    with pytest.raises(SerializationError):
        to_string(records, format="bib", mapping_fields=["provenance"])


def test_structured_field_declaration_must_be_unambiguous() -> None:
    with pytest.raises(RecordValidationError, match="both mappings and lists"):
        to_string(
            {"example": {"ENTRYTYPE": "misc"}},
            format="bib",
            mapping_fields=["data"],
            list_fields=["data"],
        )


def test_raw_file_writer_uses_legacy_mapping_and_list_formats(tmp_path: Path) -> None:
    provenance = {"CURATED": {"source": "github...", "note": ""}}
    origins = ["CROSSREF.bib/001792", "DBLP.bib/001703"]
    records = {
        "example": {
            "ENTRYTYPE": "article",
            "provenance": provenance,
            "colrev_origin": origins,
        }
    }
    path = tmp_path / "raw.bib"

    write(
        records,
        path=path,
        mapping_fields=["provenance"],
        list_fields=["colrev_origin"],
    )

    loaded = load_raw(
        path, mapping_fields=["provenance"], list_fields=["colrev_origin"]
    )
    assert loaded[0]["provenance"] == provenance
    assert loaded[0]["colrev_origin"] == origins
