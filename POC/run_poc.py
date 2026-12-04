"""psf-verify proof of concept: a client's compiled circuits in, a job with the checks added, cards and a report out.

Author: The Architect. Workplace Claude, 2026-12-03 (home's instruction 2026-12-03, item 1.2).

  python POC/run_poc.py CIRCUITS.qpy --out DIR [--answers ANSWERS.json] [--shots 1000] [--backend fake_fez]
                        [--seed 20261203] [--title TEXT]

1. Reads the client's circuits from a QPY file, compiled for the device they will run on (physical qubits, the CZ /
   RZ / SX / X basis; psf-verify 0.1 stops with UnsupportedGates otherwise, and this script reports the refusal).
2. Adds psf_verify's checks to every circuit (build.checks: the floor, the |0> mirror, the Clifford twin).
3. Runs the circuits and the checks as one job. By default on a simulator: Aer with the noise model of one of
   qiskit-ibm-runtime's fake devices (--backend fake_fez, fake_marrakesh, fake_kingston, ...; a local copy of a
   device's properties, no account, no network). A real device only with --backend ibm_<name> --device-run: then the
   IBM account comes from the environment as qiskit-ibm-runtime reads it (a saved account or its environment
   variables); this script never asks for, prints or writes a key. SamplerV2 runs with dynamical decoupling and
   twirling off, so that the circuits run as sent.
4. Reads the counts back with psf_verify.recount.card and writes DIR/report.md and DIR/report.json: per circuit the
   headline numbers beside the numbers that say what they are made of, the checks' words, and the limits. With
   --answers (the client's exact <Z>, see below) the circuit itself is judged; without, the card holds the checks.

ANSWERS.json (optional): {circuit label: {measured physical qubit: exact <Z>}} or {label: [values in clbit order]}.
The labels are the circuits' names in the QPY file (or c0, c1, ... when a name repeats or is empty).

Nothing here corrects a result, reads a calibration number, or places or routes a circuit.
"""
import argparse
import datetime
import json
import os
import sys
import time

import numpy as np

LIMITS = [
    "The twin can be nearly the identity: it rounds every RZ angle to a multiple of pi/2, so in a circuit of small "
    "angles its exact answer can be all +1 or the starting pattern itself; then it measures how much of the starting "
    "state the device keeps, not how the signal travels.",
    "The mirror (U, a barrier, U-dagger) does not see errors that cancel between U and U-dagger (a fixed ZZ coupling, "
    "for example).",
    "psf-verify 0.1 accepts only the CZ / RZ / SX / X gate set (with measure, barrier, delay, id); its tests are on "
    "IBM Heron records only.",
    "A simulator's values depend on the machine and on the numpy and scipy versions in their last digits; and a "
    "simulator holds only the noise its model writes down.",
    "When many circuits or cells are compared, a few will differ from their exact values by more than their error "
    "bars from shot noise alone (in the lab notebook's noise-free dry runs, 5 to 7 % of 60 cells).",
]

HOW_TO_READ = [
    "**READS / DOES NOT READ** (with an exact answer): the result reads when its mean square error is at most half "
    "the exact pattern's mean square, the level a pure shrink reaches at r = 1 - 1/sqrt(2) = 0.293.",
    "**r** is the share of the exact pattern the device kept (1 = all, 0 = none), fitted over the measured qubits; "
    "**the rest** is the part of the error a pure shrink does not explain (a bent pattern, not a smaller one).",
    "**The Clifford twin** is your circuit with its rotation angles rounded to multiples of pi/2, run in the same job; "
    "its exact answer is computed classically, so **r_twin** says what share the device keeps on a circuit of your "
    "circuit's shape and size even when your own exact answer is unknown. Where both are known, read r beside r_twin: "
    "close values say the twin stands in well for your circuit on this device; far apart, it does not.",
    "**Floor and mirror**: both are 1 without noise. The floor is your circuit without its non-diagonal one-qubit "
    "gates (what the readout and the CZ layers lose); the mirror runs your circuit and then its inverse (what the "
    "gates lose over twice the circuit). No level is declared safe: they are reported, never turned into a verdict.",
    "**Flagged qubits**: a qubit is flagged when its floor minus its mirror exceeds the line, the median of that "
    "difference over the measured qubits plus five robust standard deviations (at least 0.05): a qubit that loses "
    "much more on the mirror than the others.",
    "**The twin's caveat** cites a case from the lab notebook (a Hubbard-model circuit, interaction U = 4, after 6 "
    "steps) where the twin promised more than the circuit gave: r_twin is reliable only when the device's error on "
    "the circuit is mostly a shrink.",
]


