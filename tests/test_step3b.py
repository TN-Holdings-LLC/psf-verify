"""Step 3b (home's decisions of 2026-12-02): the check circuits read into the user circuit's register (decision 4),
fractional-angle gates stop build.checks (decision 5), and a flat twin is marked in the manifest. No notebook needed."""
import math

import pytest


def _compiled(creg="meas", angles=(0.3, -1.1, 0.7), measure_all=True):
    """A small circuit in the CZ / RZ / SX / X basis on 3 of 5 qubits, measured into one register `creg`."""
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    q = QuantumRegister(5, "q")
    if measure_all:
        c = QuantumCircuit(q)
    else:
        c = QuantumCircuit(q, ClassicalRegister(3, creg))
    for k, a in zip((1, 2, 3), angles):
        c.sx(k)
        c.rz(a, k)
        c.sx(k)
    c.cz(1, 2)
    c.cz(2, 3)
    c.rz(0.4, 2)
    c.sx(2)
    if measure_all:                               # the register added last, as measure_all adds "meas"
        c.add_register(ClassicalRegister(3, creg))
    for i, k in enumerate((1, 2, 3)):
        c.measure(k, i)
    return c


def test_checks_read_into_the_user_register():
    from psf_verify import build
    c = _compiled("meas")
    spec = build.RulerSpec(string_mirrors=(build.StringMirror("u_smirror", of="u", flips=(2,)),),
                           readouts=(build.Readout("ro", physical=(1, 2, 3), bits="010", clbit_order=(1, 2, 3),
                                                   n_qubits=5),))
    p = build.checks({"u": c}, rulers=spec)
    for e in p.manifest:
        assert e["cregs"] == ["meas"], e
        assert [r.name for r in p.circuits[e["label"]].cregs] == ["meas"]
    # the renaming moves no gate, qubit or clbit
    from psf_verify.assent import gate_list
    q = build.checks({"u": c}, rulers=spec, creg="c")
    for lab in p.circuits:
        assert gate_list(p.circuits[lab]) == gate_list(q.circuits[lab])
    assert all(e["cregs"] == ["c"] for e in q.manifest if e["kind"] != "user")


def test_readouts_need_one_register_name():
    from psf_verify import build
    spec = build.RulerSpec(readouts=(build.Readout("ro", physical=(1,), bits="1", clbit_order=(1,), n_qubits=5),))
    with pytest.raises(ValueError, match="pass creg"):
        build.checks({"a": _compiled("meas"), "b": _compiled("c", measure_all=False)}, kinds=(), rulers=spec)
    p = build.checks({"a": _compiled("meas"), "b": _compiled("c", measure_all=False)}, kinds=(), rulers=spec,
                     creg="meas")
    assert [r.name for r in p.circuits["ro"].cregs] == ["meas"]


@pytest.mark.parametrize("gate", ["rzz", "rx"])
def test_fractional_gates_stop_build(gate):
    from psf_verify import build
    c = _compiled("meas")
    if gate == "rzz":
        c.rzz(0.2, 1, 2)
    else:
        c.rx(0.2, 1)
    with pytest.raises(build.UnsupportedGates, match="fractional") as ei:
        build.checks({"u": c})
    assert gate in str(ei.value) and "'u'" in str(ei.value) and "without fractional gates" in str(ei.value)


def test_other_gates_stop_build():
    from psf_verify import build
    c = _compiled("meas")
    c.h(1)
    with pytest.raises(build.UnsupportedGates, match="outside the CZ / RZ / SX / X basis"):
        build.checks({"u": c}, kinds=("floor",))


def test_flat_twin_is_marked():
    from psf_verify import build
    from qiskit import QuantumCircuit
    flat = QuantumCircuit(3, 3)                    # rz angles round to 0: the twin is the identity, every <Z> = +1
    for k in range(3):
        flat.rz(0.1, k)
    flat.cz(0, 1)
    flat.cz(1, 2)
    flat.measure(range(3), range(3))
    shaped = QuantumCircuit(3, 3)                  # x on qubit 1: its <Z> is -1
    shaped.x(1)
    shaped.cz(0, 1)
    shaped.rz(math.pi / 2, 2)
    shaped.measure(range(3), range(3))
    p = build.checks({"flat": flat, "shaped": shaped}, kinds=("twin",))
    tw = {e["of"]: e for e in p.manifest if e["kind"] == "twin"}
    assert tw["flat"]["twin_flat"] is True
    assert tw["shaped"]["twin_flat"] is False
    assert all("twin_flat" not in e for e in p.manifest if e["kind"] != "twin")
