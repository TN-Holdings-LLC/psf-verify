# psf-verify proof of concept: sample report from a device job

**Source.** The lab notebook's record `results/ohm-ruler6-night-2026-12-01` (psf-os-lab-notebook on GitHub): a job of 175 circuits on ibm_fez, IBM job dc7a41inj2vs73do4tl0, 1000 shots, run on 2026-12-01 under a declaration written before the data. This report reads that job's raw counts again with psf-verify 0.1 alone (`psf_verify.recount.score3`, `score5`); every number below was recomputed here and equals the record's own scores (largest relative difference 0e+00).

**The circuits.** The light-cone circuits of the notebook's Ohm (transfer) problem on a chain, in three arms (A0, A1, A2) at t = 1, 3, 4 time steps, 7 to 9 pairs of strings per cell, with |0> mirrors, string mirrors and readout circuits in the same job. The exact answers were computed classically and sealed before the night.

## Headline beside essential

| cell | headline: raw W, does it read? | essential: W device / exact, excess (2 SE) | essential: ruler (de), d (t width) | essential: readout alone (e), d (t width) |
|---|---|---|---|---|
| A0_t1_L | 0.012 **READS** | 0.260 / 0.250, +0.010 (0.039) | +0.002 (0.040) AGREES | +0.006 (0.044) AGREES |
| A0_t3_L | 0.060 **READS** | 0.590 / 0.435, +0.155 (0.079) | +0.011 (0.057) AGREES | +0.132 (0.090) DIFFERS |
| A0_t4_L | 0.099 **READS** | 0.747 / 0.526, +0.221 (0.161) | +0.011 (0.089) AGREES | +0.196 (0.173) DIFFERS |
| A1_t1_L | 0.010 **READS** | 0.263 / 0.250, +0.013 (0.033) | +0.004 (0.030) AGREES | +0.010 (0.037) AGREES |
| A1_t3_L | 0.128 **READS** | 0.587 / 0.368, +0.219 (0.076) | +0.038 (0.041) AGREES | +0.196 (0.086) DIFFERS |
| A1_t4_L | 0.214 **READS** | 0.717 / 0.388, +0.329 (0.170) | +0.001 (0.088) AGREES | +0.304 (0.183) DIFFERS |
| A2_t1_L | 0.006 **READS** | 0.264 / 0.250, +0.014 (0.026) | +0.004 (0.019) AGREES | +0.011 (0.027) AGREES |
| A2_t3_L | 0.255 **READS** | 0.522 / 0.279, +0.244 (0.080) | +0.033 (0.050) AGREES | +0.220 (0.091) DIFFERS |
| A2_t4_L | 0.432 **READS** | 0.648 / 0.312, +0.336 (0.180) | -0.012 (0.045) AGREES | +0.310 (0.190) DIFFERS |

How to read it:

- Headline: 9 of 9 cells read (raw W ratio at or below 0.5).
- Words: READS when the raw W's ratio is at or below 0.5; a ruler AGREES when its d (the ruler's W minus the exact W) lies within its t width (the 97.5 % t quantile times its SE, from the cell's 7 or 9 pairs), and DIFFERS otherwise. With many cells, a few DIFFERS come from shot noise alone.
- Essential: the device's raw W sits above the exact W in every cell at t = 3 and 4 (the excess column); the ruler carried inside the job (de: the string mirrors with the readout's half put back) takes that excess down to within its width (AGREES); the readout alone (e) does not (DIFFERS at t >= 3). Read together, as the declaration's table writes it, this points to a shrink in the gates that the string mirrors carry, not to the readout alone.
- Nothing was corrected: the rulers are read beside the raw values, never used to change them.

## The |0> mirror on four qubits (t = 4)

| arm | q101 | q102 | q103 | q104 |
|---|---|---|---|---|
| A0 | 0.034 | 0.174 | 0.166 | -0.010 |
| A1 | 0.198 | 0.072 | 0.212 | -0.080 |
| A2 | 0.218 | -0.002 | 0.158 | -0.076 |

Physical qubits 101 to 104 return far less than 1 on the |0> mirror (U then U-dagger): the job itself shows where the device loses the signal, without reading any calibration number.

## Limits

- One night on one device; another night or device can differ.
- The mirrors do not see errors that cancel between U and U-dagger.
- A few DIFFERS words come from shot noise alone when there are many cells.

