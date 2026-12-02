"""psf-verify: checks made of the user's own compiled circuit, added to the same job and read back from the raw counts.

Pre-release (0.1.0.dev0). It holds the check circuits (psf_verify.build), the circuit as sent (psf_verify.assent),
and the read-back side: the recount from raw counts (psf_verify.recount), its words (psf_verify.words) and the seals
of the answers (psf_verify.seal). It never imports psf-os.
"""
__version__ = "0.1.0.dev0"
