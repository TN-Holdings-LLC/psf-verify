"""End to end on a simulator: a circuit compiled by Qiskit, psf_verify's checks added, one job, raw counts back.

Workplace VS, 2026-12-02 (home's instruction c, item 2). Author: The Architect. Simulation only: FakeFez is a local copy
of an IBM device's properties and AerSimulator.from_backend adds its noise; no account, no network, no device.

1. A 12-qubit 1D Ising quench: start from the Neel state |0101...>, then 3 steps of RZZ on every bond and RX on
   every qubit; every qubit measured (measure_all). The quantities: the staggered magnetisation
   m_s = mean_i (-1)^i <Z_i> and the nearest-neighbour correlation mean_i <Z_i Z_i+1>. The Neel start keeps the Clifford
   twin's exact pattern from being flat (a flat +1 pattern carries no shape).
2. Qiskit's standard compilation for FakeFez (optimization level 1, no fractional gates).
3. psf_verify.build.checks adds the floor, the |0> mirror (level 1) and the Clifford twin, with a manifest.
4. User circuit and checks run as one job on AerSimulator.from_backend(FakeFez()), 1000 shots.
5. Printed: the user circuit's values and, beside them, the checks' raw values. The words (AGREES, READS, ...) come
   from psf_verify.recount, which is not moved yet: until then the raw counts and the manifest are written to JSON
   for it (--out). No check corrects the user's value.

  pip install "./psf-verify[examples]"
  python psf-verify/examples/e2e_qiskit_fakefez.py [--out e2e_out.json] [--threads 2]
"""
import argparse
import importlib.util
import json
import sys
import time

if importlib.util.find_spec("psf_os") is not None:
    sys.exit("e2e_qiskit_fakefez: psf_os is importable in this environment; run it where psf-os is not installed")

import numpy as np
import qiskit
import qiskit_aer
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
from qiskit.transpiler import generate_preset_pass_manager
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime.fake_provider import FakeFez

import psf_verify
from psf_verify import build
from psf_verify.build import twin as twin_mod

N, STEPS, J, H = 12, 3, 0.4, 0.6          # RZZ and RX angles per step (illustrative)
SHOTS, SEED = 1000, 20261202


def quench():
    qc = QuantumCircuit(N, name="ising_quench")
    for q in range(1, N, 2):
        qc.x(q)                            # the Neel state |0101...> (qubit 0 rightmost in Qiskit's strings)
    for _ in range(STEPS):
        for start in (0, 1):
            for i in range(start, N - 1, 2):
                qc.rzz(J, i, i + 1)
        for q in range(N):
            qc.rx(H, q)
    qc.measure_all()
    return qc


def z_from_counts(counts, n_clbits):
    """<Z> of each clbit (clbit k = the k-th character from the right) and <Z_k Z_k+1>."""
    shots = sum(counts.values())
    z = np.zeros(n_clbits)
    zz = np.zeros(n_clbits - 1)
    for bits, c in counts.items():
        b = bits.replace(" ", "")[::-1]
        s = np.array([1 - 2 * int(ch) for ch in b[:n_clbits]])
        z += c * s
        zz += c * s[:-1] * s[1:]
    return z / shots, zz / shots


def exact(logical):
    sv = Statevector(logical.remove_final_measurements(inplace=False))
    z, zz = [], []
    for q in range(N):
        p = sv.probabilities([q])
        z.append(float(p[0] - p[1]))
    for q in range(N - 1):
        p = sv.probabilities([q, q + 1])          # index = bit_q + 2 bit_q+1
        zz.append(float(p[0] - p[1] - p[2] + p[3]))
    return np.array(z), np.array(zz)


def stag(z):
    return float(np.mean([(-1) ** i * z[i] for i in range(len(z))]))


