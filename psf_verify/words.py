"""The words of the recount: rules, reading tables and the card's words, moved unchanged.

Moved from the lab notebook (psf-os-lab-notebook 00269efa) and psf-os 0.3.3 (e652257); computation and wording
unchanged, every [OWNER] mark moved with its rule:
  LEVEL, word_ruler, word_uniform           gpu/ohm_ruler_night.py (7ef4ebef)
  T975, t975, words                          gpu/ohm_ruler_night2.py (8e65081c)
  TAU, KEEP_FRACTION, READ_TABLE_A, READ_TABLE_B, word
                                             gpu/ohm_ruler_night3.py (ab9c3349)
  TAU5, TAUS_BESIDE, READ_TABLE_C, EXPECT, READ_EXPECTED (table D), READ_DE_VS_D
                                             gpu/ohm_ruler_night5.py (12e39220; its TAU is TAU5 here)
  verdict, READ_LINE, CAVEAT                 psf-os 0.3.3 psf_os/entrance.py
The words of the floor and the mirror (the flag rule) are with the card in psf_verify/recount.py (flags).
"""
from __future__ import annotations

__all__ = ["LEVEL", "T975", "t975", "words", "word", "word_ruler", "word_uniform", "TAU", "KEEP_FRACTION", "RULERS",
           "READ_TABLE_A", "READ_TABLE_B", "TAU5", "TAUS_BESIDE", "READ_TABLE_C", "EXPECT", "READ_EXPECTED",
           "READ_DE_VS_D", "READ_LINE", "CAVEAT", "verdict"]

import math

import numpy as np

# ------------------------------------------------------------------------------- gpu/ohm_ruler_night.py (11-24)
LEVEL = 0.05


def word_ruler(d, se):                                      # [OWNER]
    """The 11-24 night's ruler word: AGREES when |d| < 2 se."""
    return "AGREES" if abs(d) < 2 * se else "DIFFERS"


def word_uniform(p, n):                                     # [OWNER]
    """The one-factor test's word: NOT READ below two positions, UNIFORM when p >= LEVEL."""
    if n < 2:
        return "NOT READ"
    return "UNIFORM" if p >= LEVEL else "NOT UNIFORM"


# ------------------------------------------------------------------------------- gpu/ohm_ruler_night2.py
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
        11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086}


def t975(dof):
    """Two-sided 95 % quantile of Student's t (table to 20 degrees of freedom, 1.96 beyond)."""
    return T975.get(dof, 1.96)


def words(d, se, K):
    """The 2 SE word and the t-quantile word (K - 1 degrees of freedom) of d against se."""
    return {"2se": "AGREES" if abs(d) < 2 * se else "DIFFERS",
            "t": "AGREES" if abs(d) < t975(K - 1) * se else "DIFFERS"}


# ------------------------------------------------------------------------------- gpu/ohm_ruler_night3.py (11-25)
TAU = 0.3            # [OWNER] candidate 1: a qubit whose mirror value is below TAU leaves the ruler's mean
KEEP_FRACTION = 0.5  # [OWNER] candidate 1: fewer than this fraction left -> NOT READ
RULERS = ("a", "b", "b_out", "c", "d", "d1")

# [OWNER] the reading tables, word for word as the draft's tables A and B (prereg/drafts-2026-11-25); each row reads on
# its own conditions only
READ_TABLE_A = {
    ("a", "AGREES"): "the circuit's total carries the window's shrink",
    ("a", "DIFFERS"): "the circuit's total does not carry the window's shrink",
    ("a", "NOT READ"): "no scatter between the pairs (rule 5)",
    ("b", "AGREES"): "the |0> mirror's mean over the circuit carries the window's shrink",
    ("b", "DIFFERS"): "the |0> mirror's mean over the circuit does not carry the window's shrink",
    ("b", "NOT READ"): "no scatter (rule 5)",
    ("b_out", "AGREES"): "the |0> mirror's mean over the circuit, its low qubits outside the window left out, carries the window's shrink",
    ("b_out", "DIFFERS"): "the |0> mirror's mean over the circuit, its low qubits outside the window left out, does not carry the window's shrink",
    ("b_out", "NOT READ"): "fewer than half of the circuit's qubits left, or no scatter (rule 5)",
    ("c", "AGREES"): "the |0> mirror's mean over the window carries the window's shrink",
    ("c", "DIFFERS"): "the |0> mirror's mean over the window does not carry the window's shrink",
    ("c", "NOT READ"): "no scatter (rule 5)",
    ("d", "AGREES"): "the string mirrors' odd part over the window carries the window's shrink",
    ("d", "DIFFERS"): "the string mirrors' odd part over the window does not carry the window's shrink",
    ("d", "NOT READ"): "no scatter (rule 5)",
}
READ_TABLE_B = {
    ("WINDOW SHRINKS LESS", "DIFFERS"): "the window keeps more of its odd part than the circuit's total: the total overstates the window's shrink",
    ("WINDOW SHRINKS LESS", "AGREES"): "the window keeps more than the total, within what ruler (a)'s word can see",
    ("WINDOW SHRINKS MORE", "DIFFERS"): "the window loses more of its odd part than the circuit's total: the total understates the window's shrink",
    ("WINDOW SHRINKS MORE", "AGREES"): "the window loses more than the total, within what ruler (a)'s word can see",
    ("NOT SEEN", "DIFFERS"): "no lean between the window and the total is seen, yet the total does not carry the window's shrink: read with the one-factor word",
    ("NOT SEEN", "AGREES"): "the window and the total shrink alike",
}


