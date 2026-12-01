"""The rulers' check circuits: |0> mirrors of the compiled circuit, string mirrors, readout circuits.

Moved from the lab notebook (psf-os-lab-notebook 6c04abe1):
  string_mirror      gpu/ohm_ruler_night3.py, string_mirror (unchanged)
  readout_circuit    gpu/ohm_ruler_night4.py, readout_circuit (unchanged; the fifth night's build5 calls it for the
                     head pair and the tail four)
  zero_mirror        gpu/hub_build.py, _mirror_from_compiled's inner mirror (the same composition as psf-os 0.3.3
                     grid3d.mirror_of_compiled) (the compiled body, a barrier, its inverse,
                     Z readout), followed by the finishing pass that psf-os's user2d.build_batch runs on every mirror
                     (a level-1 preset pass manager, routing none, seed 0, trivial layout).
New here (not in psf-os or the notebook): target_of(circuit). psf-os builds the finishing pass's Target from the device
record (device.map_free_target: the working qubits and couplers, no error or duration). psf-verify never reads a device
record, so it takes the Target from the circuit itself: SX, X, RZ, measure and delay on the qubits the circuit touches,
CZ both ways on the couplers it uses, no error or duration. On the records tested (tests/test_records.py) the mirrors so
built are gate-identical to the ones sent; a circuit for which the two Targets would lead the pass to other gates is not
known (a guess, not measured, that none exists while the mirror uses only the user circuit's own qubits and couplers).

The rulers need more than the user circuit: a string mirror needs the string's flips (physical qubits), and a readout
circuit needs the string's bits, the physical qubits and the clbit order of the user records. These come from the
caller (in the notebook, from build.json and each record's json).
"""
from __future__ import annotations


def target_of(circuit):
    """A Qiskit Target with no error or duration: SX, X, RZ, measure and delay on the qubits `circuit` touches, CZ both
    ways on the couplers it uses."""
    from qiskit.circuit import Delay, Measure, Parameter
    from qiskit.circuit.library import CZGate, RZGate, SXGate, XGate
    from qiskit.transpiler import Target
    qs = sorted({circuit.find_bit(q).index for ins in circuit.data for q in ins.qubits})
    t = Target(num_qubits=circuit.num_qubits)
    for gate in (SXGate(), XGate()):
        t.add_instruction(gate, {(q,): None for q in qs})
    t.add_instruction(RZGate(Parameter("theta")), {(q,): None for q in qs})
    t.add_instruction(Measure(), {(q,): None for q in qs})
    t.add_instruction(Delay(Parameter("t")), {(q,): None for q in qs})
    cz = {}
    for ins in circuit.data:
        if ins.operation.name == "cz":
            a, b = (circuit.find_bit(q).index for q in ins.qubits)
            cz[(a, b)] = None
            cz[(b, a)] = None
    t.add_instruction(CZGate(), cz)
    return t


def finish(circuit, target, level=1):
    """The finishing pass psf-os runs on a mirror: a preset pass manager at `level` (1: user2d.build_batch, the 2D
    circuits and the rulers; 0, translation only: grid3d.mirror_of_compiled, the 3D lattices), the given Target,
    trivial layout, no routing, seed 0."""
    from qiskit.transpiler import generate_preset_pass_manager
    pm = generate_preset_pass_manager(level, target=target, initial_layout=list(range(circuit.num_qubits)),
                                      routing_method="none", seed_transpiler=0)
    return pm.run(circuit)


def zero_mirror(compiled, measure_qubits, level=1, target=None):
    """The |0> mirror of a compiled user circuit (its final measurements are dropped): the body, a barrier, its inverse,
    then clbit k = Z of measure_qubits[k]; finished as psf-os finishes a mirror, with target_of(compiled), at `level`
    (1 as user2d.build_batch; 0 as grid3d.mirror_of_compiled, psf-os 0.3.3 psf_os/grid3d.py (e652257)).
    `target`: a Qiskit Target to finish with in place of target_of(compiled) (home's decision of 2026-12-01: psf-os
    0.4 may pass its own); which level was used is to be written in the manifest (the next part)."""
    from qiskit import QuantumCircuit
    body = compiled.remove_final_measurements(inplace=False) if compiled.num_clbits else compiled
    phys = list(measure_qubits)
    out = QuantumCircuit(body.num_qubits, len(phys))
    out.compose(body, qubits=list(range(body.num_qubits)), inplace=True)
    out.barrier()
    out.compose(body.inverse(), qubits=list(range(body.num_qubits)), inplace=True)
    for k, q in enumerate(phys):
        out.measure(q, k)
    return finish(out, target if target is not None else target_of(compiled), level)


def measured_qubits(circuit):
    """The physical qubit measured into each clbit, in clbit order (the measure_qubits of zero_mirror)."""
    m = {circuit.find_bit(i.clbits[0]).index: circuit.find_bit(i.qubits[0]).index
         for i in circuit.data if i.operation.name == "measure"}
    return [m[k] for k in sorted(m)]


def string_mirror(c, flips):
    """The compiled |0> mirror c (body, barrier, inverse, measures) with a barrier and X on `flips` (physical qubits)
    inserted before its measurements: ideal readout = the string."""
    from qiskit import QuantumCircuit
    out = QuantumCircuit(*c.qregs, *c.cregs, name=c.name)
    meas = [ins for ins in c.data if ins.operation.name == "measure"]
    for ins in c.data:
        if ins.operation.name != "measure":
            out.append(ins)
    out.barrier()
    for q in flips:
        out.x(q)
    for ins in meas:
        out.append(ins)
    return out


def readout_circuit(n_qubits, phys, bits, clbit_order):
    """X on the physical qubits whose bit is 1, then measure clbit_order[k] into clbit k (the user records' order of
    labels, so that the job reader maps clbits to qubits as for every other record): no other gate."""
    from qiskit import QuantumCircuit
    qc = QuantumCircuit(n_qubits, len(phys))
    for q, b in zip(phys, bits):
        if b == "1":
            qc.x(q)
    qc.barrier(phys)
    for k, q in enumerate(clbit_order):
        qc.measure(q, k)
    return qc
