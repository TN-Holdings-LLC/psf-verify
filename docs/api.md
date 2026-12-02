# psf-verify 0.1.0: the entries

Everything below is importable as written; anything not listed (names starting with `_`, or not in a module's
`__all__`) may change without notice. psf-verify never imports psf-os. The examples run as they stand once psf-verify is installed
with its examples extra, from GitHub until it is on PyPI (`pip install "./psf-verify[examples]"` in a clone, or
`pip install "psf-verify[examples] @ git+https://github.com/TN-Holdings-LLC/psf-verify@v0.1.0"`; README, Quick start);
the ones marked *notebook* also need a checkout of
[psf-os-lab-notebook](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook) at `PSF_VERIFY_NOTEBOOK`.

## psf_verify.build

### `checks(compiled, kinds=("floor", "mirror", "twin"), rulers=None, mirror_level=1, target=None, suffix=None, creg=None, cells=None) -> Plan`

The check circuits for compiled user circuits, built from the circuits themselves (no calibration number, no device
record), and their manifest.

- `compiled`: `{label: circuit}`, each compiled as it will be sent (physical qubits, the CZ / RZ / SX / X basis, final
  measurements).
- `kinds`: any of `"floor"` (the circuit without its non-diagonal one-qubit gates), `"mirror"` (the |0> mirror: the
  body, a barrier, its inverse), `"twin"` (the Clifford twin: every RZ rounded to a multiple of pi/2).
