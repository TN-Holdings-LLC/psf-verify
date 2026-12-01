"""The check circuits psf_verify builds, rebuilt from a record alone, are gate-identical to the ones sent (design draft
v0, section 5.1). The lab notebook is read from PSF_VERIFY_NOTEBOOK (a checkout of psf-os-lab-notebook); nothing of
it is copied here. Without it these tests are skipped.

Per record folder (the one holding runs/ and job/): the circuits as sent are read from job/circuits.qpy by the
manifest's cell names where that file exists, else from runs/<name>.qpy(.gz). Inputs taken from the record only:
the compiled user circuit (runs/<tag>.qpy), its measured qubits, the string mirror's flips (runs/<tag>_smirror.json),
the readout circuits' string, positions, physical qubits, labels and mapping (their json) and the strings
(build.json). Compared by psf_verify.assent.gate_list.
"""
import ast
import gzip
import io
import json
import os

import pytest

NB = os.environ.get("PSF_VERIFY_NOTEBOOK")
pytestmark = pytest.mark.skipif(not NB, reason="PSF_VERIFY_NOTEBOOK is not set")

RECORDS = {
    "ohm-ruler7-night-2026-11-30": "results/ohm-ruler7-night-2026-11-30/or7",
    "ohm-ruler5-night-2026-11-27": "results/ohm-ruler5-night-2026-11-27/or5",
    "ohm-ruler4-night-2026-11-26": "results/ohm-ruler4-night-2026-11-26/or4",
    "twin-2026-11-13-hub": "results/twin-2026-11-13/ibm_marrakesh_hub",
    "twin-2026-11-13-xx": "results/twin-2026-11-13/ibm_marrakesh_xx",
    "daily-2026-11-05-fez": "results/daily/2026-11-05/ibm_fez/run",
    "os3d-gate-2026-11-07": "results/os3d-gate-2026-11-07/ibm_marrakesh/run",
}
# The mirror's finishing pass: level 1 (psf-os user2d.build_batch) except the 3D lattices, finished at level 0
# (translation only, psf-os grid3d.mirror_of_compiled).
MIRROR_LEVEL = {"os3d-gate-2026-11-07": 0}
# Mirrors psf-os built from the LOGICAL circuit (user2d's own mirror, recompiled at level 1), not from the compiled
# one: a mirror of the compiled circuit gives other gates, and the logical circuit is not among the record's files.
# Listed, not compared (reported as NOT REBUILT).
FROM_LOGICAL = {"os3d-gate-2026-11-07": {"p2d_hex_t1_mirror", "p2d_hex_t2_mirror", "p2d_hex_t3_mirror"}}


def _qpy(path):
    from qiskit import qpy
    if os.path.exists(path):
        return qpy.load(open(path, "rb"))
    return qpy.load(io.BytesIO(gzip.open(path + ".gz").read()))


def _json(path):
    d = json.load(open(path))
    for k in ("mapping", "labels"):
        if isinstance(d.get(k), str):
            d[k] = ast.literal_eval(d[k])
    return d


def sent_circuits(folder):
    """{record name: [circuits as sent]}."""
    job = os.path.join(folder, "job")
    man = json.load(open(os.path.join(job, "manifest.json")))
    cname = {c["cell"]: c["name"] for c in man["cells"]}
    out = {}
    if os.path.exists(os.path.join(job, "circuits.qpy")) or os.path.exists(os.path.join(job, "circuits.qpy.gz")):
        cs = _qpy(os.path.join(job, "circuits.qpy"))
        for k, p in enumerate(man["pubs"]):
            out.setdefault(cname[p["cell"]], []).append(cs[k])
    else:
        for name in cname.values():
            out[name] = _qpy(os.path.join(folder, "runs", name + ".qpy"))
    return out


