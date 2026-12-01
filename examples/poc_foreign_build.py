"""Proof of concept, build side only: psf_verify's check circuits added to a circuit that Qiskit compiled, not psf-os.

Workplace VS, 2026-12-02 (home's instruction of 2026-12-02, item 6). Author: The Architect.

1. A 12-qubit 1D Ising time evolution (RZZ on the bonds, then RX on every qubit, 3 steps; every qubit measured at the
   end with QuantumCircuit.measure_all, the most common way to measure in Qiskit).
   Beside it, a second circuit that cannot sit on heavy-hex without SWAPs (bonds i, i+1 and i, i+2: a J1-J2 chain), so
   that a routed circuit, a non-trivial final layout and ancilla qubits in the path are tried too.
2. Qiskit's standard compilation: generate_preset_pass_manager(optimization_level=1, backend=FakeFez()).
3. psf_verify adds the floor, the |0> mirror (rulers.zero_mirror at level 1, once with target_of the circuit and once
   with FakeFez's own target) and the Clifford twin.
4. Noise-free checks: every mirror returns |0...0> on its measured qubits; the twin is Clifford and its statevector
   <Z> equals twin.z_exact; the floor holds diagonal gates only (and so returns |0...0>); every instruction of every
   circuit is one of FakeFez's instructions on its qubits (target.instruction_supported); the twin keeps the user
   circuit's non-RZ schedule; the mirror has twice the user circuit's CZ.

No noise, no read-back (the recount is not moved yet), no account and no network: FakeFez is a local copy of a device.

  pip install "./psf-verify[examples]"
  python psf-verify/examples/poc_foreign_build.py
"""
import importlib.util
import sys

if importlib.util.find_spec("psf_os") is not None:
    sys.exit("poc_foreign_build: psf_os is importable in this environment; run it where psf-os is not installed")

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Clifford, Statevector
from qiskit.transpiler import generate_preset_pass_manager
from qiskit_ibm_runtime.fake_provider import FakeFez

from psf_verify.build import floor, rulers, twin

N, STEPS, J, H = 12, 3, 0.4, 0.6          # angles of RZZ and RX per step (illustrative)
SKIP = ("barrier", "measure", "delay")
DIAGONAL = {"rz", "cz", "id", "barrier", "measure", "delay"}


def ising(bonds, name):
    qc = QuantumCircuit(N, name=name)
    for _ in range(STEPS):
        for a, b in bonds:
            qc.rzz(J, a, b)
        for q in range(N):
            qc.rx(H, q)
    qc.measure_all()
    return qc


def active(c):
    """Physical qubits touched by anything but barriers, sorted."""
    return sorted({c.find_bit(q).index for i in c.data if i.operation.name != "barrier" for q in i.qubits})


def statevector(c, keep):
    """The statevector of c's unitary part on the qubits `keep` (c must not act outside them)."""
    if len(keep) > 22:                          # keep the example light: 2^22 amplitudes at most
        raise RuntimeError(f"{len(keep)} qubits touched; too many for this example's statevector")
    pos = {p: k for k, p in enumerate(keep)}
    r = QuantumCircuit(len(keep))
    for ins in c.data:
        if ins.operation.name in SKIP:
            continue
        r.append(ins.operation, [pos[c.find_bit(q).index] for q in ins.qubits])
    return Statevector(r), pos


def p_all_zero(c, measured):
    keep = sorted(set(active(c)) | set(measured))
    sv, pos = statevector(c, keep)
    return float(sv.probabilities([pos[q] for q in measured])[0])


def z_of(c, measured):
    keep = sorted(set(active(c)) | set(measured))
    sv, pos = statevector(c, keep)
    out = []
    for q in measured:
        p = sv.probabilities([pos[q]])
        out.append(float(p[0] - p[1]))
    return np.array(out)


def unsupported(c, target):
    """Instructions that are not FakeFez's on those qubits: [(name, qubits)]."""
    bad = []
    for ins in c.data:
        name = ins.operation.name
        if name == "barrier":
            continue
        qs = tuple(c.find_bit(q).index for q in ins.qubits)
        if not target.instruction_supported(name, qs):
            bad.append((name, qs))
    return bad


def cz(c):
    return sum(1 for i in c.data if i.operation.name == "cz")


