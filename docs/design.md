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

1. A cell (the rulers' unit: arm, depth, pairs) is not in the manifest yet; the recount needs it. Proposal: a `cell`
   field on every entry, filled from the RulerSpec (e.g. `StringMirror(..., cell="A0_t3_L")`).
2. Twirled readout circuits (decide in 0.4): a `frames` field on readout entries, or a manifest note that they are
   not twirled.
3. Circuits compiled outside psf-os (the workplace VS's foreign-circuit trial, 2026-12-02): `final_layout`, measured
   qubits in another order, idle qubits and ancilla registers are to be read from that trial before this section is
   final.
