"""Moved from psf-os 0.3.3 psf_os/mirror2d.py (mirror, cz_count; the docstring) (e652257). Computation unchanged.
Not moved: build, score, flags (they read psf-os job and device folders and psf_os.ising2d).

A sentinel made of the user's own 2D circuit: U, a barrier, then U^dagger (gate list reversed, angles negated), on
the same qubits and the same edge order, in the same job. Ideal output |0...0>, so <Z_q> = 1 for every qubit and no
classical answer is needed. Per qubit, the drop of this mirror signal below the readout floor (the theta_x = 0 control
of the same job) marks where the circuit loses its signal.

Pitfall: the level-1 pass manager cancels mutually inverse gates that meet at the join of U and U^dagger. A barrier
sits at the join, and acceptance requires exactly twice U's CZ count.

Limit, stated first: a mirror cancels some errors, coherent ones in particular (a static ZZ, as the frame flip showed
on mirror circuits). A healthy mirror does not show that the problem's answer is right; a failing mirror shows that
something on those qubits loses the signal. The flags are a check, not a correction.

The flag rule of psf-os's mirror2d (flags) is not moved: it belongs to the recount, the next part.
"""
from __future__ import annotations


def mirror(logical, measure_qubits=None):
    """U, barrier, U^dagger, then Z measurement of `measure_qubits` (physical; clbit k = k-th of them)."""
    from qiskit import QuantumCircuit
    u = logical.remove_final_measurements(inplace=False) if logical.num_clbits else logical
    qs = list(measure_qubits) if measure_qubits is not None else sorted(
        {u.find_bit(q).index for ins in u.data for q in ins.qubits})
    out = QuantumCircuit(u.num_qubits, len(qs))
    out.compose(u, inplace=True)
    out.barrier()
    out.compose(u.inverse(), inplace=True)
    for k, q in enumerate(qs):
        out.measure(q, k)
    return out


def cz_count(c):
    """The number of CZ gates of circuit c."""
    return sum(1 for i in c.data if i.operation.name == "cz")