def r3(x):
    return None if x is None else round(float(x), 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="e2e_out.json")
    ap.add_argument("--threads", type=int, default=0, help="Aer threads (0: Aer's default, every core)")
    a = ap.parse_args()
    times = {}
    t0 = time.perf_counter()
    backend = FakeFez()
    logical = quench()
    user = generate_preset_pass_manager(optimization_level=1, backend=backend, seed_transpiler=1).run(logical)
    times["compile_s"] = time.perf_counter() - t0

    t0 = time.perf_counter()
    plan = build.checks({"ising": user}, kinds=("floor", "mirror", "twin"), mirror_level=1)
    times["checks_s"] = time.perf_counter() - t0
    labels = list(plan.circuits)
    entry = {e["label"]: e for e in plan.manifest}

    t0 = time.perf_counter()
    opts = {"max_parallel_threads": a.threads} if a.threads else {}
    sim = AerSimulator.from_backend(backend, **opts)
    res = sim.run([plan.circuits[k] for k in labels], shots=SHOTS, seed_simulator=SEED).result()
    counts = {k: res.get_counts(i) for i, k in enumerate(labels)}
    times["simulate_s"] = time.perf_counter() - t0

    # the values (raw, beside each other; nothing corrected)
    z_ex, zz_ex = exact(logical)
    z_u, zz_u = z_from_counts(counts["ising"], N)
    tw = plan.circuits["ising_twin"]
    meas = entry["ising_twin"]["measured"]
    tw_exact = twin_mod.z_exact(tw, meas)
    z_tw, _ = z_from_counts(counts["ising_twin"], len(meas))
    r_twin = twin_mod.kept_share(z_tw, tw_exact)
    z_m, _ = z_from_counts(counts["ising_mirror"], len(entry["ising_mirror"]["measured"]))
    z_f, _ = z_from_counts(counts["ising_floor"], len(entry["ising_floor"]["measured"]))
    r_user = twin_mod.kept_share(z_u, z_ex)       # needs the exact answer: shown here only because it is known
    flat = bool(np.all(tw_exact == tw_exact[0]))

    lines = [
        f"psf_verify end-to-end example (simulation only: AerSimulator.from_backend(FakeFez()), {SHOTS} shots)",
        f"versions: qiskit {qiskit.__version__}, qiskit-aer {qiskit_aer.__version__}, numpy {np.__version__}",
        f"user circuit: {N}-qubit Ising quench from the Neel state, {STEPS} steps; compiled for {backend.name}: "
        f"{dict(user.count_ops())}; measured physical qubits {entry['ising']['measured']}",
        f"job: {len(labels)} circuits {labels}",
        "",
        "user circuit (raw, uncorrected)            device     exact",
        f"  staggered magnetisation m_s          {stag(z_u):+9.3f} {stag(z_ex):+9.3f}",
        f"  nearest-neighbour <ZZ> (mean)        {np.mean(zz_u):+9.3f} {np.mean(zz_ex):+9.3f}",
        "",
        "beside: the checks (raw; the words come with psf_verify.recount, not moved yet)",
        f"  twin: kept share r_twin = {r3(r_twin):.3f} (its exact pattern is {'flat' if flat else 'not flat'}: "
        f"{''.join('+' if v > 0 else '-' for v in tw_exact)})",
        f"  mirror: mean <Z> {np.mean(z_m):.3f}, lowest qubit {np.min(z_m):.3f} (exact 1 on every qubit)",
        f"  floor: mean <Z> {np.mean(z_f):.3f} (exact 1 on every qubit)",
        f"  for this example only, where the exact answer is known: the user circuit's kept share r = "
        f"{r3(r_user):.3f}",
        "",
        f"time: compile {times['compile_s']:.1f} s, checks {times['checks_s']:.1f} s, simulate {times['simulate_s']:.1f} s",
        f"raw counts and manifest written to {a.out} (for psf_verify.recount.card)",
    ]
    print("\n".join(lines))
    out = dict(
        example="e2e_qiskit_fakefez", simulation_only=True, backend=backend.name, shots=SHOTS, seed_simulator=SEED,
        versions=dict(qiskit=qiskit.__version__, qiskit_aer=qiskit_aer.__version__, numpy=np.__version__,
                      psf_verify=getattr(psf_verify, "__version__", None)),
        manifest=plan.manifest, counts=counts,
        values=dict(user_m_s=r3(stag(z_u)), exact_m_s=r3(stag(z_ex)), user_zz=r3(np.mean(zz_u)),
                    exact_zz=r3(np.mean(zz_ex)), r_twin=r3(r_twin), twin_exact=[int(v) for v in tw_exact],
                    mirror_mean=r3(np.mean(z_m)), floor_mean=r3(np.mean(z_f)), r_user_with_exact=r3(r_user)),
        seconds={k: round(v, 1) for k, v in times.items()})
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
