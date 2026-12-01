"""psf_verify.assent.summary of every circuit as sent equals the summary psf-os wrote into the job's manifest
(compiled.summary: cz, depth, gates_sha256) on the 0.3.3 records. Reads PSF_VERIFY_NOTEBOOK; skipped without it."""
import gzip
import io
import json
import os

import pytest

NB = os.environ.get("PSF_VERIFY_NOTEBOOK")
pytestmark = pytest.mark.skipif(not NB, reason="PSF_VERIFY_NOTEBOOK is not set")
JOBS = ["results/ohm-ruler7-night-2026-11-30/or7/job", "results/ohm-ruler5-night-2026-11-27/or5/job",
        "results/ohm-ruler4-night-2026-11-26/or4/job"]


@pytest.mark.parametrize("job", JOBS)
def test_summary_equals_the_manifest(job):
    from qiskit import qpy
    from psf_verify.assent import summary
    d = os.path.join(NB, job)
    man = json.load(open(os.path.join(d, "manifest.json")))
    want = man["compiled"]["summary"]
    p = os.path.join(d, "circuits.qpy")
    cs = qpy.load(open(p, "rb")) if os.path.exists(p) else qpy.load(io.BytesIO(gzip.open(p + ".gz").read()))
    got = [summary(c) for c in cs]
    assert len(got) == len(want)
    bad = [k for k, (g, w) in enumerate(zip(got, want)) if g != w]
    assert not bad, f"{len(bad)} circuits differ, e.g. pub {bad[0]}: {got[bad[0]]} against {want[bad[0]]}"
