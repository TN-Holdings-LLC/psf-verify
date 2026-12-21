# psf-verify

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24746206.svg)](https://doi.org/10.5281/zenodo.24746206)

Checks made of the user's own compiled circuit, added to the same job and read back from the raw counts. Per job they
answer two questions: can this result be read, and how much of the signal did the device keep.

psf-verify is not affiliated with or endorsed by the Python Software Foundation.

**Status: 0.1.1, on PyPI (`pip install psf-verify`); it behaves as 0.1.0, the first release (tag `v0.1.0`).** It holds the check circuits (`psf_verify.build`: floor,
mirror, Clifford twin, the rulers' |0> mirrors, string mirrors and readout circuits) with `build.checks` and its
manifest, the circuit as sent (`psf_verify.assent`: waits, parked qubits, gate summary and hash), and the read-back
side moved from the notebook and psf-os 0.3.3 (`psf_verify.recount`, `psf_verify.words`, `psf_verify.seal`: the cards
and scores from the raw counts, the words and reading tables, the sealed answers). The entries are described in
[`docs/api.md`](https://github.com/TN-Holdings-LLC/psf-verify/blob/main/docs/api.md); the release's content in [`CHANGELOG.md`](https://github.com/TN-Holdings-LLC/psf-verify/blob/main/CHANGELOG.md). Circuits with fractional-angle
gates (rzz, rx) are not handled in 0.1: `build.checks` stops and asks for a compilation without them.

What it does:
- works on the circuit **as it will be sent** (physical qubits, the device's gates, after any compiler);
- builds the check circuits that run in the same job as the user's circuits;
- reads them back from the raw counts and reports them beside the result (`psf_verify.recount`).

What it does not do:
- it never places, routes or translates the user's gates, and never reads a calibration number;
- it cannot check a job after the fact: the check circuits have to be built before the job and run in it;
- it never corrects a result with a check.

**Why this exists.** In finance, the executed record and the model's estimate are kept apart and both are shown.
psf-os and psf-verify take that habit to quantum devices: they report what the raw counts carry, beside the result,
and leave estimates of the noiseless value to the methods built for that, such as error mitigation; and a quality map
published by the device's maker is checked against one's own measurements rather than taken as given. Where a part of
the device is degraded, they find it and work around it rather than correcting for it afterwards.
Because the record says where the loss sits (a qubit, a coupler, a readout) from the raw counts alone, it is
also useful to whoever improves the device.

**Try it, ask for a POC, send a result:** [ask for a proof of concept (a form)](https://github.com/TN-Holdings-LLC/psf-verify/issues/new?template=poc_request.yml) ·
[send a POC result (a form; recounted automatically)](https://github.com/TN-Holdings-LLC/psf-verify/issues/new?template=poc_result.yml) · how to run it yourself: [`POC/README.md`](https://github.com/TN-Holdings-LLC/psf-verify/blob/main/POC/README.md).
Issues are public; confidential matters go to love.os.architect@proton.me.

The backend has to run each circuit as sent (no pass that cancels a mirror) and return counts per circuit. Nothing in
it assumes heavy-hex; its tests are on IBM Heron records of
[psf-os-lab-notebook](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook). It never imports
[psf-os](https://github.com/TN-Holdings-LLC/psf-os); psf-os 0.4 depends on it.

## Quick start

From PyPI:

```
python3 -m venv venv && . venv/bin/activate
pip install "psf-verify[examples]"
```

The example is not inside the installed package: take `examples/e2e_qiskit_fakefez.py` from this repository (or from
the sdist of the release, which carries it) and run it with `python e2e_qiskit_fakefez.py`. With a clone instead:

```
git clone --branch v0.1.1 https://github.com/TN-Holdings-LLC/psf-verify.git
python3 -m venv venv && . venv/bin/activate
pip install "./psf-verify[examples]"
python psf-verify/examples/e2e_qiskit_fakefez.py
```

It compiles a 12-qubit Ising circuit for FakeFez with Qiskit, adds the floor, the mirror and the Clifford twin, runs
them as one job and prints the circuit's values beside the card (the mirror's flags, the twin's READS and r_twin).
Simulation only: FakeFez is a local copy of a device's properties and Aer adds its noise; no account, no device.
Measured on 2026-12-02 on 4-vCPU Linux machines (Ubuntu 24.04, Python 3.11 to 3.13): the install 16 to 24 s, the run
19 to 38 s, depending on the machine.
The seeds are fixed, so two runs on one machine print the same values; the last digit can differ from machine to
machine. The card's M is the plain mean of <Z> over the measured qubits: for a pattern whose mean is near zero (here
the alternating Neel pattern) it stays small however much of the signal the device keeps, so read it with the MSE
and the twin, not alone. The user circuit itself is judged (READS, r) only when its exact answers are given to
`recount.card`; without them the card holds the checks alone.

## How this differs from a standard Qiskit workflow

What each side does, and the record where this project checked its own side. The table says "does" and "does not";
it does not say which is better. What has not been measured is written as such.

| | Standard Qiskit flow (transpile, then run) | psf-os / psf-verify | Where it was checked |
|---|---|---|---|
| Information used to place the circuit | The provider's reported error rates: by default VF2Layout and VF2PostLayout score candidate layouts from the error rates in the target [1][2]; optimization levels 2 and 3 prefer the best-calibrated qubits [3][4] | The coupling graph, the elements marked failed, and the project's own measurements (edge scans, a small readout job); never a reported error rate | [psf-os README, "No calibration map"](https://github.com/TN-Holdings-LLC/psf-os#readme); edge scans [results/edge-scan-2026-12-07](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook/tree/main/results/edge-scan-2026-12-07) and [results/edge-repeat-F-2026-12-12](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook/tree/main/results/edge-repeat-F-2026-12-12); readout job and list [results/avoid-pays-2026-12-14](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook/tree/main/results/avoid-pays-2026-12-14) |
| Pass condition | Not a step of the standard flow (its stages: init, layout, routing, translation, optimization, scheduling [3]) | Declared and committed to git before the job | [prereg/wall_night_2026-12-18.md](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook/blob/main/prereg/wall_night_2026-12-18.md) and the record's commit |
| When a condition is not met | The compiled circuit is returned and can be sent | The run stops before sending | [results/avoid-pays-2026-12-18/README.md](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook/blob/main/results/avoid-pays-2026-12-18/README.md) (the main build stopped; the main job was not sent) |
| Where the loss sits | Not a step of the standard flow | Named per qubit, coupler and readout from the raw counts | [results/avoid-pays-2026-12-14/README.md](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook/blob/main/results/avoid-pays-2026-12-14/README.md), section "Beside" |
| Raw counts | Returned by the sampler; keeping or publishing them is up to the user | Committed with every record | e.g. [results/wall-night-2026-12-18/wall/job/raw_counts.json](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook/blob/main/results/wall-night-2026-12-18/wall/job/raw_counts.json) |
| Re-computation by a second hand | Up to the user | Every record re-scored from its raw counts without IBM; a second, independent computation agreed on the wall night of 2026-12-18 | [reproduce.py](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook/blob/main/reproduce.py), [docs/REPRODUCE.md](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook/blob/main/docs/REPRODUCE.md); [results/wall-night-2026-12-18/README.md](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook/blob/main/results/wall-night-2026-12-18/README.md), section "Second hand" |
| Detection rate and false-alarm rate | — | Not measured yet (a declared night with planted faults will measure them, beside a run with no per-site check) | — |

Sources for the Qiskit column (Qiskit 2.6 documentation, read on 2026-12-21):
[1] [VF2Layout](https://quantum.cloud.ibm.com/docs/en/api/qiskit/qiskit.transpiler.passes.VF2Layout);
[2] [VF2PostLayout](https://quantum.cloud.ibm.com/docs/en/api/qiskit/qiskit.transpiler.passes.VF2PostLayout);
[3] [Transpiler stages](https://quantum.cloud.ibm.com/docs/guides/transpiler-stages);
[4] [Preset pass managers](https://quantum.cloud.ibm.com/docs/api/qiskit/transpiler_preset).

**Why there is no quality comparison with Qiskit.** The two start from different premises: Qiskit's layout reads the
provider's error rates, and psf-os deliberately does not, so a score race would mostly compare those premises. What
this work offers is not a score but an answer to "which result can be trusted, and where is the loss"; that is put
in numbers by a declared night with planted faults, against a run with no per-site check.

## Limits

- **The twin can be nearly the identity.** The Clifford twin rounds every RZ angle to the nearest multiple of pi/2. In
  a circuit whose angles are small, most rotations round to 0 and the twin is close to the identity: its exact answer
  can be all +1 (the manifest's `twin_flat`) or the starting pattern itself. Such a twin does not measure how the
  signal travels through the circuit; it measures only how much of the starting state the device keeps.
- **The mirror does not see errors that cancel.** A mirror (U, a barrier, U-dagger) returns to its start whatever
  happened in between, as long as the error made in U is undone in U-dagger (a fixed ZZ coupling, for example). Such
  errors are not seen by the mirror.
- **Gates and devices.** 0.1 accepts only CZ, RZ, SX and X (with measure, barrier, delay and id); circuits with
  fractional-angle gates (rzz, rx, rzx) stop with `UnsupportedGates`. Its tests are on IBM Heron records only.
- **Simulated values depend on the machine.** With noise, the values of a simulation (the example, the noisy tests)
  can change in the last digits with the CPU and the versions of numpy and scipy, even with fixed seeds. Compare them
  within a set tolerance, not digit for digit; where exactness matters, use the exact statevector values.
- **A few DIFFERS come from noise alone.** With many cells, some words are DIFFERS without any device effect: in the
  notebook's noise-free runs of the seventh ruler night (`notes/dry7_2026-12-01/`, 20 shot seeds), 3 to 4 of 60 cells
  per time step (5 to 7 %) were DIFFERS from shot noise alone. The rulers of one cell share the shot noise of the raw
  counts, so they tend to be DIFFERS together.

**Compatibility.** Within 0.1.x, the names listed in each module's `__all__` and their arguments do not change.

## Tests

```
pip install "./psf-verify[test]"
PSF_VERIFY_NOTEBOOK=<a checkout of psf-os-lab-notebook> pytest psf-verify/tests
```

Without `PSF_VERIFY_NOTEBOOK` the tests that rebuild recorded circuits are skipped. At 0.1.0: with the notebook,
69 passed; without it, 25 passed and 44 skipped (the same from the sdist's `tests/`).

The record tests read only these folders of the notebook (a full checkout is over 1 GB; these alone are enough):
`results/ohm-ruler7-night-2026-11-30/or7`, `results/ohm-ruler5-night-2026-11-27/or5`,
`results/ohm-ruler4-night-2026-11-26/or4`, `results/twin-2026-11-13/ibm_marrakesh_hub`,
`results/twin-2026-11-13/ibm_marrakesh_xx`, `results/daily/2026-11-05/ibm_fez/run`,
`results/os3d-gate-2026-11-07/ibm_marrakesh/run`; and for the recount, also `results/ohm-ruler3-night-2026-11-25`,
`results/ohm-ruler6-night-2026-12-01/or6`, the `answers/` folders of the five ruler nights,
`results/twin-2026-11-13/answers`, `results/os2d-2026-11-04` and `results/p6-answers-2026-11-04/answers_cpu.json`.

The recount tests re-score the records from their raw counts and compare with the recorded scores: every number to
1e-9 (|a - b| <= 1e-9 x max(1, |a|, |b|), as the notebook's reproduce.py) and every word the same. The ring
sentinel's status (psf-os sentinel.verdict) is not recomputed: it is taken from the record.

Records left out of the release condition "same circuits" (home's decision of 2026-12-01), because they cannot be
rebuilt from what they hold: `results/os2d-2026-11-04` (its folders hold no circuit files: `V/runs/` has json only and
`V/job/` no circuits.qpy), and the three hexagonal-lattice mirrors of `results/os3d-gate-2026-11-07`
(`p2d_hex_t1_mirror` to `p2d_hex_t3_mirror`), which psf-os built from the logical circuit, a file the record does not
hold; a mirror of the compiled circuit gives other gates. The test names those three and does not compare them.

"Gate-identical" means: the same gate names, qubits, classical bits and order, with every angle rounded to 10
decimals (`psf_verify.assent.gate_list`, psf-os's gatehash rule). On one Windows machine with numpy 2.4.6, three string
mirrors' RZ angles differed from the recorded ones in the last digit (below 1e-15); on Linux with numpy 2.5.5 they
were equal to the last digit. Agreement beyond the rounding depends on the machine.

## Release condition

psf-verify 0.1.0 is released when the five conditions of its design (the notebook's
`notes/psfos_0.4_plan/psf_verify_design.md`, section 5) hold. Where each stands:

| | Condition | How it is met | Where |
|---|---|---|---|
| 1 | **Same circuits**: the check circuits psf-verify builds are gate-identical to the ones sent | 146 recorded check circuits rebuilt gate-identical from 7 record folders (three ruler nights, two twin jobs, a daily job, the 3D lattices); `build.checks` rebuilds every one of them with the finishing level recorded. Left out, with the reason above: `os2d-2026-11-04` (no circuit files) and three hexagonal mirrors built from a logical circuit | `tests/test_records.py`, `tests/test_plan.py` |
| 2 | **Same numbers**: the recount gives every committed score to 1e-9, with the same words | The five ruler nights 11-25 to 12-01: `scores3.json` (5 nights), `scores4.json` (11-26), `scores5.json` (3 nights) and `qubits.csv` (4 nights), no difference; the cards and twin rows of `twin-2026-11-13` (2 jobs); the floor, mirror and flag rule of `os2d-2026-11-04`; the 11-25 answers sealed byte for byte | `tests/test_recount_records.py` |
| 3 | **Reproduce**: the notebook's `reproduce.py` with psf-os 0.4 and psf-verify 0.1, every result SAME | Passed on 2026-12-02: psf-os 0.4.0 and psf-verify 0.1.0 installed as their Quick starts say, `reproduce.py --gate-hash` at the notebook's 1b378fe6: 100 of 100 SAME, the rebuilt gates the same in 4 of 4; psf-os's own tests 366 passed (not slow) | the notebook's `docs/REPRODUCE.md` |
| 4 | **Second hand**: an independent recount agrees | Nights 11-27, 11-30 and 12-01: psf-verify's recount against the independent check of each night, every value equal (about 900 to 1 100 numbers and 350 to 390 words a night); the only differences were the independent check's shortened sentences of one reading table | the notebook's `notes/verify_2026-11-27/`, `notes/verify_2026-11-30/`, `notes/verify_2026-12-01/` |
| 5 | **A stranger's trial**: the Quick start passes in an empty environment without psf-os | Passed on 2026-12-02: the wheel alone in new empty environments (Python 3.11 and 3.13, 4 vCPUs), the example run twice with the same values, the tests without the notebook passing; every example of `docs/api.md` ran, and every exception it names was raised as described | |

## Collaboration beyond IBM

psf-verify's checks are built from the circuit as it will be sent and read back from raw counts; nothing in them
depends on a provider's calibration data or layout. Its tests so far are on IBM Heron records, and version 0.1 accepts
the gate set CZ, RZ, SX and X. We are open to collaboration with other hardware providers, cloud platforms and research
groups: for example, other native gate sets (such as ECR, iSWAP or Mølmer-Sørensen gates), other connectivities
(square lattices, all-to-all trapped ions) or other ways of returning counts, and partnerships for running the checks
on other devices. What a backend needs: it runs circuits as sent (no compiler pass that cancels a mirror) and returns
raw counts per circuit.

Contributions are released under AGPL-3.0 and credited in the changelog; contributors sign the contributor licence
agreement in `CONTRIBUTING.md`, which also lets TN Holdings LLC offer psf-verify under other terms. The agreement is a
draft and not yet in force: until it is, please open an issue to discuss a contribution before writing code; no pull
request is merged before then. Papers are discussed case by case. Contact: love.os.architect@proton.me

## Contact

- Ask for a proof of concept: [the POC request form](https://github.com/TN-Holdings-LLC/psf-verify/issues/new?template=poc_request.yml) (public; universities and individuals).
- Send a POC result: [the POC result form](https://github.com/TN-Holdings-LLC/psf-verify/issues/new?template=poc_result.yml) (public; the report is recounted automatically and answered in a
  comment).
- Questions and comments on the design: an issue at https://github.com/TN-Holdings-LLC/psf-verify/issues. Issues are
  public.
- Confidential matters (confidential circuits or results, a company's name, a non-disclosure agreement, a commercial
  licence, a contract): love.os.architect@proton.me.

## Licence

AGPL-3.0-only (`LICENSE`). Contributions: see `CONTRIBUTING.md` (a draft, not in force).
