# Changelog

## 0.1.1 (DRAFT, not released; ahead of psf-os 0.4.2, the owner's decision 8 of 2026-12-21)

The first release on PyPI (the owner's decision of 2026-12-18 04:22 CET: 0.1.1, since PyPI never takes a version
number twice and the tag `v0.1.0` has no publishing workflow). **Only changes for distributing on PyPI; the package
behaves as 0.1.0 does** (`psf_verify/` is unchanged since 0.1.0's release checks, 77f1566).

- `.github/workflows/publish.yml`: on a `v*` tag, build and `twine check --strict`, then PyPI (no TestPyPI step), by
  Trusted Publishing (no API token).
- README: says that psf-verify is on PyPI (`pip install psf-verify`), with the clone as the other way; written in
  before the tag, since the PyPI page shows the README of the release (the owner's decision 9 of 2026-12-21).
- README: the links into the repository are absolute (`https://github.com/TN-Holdings-LLC/psf-verify/...`), so that
  they work on the PyPI page; one sentence: psf-verify is not affiliated with or endorsed by the Python Software
  Foundation.
- The proof-of-concept files below (`POC/`, under "Unreleased" since 0.1.0) stay in the repository; they are not part
  of the package.

## Unreleased (repository only, after 0.1.0)

### Proof of concept (`POC/`, home's instruction of 2026-12-03)

- `POC/README.md`: what psf-verify does for a client's own compiled circuits, what it needs, what it returns, the
  limits, and that a device run is the client's own run on the client's own account (no key is handled).
- `POC/run_poc.py`: a QPY file in, the checks added (`build.checks`), the job run on a fake device's noise model by
  default (a real device only with `--backend ibm_<name> --device-run`), the cards and a report out (Markdown and
  JSON, the headline beside the essential numbers). `POC/make_sample_input.py` makes its sample input.
- `POC/sample_report/`: two sample reports, one from the lab notebook's sixth Ohm ruler night (ibm_fez, 2026-12-01)
  read again by psf-verify alone (every number equal to the record's), one on a simulator.
- `POC/make_poc_docs.js`: the request form and report template (docx), made as psf-os's.
- `POC/examples/three_compilers.py`: one circuit compiled by Qiskit, TKET and BQSKit, the same checks added to each
  output, run on a noisy simulator; not a ranking.
- `tests/test_poc.py` (5 tests; with the notebook 74 passed, without it 30 passed and 44 skipped). No computation of
  the package changed.

### Sending a POC result (home's instruction f of 2026-12-03)

- `POC/check_report.py`: a POC report's cards rebuilt from its own `manifest` and `counts` and compared with its
  `cards` (exit 0 the same, 1 differs, 2 cannot be read; Markdown for an issue comment). It says in every answer that
  it checks only that the numbers follow from the counts, not that the counts came from a device. The input is not
  trusted (5 MB, JSON only, labels reduced to safe characters).
- `POC/fetch_report.py`: the report taken from an issue body (the first github.com/user-attachments link, redirects
  only to GitHub's hosts, 5 MB; or the first ```json block).
- `.github/ISSUE_TEMPLATE/poc_result.yml` and `config.yml`: the form (label `poc-result`), a public-issue notice, the
  contact address for anything private.
- `.github/workflows/poc_check.yml`: on an issue with the label `poc-result` (opened or edited), the recount and one
  comment (rewritten on an edit) with one of the labels `recount-match`, `recount-differs`, `recount-unreadable`;
  `contents: read` and `issues: write` only, no secrets, the issue body passed through an environment variable.
- `POC/README.md`: a section on sending a result. `tests/test_check_report.py` (6 tests). No computation of the package
  changed.

### Asking for a POC (home's instruction a of 2026-12-04)

- `.github/ISSUE_TEMPLATE/poc_request.yml`: the POC request form (label `poc-request`; public, for universities and
  individuals; what to check, the circuits' kind and size, the machine, whether anything is confidential, how to be
  contacted; a required public-issue box).
- `.github/workflows/poc_request_ack.yml`: one fixed comment on a new request (reply within 7 days, e-mail for anything
  confidential, how a POC runs); it never reads the issue's text, writes once per issue, and has `issues: write` only.
- `README.md` and `POC/README.md`: links straight to the two forms (near the top and in Contact; POC/README gains
  "How to ask for a POC", the form and e-mail). `poc_result.yml`: the paste instruction written without backticks
  (GitHub showed it broken).
- After the workplace VS's second hand (23 broken reports and a reading of the workflow): the recount workflow's
  fallback comment now carries the sentence on what is not checked, an empty answer file falls back to it too, and the
  comment step runs unless the run was cancelled; the twin row reads "not recounted: the reported twin row is not
  checked at all"; the shots rows lose their nested backticks; a manifest entry that names a qubit twice cannot be
  read (exit 2); an attachment link may carry percent-encoded characters. `tests/test_check_report.py`: 7 tests.
- The acknowledgement says the reply comes here or by e-mail, as chosen in the form (the workplace VS's second hand,
  2026-12-04).

### The cost of checking (home's instruction i of 2026-12-04, plan E-4)

- `POC/run_poc.py`: the report starts with one line on the cost of checking (circuits added and how many times the
  user's, shots added, seconds by the charge formula with and without the checks); `report.json` gains the new key
  `cost_of_checking` (no existing key changes; the cards and words are unchanged). `check_report.py` reads reports
  with or without the key. `tests/test_check_report.py` and `tests/test_poc.py`: the key's numbers and that a report
  holding it recounts the same.

### Who the POC is for (home's handover of 2026-12-07, 3-3)

- `POC/README.md`: one sentence: the POC is also for those who build the devices (an error on one coupler that adds up
  in one direction, found by circuits run as sent, is an independent check for them).

### The simulated sample report made again (home's instruction c of 2026-12-07)

- `POC/sample_report/simulated_ising12/`: made again by `run_poc.py` (the same input, answers, seed and title), so that
  it holds `cost_of_checking`; on the workplace's cloud workspace (Qiskit 2.6.2, Aer 0.18.4, numpy 2.5.3, as the first
  run) the counts and cards came out equal to the first run's, only the date, the seconds and the new key changed.
  `POC/README.md`: a simulator's values can differ in their last digits from machine to machine.

### A plain answer when psf-verify is missing (home's instruction f of 2026-12-07)

- `POC/check_report.py`: when psf-verify itself cannot be imported, the answer says "psf-verify is not installed in
  this Python" and how to install it, in place of "an unexpected error (ModuleNotFoundError)"; the exit stays 2 (one
  test in `tests/test_check_report.py`).

### Planned for 0.2 (not built yet; the owner's decision of 2026-12-07)

- **The check circuits as templates, only their angles rebound.** In a loop of new angles (a training loop, for
  example), today's `build.checks` builds the floor, the |0> mirror and the Clifford twin again on every call: on the
  workplace VS's measurement of 2026-12-07 (Qiskit 2.5.2, ring classifiers of 12 to 24 qubits, 16 layers) that build
  is about 97 % of one iteration, 167 to 487 ms, against 5 to 9 ms for psf-zero's `compile_template` bind; heaviest
  the twin (its `Clifford.from_circuit` builds about 2 350 nested circuits per call), then the mirror (one `append`
  per gate and `remove_final_measurements`). The plan: build each check once per circuit structure and rebind only its
  angles (the twin's angles are fixed multiples of pi/2, so it is rebuilt only when the rounded angles change). The
  checks' circuits and every number they give stay as they are; tests compare the rebound checks with a fresh build,
  gate for gate.

## 0.1.0 (2026-12-02)

The first release. psf-verify gathers the parts of psf-os 0.3.3 and of the lab notebook that build checks made of the
user's own compiled circuit and read them back from the raw counts, so that they can be used without psf-os. The
calculation of every moved part is unchanged; each file names its source and commit in its first lines.

### Build (`psf_verify.build`)

- `build.checks`: the check circuits for compiled user circuits and their manifest (new). The manifest records each
  mirror's finishing level, the classical register names, each user circuit's CZ couplers (`edges`), a `cell` per
  entry and whether a twin is flat (`twin_flat`). Check circuits read into the user circuit's register. Circuits with
  fractional-angle gates (rzz, rx, rzx) or any gate outside the CZ / RZ / SX / X basis stop with `UnsupportedGates`.
- Moved from psf-os 0.3.3 (e652257): the floor (`user2d.floor_of`), the |0> mirror (`mirror2d.mirror`), the Clifford
  twin (`twin.py`); from the lab notebook: the string mirror and the readout circuit (`gpu/ohm_ruler_night3.py`,
  `gpu/ohm_ruler_night4.py`) and the compiled circuit's mirror (`gpu/hub_build.py`). New: `target_of`, a Target made
  from the circuit's own qubits and couplers for the mirrors' finishing pass.

### The circuit as sent (`psf_verify.assent`)

- Moved from psf-os 0.3.3: `compiled.py` and `gatehash.py` (waits, parked qubits, gate summary and hash), with the
  parts of `footprint.py` and `feedforward.py` they use (`psf_verify._sim`).

### Read-back (`psf_verify.recount`, `psf_verify.words`, `psf_verify.seal`)

- `recount.score3`, `score4`, `score5`: the ruler nights' scores, from the lab notebook's `gpu/ohm_ruler_night3.py`,
  `night4.py` and `night5.py` (with `night.py` and `night2.py`).
- `recount.card_of`: psf-os 0.3.3's `user2d.card`; `recount.card`: the same card from `build.checks`' plan and the
  counts, with the answers by qubit or in clbit order, the twin's exact values computed when not given, and the user
  circuit judged only when answers are given.
- `words`: the words, rules and reading tables, every `[OWNER]` mark moved with its rule; `entrance.verdict` and the
  twin's line from psf-os 0.3.3.
- `seal`: the answers by label and their hash, as the lab notebook writes them.
- Not moved: the ring sentinel's scorer (it stays in psf-os; the card takes its value), the 11-24 night's scores.

### Release condition (design section 5)

1. Same circuits: 146 recorded check circuits rebuilt gate-identical (7 record folders).
2. Same numbers: the ruler nights 11-25 to 12-01 (scores3, scores4, scores5, qubits.csv), the twin-2026-11-13 cards
   and the os2d-2026-11-04 flags re-scored from the raw counts, no difference to 1e-9 and no word changed.
3. Reproduce with psf-os 0.4: passed (100 of 100 SAME, gates 4 of 4, with psf-os 0.4.0).
4. Second hand: 11-27, 11-30 and 12-01 agree with the independent checks of those nights, every value.
5. A stranger's trial from the wheel alone (Python 3.11 and 3.13, no psf-os): passed.

### Limits, compatibility and tests (README)

- A section "Limits": the twin can be nearly the identity in a circuit of small angles (its exact answer all +1 or the
  starting pattern), the mirror does not see errors that cancel between U and U-dagger, only the CZ / RZ / SX / X gate
  set and IBM Heron records so far, simulated values that differ in the last digits from machine to machine, and the
  DIFFERS that noise alone gives when there are many cells (the notebook's `notes/dry7_2026-12-01/`).
- Compatibility: within 0.1.x, the names in each module's `__all__` and their arguments do not change.
- The test counts: with the notebook 69 passed; without it 25 passed and 44 skipped.

### Packaging

- Installed from GitHub, the tag `v0.1.0` (a clone and `pip install ./psf-verify`, or `pip install` of
  `git+https://github.com/TN-Holdings-LLC/psf-verify@v0.1.0`); not on PyPI yet, it will be uploaded there later.
- Python 3.11 or later; numpy 2.4 or later and qiskit 2.6 or later (the oldest versions tested). Extras: `test`
  (pytest), `examples` (qiskit-ibm-runtime for FakeFez, qiskit-aer).
- The sdist carries `docs/`, `examples/`, the changelog and the citation file (`MANIFEST.in`); the wheel is built with
  `SOURCE_DATE_EPOCH` so that rebuilding it gives the same bytes.
- `examples/e2e_qiskit_fakefez.py`: end to end on a simulator (a circuit Qiskit compiled for FakeFez, the checks
  added, one job on Aer, the card).
