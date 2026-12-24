"""Tests for repairing BibTeX files."""

import logging
from pathlib import Path

import pytest

from bibliography_io import fix_bib_file


def test_fix_bib_file_repairs_citation_keys_and_field_names(
    tmp_path: Path, caplog
) -> None:
    caplog.set_level(logging.INFO)
    path = tmp_path / "malformed.bib"
    path.write_text(
        """\
@article{first;key,
  author name = {Example, Alex},
  title={Preserve this field},
}
@article{second key,
  title={Another entry},
}
""",
        encoding="utf-8",
    )

    fix_bib_file(path, logger=logging.getLogger(__name__))

    repaired = path.read_text(encoding="utf-8")
    assert "@article{first_key," in repaired
    assert "author_name = {Example, Alex}," in repaired
    assert "title={Preserve this field}," in repaired
    assert "@article{second_key," in repaired
    assert "title={Another entry}," in repaired
    assert "Fix invalid key" in caplog.text


def test_fix_bib_file_adds_alphabetic_suffix_to_duplicate_ids(
    tmp_path: Path, caplog
) -> None:
    caplog.set_level(logging.INFO)
    path = tmp_path / "duplicates.bib"
    path.write_text(
        """\
@article{same,
  title={First},
}
@article{same,
  title={Second},
}
@article{samea,
  title={Already suffixed},
}
@article{same,
  title={Third},
}
""",
        encoding="utf-8",
    )

    fix_bib_file(path, logger=logging.getLogger(__name__))

    repaired = path.read_text(encoding="utf-8")
    assert [
        line.split("{", 1)[1].split(",", 1)[0]
        for line in repaired.splitlines()
        if line.startswith("@article{")
    ] == ["same", "samea", "sameaa", "sameb"]
    assert "title={First}" in repaired
    assert "title={Second}" in repaired
    assert "title={Third}" in repaired
    assert "Fix duplicate ID: same >> samea" in caplog.text
    assert "Fix duplicate ID: same >> sameb" in caplog.text


@pytest.mark.parametrize("contents", ["", "short"])
def test_fix_bib_file_leaves_short_files_unchanged(
    tmp_path: Path, contents: str
) -> None:
    path = tmp_path / "short.bib"
    path.write_text(contents, encoding="utf-8")

    fix_bib_file(path, logger=logging.getLogger(__name__))

    assert path.read_text(encoding="utf-8") == contents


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
