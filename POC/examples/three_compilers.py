"""One circuit, three compilers, the same checks: psf-verify on the output of Qiskit, TKET and BQSKit.

Author: The Architect. Workplace Claude, 2026-12-03 (home's instruction 2026-12-03, item 1.5). Simulation only:
FakeFez is a local copy of an IBM device's properties and Aer adds its noise model; no account, no device.

What it shows: psf-verify's checks are built from whatever circuit a compiler gives, so the same floor, mirror and
twin go with each compiler's output. What it does not show: which compiler is better. The three outputs differ in
gate counts and in where they put the qubits; their numbers differ for those reasons and are printed side by side,
not ranked.

1. The README example's circuit: a 12-qubit Ising quench from the Neel state (3 steps of RZZ and RX), every qubit
   measured.
2. Each compiler gets the same target: a 16-qubit line of FakeFez (physical qubits 0 to 15, its couplers among them)
   and the gate set CZ, RZ, SX, X. The line keeps BQSKit's synthesis to seconds; all three get it so that the target
   is the same.
   - Qiskit: generate_preset_pass_manager(optimization_level=1, coupling_map=the line, basis_gates=cz rz sx x).
   - TKET (pytket, pytket-qiskit): FullPeepholeOptimise, DefaultMappingPass(the line), AutoRebase to CZ, Rz, SX, X,
     RemoveRedundancies.
   - BQSKit: bqskit.compile(optimization_level=1, MachineModel(the line, gate set CZ, RZ, SX, X), seed 1); it
     synthesises numerically, so its output equals the circuit up to a small synthesis error, measured below.
   Each output is checked against the circuit: its exact <Z> per measured qubit (state vector) against the circuit's.
3. psf_verify.build.checks adds the floor, the |0> mirror and the Clifford twin to each output. A compiler output
   outside psf-verify 0.1's gate set stops with UnsupportedGates; that is written as it is, nothing is forced through.
4. All checks and outputs run on AerSimulator.from_backend(FakeFez()), 1000 shots, seed fixed; recount.card reads
   each output's counts with the exact answers.

Licences: Qiskit and Qiskit Aer, Apache-2.0; TKET (pytket and pytket-qiskit, Quantinuum), Apache-2.0; BQSKit (Lawrence
Berkeley National Laboratory), BSD-3-Clause (with LBNL's notice). Each is a separate package; none is distributed here.

  pip install "./psf-verify[examples]" pytket pytket-qiskit bqskit
  python psf-verify/POC/examples/three_compilers.py [--out three_compilers.json] [--shots 1000]
"""
import argparse
import json
import sys
import time
from importlib.metadata import version

import numpy as np

N, STEPS, J, H = 12, 3, 0.4, 0.6
LINE = list(range(16))                     # physical qubits 0 to 15 of FakeFez
SHOTS, SEED = 1000, 20261203
BASIS = ["cz", "rz", "sx", "x"]


def quench(measure=True):
    from qiskit import QuantumCircuit
    qc = QuantumCircuit(N, name="ising_quench")
    for q in range(1, N, 2):
        qc.x(q)
    for _ in range(STEPS):
        for start in (0, 1):
            for i in range(start, N - 1, 2):
                qc.rzz(J, i, i + 1)
        for q in range(N):
            qc.rx(H, q)
    if measure:
        qc.measure_all()
    return qc


def line_edges(backend):
    return sorted({(a, b) for a, b in backend.coupling_map.get_edges() if a in LINE and b in LINE})


def on_device(qc, width):
    """`qc` (its qubit k = physical qubit k) widened to the device's qubits, one classical register 'meas' of N."""
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    out = QuantumCircuit(QuantumRegister(width, "q"), ClassicalRegister(N, "meas"), name=qc.name)
    cmap = {qc.find_bit(c).index: k for k, c in enumerate(qc.clbits)}
    for ins in qc.data:
        qs = [out.qubits[qc.find_bit(q).index] for q in ins.qubits]
        cs = [out.clbits[cmap[qc.find_bit(c).index]] for c in ins.clbits]
        out.append(ins.operation, qs, cs)
    return out


