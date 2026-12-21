# Putting psf-verify on PyPI (DRAFT, 2026-12-18; nothing has been uploaded; 0.1.1 decided)

The owner's decisions of 2026-12-18: psf-verify goes to PyPI first (psf-os depends on psf-verify 0.1); on 2026-12-21
(decision 8): psf-verify 0.1.1 goes out now, psf-os 0.4.2 after the demon night; a personal PyPI account; Trusted Publishing from GitHub Actions (no API token). This file is not part
of the sdist or the wheel.

## What this branch (pypi-0.1.x) adds

- `.github/workflows/publish.yml`, in psf-os's form: on a `v*` tag, build (and `twine check --strict`), then PyPI
  (environment `pypi`), the publishing job with `id-token: write`, by `pypa/gh-action-pypi-publish@release/v1`. No
  TestPyPI step (the owner, 2026-12-19). `pyproject.toml` already has the PyPI fields.

## The version: 0.1.1 (the owner's decision of 2026-12-18 04:22 CET)

- PyPI never takes a version number twice (not even after a deletion), and the tag `v0.1.0` has no `publish.yml`, so
  psf-verify goes out as **0.1.1**: `pyproject.toml`, `psf_verify/__init__.py`, `CITATION.cff` (its date and DOI stay
  0.1.0's, marked as drafts until the release) and the CHANGELOG's 0.1.1 entry ("only changes for distributing on PyPI;
  the package behaves as 0.1.0 does": `psf_verify/` is unchanged since 0.1.0's release checks). The tag is `v0.1.1`.
  psf-os's dependency `psf-verify==0.1.*` accepts it. There is no `.zenodo.json` in this repository.

## The README's links are absolute (done on 2026-12-18)

So that they work on the PyPI page, the README's links into the repository point at GitHub's main branch. The README
also says, after its first paragraph: "psf-verify is not affiliated with or endorsed by the Python Software
Foundation." (the workplace VS's commit of 2026-12-18, picked onto this branch).

- `docs/api.md` -> https://github.com/TN-Holdings-LLC/psf-verify/blob/main/docs/api.md
- `CHANGELOG.md` -> https://github.com/TN-Holdings-LLC/psf-verify/blob/main/CHANGELOG.md
- `POC/README.md` -> https://github.com/TN-Holdings-LLC/psf-verify/blob/main/POC/README.md

## After it is on PyPI (not before): the README

Superseded on 2026-12-21 (the owner's decision 9): the README says psf-verify is on PyPI (`pip install
"psf-verify[examples]"`, the clone as the other way) already in the commit before the tag, since the PyPI page shows
the README of the release and cannot be changed without a new version.

## Checked at the workplace on 2026-12-18 (no upload, no login)

`python -m build` and `twine check --strict` pass; the wheel holds `psf_verify/` and the dist-info only; it installs in
a new venv and psf-os 0.4.2's wheel installs on top of it.
