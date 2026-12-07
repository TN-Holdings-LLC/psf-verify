# psf-verify proof of concept: sample report on a simulator (12-qubit Ising quench, FakeFez)

Written 2026-12-07T01:31:31+01:00. Input `ising12_fakefez.qpy`: 1 circuit(s), 1000 shots, simulation only: Aer with fake_fez's noise model, a local copy of a device's properties; no account, no device.
psf-verify 0.1.0, Qiskit 2.6.2, Aer 0.18.4.

Every number below is raw: nothing is corrected. A headline number is always shown beside the number that says what it is made of.

**The cost of checking:** 3 circuits added for the checks (4 in the job, 4 times your 1), 3 000 shots added at 1 000 per circuit; 3.7 s by the charge formula (2.6 + 0.000269 x circuits x shots), 2.9 s without the checks.

## Circuits

### `ising12`

Measured physical qubits: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]; CZ in the circuit: 66.

| | headline | what it is made of |
|---|---|---|
| does it read? | **READS** (MSE 0.001 against half the mean square 0.003) | r = 0.948: the share of the exact pattern kept; shrink (1 - r)^2 = 0.003 and the rest 0.135 add up to MSE / mean square 0.138 (the rest is what a pure shrink does not explain) |
| agreement | 10 of 12 qubits within 0.05 of the exact <Z> | the 0.05 window is narrow where the pattern is small and wide where it is near 1: read it with r |
| mean <Z> | +0.001 against exact +0.000 | difference +0.001 (2 SE 0.018); the mean of an alternating pattern stays near 0 whatever the shrink |
| floor | mean <Z> 0.920 (exact 1) | the circuit without its non-diagonal one-qubit gates: the readout and the CZ layers' damage, without the signal's travel |
| mirror | mean <Z> 0.828 (exact 1) | U then U-dagger: flagged qubits [] (floor minus mirror above the line 0.277); blind to errors that cancel |
| Clifford twin | **READS**, r_twin 0.901 (line 0.293) | the same gates with angles rounded to pi/2, run in the same job; r_twin >= 0.293 says the device would read if its error on this circuit were a pure shrink; where the error also bends the pattern (Hubbard U = 4 at 6 steps: r 0.38-0.42 and did not read) it over-promises |

## How to read the cards

- **READS / DOES NOT READ** (with an exact answer): the result reads when its mean square error is at most half the exact pattern's mean square, the level a pure shrink reaches at r = 1 - 1/sqrt(2) = 0.293.
- **r** is the share of the exact pattern the device kept (1 = all, 0 = none), fitted over the measured qubits; **the rest** is the part of the error a pure shrink does not explain (a bent pattern, not a smaller one).
- **The Clifford twin** is your circuit with its rotation angles rounded to multiples of pi/2, run in the same job; its exact answer is computed classically, so **r_twin** says what share the device keeps on a circuit of your circuit's shape and size even when your own exact answer is unknown. Where both are known, read r beside r_twin: close values say the twin stands in well for your circuit on this device; far apart, it does not.
- **Floor and mirror**: both are 1 without noise. The floor is your circuit without its non-diagonal one-qubit gates (what the readout and the CZ layers lose); the mirror runs your circuit and then its inverse (what the gates lose over twice the circuit). No level is declared safe: they are reported, never turned into a verdict.
- **Flagged qubits**: a qubit is flagged when its floor minus its mirror exceeds the line, the median of that difference over the measured qubits plus five robust standard deviations (at least 0.05): a qubit that loses much more on the mirror than the others.
- **The twin's caveat** cites a case from the lab notebook (a Hubbard-model circuit, interaction U = 4, after 6 steps) where the twin promised more than the circuit gave: r_twin is reliable only when the device's error on the circuit is mostly a shrink.

## Limits

- The twin can be nearly the identity: it rounds every RZ angle to a multiple of pi/2, so in a circuit of small angles its exact answer can be all +1 or the starting pattern itself; then it measures how much of the starting state the device keeps, not how the signal travels.
- The mirror (U, a barrier, U-dagger) does not see errors that cancel between U and U-dagger (a fixed ZZ coupling, for example).
- psf-verify 0.1 accepts only the CZ / RZ / SX / X gate set (with measure, barrier, delay, id); its tests are on IBM Heron records only.
- A simulator's values depend on the machine and on the numpy and scipy versions in their last digits; and a simulator holds only the noise its model writes down.
- When many circuits or cells are compared, a few will differ from their exact values by more than their error bars from shot noise alone (in the lab notebook's noise-free dry runs, 5 to 7 % of 60 cells).

## The job

4 circuits: `ising12`, `ising12_floor`, `ising12_mirror`, `ising12_twin`

