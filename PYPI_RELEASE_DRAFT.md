# Putting psf-verify on PyPI (DRAFT, 2026-12-18; nothing has been uploaded)

The owner's decisions of 2026-12-18: psf-verify goes to PyPI first, with psf-os's 0.4.2 release (psf-os depends on
psf-verify 0.1); a personal PyPI account; Trusted Publishing from GitHub Actions (no API token). This file is not part
of the sdist or the wheel.

## What this branch (pypi-0.1.x) adds

- `.github/workflows/publish.yml`, in psf-os's form: on a `v*` tag, build (and `twine check --strict`), then TestPyPI
  (environment `testpypi`), then PyPI (environment `pypi`), each publishing job with `id-token: write`, by
  `pypa/gh-action-pypi-publish@release/v1`. `pyproject.toml` already has the PyPI fields.

## [OWNER] The version: 0.1.0 as it is, or 0.1.1

- **PyPI never takes a version number twice:** once a file of a version is uploaded, that version cannot be uploaded
  again, not even after it is deleted. A mistake is mended only by a new number.
- **0.1.0.** The tag `v0.1.0` exists and its commit has no `publish.yml`, so a tag-triggered workflow cannot publish it
  from that tag. Publishing 0.1.0 would mean building from a later commit under the same number (main's README
  differs from the tagged one since `v0.1.0`), so the files on PyPI would not be the tagged `v0.1.0`; or moving the
  tag, which changes what `v0.1.0` has meant on GitHub.
- **0.1.1.** The version in `pyproject.toml` and `psf_verify/__init__.py` becomes 0.1.1, the CHANGELOG gets a line
  ("the same code as 0.1.0; first release on PyPI"), and the new tag `v0.1.1` publishes it. psf-os's dependency
  `psf-verify==0.1.*` accepts it. (The workplace's reading: this one keeps the tag and the files the same; the choice
  is the owner's.)

## After it is on PyPI (not before): the README

The README keeps "not on PyPI yet, it will be uploaded there later" (twice) and the `git clone` lines until then. After
publishing: `pip install "psf-verify[examples]"` (the example script still comes from the repository or the sdist).

## Checked at the workplace on 2026-12-18 (no upload, no login)

`python -m build` and `twine check --strict` pass; the wheel holds `psf_verify/` and the dist-info only; it installs in
a new venv and psf-os 0.4.2's wheel installs on top of it.