def word(d, se, K):
    """Rule 4 (t quantile, K - 1 dof) and rule 5 (SE 0: NOT READ); the 2 SE word beside."""
    if not (se > 0) or not math.isfinite(se) or not math.isfinite(d):
        return dict(t="NOT READ", **{"2se": "NOT READ"})
    tq = t975(K - 1)
    return {"t": "AGREES" if abs(d) < tq * se else "DIFFERS", "2se": "AGREES" if abs(d) < 2 * se else "DIFFERS"}


# ------------------------------------------------------------------------------- gpu/ohm_ruler_night5.py (11-27)
TAU5 = 0.3
TAUS_BESIDE = (0.2, 0.3, 0.4)

# [OWNER] reading table C (the readout rulers), word for word as the draft
READ_TABLE_C = {
    ("e", "AGREES"): "the readout's shrink on the window carries the window's shrink",
    ("e", "DIFFERS"): "the readout's shrink on the window does not carry the window's shrink",
    ("e", "NOT READ"): "no scatter (rule 5)",
    ("de", "AGREES"): "the string mirrors with the readout's half put back carry the window's shrink",
    ("de", "DIFFERS"): "the string mirrors with the readout's half put back do not carry the window's shrink",
    ("de", "NOT READ"): "no scatter (rule 5), or a mirror or readout value not positive",
    ("a_prime", "AGREES"): "the circuit's total over the kept qubits carries the window's shrink",
    ("a_prime", "DIFFERS"): "the circuit's total over the kept qubits does not carry the window's shrink",
    ("a_prime", "NOT READ"): "fewer than half of the circuit's qubits kept, or no scatter (rule 5)",
}
# the dry runs' expectation per (ruler, t), from notes/ohm_ruler5_2026-11-27/expect5.py (the fourth night's dry runs;
# tests/test_ohm_ruler_night5.py checks that this table equals that tool's output)
EXPECT = {("de", 1): "EXPECTED TO AGREE", ("de", 3): "EXPECTED TO AGREE", ("de", 4): "EXPECTED TO AGREE",
          ("a_prime", 3): "EXPECTED TO DIFFER", ("a_prime", 4): "MIXED",
          ("e", 1): "EXPECTED TO AGREE", ("e", 3): "EXPECTED TO DIFFER", ("e", 4): "EXPECTED TO DIFFER"}
# [OWNER] reading table D, the word against the dry runs' expectation, word for word as the draft
READ_EXPECTED = {
    ("EXPECTED TO AGREE", "AGREES"): "as the dry runs expect",
    ("EXPECTED TO AGREE", "DIFFERS"): "against the dry runs: the device holds a fault that none of the dry runs' illustrative noises holds",
    ("EXPECTED TO DIFFER", "AGREES"): "against the dry runs: the gates shrank the signal less than the dry runs' gate noise, or not at all",
    ("EXPECTED TO DIFFER", "DIFFERS"): "as the dry runs expect under gate noise or damping",
    ("MIXED", "AGREES"): "within what the dry runs allow",
    ("MIXED", "DIFFERS"): "within what the dry runs allow",
}
# beside, never judged: compared with (d), as the addendum asks (a reading row, not a prediction)
READ_DE_VS_D = {
    "SMALLER": "|d| of (de) below |d| of (d): the readout would explain part of (d)'s gap",
    "NOT SMALLER": "|d| of (de) not below |d| of (d): the readout does not explain (d)'s gap",
}


# ------------------------------------------------------------------------------- psf-os 0.3.3: the card's words
READ_LINE = 1 - 1 / np.sqrt(2)   # r at which a pure shrink reaches MSE = mean square / 2


def verdict(z, e):
    """READS (MSE <= mean square / 2), AGREES count (|z - e| <= 0.05), r = sum z e / sum e^2 and the split
    MSE / mean square = (1 - r)^2 + rest (notebook notes/paper9/r_thread_2026-11-13)."""
    z, e = np.asarray(z, float), np.asarray(e, float)
    mse, ms = float(np.mean((z - e) ** 2)), float(np.mean(e ** 2))
    r = float(z @ e / (e @ e)) if e @ e > 0 else None
    ratio = mse / ms if ms > 0 else None
    shrink = (1 - r) ** 2 if r is not None else None
    return dict(mse=mse, mean_square=ms, ratio=ratio, reads="READS" if ms > 0 and mse <= ms / 2 else "DOES NOT READ",
                agrees=int(np.sum(np.abs(z - e) <= 0.05)), of=len(z), r=r, shrink=shrink,
                rest=(ratio - shrink) if ratio is not None and shrink is not None else None)


CAVEAT = ("r_twin >= 0.293 says the device would read if its error on this circuit were a pure shrink; where the "
          "error also bends the pattern (Hubbard U = 4 at 6 steps: r 0.38-0.42 and did not read) it over-promises")
