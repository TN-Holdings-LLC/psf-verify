"""Step 4 (home's decisions of 2026-12-02): the manifest's edges and cells, and the card's answers. No notebook
needed."""
import json

import pytest


def _circ():
    from qiskit import QuantumCircuit
    c = QuantumCircuit(5, 3)
    c.x(1)
    c.sx(2)
    c.cz(2, 1)
    c.cz(2, 3)
    c.cz(1, 2)                                     # the same coupler again: listed once
    c.rz(0.3, 3)
    c.measure([1, 2, 3], [0, 1, 2])
    return c


def test_edges_and_cells_in_the_manifest():
    from psf_verify import build
    spec = build.RulerSpec(string_mirrors=(build.StringMirror("u_sm", of="u", flips=(2,)),),
                           readouts=(build.Readout("ro", (1, 2, 3), "010", (1, 2, 3), 5, cell="head"),))
    cell = {"arm": "A0", "t": 3, "pair": "s00"}
    p = build.checks({"u": _circ()}, rulers=spec, cells={"u": cell})
    by = {e["label"]: e for e in p.manifest}
    assert by["u"]["edges"] == [[1, 2], [2, 3]]
    assert all("edges" not in e for e in p.manifest if e["kind"] != "user")
    for lab in ("u", "u_floor", "u_mirror", "u_twin", "u_sm"):
        assert by[lab]["cell"] == cell
    assert by["ro"]["cell"] == "head"
    json.dumps(p.manifest)
    with pytest.raises(ValueError, match="cells for circuits not given"):
        build.checks({"u": _circ()}, cells={"v": cell})
    q = build.checks({"u": _circ()})
    assert all(e["cell"] is None for e in q.manifest)


def _chain():
    """CZ on a chain of six qubits, each measured: enough qubits for the flag rule's median to stay low."""
    from qiskit import QuantumCircuit
    c = QuantumCircuit(7, 6)
    for q in (0, 2, 4):
        c.x(q)                                     # the twin's exact pattern is then -1 / +1, not flat
    c.sx(5)
    c.rz(0.3, 5)
    for q in range(5):
        c.cz(q, q + 1)
    c.measure(range(6), range(6))
    return c


def _counts_for(c, shots=500):
    """Noise-free counts of a measured circuit (statevector probabilities, rounded to whole shots)."""
    from qiskit.quantum_info import Statevector

    from psf_verify.build import rulers
    body = c.remove_final_measurements(inplace=False)
    probs = Statevector(body).probabilities_dict(qargs=rulers.measured_qubits(c))
    return {k: int(round(v * shots)) for k, v in probs.items() if round(v * shots)}


def test_card_from_a_plan():
    """The card from a Plan: the flagged edges come from the manifest; the twin's exact values are computed here;
    the user circuit is judged only with answers, given by qubit or in clbit order."""
    from psf_verify import build, recount
    p = build.checks({"u": _chain()})
    counts = {lab: _counts_for(c) for lab, c in p.circuits.items()}
    c0 = recount.card(p, counts)
    assert "verdict" not in c0 and "answered" not in c0
    assert c0["twin"]["r_twin"] is not None and c0["twin"]["reads"] in ("READS", "DOES NOT READ")
    assert c0["mirror_flags"]["qubits"] == [] and c0["mirror_flags"]["edges"] == []
    json.dumps(c0)
    meas = next(e for e in p.manifest if e["kind"] == "user")["measured"]
    exact = [0.1 * k for k in range(len(meas))]
    a = recount.card(p, counts, answers=exact)
    b = recount.card(p, counts, answers=dict(zip(meas, exact)))
    assert a == b and a["verdict"]["of"] == len(meas)
    # a mirror that loses qubits 1 and 2 (clbits 1 and 2) flags them and their coupler, from the manifest's edges
    bad = dict(counts)
    bad["u_mirror"] = {"000000": 200, "000110": 300}
    f = recount.card(p, bad)["mirror_flags"]
    assert f["qubits"] == [1, 2] and f["edges"] == [[1, 2]]
