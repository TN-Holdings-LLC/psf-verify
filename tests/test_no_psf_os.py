"""psf_verify never imports psf_os (design draft v0, section 2)."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_no_import_of_psf_os_in_the_source():
    bad = []
    for dp, _, fn in os.walk(os.path.join(ROOT, "psf_verify")):
        for f in fn:
            if f.endswith(".py"):
                for k, line in enumerate(open(os.path.join(dp, f), encoding="utf-8"), 1):
                    if re.match(r"\s*(import\s+psf_os\b|from\s+psf_os\b)", line):
                        bad.append(f"{f}:{k}")
    assert not bad, bad


def test_imports_with_psf_os_blocked():
    code = ("import sys; sys.modules['psf_os'] = None; sys.path.insert(0, %r); "
            "import psf_verify, psf_verify.build, psf_verify.assent, psf_verify._sim; "
            "import psf_verify.recount, psf_verify.words, psf_verify.seal; "
            "from psf_verify.build import floor, mirror, twin, rulers; print('ok')") % ROOT
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == "ok", out.stderr
