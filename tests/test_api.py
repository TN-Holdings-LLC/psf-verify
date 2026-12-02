"""The entries of docs/api.md: every name in a module's __all__ exists, the version agrees with pyproject.toml, and
every example of docs/api.md runs (the notebook one only with PSF_VERIFY_NOTEBOOK)."""
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULES = ("psf_verify", "psf_verify.build", "psf_verify.recount", "psf_verify.words", "psf_verify.seal",
           "psf_verify.assent")


@pytest.mark.parametrize("name", MODULES)
def test_all_names_exist(name):
    import importlib
    m = importlib.import_module(name)
    assert m.__all__ and all(hasattr(m, n) for n in m.__all__)


def test_version_agrees_with_pyproject():
    import psf_verify
    text = open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8").read()
    assert re.search(r'^version = "([^"]+)"', text, re.M).group(1) == psf_verify.__version__


def _examples():
    path = os.path.join(ROOT, "docs", "api.md")
    if not os.path.exists(path):
        return []
    return re.findall(r"```python\n(.*?)```", open(path, encoding="utf-8").read(), re.S)


def test_api_md_is_present():
    """docs/api.md is in the checkout and in the sdist (MANIFEST.in); without it the examples below would not run."""
    assert _examples(), "docs/api.md not found or without examples"


@pytest.mark.parametrize("k", range(len(_examples())))
def test_api_example_runs(k):
    code = _examples()[k]
    if "PSF_VERIFY_NOTEBOOK" in code and not os.environ.get("PSF_VERIFY_NOTEBOOK"):
        pytest.skip("needs PSF_VERIFY_NOTEBOOK")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-900:]