def labels_of(circuits):
    names = [c.name or "" for c in circuits]
    if len(set(names)) == len(names) and all(names):
        return names
    return [f"c{k}" for k in range(len(circuits))]


def load_answers(path):
    if not path:
        return {}
    a = json.load(open(path, encoding="utf-8"))
    out = {}
    for lab, v in a.items():
        out[lab] = {int(k): float(x) for k, x in v.items()} if isinstance(v, dict) else [float(x) for x in v]
    return out


def simulator(name, seed):
    from qiskit_aer import AerSimulator
    from qiskit_ibm_runtime import fake_provider
    cls = "".join(p.capitalize() for p in name.split("_"))          # fake_fez -> FakeFez
    if not hasattr(fake_provider, cls):
        raise SystemExit(f"run_poc: no fake device {cls} in qiskit_ibm_runtime.fake_provider")
    backend = getattr(fake_provider, cls)()
    return backend, AerSimulator.from_backend(backend)


def run_sim(sim, circuits, shots, seed):
    res = sim.run(circuits, shots=shots, seed_simulator=seed).result()
    return [res.get_counts(i) for i in range(len(circuits))]


def run_device(name, circuits, shots):
    """SamplerV2 on a real device with DD and twirling off; the account as qiskit-ibm-runtime reads it."""
    from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2
    svc = QiskitRuntimeService()                      # a saved account or environment variables; never printed
    backend = svc.backend(name)
    sampler = SamplerV2(mode=backend)
    sampler.options.dynamical_decoupling.enable = False
    sampler.options.twirling.enable_gates = False
    sampler.options.twirling.enable_measure = False
    job = sampler.run([(c, None, shots) for c in circuits])
    res = job.result()
    out = []
    for c, r in zip(circuits, res):
        reg = c.cregs[0].name
        out.append(getattr(r.data, reg).get_counts())
    return backend, out, job.job_id()


def charge_seconds(circuits, shots):
    """The project's charge formula: 2.6 s per job + 0.000269 s per circuit and shot."""
    return 2.6 + 0.000269 * circuits * shots


def cost_of_checking(n_user, n_total, shots):
    """What the checks add to the job: circuits (and how many times the user's), shots, and the seconds by the charge
    formula with and without the checks. Reported beside the cards; it changes none of them."""
    added = n_total - n_user
    return dict(user_circuits=n_user, circuits_with_checks=n_total, circuits_added=added,
                times_the_user_circuits=round(n_total / n_user, 3) if n_user else None,
                shots_per_circuit=shots, shots_added=added * shots,
                seconds_with_checks=round(charge_seconds(n_total, shots), 1),
                seconds_without_checks=round(charge_seconds(n_user, shots), 1),
                formula="2.6 + 0.000269 x circuits x shots")


def _n(x):
    """A number for the report's text: thousands apart by a space (3 000), whole ratios without decimals."""
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return f"{x:,}".replace(",", " ") if isinstance(x, int) else f"{x:g}"


def cost_line(c):
    return (f"**The cost of checking:** {_n(c['circuits_added'])} circuits added for the checks "
            f"({_n(c['circuits_with_checks'])} in the job, {_n(c['times_the_user_circuits'])} times your "
            f"{_n(c['user_circuits'])}), {_n(c['shots_added'])} shots added at {_n(c['shots_per_circuit'])} per "
            f"circuit; "
            f"{c['seconds_with_checks']} s by the charge formula ({c['formula']}), "
            f"{c['seconds_without_checks']} s without the checks.")


