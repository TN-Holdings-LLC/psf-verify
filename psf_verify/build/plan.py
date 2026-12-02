"""build.checks: the check circuits for a set of compiled user circuits, with their manifest (psf-verify step 3,
workplace Claude, 2026-12-02; home's decisions of 2026-12-01, design draft section 8). New code: it only calls the
moved builders (floor, mirror, twin, rulers) and records what it built.

    from psf_verify import build
    spec = build.RulerSpec(string_mirrors=[build.StringMirror("u1_smirror", of="u1", flips=[14, 23])],
                           readouts=[build.Readout("ro_head", physical=[...], bits="0101...", clbit_order=[...],
                                                   n_qubits=156)])
    plan = build.checks({"u1": compiled_u1}, kinds=("floor", "mirror", "twin"), rulers=spec, mirror_level=1)
    plan.circuits      # label -> circuit (the user's circuits first, then the checks)
    plan.manifest      # list of dicts, one per circuit: label, kind, of, mirror_level, measured, cz, cregs, cell
                       # (user entries also edges, twin entries also twin_flat)

The rulers cannot be built from the user's circuit alone: a string mirror needs the string's X positions (physical
qubits) and a readout circuit the string's bits, the physical qubits and the clbit order of the user records; the
caller passes them in a RulerSpec (psf-os 0.4 fills it from its cells). Every mirror, |0> or string, records the
finishing level it was built with (mirror_level: 1 as psf-os user2d and the rulers, 0 as psf-os grid3d).

Home's decisions of 2026-12-02 (step 3b):
- Classical register (decision 4): every check circuit reads into the user circuit's own classical register name
  (the register its measurements write into), so a sampler returns the user circuit and its checks under one name.
  The psf-os records all used `c` for every circuit, so circuits rebuilt from a record keep the names they were sent
  with (and stay gate-identical). `creg="c"` (or any name) sets one name for every check circuit instead. The manifest
  writes each circuit's register names (`cregs`).
- Fractional-angle gates (decision 5): psf-verify 0.1 builds checks only for circuits in the CZ / RZ / SX / X basis
  (with measure, barrier, delay, id). A circuit holding rzz or rx (IBM's fractional-angle gates) or any other gate
  stops build.checks with UnsupportedGates, naming the circuit and the gates and asking for a compilation without
  fractional gates. To be considered after psf-os 0.4.
- A flat twin: every twin entry writes `twin_flat`, True when every exact <Z> of the twin on its measured qubits is
  +1 (the twin then carries no shape; seen on a circuit of small angles, the workplace VS, 2026-12-02), None when the
  twin measures nothing.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from psf_verify.build import floor as _floor
from psf_verify.build import rulers as _rulers
from psf_verify.build import twin as _twin

KINDS = ("floor", "mirror", "twin")
BASIS = ("cz", "rz", "sx", "x", "measure", "barrier", "delay", "id")   # the gates every builder here takes
FRACTIONAL = ("rzz", "rx", "rzx")                                       # IBM's fractional-angle gates


class UnsupportedGates(ValueError):
    """A user circuit holds gates outside the CZ / RZ / SX / X basis (home's decision 5 of 2026-12-02)."""


@dataclass(frozen=True)
class StringMirror:
    """A string mirror: the |0> mirror of user circuit `of`, then X on `flips` (physical qubits) before readout."""
    label: str
    of: str
    flips: tuple = ()
    cell: object = None                # the manifest's cell for this entry (default: the cell of `of`)


@dataclass(frozen=True)
class Readout:
    """A readout circuit: X on the physical qubits whose bit is 1, then clbit k reads clbit_order[k]."""
    label: str
    physical: tuple
    bits: str
    clbit_order: tuple
    n_qubits: int
    cell: object = None                # written as given in the manifest (a readout circuit belongs to no user circuit)


@dataclass(frozen=True)
class RulerSpec:
    """What the rulers need beyond the user circuits: string mirrors, readout circuits, and the user labels that
    get a |0> mirror even when "mirror" is not among the kinds."""
    string_mirrors: tuple = ()
    readouts: tuple = ()
    zero_mirrors_of: tuple = ()        # user labels that get a |0> mirror even when "mirror" is not in kinds


@dataclass
class Plan:
    """build.checks' result: circuits (label -> circuit, the user's first) and manifest (one dict per circuit)."""
    circuits: dict = field(default_factory=dict)
    manifest: list = field(default_factory=list)


def _cz(c):
    return sum(1 for i in c.data if i.operation.name == "cz")


def _entry(label, kind, c, of=None, mirror_level=None, **extra):
    e = dict(label=label, kind=kind, of=of, mirror_level=mirror_level, measured=_rulers.measured_qubits(c), cz=_cz(c),
             cregs=[r.name for r in c.cregs])
    e.update(extra)
    return e


def edges_of(c):
    """The couplers the circuit's CZ gates use: sorted [a, b] pairs of physical qubits, a < b, each once."""
    out = set()
    for ins in c.data:
        if ins.operation.name == "cz":
            a, b = sorted(c.find_bit(q).index for q in ins.qubits)
            out.add((a, b))
    return [list(e) for e in sorted(out)]


def check_basis(compiled):
    """Raise UnsupportedGates when a user circuit holds a gate outside BASIS (decision 5: not handled in 0.1)."""
    for lab, c in compiled.items():
        names = sorted({i.operation.name for i in c.data} - set(BASIS))
        if not names:
            continue
        frac = [n for n in names if n in FRACTIONAL]
        if frac:
            raise UnsupportedGates(
                f"build.checks: circuit {lab!r} holds fractional-angle gates ({', '.join(names)}); psf-verify 0.1 does "
                "not build checks for them. Compile without fractional gates (CZ / RZ / SX / X basis; in Qiskit, a "
                "backend or Target without use_fractional_gates) and build again.")
        raise UnsupportedGates(
            f"build.checks: circuit {lab!r} holds gates outside the CZ / RZ / SX / X basis ({', '.join(names)}); "
            "psf-verify 0.1 builds checks only for circuits compiled to that basis (IBM Heron, without fractional "
            "gates).")


def creg_of(c):
    """The name of the classical register the circuit's measurements write into; None when it measures nothing.
    Raises when they write into more than one register (then pass creg= to build.checks)."""
    names = {c.find_bit(i.clbits[0]).registers[0][0].name for i in c.data if i.operation.name == "measure"}
    if len(names) > 1:
        raise ValueError(f"the measurements write into {len(names)} classical registers ({sorted(names)}): pass creg=")
    return names.pop() if names else None


def with_creg(c, name):
    """The circuit with its one classical register renamed `name` (the same gates, qubits and clbit indices); the
    circuit itself when it already has that name or name is None."""
    if name is None or [r.name for r in c.cregs] == [name]:
        return c
    from qiskit import ClassicalRegister, QuantumCircuit
    if len(c.cregs) != 1:
        raise ValueError(f"cannot rename {len(c.cregs)} classical registers to one name {name!r}")
    out = QuantumCircuit(*c.qregs, ClassicalRegister(c.num_clbits, name), name=c.name, global_phase=c.global_phase,
                         metadata=dict(c.metadata or {}))
    for ins in c.data:
        out.append(ins.operation, [out.qubits[c.find_bit(q).index] for q in ins.qubits],
                   [out.clbits[c.find_bit(b).index] for b in ins.clbits])
    out._layout = c._layout                        # the finishing pass's layout, kept as it was (not read here)
    return out


def twin_flat(t):
    """True when every exact <Z> of twin t on its measured qubits is +1; None when it measures nothing."""
    qs = _rulers.measured_qubits(t)
    if not qs:
        return None
    return bool(np.all(np.abs(_twin.z_exact(t, qs) - 1.0) < 1e-9))


def checks(compiled, kinds=KINDS, rulers=None, mirror_level=1, target=None, suffix=None, creg=None, cells=None):
    """The check circuits for `compiled` (dict: label -> compiled user circuit, as it will be sent).

    kinds: any of "floor", "mirror", "twin" (each user circuit gets one of each); rulers: a RulerSpec or None;
    mirror_level: the finishing level of every mirror (1 or 0); target: a Qiskit Target for the mirrors' finishing
    pass (default: target_of each user circuit); suffix: the label suffix per kind (default _floor, _mirror, _twin);
    creg: the classical register name of every check circuit (default: the user circuit's own, decision 4);
    cells: {user label: cell} (any JSON value, e.g. {"arm": "A0", "t": 3, "pair": "s00"}), written on the user entry and
    on every check made from it (home's decision 2 of 2026-12-02); user entries also get `edges` (edges_of).
    Raises UnsupportedGates for a user circuit outside the CZ / RZ / SX / X basis (decision 5)."""
    bad = set(kinds) - set(KINDS)
    if bad:
        raise ValueError(f"unknown kinds: {sorted(bad)}")
    if mirror_level not in (0, 1):
        raise ValueError("mirror_level is 1 (psf-os user2d, the rulers) or 0 (psf-os grid3d)")
    suf = dict(floor="_floor", mirror="_mirror", twin="_twin")
    suf.update(suffix or {})
    check_basis(compiled)
    name_of = {lab: creg if creg is not None else creg_of(c) for lab, c in compiled.items()}
    cell_of = dict(cells or {})
    unknown = set(cell_of) - set(compiled)
    if unknown:
        raise ValueError(f"cells for circuits not given: {sorted(unknown)}")
    p = Plan()
    for lab, c in compiled.items():
        p.circuits[lab] = c
        p.manifest.append(_entry(lab, "user", c, edges=edges_of(c)))
    zero = {}
    want_zero = set(compiled) if "mirror" in kinds else set()
    if rulers is not None:
        want_zero |= set(rulers.zero_mirrors_of) | {s.of for s in rulers.string_mirrors}
    for lab, c in compiled.items():
        if "floor" in kinds:
            f = with_creg(_floor.floor_of(c), creg)          # the user's registers already, unless creg is set
            p.circuits[lab + suf["floor"]] = f
            p.manifest.append(_entry(lab + suf["floor"], "floor", f, of=lab))
        if lab in want_zero:
            zero[lab] = with_creg(_rulers.zero_mirror(c, _rulers.measured_qubits(c), mirror_level, target),
                                  name_of[lab])
            if "mirror" in kinds or (rulers is not None and lab in rulers.zero_mirrors_of):
                p.circuits[lab + suf["mirror"]] = zero[lab]
                p.manifest.append(_entry(lab + suf["mirror"], "zero_mirror", zero[lab], of=lab,
                                         mirror_level=mirror_level))
        if "twin" in kinds:
            t = with_creg(_twin.twin(c), creg)                # the user's registers already, unless creg is set
            p.circuits[lab + suf["twin"]] = t
            p.manifest.append(_entry(lab + suf["twin"], "twin", t, of=lab, twin_flat=twin_flat(t)))
    if rulers is not None:
        for s in rulers.string_mirrors:
            if s.of not in zero:
                raise ValueError(f"string mirror {s.label}: no user circuit {s.of!r}")
            sm = _rulers.string_mirror(zero[s.of], list(s.flips))
            p.circuits[s.label] = sm
            p.manifest.append(_entry(s.label, "string_mirror", sm, of=s.of, mirror_level=mirror_level,
                                     flips=list(s.flips)))
        ro_names = {n for n in name_of.values() if n is not None}
        if rulers.readouts and creg is None and len(ro_names) > 1:
            raise ValueError(f"the user circuits read into different registers ({sorted(ro_names)}): pass creg= for "
                             "the readout circuits")
        ro_name = creg if creg is not None else (ro_names.pop() if ro_names else None)
        for r in rulers.readouts:
            rc = with_creg(_rulers.readout_circuit(r.n_qubits, list(r.physical), r.bits, list(r.clbit_order)), ro_name)
            p.circuits[r.label] = rc
            p.manifest.append(_entry(r.label, "readout", rc, physical=list(r.physical), bits=r.bits))
    spec_cell = {}
    if rulers is not None:
        spec_cell = {x.label: x.cell for x in (*rulers.string_mirrors, *rulers.readouts) if x.cell is not None}
    for e in p.manifest:                               # the cell: the spec's own, else the user circuit's
        e["cell"] = spec_cell.get(e["label"], cell_of.get(e["of"] or e["label"]))
    labels = [e["label"] for e in p.manifest]
    if len(set(labels)) != len(labels):
        raise ValueError("two circuits of the plan have the same label")
    return p
