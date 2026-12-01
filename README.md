# psf-verify

Checks made of the user's own compiled circuit, added to the same job and read back from the raw counts. Per job they
answer two questions: can this result be read, and how much of the signal did the device keep.

**Status: pre-release (0.1.0.dev0).** Not on PyPI. To be released together with psf-os 0.4. This first part holds the
check circuits (`psf_verify.build`: floor, mirror, Clifford twin, the rulers' |0> mirrors, string mirrors and readout
circuits) and the circuit as sent (`psf_verify.assent`: waits, parked qubits, gate summary and hash). The recount, the
words and the sealed answers come next.

What it does:
- works on the circuit **as it will be sent** (physical qubits, the device's gates, after any compiler);
- builds the check circuits that run in the same job as the user's circuits;
- (next) reads them back from the raw counts and reports them beside the result.

What it does not do:
- it never places, routes or translates the user's gates, and never reads a calibration number;
- it cannot check a job after the fact: the check circuits have to be built before the job and run in it;
- it never corrects a result with a check.

The backend has to run each circuit as sent (no pass that cancels a mirror) and return counts per circuit. Nothing in
it assumes heavy-hex; its tests are on IBM Heron records of
[psf-os-lab-notebook](https://github.com/TN-Holdings-LLC/psf-os-lab-notebook). It never imports
[psf-os](https://github.com/TN-Holdings-LLC/psf-os); psf-os 0.4 will depend on it.

## Tests

```
pip install "./psf-verify[test]"
PSF_VERIFY_NOTEBOOK=<a checkout of psf-os-lab-notebook> pytest psf-verify/tests
```

Without `PSF_VERIFY_NOTEBOOK` the tests that rebuild recorded circuits are skipped.

## Licence

AGPL-3.0-only (`LICENSE`). Contributions: see `CONTRIBUTING.md` (a draft, not in force).