def r3(x):
    return None if x is None else round(float(x), 3)


def plain(o):
    if isinstance(o, dict):
        return {str(k): plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [plain(v) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return round(float(o), 4)
    return o


def card_lines(lab, card, entry):
    """The report's lines for one circuit: headline beside essential, then the checks."""
    L = [f"### `{lab}`", ""]
    L.append(f"Measured physical qubits: {entry['measured']}; CZ in the circuit: {entry.get('cz')}.")
    L.append("")
    L.append("| | headline | what it is made of |")
    L.append("|---|---|---|")
    v = card.get("verdict")
    if v:
        L.append(f"| does it read? | **{v['reads']}** (MSE {v['mse']:.3f} against half the mean square "
                 f"{v['mean_square'] / 2:.3f}) | r = {r3(v['r'])}: the share of the exact pattern kept; shrink "
                 f"(1 - r)^2 = {r3(v['shrink'])} and the rest {r3(v['rest'])} add up to MSE / mean square "
                 f"{r3(v['ratio'])} (the rest is what a pure shrink does not explain) |")
        L.append(f"| agreement | {v['agrees']} of {v['of']} qubits within 0.05 of the exact <Z> | the 0.05 window "
                 f"is narrow where the pattern is small and wide where it is near 1: read it with r |")
        an = card["answered"]
        L.append(f"| mean <Z> | {an['M']:+.3f} against exact {an['M_exact']:+.3f} | difference "
                 f"{an['difference']:+.3f} (2 SE {an['two_se']:.3f}); the mean of an alternating pattern stays near "
                 f"0 whatever the shrink |")
    else:
        L.append(f"| mean <Z> | {card['M']:+.3f} (2 SE {card['M_two_se']:.3f}) | no exact answer given: the "
                 f"circuit itself is not judged; the checks below are what can be said |")
    L.append(f"| floor | mean <Z> {card['floor_mean']:.3f} (exact 1) | the circuit without its non-diagonal "
             f"one-qubit gates: the readout and the CZ layers' damage, without the signal's travel |")
    fl = card["mirror_flags"]
    line = "" if fl.get("line") is None else f" (floor minus mirror above the line {fl['line']:.3f})"
    L.append(f"| mirror | mean <Z> {card['mirror_mean']:.3f} (exact 1) | U then U-dagger: flagged qubits "
             f"{fl['qubits']}{line}; blind to errors that cancel |")
    t = card.get("twin")
    if t:
        if t.get("r_twin") is None:
            L.append("| Clifford twin | r_twin not defined | the twin's exact pattern is all 0 (a circuit that starts "
                     "from a superposition, for example): it carries no pattern to keep, so it says nothing here |")
        else:
            what = ("its exact pattern is flat (all +1): it carries no shape" if entry.get("twin_flat") else
                    "the same gates with angles rounded to pi/2, run in the same job")
            L.append(f"| Clifford twin | **{t['reads']}**, r_twin {t['r_twin']:.3f} (line {t['line']:.3f}) | "
                     f"{what}; {t['caveat']} |")
    L.append("")
    return L


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("qpy")
    ap.add_argument("--out", required=True)
    ap.add_argument("--answers")
    ap.add_argument("--shots", type=int, default=1000)
    ap.add_argument("--backend", default="fake_fez")
    ap.add_argument("--device-run", action="store_true", help="needed with a real device (--backend ibm_<name>)")
    ap.add_argument("--seed", type=int, default=20261203)
    ap.add_argument("--title", default="psf-verify proof of concept")
    a = ap.parse_args(argv)
    import qiskit
    import qiskit_aer
    from qiskit import qpy
    import psf_verify
    from psf_verify import build, recount

    os.makedirs(a.out, exist_ok=True)
    with open(a.qpy, "rb") as fh:
        circuits = qpy.load(fh)
    labels = labels_of(circuits)
    compiled = dict(zip(labels, circuits))
    answers = load_answers(a.answers)
    unknown = set(answers) - set(labels)
    if unknown:
        raise SystemExit(f"run_poc: answers for circuits not in the QPY file: {sorted(unknown)}")
    from zoneinfo import ZoneInfo
    report = dict(title=a.title, written=datetime.datetime.now(ZoneInfo("Europe/Zurich")).isoformat(timespec="seconds"),
                  input=os.path.basename(a.qpy), circuits=labels, shots=a.shots, backend=a.backend,
                  versions=dict(psf_verify=psf_verify.__version__, qiskit=qiskit.__version__,
                                qiskit_aer=qiskit_aer.__version__, numpy=np.__version__))
    t0 = time.perf_counter()
    try:
        plan = build.checks(compiled, kinds=("floor", "mirror", "twin"))
    except build.UnsupportedGates as e:
        report.update(refused=str(e))
        _write(a.out, report, [f"# {a.title}", "", "**Not built.** psf-verify 0.1 refused the circuits:", "",
                               f"> {e}", "", "Nothing was run."])
        print(f"run_poc: refused: {e}")
        return 2
    report["seconds"] = dict(checks=round(time.perf_counter() - t0, 1))
    names = list(plan.circuits)
    t0 = time.perf_counter()
    if a.backend.startswith("ibm_"):
        if not a.device_run:
            raise SystemExit("run_poc: a real device needs --device-run (and the client's own account)")
        backend, counts_list, job_id = run_device(a.backend, [plan.circuits[k] for k in names], a.shots)
        report.update(simulation=False, job_id=job_id)
    else:
        backend, sim = simulator(a.backend, a.seed)
        counts_list = run_sim(sim, [plan.circuits[k] for k in names], a.shots, a.seed)
        report.update(simulation=True, seed_simulator=a.seed,
                      note=f"simulation only: Aer with {backend.name}'s noise model, a local copy of a device's "
                           "properties; no account, no device")
    report["seconds"]["run"] = round(time.perf_counter() - t0, 1)
    counts = dict(zip(names, counts_list))
    entry = {e["label"]: e for e in plan.manifest}
    cards = {}
    report["cost_of_checking"] = cost_of_checking(len(labels), len(names), a.shots)
    lines = [f"# {a.title}", "",
             f"Written {report['written']}. Input `{report['input']}`: {len(labels)} circuit(s), {a.shots} shots, "
             f"{report['note'] if report['simulation'] else 'device ' + a.backend + ', job ' + report['job_id']}.",
             f"psf-verify {psf_verify.__version__}, Qiskit {qiskit.__version__}, Aer {qiskit_aer.__version__}.", "",
             "Every number below is raw: nothing is corrected. A headline number is always shown beside the number "
             "that says what it is made of.", "", cost_line(report["cost_of_checking"]), "", "## Circuits", ""]
    for lab in labels:
        c = recount.card(plan, counts, answers=answers.get(lab), label=lab)
        cards[lab] = c
        lines += card_lines(lab, c, entry[lab])
    lines += ["## How to read the cards", ""] + [f"- {x}" for x in HOW_TO_READ] + [""]
    lines += ["## Limits", ""] + [f"- {x}" for x in LIMITS] + [""]
    lines += ["## The job", "", f"{len(names)} circuits: " + ", ".join(f"`{n}`" for n in names), ""]
    report.update(manifest=plan.manifest, counts=counts, cards=cards)
    _write(a.out, report, lines)
    print(f"run_poc: {len(labels)} circuit(s), {len(names)} in the job; report in {os.path.join(a.out, 'report.md')}")
    return 0


def _write(out, report, lines):
    with open(os.path.join(out, "report.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(plain(report), fh, indent=1)
        fh.write("\n")
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
