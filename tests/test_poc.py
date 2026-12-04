"""POC/run_poc.py: a report is made from a compiled circuit without the lab notebook; a circuit outside the gate set is
refused with a report saying so; the sample input is consistent. Author: The Architect (2026-12-03)."""
import importlib.util
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
POC = os.path.join(HERE, "..", "POC")
need = pytest.mark.skipif(importlib.util.find_spec("qiskit_aer") is None
                          or importlib.util.find_spec("qiskit_ibm_runtime") is None,
                          reason="needs the examples extra (qiskit-aer, qiskit-ibm-runtime)")


def _run_poc():
    sys.path.insert(0, POC)
    try:
        import run_poc
    finally:
        sys.path.remove(POC)
    return run_poc


def _small_compiled():
    """A 3-qubit chain compiled by Qiskit for FakeFez (CZ / RZ / SX / X)."""
    from qiskit import QuantumCircuit
    from qiskit.transpiler import generate_preset_pass_manager
    from qiskit_ibm_runtime.fake_provider import FakeFez
    qc = QuantumCircuit(3, name="chain3")
    qc.x(1)
    for _ in range(2):
        qc.rzz(0.4, 0, 1)
        qc.rzz(0.4, 1, 2)
        for q in range(3):
            qc.rx(0.6, q)
    qc.measure_all()
    return generate_preset_pass_manager(optimization_level=1, backend=FakeFez(), seed_transpiler=1).run(qc)


@need
def test_run_poc_makes_a_report(tmp_path):
    from qiskit import qpy
    c = _small_compiled()
    qf = tmp_path / "chain3.qpy"
    with open(qf, "wb") as fh:
        qpy.dump([c], fh)
    out = tmp_path / "out"
    assert _run_poc().main([str(qf), "--out", str(out), "--shots", "200"]) == 0
    rep = json.load(open(out / "report.json"))
    assert rep["simulation"] is True and rep["circuits"] == ["chain3"]
    card = rep["cards"]["chain3"]
    assert "verdict" not in card                      # no answers given: the circuit itself is not judged
    assert {"floor_mean", "mirror_mean", "twin"} <= set(card)
    text = open(out / "report.md").read()
    assert "## Limits" in text and "nothing is corrected" in text
    cost = rep["cost_of_checking"]                    # 1 user circuit, its floor, mirror and twin
    assert (cost["user_circuits"], cost["circuits_with_checks"], cost["shots_added"]) == (1, 4, 600)
    assert "The cost of checking" in text


@need
def test_run_poc_refuses_fractional_gates(tmp_path):
    from qiskit import QuantumCircuit, qpy
    qc = QuantumCircuit(2, name="frac")
    qc.rzz(0.3, 0, 1)
    qc.measure_all()
    qf = tmp_path / "frac.qpy"
    with open(qf, "wb") as fh:
        qpy.dump([qc], fh)
    out = tmp_path / "out"
    assert _run_poc().main([str(qf), "--out", str(out)]) == 2
    rep = json.load(open(out / "report.json"))
    assert "refused" in rep
    assert "Not built" in open(out / "report.md").read()


@need
def test_sample_input_answers_match_its_measured_qubits():
    from qiskit import qpy
    from psf_verify import build
    with open(os.path.join(POC, "sample_input", "ising12_fakefez.qpy"), "rb") as fh:
        (c,) = qpy.load(fh)
    ans = json.load(open(os.path.join(POC, "sample_input", "ising12_answers.json")))
    measured = build.checks({c.name: c}, kinds=("floor",)).manifest[0]["measured"]
    assert sorted(int(q) for q in ans[c.name]) == sorted(measured)


def test_a_device_run_needs_the_flag(tmp_path):
    pytest.importorskip("qiskit_aer")
    pytest.importorskip("qiskit_ibm_runtime")
    from qiskit import QuantumCircuit, qpy
    qc = QuantumCircuit(1, name="one")
    qc.x(0)
    qc.measure_all()
    qf = tmp_path / "one.qpy"
    with open(qf, "wb") as fh:
        qpy.dump([qc], fh)
    with pytest.raises(SystemExit, match="--device-run"):
        _run_poc().main([str(qf), "--out", str(tmp_path / "o"), "--backend", "ibm_fez"])


@need
def test_run_poc_with_a_twin_whose_exact_pattern_is_all_zero(tmp_path):
    """The workplace VS's circuit of 2026-12-03 (sx first, a CZ chain, small RZ): the twin's exact <Z> are all 0, so
    r_twin is not defined; the report says so instead of stopping."""
    from qiskit import QuantumCircuit, qpy
    from qiskit.transpiler import generate_preset_pass_manager
    from qiskit_ibm_runtime.fake_provider import FakeFez
    qc = QuantumCircuit(5, name="vs_small")
    for q in range(5):
        qc.sx(q)
    for _ in range(2):
        for q in range(4):
            qc.cz(q, q + 1)
        for q in range(5):
            qc.rz(0.3 + 0.1 * q, q)
            qc.sx(q)
    qc.measure_all()
    c = generate_preset_pass_manager(optimization_level=1, backend=FakeFez(), seed_transpiler=7).run(qc)
    qf = tmp_path / "vs_small.qpy"
    with open(qf, "wb") as fh:
        qpy.dump([c], fh)
    out = tmp_path / "out"
    assert _run_poc().main([str(qf), "--out", str(out), "--shots", "200"]) == 0
    assert "r_twin not defined" in open(out / "report.md").read()
