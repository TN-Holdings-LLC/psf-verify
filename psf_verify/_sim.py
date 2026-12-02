"""Noiseless branch simulation helpers for psf_verify.assent.

Moved from psf-os 0.3.3 psf_os/footprint.py (_active, _reduced, _simulate, MAX_QUBITS, MAX_WORK, EPS) and
psf_os/feedforward.py (walk, cz_count) (e652257). Computation unchanged; the only edit is the import of walk.
"""
from __future__ import annotations

import numpy as np

MAX_QUBITS = 14
MAX_WORK = 2 ** 20      # branches x 2^qubits held at once (after-2026-11-20: a bound, so a build never stalls on it;
                        # about 0.5 s per circuit at worst on the workplace container)
EPS = 1e-9


def walk(qc):
    """Every instruction, top level and inside blocks: (name, qubit indices of the top circuit)."""
    out = []

    def rec(c, qmap):
        for ins in c.data:
            qs = [qmap[c.find_bit(x).index] for x in ins.qubits]
            out.append((ins.operation.name, tuple(qs)))
            if ins.operation.name == "if_else":
                for b in ins.operation.blocks:
                    if b is not None:
                        rec(b, {j: qs[j] for j in range(len(qs))})
    rec(qc, {j: j for j in range(qc.num_qubits)})
    return out


def cz_count(qc):
    """The number of CZ gates of qc, inside conditional blocks too."""
    return sum(1 for n, _ in walk(qc) if n == "cz")


def _active(qc):
    return sorted({q for n, qs in walk(qc) if n not in ("barrier", "delay") for q in qs})


def _reduced(sv, k, n):
    """One-qubit reduced density matrix of qubit k from an n-qubit statevector (little-endian, as qiskit)."""
    psi = np.asarray(sv).reshape([2] * n)               # axis i is qubit n-1-i
    ax = n - 1 - k
    psi = np.moveaxis(psi, ax, 0).reshape(2, -1)
    return psi @ psi.conj().T


def _simulate(qc, stops):
    """Branches (p, statevector over the active qubits, clbits) after the whole circuit, and at each instruction
    index in `stops` (before it) the branch list then."""
    from qiskit.quantum_info import Statevector
    act = _active(qc)
    if len(act) > MAX_QUBITS:
        raise ValueError(f"{len(act)} active qubits: above {MAX_QUBITS}")
    pos = {q: i for i, q in enumerate(act)}
    n = max(len(act), 1)
    ncl = qc.num_clbits
    branches = [(1.0, Statevector.from_label("0" * n), [0] * ncl)]
    at = {}
    stops = set(stops)

    def collapse(brs, k, cb):
        new = []
        for p, sv, bits in brs:
            probs = sv.probabilities([k])
            for v in (0, 1):
                if probs[v] < 1e-15:
                    continue
                proj = np.zeros((2, 2))
                proj[v, v] = 1.0
                s2 = Statevector(sv.evolve(proj, [k]).data / np.sqrt(probs[v]))
                b2 = list(bits)
                if cb is not None:
                    b2[cb] = v
                elif v == 1:                                   # reset: flip the |1> branch back to |0>
                    s2 = s2.evolve(np.array([[0, 1], [1, 0]]), [k])
                new.append((p * probs[v], s2, b2))
        if len(new) * 2 ** n > MAX_WORK:
            raise ValueError(f"{len(new)} branches on {n} qubits: above the bound {MAX_WORK}")
        return new

    def apply(brs, circ, qmap, ins_list):
        for bi in ins_list:
            name = bi.operation.name
            if name in ("barrier", "delay"):
                continue
            qs = [qmap[circ.find_bit(q).index] for q in bi.qubits]
            if name == "measure":
                raise ValueError("a measurement inside a conditional block is not supported here")
            brs = [(p, sv.evolve(bi.operation, qs), b) for p, sv, b in brs]
        return brs

    top = {qc.find_bit(q).index: pos.get(qc.find_bit(q).index) for q in qc.qubits}
    for i, ins in enumerate(qc.data):
        if i in stops:
            at[i] = list(branches)
        op = ins.operation
        name = op.name
        if name in ("barrier", "delay"):
            continue
        if name == "measure":
            k = pos[qc.find_bit(ins.qubits[0]).index]
            branches = collapse(branches, k, qc.find_bit(ins.clbits[0]).index)
            continue
        if name == "reset":
            branches = collapse(branches, pos[qc.find_bit(ins.qubits[0]).index], None)
            continue
        if name == "if_else":
            tgt, val = op.condition
            idx = ([qc.find_bit(x).index for x in tgt] if type(tgt).__name__ == "ClassicalRegister"
                   else [qc.find_bit(tgt).index])
            new = []
            for p, sv, bits in branches:
                v = sum(bits[b] << t for t, b in enumerate(idx))
                blk = op.blocks[0] if v == int(val) else (op.blocks[1] if len(op.blocks) > 1 else None)
                if blk is not None:
                    qmap = {blk.find_bit(bq).index: top[qc.find_bit(q).index] for bq, q in zip(blk.qubits, ins.qubits)}
                    sv = apply([(p, sv, bits)], blk, qmap, blk.data)[0][1]
                new.append((p, sv, bits))
            branches = new
            continue
        qs = [pos[qc.find_bit(q).index] for q in ins.qubits]
        branches = [(p, sv.evolve(op, qs), bits) for p, sv, bits in branches]
    return branches, dict(at=at, act=act, pos=pos)
