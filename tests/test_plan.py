"""build.checks with a RulerSpec rebuilds every recorded check circuit gate-identical, and its manifest records the
finishing level of every mirror (step 3, 2026-12-02). Reads PSF_VERIFY_NOTEBOOK; skipped without it."""
import importlib.util
import json
import os

import pytest

NB = os.environ.get("PSF_VERIFY_NOTEBOOK")
pytestmark = pytest.mark.skipif(not NB, reason="PSF_VERIFY_NOTEBOOK is not set")
_spec = importlib.util.spec_from_file_location("test_records_helpers", os.path.join(os.path.dirname(__file__),
                                                                                    "test_records.py"))
TR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(TR)


def plan_of(key):
    """build.checks for one record folder, its inputs taken from the record as in test_records.py."""
    from psf_verify import build
    folder = os.path.join(NB, TR.RECORDS[key])
    sent = TR.sent_circuits(folder)
    runs = os.path.join(folder, "runs")
    b = json.load(open(os.path.join(folder, "build.json"))) if os.path.exists(os.path.join(folder, "build.json")) else {}
    names = set(sent)
    users = {n for n in names if not n.endswith(("_mirror", "_smirror", "_floor", "_twin")) and "readout" not in n
             and not n.startswith("ksent")}
    ruler_night = any(n.endswith("_smirror") for n in names)
    smirrors, readouts = [], []
    for n in sorted(names):
        if n.endswith("_smirror"):
            r = TR._json(os.path.join(runs, n + ".json"))
            smirrors.append(build.StringMirror(n, of=n[: -len("_smirror")], flips=tuple(r["flips"])))
        elif "readout" in n:
            r = TR._json(os.path.join(runs, n + ".json"))
            bits = "".join(b["strings"][r["string"]][p] for p in r["positions"])
            order = tuple(int(r["mapping"][str(lb)] if str(lb) in r["mapping"] else r["mapping"][lb]) for lb in r["labels"])
            readouts.append(build.Readout(n, tuple(r["physical"]), bits, order, sent[n][0].num_qubits))
    zero_of = tuple(sorted(n[: -len("_mirror")] for n in names if n.endswith("_mirror")))
    compiled = {u: sent[u][0] for u in sorted(users)}
    level = TR.MIRROR_LEVEL.get(key, 1)
    if ruler_night:
        spec = build.RulerSpec(string_mirrors=tuple(smirrors), readouts=tuple(readouts), zero_mirrors_of=zero_of)
        return build.checks(compiled, kinds=(), rulers=spec, mirror_level=level), sent
    kinds = tuple(k for k in ("floor", "mirror", "twin") if any(n.endswith("_" + k) for n in names))
    compiled = {u: c for u, c in compiled.items() if any(n.startswith(u + "_") for n in names)}
    return build.checks(compiled, kinds=kinds, mirror_level=level), sent


@pytest.mark.parametrize("key", sorted(TR.RECORDS))
def test_plan_rebuilds_the_record(key):
    from psf_verify.assent import gate_list
    plan, sent = plan_of(key)
    skip = TR.FROM_LOGICAL.get(key, set())
    checked = [e for e in plan.manifest if e["kind"] != "user" and e["label"] in sent and e["label"] not in skip]
    assert checked, "no check circuit compared"
    bad = [e["label"] for e in checked if gate_list(plan.circuits[e["label"]]) != gate_list(sent[e["label"]][0])]
    assert not bad, bad
    # decision 4 (2026-12-02): circuits rebuilt from a record keep the register names they were sent with
    names = [e["label"] for e in checked if [r.name for r in plan.circuits[e["label"]].cregs] !=
             [r.name for r in sent[e["label"]][0].cregs]]
    assert not names, names
    sent_checks = {n for n in sent if n.endswith(("_mirror", "_smirror", "_floor", "_twin")) or "readout" in n}
    assert sent_checks - skip <= {e["label"] for e in checked}, sorted(sent_checks - skip - {e["label"] for e in checked})


@pytest.mark.parametrize("key", sorted(TR.RECORDS))
def test_manifest_records_the_mirror_level(key):
    plan, _ = plan_of(key)
    want = TR.MIRROR_LEVEL.get(key, 1)
    mirrors = [e for e in plan.manifest if e["kind"] in ("zero_mirror", "string_mirror")]
    assert mirrors and all(e["mirror_level"] == want for e in mirrors)
    assert all(e["mirror_level"] is None for e in plan.manifest if e["kind"] not in ("zero_mirror", "string_mirror"))
    json.dumps(plan.manifest)                                            # the manifest is plain JSON


# The 3D lattices' records hold the logical lattice's edges (28 per circuit, routed onto 18 physical couplers): not the
# couplers of the compiled circuit's CZ gates, so they are not compared.
EDGES_NOT_COMPARED = {"os3d-gate-2026-11-07": {f"p2d_g3d{g}_t{t}" for g in range(4) for t in (1, 2, 3)}}


@pytest.mark.parametrize("key", sorted(TR.RECORDS))
def test_manifest_edges_are_the_recorded_edges(key):
    """Home's decision 2 of 2026-12-02: each user entry's edges (the couplers of its CZ gates) equal the edges the
    record wrote for that circuit, mapped to physical qubits."""
    plan, _ = plan_of(key)
    folder = os.path.join(NB, TR.RECORDS[key])
    skip = EDGES_NOT_COMPARED.get(key, set())
    compared = 0
    for e in plan.manifest:
        if e["kind"] != "user" or e["label"] in skip:
            continue
        r = TR._json(os.path.join(folder, "runs", e["label"] + ".json"))
        m = r.get("mapping") or {}
        phys = sorted(sorted(int(m[str(a)] if str(a) in m else m.get(a, a)) for a in ed) for ed in r["edges"])
        assert phys == e["edges"], e["label"]
        compared += 1
    assert compared
