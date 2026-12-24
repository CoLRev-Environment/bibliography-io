# Releasing

Keep the project version, release notes, and Git tag synchronized when
preparing a release.

## Required pre-release checks

1. Ensure the CI test job passes. For each supported Python version, it runs the
   test suite twice: with only the test extra, which runs the core suite and
   skips tests that need optional extras, and with all extras, which runs the
   complete suite. See `docs/development.rst` for running both locally.
2. Build and validate the release artifacts, then install the wheel into a clean
   environment without optional extras. The CI `build-and-wheel-smoke` job runs
   these checks; to run them locally:

   ```shell
   python -m pip install --upgrade build twine
   python -m build
   python -m twine check dist/*
   python -m venv /tmp/bibliography-io-wheel-smoke
   /tmp/bibliography-io-wheel-smoke/bin/python -m pip install dist/*.whl
   ```

   From outside the source checkout, smoke-test imports and a primary BibTeX
   round-trip (`write_primary()` then `load_primary()`) with the installed wheel. The wheel test must not install the
   optional extras.
3. Update `project.version` in `pyproject.toml`, add release notes, and keep the
   version in the Git tag synchronized with package metadata.

## TestPyPI verification

Upload the built artifacts and test installation of the base bibliography-io
package without optional extras:

```shell
python -m twine upload --repository testpypi dist/*
python -m venv /tmp/bibliography-io-testpypi
/tmp/bibliography-io-testpypi/bin/python -m pip install \
    --index-url https://test.pypi.org/simple/ \
    --extra-index-url https://pypi.org/simple/ \
    "bibliography-io==<version>"
```

Repeat the installed-wheel smoke test against the TestPyPI installation. The
`--extra-index-url` allows runtime dependencies not mirrored on TestPyPI to
resolve from PyPI.

## PyPI publication with GitHub Actions

`.github/workflows/publish.yml` builds distributions and publishes them to PyPI
when a GitHub Release is published. Before using it:

1. Create the `bibliography-io` project on PyPI and configure a Trusted
   Publisher for this repository, the `publish.yml` workflow, and the `pypi`
   environment.
2. Create the matching GitHub `pypi` environment and configure any required
   protection rules.
3. Publish only after CI and TestPyPI verification pass. Use a `v<version>` tag
   matching `project.version` (for example, `v0.6.0`).
