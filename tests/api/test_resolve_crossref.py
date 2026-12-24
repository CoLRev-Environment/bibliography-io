"""Tests for resolving BibTeX crossref fields."""

import logging

from bibliography_io import resolve_crossref


def test_resolve_crossref_inherits_parent_fields_and_removes_parent(caplog) -> None:
    records = {
        "child": {
            "ID": "child",
            "ENTRYTYPE": "inproceedings",
            "crossref": "proceedings",
            "title": "Child title",
        },
        "proceedings": {
            "ID": "proceedings",
            "ENTRYTYPE": "proceedings",
            "booktitle": "Conference",
            "title": "Parent title",
        },
        "standalone": {"ID": "standalone", "ENTRYTYPE": "article"},
    }

    resolve_crossref(records, logger=logging.getLogger(__name__))

    assert records == {
        "child": {
            "ID": "child",
            "ENTRYTYPE": "inproceedings",
            "title": "Child title",
            "booktitle": "Conference",
        },
        "standalone": {"ID": "standalone", "ENTRYTYPE": "article"},
    }


def test_resolve_crossref_logs_and_preserves_child_for_missing_parent(caplog) -> None:
    records = {"child": {"ID": "child", "crossref": "missing"}}

    resolve_crossref(records)

    assert records == {"child": {"ID": "child", "crossref": "missing"}}
    assert "crossref record (ID=missing) not found" in caplog.text
    assert [record.name for record in caplog.records] == ["bibliography_io"]


def test_resolve_crossref_removes_shared_parent_only_once() -> None:
    records = {
        "first": {"ID": "first", "crossref": "parent"},
        "second": {"ID": "second", "crossref": "parent"},
        "parent": {"ID": "parent", "booktitle": "Conference"},
    }

    resolve_crossref(records, logger=logging.getLogger(__name__))

    assert records == {
        "first": {"ID": "first", "booktitle": "Conference"},
        "second": {"ID": "second", "booktitle": "Conference"},
    }