def compile_qiskit(backend):
    from qiskit.transpiler import CouplingMap, generate_preset_pass_manager
    cm = CouplingMap([list(e) for e in line_edges(backend)] + [[b, a] for a, b in line_edges(backend)])
    pm = generate_preset_pass_manager(optimization_level=1, coupling_map=cm, basis_gates=BASIS, seed_transpiler=1)
    return pm.run(quench())


def compile_tket(backend):
    from pytket import OpType
    from pytket.architecture import Architecture
    from pytket.extensions.qiskit import qiskit_to_tk, tk_to_qiskit
    from pytket.passes import AutoRebase, DefaultMappingPass, FullPeepholeOptimise, RemoveRedundancies, SequencePass
    tk = qiskit_to_tk(quench())
    SequencePass([FullPeepholeOptimise(), DefaultMappingPass(Architecture(line_edges(backend))),
                  AutoRebase({OpType.CZ, OpType.Rz, OpType.SX, OpType.X}), RemoveRedundancies()]).apply(tk)
    out = tk_to_qiskit(tk)                       # qubit k of the register 'node' is physical qubit k
    return out


def compile_bqskit(backend):
    from qiskit import ClassicalRegister, QuantumCircuit
    from bqskit import MachineModel, compile as bq_compile
    from bqskit.ext import bqskit_to_qiskit, qiskit_to_bqskit
    from bqskit.ir.gates import CZGate, RZGate, SXGate, XGate
    model = MachineModel(len(LINE), [(LINE.index(a), LINE.index(b)) for a, b in line_edges(backend)],
                         gate_set={CZGate(), RZGate(), SXGate(), XGate()})
    out, _initial, final = bq_compile(qiskit_to_bqskit(quench(measure=False)), model=model, optimization_level=1,
                                      with_mapping=True, seed=1)
    qc = bqskit_to_qiskit(out)
    m = QuantumCircuit(qc.num_qubits)
    m.add_register(ClassicalRegister(N, "meas"))
    m.compose(qc, inplace=True)
    m.barrier()
    for k in range(N):                            # logical qubit k ends on line position final[k]
        m.measure(LINE[final[k]], k)
    return m


