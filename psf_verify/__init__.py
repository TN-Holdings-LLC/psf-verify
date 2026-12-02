"""psf-verify: checks made of the user's own compiled circuit, added to the same job and read back from the raw counts.

The entries (docs/api.md):
  psf_verify.build.checks        the check circuits (floor, |0> mirror, Clifford twin, string mirrors, readout circuits)
                                 for compiled user circuits, with their manifest
  psf_verify.recount.card        the card of one user circuit from the plan and the counts; score3 / score4 / score5,
                                 the ruler nights' scores; card_of, the card of a psf-os record
  psf_verify.seal                the answers by label and their sha256
  psf_verify.assent              the circuit as sent: waits, parked qubits, gate summary and hash
  psf_verify.words               the words, rules and reading tables
It never imports psf-os.
"""
__version__ = "0.1.0"
__all__ = ["__version__"]
