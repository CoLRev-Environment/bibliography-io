"""Shared fixtures for the bibliography-io test suite."""

import importlib
import sys
from collections.abc import Callable
from importlib.metadata import entry_points
from itertools import count
from pathlib import Path
from types import ModuleType

import pytest

_DISTRIBUTION_NUMBERS = count(1)


@pytest.fixture
def no_markdown_backend() -> None:
    """Skip the test if an installed Markdown backend would bypass GROBID."""
    if entry_points(group="bibliography_io.backends", name="markdown"):
        pytest.skip("an installed Markdown backend takes precedence over GROBID")


@pytest.fixture
def register_entry_point(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[str, str, object], None]:
    """Return a function that installs an entry point for the current test.

    Each call writes the metadata of a separate distribution to a temporary
    directory on ``sys.path``, so ``importlib.metadata.entry_points()`` finds
    the registered object as it would find one from an installed package.
    """
    site = tmp_path / "entry_points"
    site.mkdir()
    monkeypatch.syspath_prepend(str(site))

    def register(group: str, name: str, obj: object) -> None:
        module_name = f"bibliography_io_test_plugin_{next(_DISTRIBUTION_NUMBERS)}"
        module = ModuleType(module_name)
        module.plugin = obj
        monkeypatch.setitem(sys.modules, module_name, module)
        dist_info = site / f"{module_name}-0.dist-info"
        dist_info.mkdir()
        (dist_info / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: {module_name}\nVersion: 0\n",
            encoding="utf-8",
        )
        (dist_info / "entry_points.txt").write_text(
            f"[{group}]\n{name} = {module_name}:plugin\n", encoding="utf-8"
        )
        importlib.invalidate_caches()

    return register