def exact_by_clbit(qc):
    """The exact <Z> of each clbit's measured qubit (the circuit's measurements at its end)."""
    from qiskit.quantum_info import Statevector
    meas = {}
    for ins in qc.data:
        if ins.operation.name == "measure":
            meas[qc.find_bit(ins.clbits[0]).index] = qc.find_bit(ins.qubits[0]).index
    body = qc.remove_final_measurements(inplace=False)
    act = sorted({body.find_bit(q).index for i in body.data if i.operation.name != "barrier" for q in i.qubits}
                 | set(meas.values()))
    small = body.copy_empty_like()
    from qiskit import QuantumCircuit
    small = QuantumCircuit(len(act))
    pos = {q: k for k, q in enumerate(act)}
    for ins in body.data:
        if ins.operation.name == "barrier":
            continue
        small.append(ins.operation, [pos[body.find_bit(q).index] for q in ins.qubits])
    sv = Statevector(small)
    return np.array([float(sv.probabilities([pos[meas[k]]])[0] - sv.probabilities([pos[meas[k]]])[1])
                     for k in range(len(meas))])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="three_compilers.json")
    ap.add_argument("--shots", type=int, default=SHOTS)
    a = ap.parse_args(argv)
    from qiskit_aer import AerSimulator
    from qiskit_ibm_runtime.fake_provider import FakeFez
    import psf_verify
    from psf_verify import build, recount
    backend = FakeFez()
    logical_exact = exact_by_clbit(quench())
    compilers = [("qiskit", compile_qiskit, "qiskit"), ("tket", compile_tket, "pytket"),
                 ("bqskit", compile_bqskit, "bqskit")]
    rows, plans, circuits, labels = [], {}, [], []
    for name, fn, pkg in compilers:
        t0 = time.perf_counter()
        try:
            c = on_device(fn(backend), backend.num_qubits)
        except Exception as e:                      # a compiler that fails is written as it is
            rows.append(dict(compiler=name, version=version(pkg), error=f"{type(e).__name__}: {e}"))
            continue
        secs = time.perf_counter() - t0
        ops = dict(c.count_ops())
        ex = exact_by_clbit(c)
        row = dict(compiler=name, version=version(pkg), compile_s=round(secs, 1), ops=ops,
                   depth=c.depth(), max_exact_difference=float(np.max(np.abs(ex - logical_exact))))
        try:
            plan = build.checks({name: c}, kinds=("floor", "mirror", "twin"))
        except build.UnsupportedGates as e:
            row["refused"] = str(e)
            rows.append(row)
            continue
        plans[name] = plan
        for lab, cc in plan.circuits.items():
            labels.append(lab)
            circuits.append(cc)
        row["measured"] = plan.manifest[0]["measured"]
        rows.append(row)
    t0 = time.perf_counter()
    res = AerSimulator.from_backend(backend).run(circuits, shots=a.shots, seed_simulator=SEED).result()
    counts = {lab: res.get_counts(i) for i, lab in enumerate(labels)}
    sim_s = time.perf_counter() - t0
    for row in rows:
        if row["compiler"] not in plans:
            continue
        card = recount.card(plans[row["compiler"]], counts, answers=list(logical_exact), label=row["compiler"])
        v, t = card["verdict"], card["twin"]
        row["card"] = dict(reads=v["reads"], r=v["r"], mse=v["mse"], agrees=f"{v['agrees']} of {v['of']}",
                           floor_mean=card["floor_mean"], mirror_mean=card["mirror_mean"],
                           mirror_flags=card["mirror_flags"]["qubits"], twin=t["reads"], r_twin=t["r_twin"])
    lines = [f"one circuit, three compilers, the same checks (simulation only: Aer with FakeFez's noise model, "
             f"{a.shots} shots, seed {SEED}); not a ranking", ""]
    for row in rows:
        if "error" in row:
            lines.append(f"{row['compiler']} {row['version']}: the compilation failed: {row['error']}")
            continue
        lines.append(f"{row['compiler']} {row['version']}: {row['ops']}, depth {row['depth']}, "
                     f"compiled in {row['compile_s']} s; exact <Z> against the circuit's: largest difference "
                     f"{row['max_exact_difference']:.1e}")
        if "refused" in row:
            lines.append(f"  psf-verify 0.1 refused it: {row['refused']}")
            continue
        c = row["card"]
        lines.append(f"  measured physical qubits {row['measured']}")
        lines.append(f"  card: {c['reads']}, r {c['r']:.3f}, MSE {c['mse']:.4f}, agrees {c['agrees']}; floor "
                     f"{c['floor_mean']:.3f}, mirror {c['mirror_mean']:.3f} (flags {c['mirror_flags']}); twin "
                     f"{c['twin']}, r_twin {c['r_twin']:.3f}")
    lines += ["", f"simulation {sim_s:.1f} s. The numbers differ because the outputs differ (gate counts, placement); "
              "each output carries its own checks, which is the point."]
    print("\n".join(lines))
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(dict(example="three_compilers", simulation_only=True, backend=backend.name, shots=a.shots,
                       seed_simulator=SEED, line=LINE, rows=rows,
                       versions=dict({p: version(p) for p in ("qiskit", "qiskit-aer", "pytket", "pytket-qiskit",
                                                              "bqskit")}, psf_verify=psf_verify.__version__)),
                  fh, indent=1, default=float)
        fh.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
