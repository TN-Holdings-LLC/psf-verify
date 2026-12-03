"""The sample input of POC/run_poc.py: the e2e example's 12-qubit Ising quench compiled by Qiskit for FakeFez, as a
client would send it (QPY), and its exact <Z> by measured physical qubit (answers JSON).

Author: The Architect. Workplace Claude, 2026-12-03. Simulation only (FakeFez is a local copy of a device's properties).

  python POC/make_sample_input.py POC/sample_input
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# the e2e example's circuit (examples/e2e_qiskit_fakefez.py), repeated here so that this file runs where psf-os is
# installed too (the example stops there)
N, STEPS, J, H, SEED_TRANSPILER = 12, 3, 0.4, 0.6, 1


def quench():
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
    qc.measure_all()
    return qc


def exact_z(logical):
    from qiskit.quantum_info import Statevector
    sv = Statevector(logical.remove_final_measurements(inplace=False))
    return np.array([float(sv.probabilities([q])[0] - sv.probabilities([q])[1]) for q in range(N)])


def main(out):
    from qiskit import qpy
    from qiskit.transpiler import generate_preset_pass_manager
    from qiskit_ibm_runtime.fake_provider import FakeFez
    from psf_verify import build
    os.makedirs(out, exist_ok=True)
    logical = quench()
    user = generate_preset_pass_manager(optimization_level=1, backend=FakeFez(),
                                       seed_transpiler=SEED_TRANSPILER).run(logical)
    user.name = "ising12"
    z_ex = exact_z(logical)
    measured = build.checks({"ising12": user}, kinds=("floor",)).manifest[0]["measured"]
    with open(os.path.join(out, "ising12_fakefez.qpy"), "wb") as fh:
        qpy.dump([user], fh)
    with open(os.path.join(out, "ising12_answers.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"ising12": {str(q): round(float(z_ex[k]), 12) for k, q in enumerate(measured)}}, fh, indent=1)
        fh.write("\n")
    print(f"ising12: measured physical qubits {measured}; files in {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "sample_input"))
