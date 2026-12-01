"""build.checks: the check circuits for a set of compiled user circuits, with their manifest (psf-verify step 3,
workplace Claude, 2026-12-02; home's decisions of 2026-12-01, design draft section 8). New code: it only calls the
moved builders (floor, mirror, twin, rulers) and records what it built.

    from psf_verify import build
    spec = build.RulerSpec(string_mirrors=[build.StringMirror("u1_smirror", of="u1", flips=[14, 23])],
                           readouts=[build.Readout("ro_head", physical=[...], bits="0101...", clbit_order=[...],
                                                   n_qubits=156)])
    plan = build.checks({"u1": compiled_u1}, kinds=("floor", "mirror", "twin"), rulers=spec, mirror_level=1)
    plan.circuits      # label -> circuit (the user's circuits first, then the checks)
    plan.manifest      # list of dicts, one per circuit: label, kind, of, mirror_level, measured, cz

The rulers cannot be built from the user's circuit alone: a string mirror needs the string's X positions (physical
qubits) and a readout circuit the string's bits, the physical qubits and the clbit order of the user records; the
caller passes them in a RulerSpec (psf-os 0.4 fills it from its cells). Every mirror, |0> or string, records the
finishing level it was built with (mirror_level: 1 as psf-os user2d and the rulers, 0 as psf-os grid3d).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from psf_verify.build import floor as _floor
from psf_verify.build import rulers as _rulers
from psf_verify.build import twin as _twin

KINDS = ("floor", "mirror", "twin")


@dataclass(frozen=True)
class StringMirror:
    """A string mirror: the |0> mirror of user circuit `of`, then X on `flips` (physical qubits) before readout."""
    label: str
    of: str
    flips: tuple = ()


@dataclass(frozen=True)
class Readout:
    """A readout circuit: X on the physical qubits whose bit is 1, then clbit k reads clbit_order[k]."""
    label: str
    physical: tuple
    bits: str
    clbit_order: tuple
    n_qubits: int


@dataclass(frozen=True)
class RulerSpec:
    string_mirrors: tuple = ()
    readouts: tuple = ()
    zero_mirrors_of: tuple = ()        # user labels that get a |0> mirror even when "mirror" is not in kinds


@dataclass
class Plan:
    circuits: dict = field(default_factory=dict)
    manifest: list = field(default_factory=list)


def _cz(c):
    return sum(1 for i in c.data if i.operation.name == "cz")


def _entry(label, kind, c, of=None, mirror_level=None, **extra):
    e = dict(label=label, kind=kind, of=of, mirror_level=mirror_level, measured=_rulers.measured_qubits(c), cz=_cz(c))
    e.update(extra)
    return e


def checks(compiled, kinds=KINDS, rulers=None, mirror_level=1, target=None, suffix=None):
    """The check circuits for `compiled` (dict: label -> compiled user circuit, as it will be sent).

    kinds: any of "floor", "mirror", "twin" (each user circuit gets one of each); rulers: a RulerSpec or None;
    mirror_level: the finishing level of every mirror (1 or 0); target: a Qiskit Target for the mirrors' finishing
    pass (default: target_of each user circuit); suffix: the label suffix per kind (default _floor, _mirror, _twin)."""
    bad = set(kinds) - set(KINDS)
    if bad:
        raise ValueError(f"unknown kinds: {sorted(bad)}")
    if mirror_level not in (0, 1):
        raise ValueError("mirror_level is 1 (psf-os user2d, the rulers) or 0 (psf-os grid3d)")
    suf = dict(floor="_floor", mirror="_mirror", twin="_twin")
    suf.update(suffix or {})
    p = Plan()
    for lab, c in compiled.items():
        p.circuits[lab] = c
        p.manifest.append(_entry(lab, "user", c))
    zero = {}
    want_zero = set(compiled) if "mirror" in kinds else set()
    if rulers is not None:
        want_zero |= set(rulers.zero_mirrors_of) | {s.of for s in rulers.string_mirrors}
    for lab, c in compiled.items():
        if "floor" in kinds:
            f = _floor.floor_of(c)
            p.circuits[lab + suf["floor"]] = f
            p.manifest.append(_entry(lab + suf["floor"], "floor", f, of=lab))
        if lab in want_zero:
            zero[lab] = _rulers.zero_mirror(c, _rulers.measured_qubits(c), mirror_level, target)
            if "mirror" in kinds or (rulers is not None and lab in rulers.zero_mirrors_of):
                p.circuits[lab + suf["mirror"]] = zero[lab]
                p.manifest.append(_entry(lab + suf["mirror"], "zero_mirror", zero[lab], of=lab,
                                         mirror_level=mirror_level))
        if "twin" in kinds:
            t = _twin.twin(c)
            p.circuits[lab + suf["twin"]] = t
            p.manifest.append(_entry(lab + suf["twin"], "twin", t, of=lab))
    if rulers is not None:
        for s in rulers.string_mirrors:
            if s.of not in zero:
                raise ValueError(f"string mirror {s.label}: no user circuit {s.of!r}")
            sm = _rulers.string_mirror(zero[s.of], list(s.flips))
            p.circuits[s.label] = sm
            p.manifest.append(_entry(s.label, "string_mirror", sm, of=s.of, mirror_level=mirror_level,
                                     flips=list(s.flips)))
        for r in rulers.readouts:
            rc = _rulers.readout_circuit(r.n_qubits, list(r.physical), r.bits, list(r.clbit_order))
            p.circuits[r.label] = rc
            p.manifest.append(_entry(r.label, "readout", rc, physical=list(r.physical), bits=r.bits))
    labels = [e["label"] for e in p.manifest]
    if len(set(labels)) != len(labels):
        raise ValueError("two circuits of the plan have the same label")
    return p
