"""The floor: the compiled circuit with every non-diagonal single-qubit gate removed.

Moved from psf-os 0.3.3 psf_os/user2d.py (NON_DIAGONAL_1Q, floor_of) (e652257). Computation unchanged.
"""
from __future__ import annotations

NON_DIAGONAL_1Q = ("sx", "sxdg", "x", "y", "h", "rx", "ry", "u", "u1", "u2", "u3")  # after compilation only sx, x occur


def floor_of(compiled):
    """The compiled circuit without its non-diagonal single-qubit gates (CZ, RZ, barriers, measurements stay)."""
    out = compiled.copy_empty_like()
    for ins in compiled.data:
        if len(ins.qubits) == 1 and ins.operation.name in NON_DIAGONAL_1Q:
            continue
        out.append(ins.operation, ins.qubits, ins.clbits)
    return out