def rebuild(folder, sent, level=1):
    """[(record name, kind, rebuilt circuit or None, why)] for every check circuit of the record."""
    from psf_verify.build import floor, rulers, twin
    runs = os.path.join(folder, "runs")
    build = json.load(open(os.path.join(folder, "build.json"))) if os.path.exists(os.path.join(folder, "build.json")) else {}
    out = []
    for name in sorted(sent):
        for suf, kind in (("_mirror", "zero mirror"), ("_smirror", "string mirror"), ("_floor", "floor"),
                          ("_twin", "twin")):
            if name.endswith(suf):
                tag = name[: -len(suf)]
                break
        else:
            kind = "readout" if "readout" in name else None
            tag = None
        if kind is None:
            continue
        if kind == "readout":
            r = _json(os.path.join(runs, name + ".json"))
            strings = build.get("strings", {})
            if r.get("string") not in strings or "positions" not in r:
                out.append((name, kind, None, "the string or the positions are not in the record"))
                continue
            bits = "".join(strings[r["string"]][p] for p in r["positions"])
            order = [int(r["mapping"][str(lb)] if str(lb) in r["mapping"] else r["mapping"][lb]) for lb in r["labels"]]
            n = sent[name][0].num_qubits
            out.append((name, kind, rulers.readout_circuit(n, r["physical"], bits, order), ""))
            continue
        user = sent.get(tag) or (_qpy(os.path.join(runs, tag + ".qpy")) if os.path.exists(os.path.join(runs, tag + ".qpy"))
                                 or os.path.exists(os.path.join(runs, tag + ".qpy.gz")) else None)
        if user is None:
            out.append((name, kind, None, f"the user circuit {tag} is not in the record"))
            continue
        cu = user[0]
        if kind == "floor":
            out.append((name, kind, floor.floor_of(cu), ""))
        elif kind == "twin":
            out.append((name, kind, twin.twin(cu), ""))
        elif kind == "zero mirror":
            out.append((name, kind, rulers.zero_mirror(cu, rulers.measured_qubits(cu), level), ""))
        else:
            r = _json(os.path.join(runs, name + ".json"))
            zm = rulers.zero_mirror(cu, rulers.measured_qubits(cu))
            out.append((name, kind, rulers.string_mirror(zm, r["flips"]), ""))
    return out


def compare(key):
    from psf_verify.assent import gate_list
    folder = os.path.join(NB, RECORDS[key])
    sent = sent_circuits(folder)
    res = []
    for name, kind, c, why in rebuild(folder, sent, MIRROR_LEVEL.get(key, 1)):
        if name in FROM_LOGICAL.get(key, ()):
            c, why = None, "built by psf-os from the logical circuit, which the record does not hold"
        if c is None:
            res.append((name, kind, "NOT REBUILT: " + why))
        else:
            res.append((name, kind, "SAME" if gate_list(c) == gate_list(sent[name][0]) else "DIFFERENT"))
    return res


@pytest.mark.parametrize("key", sorted(RECORDS))
def test_check_circuits_are_gate_identical(key):
    res = compare(key)
    assert res, f"{key}: no check circuit found"
    bad = [r for r in res if r[2] != "SAME" and r[0] not in FROM_LOGICAL.get(key, ())]
    print(key, {k: sum(1 for r in res if r[1] == k) for k in sorted({r[1] for r in res})}, "not SAME:", bad)
    assert not bad, bad


if __name__ == "__main__":
    for key in sorted(RECORDS):
        res = compare(key)
        kinds = sorted({r[1] for r in res})
        print(key, {k: (sum(1 for r in res if r[1] == k and r[2] == "SAME"), sum(1 for r in res if r[1] == k))
                    for k in kinds}, [r for r in res if r[2] != "SAME"][:3])


def test_a_given_target_is_used():
    """zero_mirror(..., target=T) finishes with T (home's decision of 2026-12-01): with target_of(compiled) passed in,
    the circuit is the same as without it (one recorded circuit)."""
    from psf_verify.assent import gate_list
    from psf_verify.build import rulers
    folder = os.path.join(NB, RECORDS["ohm-ruler7-night-2026-11-30"])
    sent = sent_circuits(folder)
    cu = sent["p2d_A0_t3_L_s00"][0]
    q = rulers.measured_qubits(cu)
    a = rulers.zero_mirror(cu, q)
    b = rulers.zero_mirror(cu, q, target=rulers.target_of(cu))
    assert gate_list(a) == gate_list(b) == gate_list(sent["p2d_A0_t3_L_s00_mirror"][0])