def run(logical, backend, ok):
    pm = generate_preset_pass_manager(optimization_level=1, backend=backend, seed_transpiler=1)
    user = pm.run(logical)
    lay = user.layout
    init = [lay.initial_layout[q] for q in logical.qubits]
    final = lay.final_index_layout()
    meas = rulers.measured_qubits(user)
    print(f"== {logical.name}: compiled to {user.num_qubits} qubits, registers {[(r.name, r.size) for r in user.qregs]}"
          f" / {[(r.name, r.size) for r in user.cregs]}, ops {dict(user.count_ops())}")
    print(f"   initial layout (logical -> physical) {init}")
    print(f"   final layout (logical -> physical at the end) {final}; routed: {init != final}")
    print(f"   measured qubits (clbit order, read from the measurements) {meas}; equal to the final layout: "
          f"{meas == final}; touched {len(active(user))} physical qubits")

    def check(what, cond, detail=""):
        ok.append(bool(cond))
        print(f"   [{'ok' if cond else 'NOT OK'}] {what}{(': ' + detail) if detail else ''}")

    # the check circuits
    built = {}
    for label, kw in (("mirror (target_of)", {}), ("mirror (FakeFez target)", {"target": backend.target})):
        try:
            built[label] = rulers.zero_mirror(user, meas, 1, **kw)
        except Exception as e:                      # report and go on
            built[label] = None
            check(f"{label} builds", False, f"{type(e).__name__}: {e}")
    built["floor"] = floor.floor_of(user)
    try:
        built["twin"] = twin.twin(user)
    except Exception as e:
        built["twin"] = None
        check("twin builds", False, f"{type(e).__name__}: {e}")

    for label, c in built.items():
        if c is None:
            continue
        check(f"{label}: every instruction is FakeFez's on its qubits", not unsupported(c, backend.target),
              str(unsupported(c, backend.target)[:3]))
        outside = sorted(set(active(c)) - set(active(user)))
        check(f"{label}: no qubit outside the user circuit's", not outside, str(outside))
    for label in ("mirror (target_of)", "mirror (FakeFez target)"):
        m = built.get(label)
        if m is not None:
            check(f"{label}: twice the user circuit's CZ", cz(m) == 2 * cz(user), f"{cz(m)} against {cz(user)}")
            check(f"{label}: clbits = the user circuit's measured qubits, in order",
                  rulers.measured_qubits(m) == meas)
            p = p_all_zero(m, meas)
            check(f"{label}: noise-free P(all 0) on the measured qubits", abs(p - 1) < 1e-9, f"{p:.12f}")
    if built.get("mirror (target_of)") is not None and built.get("mirror (FakeFez target)") is not None:
        from psf_verify.assent import gate_list
        same = gate_list(built["mirror (target_of)"]) == gate_list(built["mirror (FakeFez target)"])
        print(f"   [info] the two mirrors gate-identical: {same}")
    f = built["floor"]
    names = set(f.count_ops())
    check("floor: diagonal gates only", names <= DIAGONAL, str(sorted(names - DIAGONAL)))
    check("floor: noise-free P(all 0)", abs(p_all_zero(f, meas) - 1) < 1e-9)
    tw = built.get("twin")
    if tw is not None:
        check("twin: same non-RZ schedule as the user circuit", twin.check_same_schedule(user, tw))
        keep = sorted(set(active(tw)) | set(meas))
        sub, _ = statevector(tw, keep)
        r = QuantumCircuit(len(keep))
        pos = {p: k for k, p in enumerate(keep)}
        for ins in tw.data:
            if ins.operation.name not in SKIP:
                r.append(ins.operation, [pos[tw.find_bit(q).index] for q in ins.qubits])
        try:
            Clifford(r)
            is_cliff = True
        except Exception:
            is_cliff = False
        check("twin: Clifford", is_cliff)
        ze = twin.z_exact(tw, meas)
        zs = z_of(tw, meas)
        check("twin: statevector <Z> = twin.z_exact", np.allclose(ze, zs, atol=1e-9),
              f"largest gap {np.max(np.abs(ze - zs)):.1e}; z_exact {np.round(ze, 3).tolist()}")
    return user, built


def main():
    backend = FakeFez()
    print(f"backend {backend.name}: {backend.num_qubits} qubits, operations {sorted(backend.target.operation_names)}")
    ok = []
    chain = ising([(i, i + 1) for i in range(0, N - 1, 2)] + [(i, i + 1) for i in range(1, N - 1, 2)], "ising_chain")
    run(chain, backend, ok)
    j1j2 = ising([(i, i + 1) for i in range(N - 1)] + [(i, i + 2) for i in range(N - 2)], "ising_j1j2_beside")
    run(j1j2, backend, ok)
    print(f"checks: {sum(ok)} of {len(ok)} ok")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
