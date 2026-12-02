# psf-verify: section 4 rewritten (a proposal for the design draft; workplace Claude, 2026-12-02)

For the lab notebook's `notes/psfos_0.4_plan/psf_verify_design.md`, section 4 ("The interface"), after home's decisions
of 2026-12-01 (section 8). What exists is marked *built* (step 3, branch step3-2026-12-02); the rest is a sketch.

## 4. The interface

```python
from psf_verify import build, recount, seal

spec = build.RulerSpec(                                     # built
    string_mirrors=[build.StringMirror("u1_smirror", of="u1", flips=(14, 23))],
    readouts=[build.Readout("ro_head", physical=(12, 13, 14), bits="010", clbit_order=(12, 13, 14), n_qubits=156)],
    zero_mirrors_of=("u1",))
plan = build.checks({"u1": compiled_u1},                    # built
                    kinds=("floor", "mirror", "twin"),       # each user circuit gets one of each kind named
                    rulers=spec,                             # what the user's circuit cannot give
                    mirror_level=1,                          # 1: psf-os user2d and the rulers; 0: psf-os grid3d
                    target=None)                             # a Qiskit Target for the mirrors; default: target_of
plan.circuits     # label -> circuit: the user's circuits first, then the checks          (built)
plan.manifest     # one dict per circuit: label, kind, of, mirror_level, measured, cz (+ flips; physical, bits) (built)

seal.write(answers, plan, out)                              # sketch (next step)
card = recount.card(plan.manifest, counts, answers=None)    # sketch (next step); counts: label -> {bitstring: n}
card.words                                                  # sketch: per cell and ruler, with d, se, width
```

- **The circuit as sent.** `compiled` holds the user's circuits as they will be sent (physical qubits, the device's
  gates). psf-verify never places or routes them. Each mirror is finished by a preset pass manager at `mirror_level`
  on `target` (default: the circuit's own qubits and couplers, no error or duration).
- **What the user's circuit cannot give.** A string mirror needs the string's X positions; a readout circuit needs
  the string's bits, the physical qubits and the clbit order of the user records. These come in the `RulerSpec`
  (psf-os 0.4 fills it from its cells). Nothing in psf-verify guesses them.
- **The manifest.** Plain JSON, one entry per circuit, in the plan's order. `kind` is one of user, floor, zero_mirror,
  string_mirror, twin, readout; `of` names the user circuit a check was made of; `mirror_level` is set on every mirror
  (and only there); `measured` lists the physical qubit of each clbit. The recount (next step) reads the manifest, not
  the circuits' names.
- **Labels.** The default suffixes are psf-os's record names (`_floor`, `_mirror`, `_twin`; string mirrors and readout
  circuits carry the label given in the spec), so the recorded jobs are rebuilt under their own names; `suffix=`
  changes them. Two circuits with one label are refused.
- **Tested** (step 3): build.checks with a RulerSpec taken from each record rebuilds every recorded check circuit
  gate-identical (the rulers of 11-26, 11-27, 11-30; twin 11-13; daily 11-05 fez; os3d-gate 11-07 at level 0, the three
  hexagonal mirrors excepted), and the manifest's mirror_level is 1 on the ruler and 2D records and 0 on os3d-gate.

## Open points for the next step

Readback (2026-12-02, branch readback-2026-12-02): the three parts of section 3's table not moved before are in
`psf_verify/recount.py`, `psf_verify/words.py` and `psf_verify/seal.py`, their calculation copied unchanged (each
file's docstring names its sources and commits). The entries:
- `recount.card(manifest, counts, answers=None, label=None, twin_answers=None, sentinel=None)`: section 4's shape,
  from build.checks' manifest and counts by label. The manifest has no edges yet, so the flag rule's qubits are read
  and its edges list is empty; `recount.card_of(read, ...)` is psf-os user2d.card's own shape (records read as psf-os
  job.read reads them), and the two give the same card on the twin-2026-11-13 records.
- `recount.score3(build, answers, read, ...)` and `recount.score5(build, answers, read, job_manifest, ...)`: not
  folded into card. They need the night's build.json (strings, items with positions and labels, cycles, the readout
  layout), which the step-3 manifest does not hold (open point 1: cells); folding them would change their inputs.
- Not recomputed: the ring sentinel's status (psf-os sentinel.verdict, not moved); the caller passes it.
- Not moved: gpu/ohm_ruler_night4.py's score4 (the 11-26 night's scores4.json and qubits.csv), not in the table.

Step 3b (2026-12-02, home's decisions of that day): the register names (decision 4: every check circuit reads into
the user circuit's register; circuits rebuilt from a record keep the names they were sent with, all `c`; the manifest
writes `cregs`), fractional-angle gates (decision 5: build.checks stops with UnsupportedGates and asks for a compilation
without fractional gates; to be considered after psf-os 0.4) and a flat twin (`twin_flat` on every twin entry) are in
build.checks (`psf_verify/build/plan.py`, `tests/test_step3b.py`). Point 3 below stays as the record of what was found.

1. A cell (the rulers' unit: arm, depth, pairs) is not in the manifest yet; the recount needs it. Proposal: a `cell`
   field on every entry, filled from the RulerSpec (e.g. `StringMirror(..., cell="A0_t3_L")`).
2. Twirled readout circuits (decide in 0.4): a `frames` field on readout entries, or a manifest note that they are
   not twirled.
3. Circuits compiled outside psf-os (the workplace VS's trial, 2026-12-02, branch poc-build-2026-12-02, f3b4e08: a
   12-qubit Ising circuit compiled by Qiskit for FakeFez at level 1; floor, mirror and twin built, 38 noise-free checks
   passed; a circuit with SWAPs, the layout's reordering, ancillas and measure_all's barrier gave no trouble;
   build.checks ran as it is). What it found, with proposals:
   - **Classical register names differ**: the user's circuit, the floor and the twin read into `meas`; the mirrors and
     readout circuits, built on a new QuantumCircuit, into `c`. A sampler returns results per register name, so the
     recount would have to read each circuit under its own name. Proposal: build the checks on the user circuit's
     register (one register: its name), or write `creg` in the manifest. (psf-os's records all use `c`; a guess, not
     all checked, that this is why it never showed.)
   - **Fractional gates** (rzz, rx; IBM's fractional-gate targets): the twin cannot be built (not in the CZ / RZ / SX
     / X basis); the mirror cannot be finished on target_of (no CZ, so no coupler in the Target); on the device's
     Target it can, but half of its rzz get negative angles, which IBM's runtime validation refuses (from reading its
     code; nothing was sent). Proposal: check the basis first in build.checks and stop with a plain message, or
     require the device's Target and check the rzz range [0, pi/2]; how to fold the inverse's angles is to be decided.
   - **A flat twin**: on this circuit every exact twin value was +1 (small angles rounded to multiples of pi/2), so the
     twin carries no shape. Proposal: mark it in the manifest (`twin_flat`).
   - `measured` read from the measurements is enough to build; `final_layout` is not needed. If the recount needs
     clbit to logical qubit, write the user circuit's final index layout in the manifest (read, not decided). A
     `touched` field (the physical qubits used) would help the recount.
