# psf-verify proof of concept: how far can you trust your own job's result?

**In one sentence.** psf-verify adds checks made of your own compiled circuit to the same job (a floor, a |0> mirror
and a Clifford twin), reads them back from the raw counts, and reports beside your result whether it can be read and
how much of the signal the device kept.

**[Ask for a POC (a form)](https://github.com/TN-Holdings-LLC/psf-verify/issues/new?template=poc_request.yml)** · **[Send a POC result (a form)](https://github.com/TN-Holdings-LLC/psf-verify/issues/new?template=poc_result.yml)** · confidential matters:
love.os.architect@proton.me. Issues are public.

This page is for research groups and companies who run their own circuits on IBM devices and want to know how far a
given job's result can be trusted. It is also for those who build the devices: a report that says an error on one coupler adds
up in one direction is an independent check, made of circuits run as sent, with no calibration number read. The software is [psf-verify](../README.md) 0.1.0 (AGPL-3.0-only;
[doi:10.5281/zenodo.24746207](https://doi.org/10.5281/zenodo.24746207)).

## What it does, and what it does not

- **It works on the circuit as you will send it**: compiled by you, with any compiler, for the device's gates. The
  checks are built from that circuit and run in the same job.
- **It reports, it never corrects.** Every number is raw; a check is printed beside the result, never used to change
  it. A headline number is always shown next to the number that says what it is made of.
- **It reads no calibration map and places nothing.** psf-verify never reads an error rate and never chooses, routes
  or moves qubits: your compiler's placement is kept as it is.

## What we need from you

| | |
|---|---|
| the compiled circuits | a QPY file (Qiskit's circuit file), one or more circuits, compiled for the device (physical qubits, the CZ / RZ / SX / X gate set) |
| the device | its name (or "simulation only") |
| shots | per circuit |
| what you want to know | the quantity you care about (a magnetisation, a correlation, ...) |
| the exact answer, if you have it | the exact <Z> of each measured qubit (JSON); without it, your circuit itself is not judged and the report holds the checks |

## What you get back

- **The job with the checks added** (your circuits first, then each one's floor, mirror and twin), ready to run.
- **The cards and a report** (`report.md`, `report.json`): per circuit, whether it reads (with the exact answer), the
  share of the exact pattern kept (r) and what a pure shrink does not explain, the floor and the mirror (with the
  qubits where the signal is lost), and the twin's verdict; then the limits.
- **The cost of checking**, one line at the top of the report (and `cost_of_checking` in `report.json`): the circuits
  the checks add and how many times your circuits that is, the shots added, and the seconds by the charge formula
  (2.6 + 0.000269 x circuits x shots) with and without the checks. For the sample input: 3 circuits added (4 in the
  job, 4 times your 1), 3 000 shots added at 1 000 per circuit, 3.7 s with the checks and 2.9 s without.
- Two sample reports are in [`sample_report/`](sample_report/): one from a real device job of the lab notebook (ibm_fez,
  2026-12-01, read again by psf-verify alone) and one on a simulator. The simulator's values depend on the machine (and on the
  numpy and scipy versions) in their last digits: a run elsewhere can differ there.

## Limits (as psf-verify's README)

- **The twin can be nearly the identity.** It rounds every RZ angle to a multiple of pi/2. In a circuit of small
  angles its exact answer can be all +1 (the manifest's `twin_flat`) or the starting pattern itself; then it measures
  how much of the starting state the device keeps, not how the signal travels.
- **The mirror does not see errors that cancel** between U and U-dagger (a fixed ZZ coupling, for example).
- **Gates and devices.** 0.1 accepts only CZ, RZ, SX and X (with measure, barrier, delay and id); circuits with
  fractional-angle gates (rzz, rx, rzx) stop with `UnsupportedGates`, and we tell you so before anything runs. Its tests
  are on IBM Heron records only.
- **Simulated values depend on the machine** in their last digits, and a simulator holds only the noise its model
  writes down.
- **A few differences come from shot noise alone**: when many circuits or cells are compared, some will differ from
  their exact values by more than their error bars without any device effect.

## Running on a device: your account, your run

On a real device, **you run the job on your own IBM Quantum account**. We never ask for, receive or handle an API
key: keep it in your own saved account (`QiskitRuntimeService.save_account(...)`), never in a file, an e-mail or a
chat. `run_poc.py` reads the account only as qiskit-ibm-runtime does from your environment, and writes no key
anywhere. SamplerV2 runs with dynamical decoupling and twirling off, so that the circuits run as sent.

## Try it (a simulator, no account)

`POC/` came after the 0.1.0 release: the tag `v0.1.0` does not hold it. Clone the repository's main branch (or the
first release tag after 0.1.0, once there is one):

```bash
git clone https://github.com/TN-Holdings-LLC/psf-verify.git
python3 -m venv venv && . venv/bin/activate
pip install "./psf-verify[examples]"
cd psf-verify
python POC/run_poc.py POC/sample_input/ising12_fakefez.qpy --answers POC/sample_input/ising12_answers.json --out poc_out
```

The sample input is the README example's 12-qubit Ising quench compiled by Qiskit for FakeFez
(`POC/make_sample_input.py` makes it again). The run uses Aer with FakeFez's noise model (a local copy of a device's
properties); it took 12 s on an 8-vCPU machine and about a minute on a 2-CPU one, and writes `poc_out/report.md` and
`poc_out/report.json`. Options: `--backend fake_marrakesh` (any fake device of qiskit-ibm-runtime), `--shots`,
`--seed`, `--title`. On a device: `--backend ibm_<name> --device-run`, with your own saved account.

**The answers file** (optional) maps each circuit's name in the QPY file to the exact <Z> of its measured qubits,
keyed by **physical** qubit (as the compiled circuit measures them) or given as a list in classical-bit order (the first three of twelve shown):

```json
{"ising12": {"0": -0.106, "1": -0.075, "2": 0.078, "...": "..."}}
{"ising12": [-0.106, -0.075, 0.078, "..."]}
```

(`POC/sample_input/ising12_answers.json` is a full example.) Without answers, your circuit itself is not judged and
the card holds the floor, the mirror and the twin.

**The quantity you care about** (a magnetisation, a correlation) is not yet an input of `run_poc.py`: `report.json`
carries the raw counts and every measured qubit's <Z>, from which we compute it, raw, for the report. A way to pass
it to the card is planned.

**Any compiler's output takes the same checks.** `POC/examples/three_compilers.py` compiles one circuit with Qiskit,
TKET and BQSKit, adds the same checks to each output and runs them on a noisy simulator. It shows that the checks do
not depend on the compiler; it does not rank the compilers. It needs two more packages:
`pip install pytket pytket-qiskit bqskit`, then `python POC/examples/three_compilers.py`.

## Sending your result (a public issue, recounted automatically)

If you ran the POC and are willing to share the result, open an issue with the
[POC result form](https://github.com/TN-Holdings-LLC/psf-verify/issues/new?template=poc_result.yml) and attach the
`report.json` that `run_poc.py` wrote (drag the file into the form's report field; a report is 30 to 63 KB, more than
an issue's text usually holds). A workflow then rebuilds the cards with psf-verify from this repository's main branch
and answers in one comment, with one of the labels `recount-match`, `recount-differs` or `recount-unreadable`.

- **What it checks**: that every card in the report follows from the `manifest` and `counts` written in the same
  report (`POC/check_report.py`; the words exactly, whole numbers exactly, other numbers to the report's rounding).
- **What it does not check**: that the counts came from a device, or from the device the report names. The exact
  answers are taken from the report as written, and the Clifford twin's row is not recounted (it needs the twin
  circuit, which the report does not carry).
- **The issue is public.** You do not need to give a name or an affiliation, and the report holds no account
  information (`run_poc.py` writes no key). Anything you would rather not post in public goes to
  love.os.architect@proton.me.
- To run the same recount yourself: `python POC/check_report.py poc_out/report.json` (exit 0 the same, 1 differs, 2
  cannot be read).

## How to ask for a POC

There are two ways in.

- **The POC request form** ([open it](https://github.com/TN-Holdings-LLC/psf-verify/issues/new?template=poc_request.yml)), a public issue, for universities and individuals: what you want to
  check, the kind and size of your circuits (qubits, roughly how many CZ), the machine, whether anything is
  confidential, and how you would like to be contacted. A workflow answers at once that the request was received; a
  person answers within the time the reply states.
- **E-mail**, love.os.architect@proton.me, for anything confidential: a company's circuits or results, a company's
  name, a non-disclosure agreement. Please do not put these in an issue.

Either way, what is checked and what is reported is fixed in writing before anything runs (step 3 below).

## A proof-of-concept evaluation

1. Fill in the request form (`POC/psf_verify_poc_request_form.docx`, in this folder): your circuits' shape, the compiler, the device, who
   runs the jobs, and what you want to know.
2. If your circuits are sensitive, we send a mutual NDA first (the template is in psf-os's POC folder:
   [`psf_zero_nda_template.pdf`](https://github.com/TN-Holdings-LLC/psf-os/blob/main/POC/psf_zero_nda_template.pdf)).
3. We fix in writing what is checked and what is reported before anything runs.
4. The result comes back in the report template (`POC/psf_verify_poc_report_template.docx`): the headline number next to
   the essential one, and the limits.

The two templates are made by `node POC/make_poc_docs.js POC` (the docx npm package), as psf-os's.
Contact: love.os.architect@proton.me.

## Licence

psf-verify is AGPL-3.0-only (`LICENSE` at the top of the repository). The request form and report template in this
folder are templates to fill in, not part of the software. TKET (pytket) and BQSKit, used only by
`examples/three_compilers.py`, are separate packages under their own licences (see that file).