- `rulers`: a `RulerSpec` for string mirrors and readout circuits, or None.
- `mirror_level`: the finishing pass of every mirror: 1 (a level-1 preset pass manager, as psf-os's 2D entrance) or 0
  (translation only, as psf-os's 3D lattices).
- `target`: a Qiskit `Target` for the mirrors' finishing pass (default: one made from each circuit's own qubits and
  couplers).
- `suffix`: the label suffix per kind (default `_floor`, `_mirror`, `_twin`).
- `creg`: the classical register name of every check circuit (default: the user circuit's own).
- `cells`: `{user label: cell}`, any JSON value, written on the user entry and on every check made from it.

Returns a `Plan`: `circuits` (`{label: circuit}`, the user's first) and `manifest` (a list of dicts, one per circuit:
`label`, `kind` (`user`, `floor`, `zero_mirror`, `twin`, `string_mirror`, `readout`), `of`, `mirror_level`, `measured`
(the physical qubit of each clbit), `cz`, `cregs`, `cell`; user entries also `edges` (their CZ couplers), twin entries
`twin_flat` (True when every exact <Z> of the twin is +1)).

Raises `UnsupportedGates` (a `ValueError`) when a user circuit holds a gate outside the CZ / RZ / SX / X basis
(with measure, barrier, delay, id), naming the circuit and the gates; for rzz / rx / rzx (fractional-angle gates) it
asks for a compilation without them. Raises `ValueError` for an unknown kind, a mirror level other than 0 or 1, cells
for circuits not given, two circuits with one label, or user circuits whose registers differ when readout circuits
need one name.

```python
from qiskit import QuantumCircuit
from psf_verify import build

c = QuantumCircuit(4, 3)
c.x(0)
c.sx(2)
c.cz(0, 1)
c.cz(1, 2)
c.rz(0.3, 2)
c.measure([0, 1, 2], [0, 1, 2])
plan = build.checks({"user": c}, cells={"user": {"note": "example"}})
print([e["label"] for e in plan.manifest])        # ['user', 'user_floor', 'user_mirror', 'user_twin']
print(plan.manifest[0]["edges"])                  # [[0, 1], [1, 2]]
```

### `RulerSpec(string_mirrors=(), readouts=(), zero_mirrors_of=())`, `StringMirror(label, of, flips=(), cell=None)`, `Readout(label, physical, bits, clbit_order, n_qubits, cell=None)`

What the rulers need beyond the user circuits. A string mirror is the |0> mirror of user circuit `of` with X on the
physical qubits `flips` before readout (ideal readout: the string). A readout circuit puts X on the physical qubits
whose bit is 1 and measures `clbit_order[k]` into clbit k. `zero_mirrors_of`: user labels that get a |0> mirror even
when `"mirror"` is not among the kinds.

```python
from qiskit import QuantumCircuit
from psf_verify import build

c = QuantumCircuit(4, 3)
c.sx(1)
c.cz(1, 2)
c.measure([1, 2, 3], [0, 1, 2])
spec = build.RulerSpec(string_mirrors=(build.StringMirror("u_sm", of="u", flips=(2,)),),
                       readouts=(build.Readout("ro", physical=(1, 2, 3), bits="010", clbit_order=(1, 2, 3),
                                               n_qubits=4),))
plan = build.checks({"u": c}, kinds=(), rulers=spec)
print([(e["label"], e["kind"]) for e in plan.manifest])
```

### `UnsupportedGates`

```python
from qiskit import QuantumCircuit
from psf_verify import build

c = QuantumCircuit(2, 2)
c.rzz(0.2, 0, 1)
c.measure([0, 1], [0, 1])
try:
    build.checks({"u": c})
except build.UnsupportedGates as e:
    print(e)          # ... holds fractional-angle gates (rzz) ... Compile without fractional gates ...
```

## psf_verify.recount

### `card(manifest, counts, answers=None, label=None, twin_answers=None, sentinel=None, circuits=None) -> dict`

The card of one user circuit, from `build.checks`' plan and the counts of the job.

- `manifest`: the `Plan`, or its manifest.
- `counts`: `{label: counts}` for every circuit run (bit strings of the one classical register, clbit 0 rightmost).
- `answers`: the user circuit's exact <Z>, as `{measured qubit: value}` (any subset) or a sequence in clbit order; or
  None.
- `label`: which user circuit (None: the plan must hold exactly one).
- `twin_answers`: the twin's exact <Z> in either form; None: computed here from the twin circuit when the circuits are
  at hand (a `Plan`, or `circuits`).
- `sentinel`: written as given (psf-os's ring sentinel is scored by psf-os).

Returns: `tag`, `labels` (the measured physical qubits), `M` and `M_two_se` (the plain mean of <Z> and its 2 SE),
`floor_mean`, `mirror_mean`, `mirror_flags` (the flag rule: `d` = floor - mirror per qubit, `median`, `sigma`,
`line`, flagged `qubits` and `edges`), `qubits` (per qubit: `z`, `two_se`, `floor`, `mirror`, and `exact` when
answered), `twin` (the twin's `reads`, `agrees`, `r_twin`, whether it `reaches_line` 1 - 1/sqrt(2), `caveat`); and
only when answers are given, `answered` (M against the exact M) and `verdict` (READS, AGREES, r, shrink, rest). M is
the plain mean of <Z>: on patterns whose mean is near 0 (alternating ones) it stays small whatever the shrink.

Raises `ValueError` when the plan holds several user circuits and no label is given, or when a sequence of answers
has another length than the measured qubits; `KeyError` when a circuit's counts are missing.

```python
from qiskit import QuantumCircuit
from qiskit.quantum_info import Pauli, Statevector
from psf_verify import build, recount
from psf_verify.build import rulers

c = QuantumCircuit(7, 6)
for q in (0, 2, 4):
    c.x(q)
c.sx(5)
for q in range(5):
    c.cz(q, q + 1)
c.measure(range(6), range(6))
plan = build.checks({"u": c})


def noise_free_counts(circ, shots=500):
    body = circ.remove_final_measurements(inplace=False)
    p = Statevector(body).probabilities_dict(qargs=rulers.measured_qubits(circ))
    return {k: round(v * shots) for k, v in p.items() if round(v * shots)}


counts = {lab: noise_free_counts(circ) for lab, circ in plan.circuits.items()}
card = recount.card(plan, counts)                         # the checks alone
print(card["floor_mean"], card["mirror_mean"], card["mirror_flags"]["qubits"], card["twin"]["reads"])
state = Statevector(c.remove_final_measurements(inplace=False))
z = [float(state.expectation_value(Pauli("I" * (6 - q) + "Z" + "I" * q))) for q in range(6)]   # clbit q = qubit q
print(recount.card(plan, counts, answers=z)["verdict"]["reads"])    # the user circuit judged: answers were given
```

### `score3(build, answers, read, tau=0.3, sentinel=None, sentinel_overlap=None) -> dict`

The ruler nights' scores (`scores3.json` of the lab notebook): per cell the raw M and W with their words, the rulers
(a), (b), (b'), (c), (d), (d1) and their tau versions, the one-factor test, the direction and the reading tables.
`build`: the night's `build.json`; `answers`: the sealed answers by label (a dict with `z`); `read`: `{record name:
(record, {(input, setting): counts})}`, as psf-os's job reader gives it; `sentinel` and `sentinel_overlap`: beside
values written as given (`sentinel_overlap_of` computes the second).

### `score4(build, answers, read, job_manifest, tau=0.3, scores3=None) -> (dict, list)` and `score5(...)`

The readout rulers (e), (de), (a') and (b') of the fourth night's form (four readout circuits) and of the fifth night's
(six, at the head and the tail of the job): `scores4.json` / `scores5.json` and the rows of `qubits.csv`.
`job_manifest`: the job's `manifest.json` (its device record gives the calibration time).

*notebook*:

```python
import gzip, json, os
from psf_verify import recount

nb = os.environ["PSF_VERIFY_NOTEBOOK"]
out = os.path.join(nb, "results/ohm-ruler6-night-2026-12-01/or6")
man = json.load(open(os.path.join(out, "job", "manifest.json")))
rows = json.load(gzip.open(os.path.join(out, "job", "raw_counts.json.gz")) if not os.path.exists(
    os.path.join(out, "job", "raw_counts.json")) else open(os.path.join(out, "job", "raw_counts.json")))["rows"]
read = {}
for cid, cell in enumerate(man["cells"]):
    rec = json.load(open(os.path.join(out, "runs", cell["name"] + ".json")))
    read[cell["name"]] = (rec, {(rec["points"][p["point"]]["input"], rec["points"][p["point"]]["setting"]):
                                rows[k]["counts"] for k, p in enumerate(man["pubs"]) if p["cell"] == cid})
build_json = json.load(open(os.path.join(out, "build.json")))
answers = json.load(open(os.path.join(nb, "results/ohm-ruler6-night-2026-12-01/answers/ohm_ruler6_answers_by_label.json")))
s3 = recount.score3(build_json, answers, read)
s5, qubit_rows = recount.score5(build_json, answers, read, man, scores3=s3)
print(s3["cells"]["A0_t3_L"]["rulers"]["d"]["words"], s5["cells"]["A0_t3_L"]["de"]["words"], len(qubit_rows))
```

### Also in `recount`

- `card_of(read, answers=None, tag=None, sentinel=None)`: the card of a psf-os record (psf-os 0.3.3's `user2d.card`).
- `sentinel_overlap_of(manifest, circuits)`: whether the ring sentinel shares qubits with the other circuits of a job.
- `twin_row(z_twin, exact_twin)`, `z_values(counts, n)`, `flags(z_floor, z_mirror, labels, edges)`: the card's parts.

## psf_verify.seal

`by_label(z_by_position, items)`, `answers_text(meta, z, rulers)`, `by_label_text(meta, z_by_label, rulers)`,
`sha256_text(text)`: the sealed answers as the lab notebook writes them, and the hash it prints.

```python
from psf_verify import seal

items = {"A0_t1_L_s00": {"given_labels": [12, 13]}}
z = seal.by_label({"A0_t1_L_s00": [0.5, -0.25]}, items)
text = seal.by_label_text({"note": "example"}, z, {})
print(z, seal.sha256_text(text)[:12])
```

## psf_verify.assent

The circuit as sent: `waits`, `waits_record`, `check_parked`, `plan_anchors`, `anchors`, `wait_spans` (waits and parked
qubits around mid-circuit reads), `summary`, `summary_difference` (CZ, depth and a gate hash), `schedule`, `lengths`
(lengths from a device's durations), `gate_list`, `circuits_hash`, `qpy_hash`, `circuits_digest`, `qpy_digest`
(gate-identity). Each has its docstring.

```python
from qiskit import QuantumCircuit
from psf_verify import assent

c = QuantumCircuit(2, 2)
c.sx(0)
c.cz(0, 1)
c.measure([0, 1], [0, 1])
print(assent.summary(c)["cz"], assent.circuits_hash([c])[:12], assent.gate_list(c)["gates"][1])
```

## psf_verify.words

The words and rules: `t975`, `word` (the t-quantile word with the 2 SE word beside, NOT READ on a zero SE), `words`,
`word_ruler`, `word_uniform`, `verdict` (READS, AGREES, r); the constants `LEVEL`, `T975`, `TAU`, `KEEP_FRACTION`,
`TAU5`, `TAUS_BESIDE`, `RULERS`, `READ_LINE`, `CAVEAT`; the reading tables `READ_TABLE_A`, `READ_TABLE_B`,
`READ_TABLE_C`, `EXPECT`, `READ_EXPECTED`, `READ_DE_VS_D`. Rules marked `[OWNER]` in the source are the owner's and
are not changed by a release.

```python
from psf_verify import words

print(words.t975(6), words.word(0.01, 0.02, 7), words.verdict([0.9, -0.8], [1.0, -1.0])["reads"])
```
