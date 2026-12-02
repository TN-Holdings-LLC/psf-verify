"""The recount: the scores of a finished job from its raw counts, moved unchanged (psf-verify, readback part).

Moved from the lab notebook (psf-os-lab-notebook 00269efa) and psf-os 0.3.3 (e652257). The calculation is copied as it
is; what changed is only where the inputs come from: the notebook's tools read build.json, the answers, the job (psf-os
job.read) and write scores3.json, scores5.json and qubits.csv; here the caller passes what was read and gets the dicts
back. No file is read or written, no argument parsed and nothing printed here.
  ARMS, H, UNIFORM_FLOOR, window, tag, ruler_a_read, chi2_sf, _z_and_shotse
                    gpu/ohm_ruler_night.py (7ef4ebef; window from gpu/ohm_window_night.py, 89a5715a)
  sentinel_overlap_of, counts_mean_se, mirror_ruler, score3
                    gpu/ohm_ruler_night3.py (ab9c3349): sentinel_overlap (the files' reading lifted out), counts_mean_se,
                    mirror_ruler, cmd_score3 (its calculation; psf-os sentinel.verdict is not called: the caller passes
                    its status)
  _z, _ruler, _direction, OR52, or5_2, score5
                    gpu/ohm_ruler_night5.py (12e39220): _z, _ruler, _direction, or5_2, cmd_score5 (its calculation)
  READOUT_STRINGS, OR42, or4_2, score4
                    gpu/ohm_ruler_night4.py (346934e9): or4_2, cmd_score4 (its calculation; its helpers are the fifth night's)
  tag_of, z_values, flags, card_of, card
                    psf-os 0.3.3: user2d._tag_of, kim.z_values, mirror2d.flags, user2d.card (its calculation; the
                    sentinel's status passed by the caller) and entrance.score's twin row; card is the entry of design
                    section 4 (a step-3 manifest and counts by label)
The words and reading tables are in psf_verify/words.py.
"""
from __future__ import annotations

__all__ = ["card", "card_of", "score3", "score4", "score5", "sentinel_overlap_of", "twin_row", "z_values", "flags"]

import math

import numpy as np

from psf_verify import words as W

# ------------------------------------------------------------------------------- gpu/ohm_ruler_night.py (11-24)
H = 20
ARMS = ("A0", "A1", "A2")
UNIFORM_FLOOR = 0.05                    # a window position takes part in the uniformity test when sum_k O_ex^2 >= this x K


def window(t):
    """The window's chain positions at depth t (positions H .. H + 2t - 2)."""
    return list(range(H, H + 2 * t - 1))


def tag(arm, t, form, name):
    """The ruler nights' item name, e.g. A0_t3_L_s00."""
    return f"{arm}_t{t}_{form}_{name}"



def ruler_a_read(t, form):
    """Ruler (a) is read where the string rule bounds |T0|: F (the whole chain) at every t, L at t >= 3. L at t = 1 has
    4 qubits, whose total can be 0: not read there."""
    return form == "F" or t >= 3



def chi2_sf(x, k):
    """Survival function of chi-square with k degrees of freedom (k >= 1)."""
    if k % 2 == 0:
        s, term = 0.0, 1.0
        for i in range(k // 2):
            if i:
                term *= (x / 2) / i
            s += term
        return math.exp(-x / 2) * s
    s = math.erfc(math.sqrt(x / 2))
    term = math.sqrt(2 * x / math.pi) * math.exp(-x / 2)
    for i in range(1, (k - 1) // 2 + 1):
        s += term
        term *= x / (2 * i + 1)
    return s



def _z_and_shotse(counts, rec_labels, labels):
    k_of = {lb: k for k, lb in enumerate(rec_labels)}
    tot = sum(counts.values())
    z = np.zeros(len(labels))
    mean_per_shot = []
    for key, c in counts.items():
        s = key.replace(" ", "")
        v = np.array([1 - 2 * int(s[-1 - k_of[lb]]) for lb in labels])
        z += c * v
        mean_per_shot.append((float(v.mean()), c))
    z /= tot
    mu = sum(m * c for m, c in mean_per_shot) / tot
    var = sum(c * (m - mu) ** 2 for m, c in mean_per_shot) / (tot - 1)
    return z, math.sqrt(var / tot)



# ------------------------------------------------------------------------------- gpu/ohm_ruler_night3.py (11-25)

def sentinel_overlap_of(man, circs):
    """The qubits the ring sentinel's circuits touch against those of every other circuit of the job, from the circuits
    as sent (every operation but barriers), as the workplace VS's tools/independent_recount.sentinel_overlap; NOT ON
    USER QUBITS when they share none. man: the job's manifest.json (dict); circs: its circuits.qpy, loaded."""
    role = {c["cell"]: c.get("role") for c in man["cells"]}
    sent, other = set(), set()
    for pb, qc in zip(man["pubs"], circs):
        act = {qc.find_bit(q).index for ins in qc.data if ins.operation.name != "barrier" for q in ins.qubits}
        (sent if role[pb["cell"]] == "sentinel" else other).update(act)
    ov = sorted(sent & other)
    return dict(sentinel_qubits=len(sent), other_qubits=len(other), overlap=len(ov), overlap_qubits=ov,
                word="NO SENTINEL" if not sent else ("NOT ON USER QUBITS" if not ov else "ON USER QUBITS"))



def counts_mean_se(counts, rec_labels, labels, weights, idx):
    """Per-label <Z>, and the shot-noise SE of the per-shot mean of weights[q] Z_q over labels[idx]."""
    k_of = {lb: k for k, lb in enumerate(rec_labels)}
    tot = sum(counts.values())
    z = np.zeros(len(labels))
    per = []
    w = np.asarray(weights, dtype=float)
    for key, c in counts.items():
        s = key.replace(" ", "")
        v = np.array([1 - 2 * int(s[-1 - k_of[lb]]) for lb in labels], dtype=float)
        z += c * v
        per.append((float((w[idx] * v[idx]).mean()) if len(idx) else 0.0, c))
    z /= tot
    mu = sum(m * c for m, c in per) / tot
    var = sum(c * (m - mu) ** 2 for m, c in per) / (tot - 1)
    return z, math.sqrt(var / tot)



def mirror_ruler(Od_w, const, w_ex, m, m_se, K):
    """W through rho = sqrt(m), d against the exact W, its SE (pairs' scatter and the mirror's shot noise)."""
    if not (m > 0):
        return dict(rho=None, d=None, se=None, words=W.word(float("nan"), 0.0, K), note="mirror mean not positive")
    rho = math.sqrt(m)
    d = (-(Od_w / rho) / 2 + const) - w_ex
    se_pairs = float(np.std(d, ddof=1) / np.sqrt(K))
    dwdm = float(np.mean(Od_w) / (4 * m ** 1.5))
    se = math.sqrt(se_pairs ** 2 + (dwdm * m_se) ** 2)
    return dict(rho=rho, mean=m, d=float(d.mean()), se=se, t_se=W.t975(K - 1) * se, words=W.word(float(d.mean()), se, K))



def score3(build, answers, read, tau=W.TAU, sentinel=None, sentinel_overlap=None):
    """scores3.json of a ruler night (gpu/ohm_ruler_night3.py cmd_score3, its calculation unchanged).

    build: the night's build.json (dict); answers: the answers by label (dict with "z"); read: {record name:
    (record, {(input, setting): counts})} of the job, as psf-os job.read returns it; tau: --tau. sentinel and
    sentinel_overlap: the beside values the notebook takes from psf-os sentinel.verdict(...)["status"] and from
    sentinel_overlap_of (both written as given; left out when None). Returns the dict the notebook writes."""
    b = build
    ans = answers["z"]
    zz, mrec = {}, {}
    for name, (rec, cc) in read.items():
        kind = rec.get("psfos_job", {}).get("kind")
        if kind not in ("user2d", "user2d_mirror", "user2d_smirror"):
            continue
        tg = tag_of(name, rec)
        labels = b["items"][tg]["given_labels"]
        counts = cc[(rec["points"][0]["input"], "z")]
        if kind == "user2d":
            zz[tg], _ = counts_mean_se(counts, rec["labels"], labels, np.ones(len(labels)), [])
        else:
            mrec[(tg, kind)] = (counts, rec["labels"], labels)
    strs = b["strings"]
    shots = b["shots"]
    tau = tau
    res = dict(device=b["device"], tau=tau, keep_fraction=W.KEEP_FRACTION, cells={}, uniform={}, direction={}, tables={},
               beside={})
    for arm in ARMS:
        for t in b["cycles"]:
            s00 = tag(arm, t, "L", "s00")
            pos = b["items"][s00]["positions"]
            win = window(t)
            wi = [i for i, p in enumerate(pos) if p in win]
            ks = sorted(n[1:] for n in strs if n.startswith("s") and tag(arm, t, "L", n) in b["items"])
            K = len(ks)
            zex = lambda tg: np.array([ans[tg][str(lb)] for lb in b["items"][tg]["given_labels"]])
            Od = np.array([(zz[tag(arm, t, "L", "s" + k)] - zz[tag(arm, t, "L", "c" + k)]) / 2 for k in ks])
            Oe = np.array([(zex(tag(arm, t, "L", "s" + k)) - zex(tag(arm, t, "L", "c" + k))) / 2 for k in ks])
            T0 = np.array([sum(1 - 2 * int(strs["s" + k][p]) for p in pos) for k in ks], dtype=float)
            const = np.array([-(sum(int(strs["s" + k][p]) for p in win) - sum(int(strs["c" + k][p]) for p in win)) / 2
                              for k in ks])
            w_ex = -Oe[:, wi].sum(axis=1) / 2 + const
            Od_w = Od[:, wi].sum(axis=1)
            w_raw = -Od_w / 2 + const
            d_raw = w_raw - w_ex
            # raw M and W as 11-23 / 11-24
            m_dev, m_ex = [], []
            for k in ks:
                for nm in ("s" + k, "c" + k):
                    tg = tag(arm, t, "L", nm)
                    m0 = sum(int(strs[nm][p]) for p in win)
                    m_dev.append(float(((1 - zz[tg][wi]) / 2).sum() - m0))
                    m_ex.append(float(((1 - zex(tg)[wi]) / 2).sum() - m0))
            m_dev, m_ex = np.array(m_dev), np.array(m_ex)
            rM = float(np.mean((m_dev - m_ex) ** 2) / np.mean(m_ex ** 2)) if np.any(m_ex) else float("nan")
            rW = float(np.mean(d_raw ** 2) / np.mean(w_ex ** 2)) if np.any(w_ex) else float("nan")
            se_raw = float(np.std(d_raw, ddof=1) / np.sqrt(K))
            cell = dict(K=K, t975=W.t975(K - 1), M_ratio=rM, M="READS" if rM <= 0.5 else "DOES NOT READ",
                        W_ratio=rW, W="READS" if rW <= 0.5 else "DOES NOT READ", W_device=float(w_raw.mean()),
                        W_exact=float(w_ex.mean()), W_excess=float(d_raw.mean()), W_excess_se=se_raw, rulers={})
            R = cell["rulers"]
            # (a) the circuit's total (t >= 3)
            rho_a = None
            if ruler_a_read(t, "L"):
                rho_a = Od.sum(axis=1) / T0
                d_a = (-(Od_w / rho_a) / 2 + const) - w_ex
                se_a = float(np.std(d_a, ddof=1) / np.sqrt(K))
                R["a"] = dict(d=float(d_a.mean()), se=se_a, t_se=W.t975(K - 1) * se_a,
                              words=W.word(float(d_a.mean()), se_a, K), rho_mean=float(rho_a.mean()))
            # the mirrors: per-qubit values and the averaging sets
            sets = {}
            if (s00, "user2d_mirror") in mrec:
                cnt, rl, lb = mrec[(s00, "user2d_mirror")]
                zm, _ = counts_mean_se(cnt, rl, lb, np.ones(len(lb)), [])
                sets["b"] = (zm, list(range(len(pos))), ("plain", cnt, rl, lb))
                sets["c"] = (zm, wi, ("plain", cnt, rl, lb))
            sig = np.array([1 - 2 * int(strs["s00"][p]) for p in pos], dtype=float)
            if (s00, "user2d_smirror") in mrec:
                cs, rls, lbs = mrec[(s00, "user2d_smirror")]
                zs, _ = counts_mean_se(cs, rls, lbs, sig, [])
                sets["d1"] = (zs * sig, wi, ("s", cs, rls, lbs))
                c00 = tag(arm, t, "L", "c00")
                if (c00, "user2d_smirror") in mrec:
                    cc_, rlc, lbc = mrec[(c00, "user2d_smirror")]
                    zc, _ = counts_mean_se(cc_, rlc, lbc, sig, [])
                    sets["d"] = ((zs - zc) / 2 * sig, wi, ("sc", (cs, rls, lbs), (cc_, rlc, lbc)))
            for r, (val, idx, src) in sets.items():
                variants = [("", list(idx)), ("_tau", [i for i in idx if val[i] >= tau])]
                if r == "b":                                  # candidate 1, home's form: outside the window only
                    variants.append(("_out", [i for i in idx if i in wi or val[i] >= tau]))
                for variant, use in variants:
                    key = r + variant
                    if variant and len(use) < W.KEEP_FRACTION * len(idx):
                        R[key] = dict(words=dict(t="NOT READ", **{"2se": "NOT READ"}), kept=len(use), of=len(idx),
                                      left_out=[pos[i] for i in idx if i not in use], note="too few qubits left")
                        continue
                    m = float(np.mean(val[use]))
                    if src[0] == "plain":
                        _, se = counts_mean_se(src[1], src[2], src[3], np.ones(len(pos)), use)
                    elif src[0] == "s":
                        _, se = counts_mean_se(src[1], src[2], src[3], sig, use)
                    else:
                        _, se_s = counts_mean_se(*src[1], sig, use)
                        _, se_c = counts_mean_se(*src[2], sig, use)
                        se = math.sqrt(se_s ** 2 + se_c ** 2) / 2
                    R[key] = mirror_ruler(Od_w, const, w_ex, m, se, K)
                    if variant:
                        R[key].update(kept=len(use), of=len(idx), left_out=[pos[i] for i in idx if i not in use])
            res["cells"][f"{arm}_t{t}_L"] = cell
            if t >= 3:
                # the one-factor test (as 11-24; shot-noise SEs) and the direction (candidate 3)
                use = [i for i in wi if np.sum(Oe[:, i] ** 2) >= UNIFORM_FLOOR * K]
                VarZ = np.array([[(1 - zz[tag(arm, t, "L", p + k)] ** 2) / shots for p in "sc"] for k in ks])
                r_pos, se_pos = [], []
                for i in use:
                    den = float(np.sum(Oe[:, i] ** 2))
                    r_pos.append(float(np.sum(Od[:, i] * Oe[:, i]) / den))
                    var_o = (VarZ[:, 0, i] + VarZ[:, 1, i]) / 4
                    se_pos.append(math.sqrt(float(np.sum(Oe[:, i] ** 2 * var_o))) / den)
                r_pos, se_pos = np.array(r_pos), np.array(se_pos)
                if len(use) < 2 or np.any(se_pos <= 0):
                    u = dict(word="NOT READ", positions=[pos[i] for i in use], r=r_pos.tolist(), se=se_pos.tolist())
                else:
                    wts = 1 / se_pos ** 2
                    pool = float(np.sum(wts * r_pos) / np.sum(wts))
                    chi2 = float(np.sum(((r_pos - pool) / se_pos) ** 2))
                    p = chi2_sf(chi2, len(use) - 1)
                    u = dict(word="UNIFORM" if p >= W.LEVEL else "NOT UNIFORM", positions=[pos[i] for i in use],
                             r=r_pos.tolist(), se=se_pos.tolist(), r_pool=pool, chi2=chi2, dof=len(use) - 1, p=p)
                    # beside: where the window departs from one factor (each position's r beyond 2 shot-noise SE of
                    # the pooled r; the SE is shot noise, not the pairs' scatter, so rule 4 does not apply)
                    u["outlying_positions"] = [dict(position=pos[i], r=float(r), se=float(e))
                                               for i, r, e in zip(use, r_pos, se_pos) if abs(r - pool) > 2 * e]
                res["uniform"][f"{arm}_t{t}_L"] = u
                if rho_a is not None and use:
                    r_k = np.sum(Od[:, use] * Oe[:, use], axis=1) / np.sum(Oe[:, use] ** 2, axis=1)
                    dl = r_k - rho_a
                    se_dl = float(np.std(dl, ddof=1) / np.sqrt(K))
                    tq = W.t975(K - 1)
                    if not (se_dl > 0):
                        wd = "NOT READ"
                    elif dl.mean() > tq * se_dl:
                        wd = "WINDOW SHRINKS LESS"
                    elif dl.mean() < -tq * se_dl:
                        wd = "WINDOW SHRINKS MORE"
                    else:
                        wd = "NOT SEEN"
                    res["direction"][f"{arm}_t{t}_L"] = dict(r_minus_rho_a=float(dl.mean()), se=se_dl, t_se=tq * se_dl,
                                                             word=wd, ruler_a=R["a"]["words"]["t"])
                    tb = W.READ_TABLE_B.get((wd, R["a"]["words"]["t"]), "not read (rule 5)")
                else:
                    tb = None
                ta = {r: W.READ_TABLE_A[(r, R[r]["words"]["t"])] for r in ("a", "b", "b_out", "c", "d") if r in R}
                res["tables"][f"{arm}_t{t}_L"] = dict(A=ta, B=tb)
    # beside, never judged: the order of W and the ruled W at t >= 3 (A0 > A1 > A2); W(t) / W(1) raw and exact; the
    # sentinel and its overlap with the user's qubits
    for t in b["cycles"]:
        if t < 3:
            continue
        cs = [res["cells"][f"{arm}_t{t}_L"] for arm in ARMS]
        order = {"W_device": [c["W_device"] for c in cs], "W_exact": [c["W_exact"] for c in cs]}
        for r in ("a", "b", "b_out", "c", "d"):
            if all(c["rulers"].get(r, {}).get("d") is not None for c in cs):
                order[f"W_{r}"] = [c["W_exact"] + c["rulers"][r]["d"] for c in cs]
        res["beside"][f"order_t{t}"] = {k: ("yes" if v[0] > v[1] > v[2] else "no") for k, v in order.items()}
    t1 = min(b["cycles"])
    for arm in ARMS:
        c1 = res["cells"][f"{arm}_t{t1}_L"]
        for t in b["cycles"]:
            if t != t1:
                ct = res["cells"][f"{arm}_t{t}_L"]
                res["beside"][f"{arm}_W{t}_over_W{t1}"] = dict(raw=ct["W_device"] / c1["W_device"],
                                                               exact=ct["W_exact"] / c1["W_exact"])
    if sentinel is not None:
        res["beside"]["sentinel"] = sentinel
    if sentinel_overlap is not None:
        res["beside"]["sentinel_overlap"] = sentinel_overlap
    return res


# ------------------------------------------------------------------------------- gpu/ohm_ruler_night5.py (11-27)
# (record name, string, place): the head pair sorts before every other record, the tail ones after every p2d_ record
READOUT = (("a_readout_s00_head", "s00", "head"), ("a_readout_c00_head", "c00", "head"),
           ("z_readout_c00_tail", "c00", "tail"), ("z_readout_c01_tail", "c01", "tail"),
           ("z_readout_s00_tail", "s00", "tail"), ("z_readout_s01_tail", "s01", "tail"))
OR52 = dict(device="ibm_fez", drow=4, physical=(101, 102, 103, 104), t=4)     # owner 2026-11-26


def _z(counts, rec_labels, labels, weights, idx):
    return counts_mean_se(counts, rec_labels, labels, weights, idx)



def _ruler(w_k, w_ex, K, extra_var=0.0):
    d = w_k - w_ex
    se = math.sqrt(float(np.std(d, ddof=1) / np.sqrt(K)) ** 2 + extra_var)
    return dict(d=float(d.mean()), se=se, t_se=W.t975(K - 1) * se, words=W.word(float(d.mean()), se, K))



def score5(build, answers, read, job_manifest, tau=W.TAU5, scores3=None):
    """scores5.json and qubits.csv's rows of a ruler night with readout circuits (gpu/ohm_ruler_night5.py cmd_score5,
    its calculation unchanged). build, answers, read: as score3; job_manifest: the job's manifest.json (dict; its
    device record gives the calibration time); scores3: score3's dict for the same night (computed when None).
    Returns (scores5 dict, qubits rows: a list of dicts, one per (arm, t, position), in qubits.csv's column order)."""
    s3 = scores3 if scores3 is not None else score3(build, answers, read, tau)
    b = build
    ans = answers["z"]
    strs, shots = b["strings"], b["shots"]
    man = job_manifest
    zz, mrec, rrec = {}, {}, {}
    for name, (rec, cc) in read.items():
        kind = rec.get("psfos_job", {}).get("kind")
        if kind not in ("user2d", "user2d_mirror", "user2d_smirror", "user2d_readout"):
            continue
        counts = cc[(rec["points"][0]["input"], "z")]
        if kind == "user2d_readout":
            rrec[(rec["string"], rec["place"])] = (counts, rec["labels"])
            continue
        if kind not in ("user2d", "user2d_mirror", "user2d_smirror"):
            continue
        tg = tag_of(name, rec)
        labels = b["items"][tg]["given_labels"]
        if kind == "user2d":
            zz[tg], _ = _z(counts, rec["labels"], labels, np.ones(len(labels)), [])
        else:
            mrec[(tg, kind)] = (counts, rec["labels"], labels)
    # the readout: e_q per chain position of the t = 4 cone (labels are the physical qubits, in position order)
    rpos = b["readout"]["positions"]
    ro_labels = b["readout"]["physical"]

    def odd(sn, cn, place):
        sig = np.array([1 - 2 * int(strs[sn][p]) for p in rpos], dtype=float)
        zs, _ = _z(rrec[(sn, place)][0], rrec[(sn, place)][1], ro_labels, sig, [])
        zc, _ = _z(rrec[(cn, place)][0], rrec[(cn, place)][1], ro_labels, sig, [])
        return (zs - zc) / 2 * sig, ((1 - zs ** 2) + (1 - zc ** 2)) / shots / 4
    e_h, v_h = odd("s00", "c00", "head")
    e_t, v_t = odd("s00", "c00", "tail")
    e_n, _ = odd("s01", "c01", "tail")
    e_of = {p: float((e_h[i] + e_t[i]) / 2) for i, p in enumerate(rpos)}
    var_e = {p: float((v_h[i] + v_t[i]) / 4) for i, p in enumerate(rpos)}
    eh_of = {p: float(e_h[i]) for i, p in enumerate(rpos)}
    et_of = {p: float(e_t[i]) for i, p in enumerate(rpos)}
    dev_rec = man.get("device", {})
    calib = (dev_rec.get("source") or {}).get("calibration_time", "") if isinstance(dev_rec.get("source"), dict) else ""
    drow = b["copy_of_F"]["drow"]
    res = dict(device=b["device"], calibration_time=calib, copy_drow=drow, tau=tau, cells={}, direction={},
               tau_beside={}, readout_beside={}, tables={}, or5_2=None)
    rows = []
    mirror_by = {}
    for arm in ARMS:
        for t in b["cycles"]:
            key = f"{arm}_t{t}_L"
            s00 = tag(arm, t, "L", "s00")
            pos = b["items"][s00]["positions"]
            phys = b["items"][s00]["physical"]
            win = window(t)
            wi = [i for i, p in enumerate(pos) if p in win]
            ks = sorted(n[1:] for n in strs if n.startswith("s") and tag(arm, t, "L", n) in b["items"])
            K = len(ks)
            zex = lambda tg: np.array([ans[tg][str(lb)] for lb in b["items"][tg]["given_labels"]])
            Od = np.array([(zz[tag(arm, t, "L", "s" + k)] - zz[tag(arm, t, "L", "c" + k)]) / 2 for k in ks])
            Oe = np.array([(zex(tag(arm, t, "L", "s" + k)) - zex(tag(arm, t, "L", "c" + k))) / 2 for k in ks])
            T0 = np.array([sum(1 - 2 * int(strs["s" + k][p]) for p in pos) for k in ks], dtype=float)
            const = np.array([-(sum(int(strs["s" + k][p]) for p in win) - sum(int(strs["c" + k][p]) for p in win)) / 2
                              for k in ks])
            w_ex = -Oe[:, wi].sum(axis=1) / 2 + const
            Od_w = Od[:, wi].sum(axis=1)
            cell = dict(K=K)
            # the |0> mirror per qubit, the string mirrors' m_q per qubit
            cnt, rl, lb = mrec[(s00, "user2d_mirror")]
            zm, _ = _z(cnt, rl, lb, np.ones(len(lb)), [])
            mirror_by[key] = dict(zip(phys, zm.tolist()))
            sig = np.array([1 - 2 * int(strs["s00"][p]) for p in pos], dtype=float)
            cs, rls, lbs = mrec[(s00, "user2d_smirror")]
            cc_, rlc, lbc = mrec[(tag(arm, t, "L", "c00"), "user2d_smirror")]
            zsm, _ = _z(cs, rls, lbs, sig, [])
            zcm, _ = _z(cc_, rlc, lbc, sig, [])
            m = (zsm - zcm) / 2 * sig
            var_m = ((1 - zsm ** 2) + (1 - zcm ** 2)) / shots / 4
            e = np.array([e_of.get(p, float("nan")) for p in pos])
            ve = np.array([var_e.get(p, float("nan")) for p in pos])
            # (e): the readout on the window, once (no square root)
            ew = float(np.mean(e[wi]))
            if ew > 0:
                w_e = -(Od_w / ew) / 2 + const
                dwde = float(np.mean(Od_w) / (2 * ew ** 2))
                cell["e"] = dict(rho=ew, **_ruler(w_e, w_ex, K, (dwde ** 2) * float(np.sum(ve[wi])) / len(wi) ** 2))
            else:
                cell["e"] = dict(words=W.word(float("nan"), 0.0, K), note="readout mean not positive")
            # (de): per window qubit sqrt(m_q e_q)
            me = m[wi] * e[wi]
            if np.all(me > 0):
                rq = np.sqrt(me)
                w_de = -(Od[:, wi] / rq).sum(axis=1) / 2 + const
                O_mean = Od[:, wi].mean(axis=0)
                gm = O_mean * e[wi] / (4 * rq ** 3)
                ge = O_mean * m[wi] / (4 * rq ** 3)
                xv = float(np.sum(gm ** 2 * var_m[wi]) + np.sum(ge ** 2 * ve[wi]))
                cell["de"] = dict(rho_q=rq.tolist(), **_ruler(w_de, w_ex, K, xv))
            else:
                cell["de"] = dict(words=W.word(float("nan"), 0.0, K), note="m_q e_q not positive on the window")
            # (a') at each tau (0.3 judged, the others beside), with its direction
            if ruler_a_read(t, "L"):
                rho_a = Od.sum(axis=1) / T0
                use = [i for i in wi if np.sum(Oe[:, i] ** 2) >= UNIFORM_FLOOR * K]
                r_k = np.sum(Od[:, use] * Oe[:, use], axis=1) / np.sum(Oe[:, use] ** 2, axis=1)
                for tau_ in sorted(set(W.TAUS_BESIDE) | {tau}):
                    keep = [i for i in range(len(pos)) if i in wi or zm[i] >= tau_]
                    out = dict(kept=len(keep), of=len(pos), left_out=[pos[i] for i in range(len(pos)) if i not in keep])
                    if len(keep) < W.KEEP_FRACTION * len(pos) or np.any(Oe[:, keep].sum(axis=1) == 0):
                        out.update(words=dict(t="NOT READ", **{"2se": "NOT READ"}))
                    else:
                        rho_ap = Od[:, keep].sum(axis=1) / Oe[:, keep].sum(axis=1)
                        out.update(rho_mean=float(rho_ap.mean()), **_ruler(-(Od_w / rho_ap) / 2 + const, w_ex, K))
                        dl = r_k - rho_ap
                        out["direction"] = _direction(dl, K)
                    # (b') at this tau, from the |0> mirror over the kept qubits
                    mb = float(np.mean(zm[keep]))
                    _, se_b = _z(cnt, rl, lb, np.ones(len(lb)), keep)
                    out["b_prime"] = mirror_ruler(Od_w, const, w_ex, mb, se_b, K) if mb > 0 else None
                    if tau_ == tau:
                        cell["a_prime"] = {k: v for k, v in out.items() if k != "b_prime"}
                        res["direction"][key] = dict(judged_a_prime=out.get("direction"),
                                                     beside_a=_direction(r_k - rho_a, K))
                    res["tau_beside"].setdefault(key, {})[str(tau_)] = dict(
                        a_prime=out.get("words"), b_prime=(out["b_prime"] or {}).get("words"),
                        left_out=out["left_out"])
            # (de) against (d): beside reading row
            d3 = s3["cells"][key]["rulers"].get("d", {})
            if cell["de"].get("d") is not None and d3.get("d") is not None:
                cell["de_vs_d"] = "SMALLER" if abs(cell["de"]["d"]) < abs(d3["d"]) else "NOT SMALLER"
            # r per position (outside the window too) for qubits.csv
            uni = s3["uniform"].get(key, {})
            pool = uni.get("r_pool")
            VarZ = np.array([[(1 - zz[tag(arm, t, "L", pp + k)] ** 2) / shots for pp in "sc"] for k in ks])
            for i, p in enumerate(pos):
                den = float(np.sum(Oe[:, i] ** 2))
                rq_, se_ = (float("nan"), float("nan"))
                if den >= UNIFORM_FLOOR * K:
                    rq_ = float(np.sum(Od[:, i] * Oe[:, i]) / den)
                    se_ = math.sqrt(float(np.sum(Oe[:, i] ** 2 * (VarZ[:, 0, i] + VarZ[:, 1, i]) / 4))) / den
                # R LOW: r_q below the window's pooled r by more than 2 shot-noise SE (the lower side only; score3's
                # outlying positions, two-sided, stay in scores3.json)
                r_low = (pool is not None and math.isfinite(rq_) and se_ > 0 and rq_ - pool < -2 * se_)
                # R HIGH: the upper side, the same test (owner, 2026-11-26)
                r_high = (pool is not None and math.isfinite(rq_) and se_ > 0 and rq_ - pool > 2 * se_)
                rows.append(dict(device=b["device"], calibration_time=calib, copy_drow=drow, arm=arm, t=t,
                                 position=p, physical=phys[i], in_window=p in win, mirror_z=round(float(zm[i]), 3),
                                 m_q=round(float(m[i]), 3), r_q="" if not math.isfinite(rq_) else round(rq_, 3),
                                 e_q="" if p not in e_of else round(e_of[p], 3),
                                 e_head="" if p not in eh_of else round(eh_of[p], 3),
                                 e_tail="" if p not in et_of else round(et_of[p], 3),
                                 r_over_e=("" if not (math.isfinite(rq_) and p in e_of and e_of[p] > 0)
                                           else round(rq_ / e_of[p], 3)),
                                 left_out_at_tau=(p not in win and zm[i] < tau),
                                 MIRROR_LOW=bool(zm[i] < tau), R_LOW=bool(r_low), R_HIGH=bool(r_high)))
            res["cells"][key] = cell
            for r in ("e", "de", "a_prime"):
                w = cell.get(r, {}).get("words", {}).get("t")
                if (r, t) in W.EXPECT and w in ("AGREES", "DIFFERS"):
                    cell[r]["expected"] = W.EXPECT[(r, t)]
                    cell[r]["against_expectation"] = W.READ_EXPECTED[(W.EXPECT[(r, t)], w)]
            if t >= 3:
                res["tables"][key] = {r: W.READ_TABLE_C[(r, cell[r]["words"]["t"])] for r in ("e", "de", "a_prime")
                                      if r in cell}
    res["readout_beside"] = {str(p): dict(e_head=float(e_h[i]), e_tail=float(e_t[i]),
                                          tail_minus_head=float(e_t[i] - e_h[i]),
                                          tail_minus_head_se=float(math.sqrt(v_h[i] + v_t[i])),
                                          e_s01c01_tail=float(e_n[i]), s01_minus_s00_tail=float(e_n[i] - e_t[i]))
                             for i, p in enumerate(rpos)}
    res["or5_2"] = or5_2(b, mirror_by)
    return res, rows


def _direction(dl, K):
    se = float(np.std(dl, ddof=1) / np.sqrt(K))
    tq = W.t975(K - 1)
    mu = float(dl.mean())
    word = ("NOT READ" if not se > 0 else "WINDOW SHRINKS LESS" if mu > tq * se else
            "WINDOW SHRINKS MORE" if mu < -tq * se else "NOT SEEN")
    return dict(r_minus_rho=mu, se=se, t_se=tq * se, word=word)



def or5_2(b, mirror_by):
    """OR5-2 (the owner's decision of 2026-11-26): on ibm_fez at copy drow 4, physical 101, 102, 103 and 104 sit below
    tau 0.3 on the t = 4 |0> mirror in all three arms. Another device or copy, or a qubit not on the t = 4 cone:
    NOT READ."""
    if b["device"] != OR52["device"] or b["copy_of_F"]["drow"] != OR52["drow"] or OR52["t"] not in b["cycles"]:
        return dict(word="NOT READ", why="another device or copy")
    vals = {}
    for arm in ARMS:
        mz = mirror_by[f"{arm}_t{OR52['t']}_L"]
        if any(q not in mz for q in OR52["physical"]):
            return dict(word="NOT READ", why="a qubit not on the t = 4 cone")
        vals[arm] = {str(q): mz[q] for q in OR52["physical"]}
    held = all(v < W.TAU5 for a_ in vals.values() for v in a_.values())
    return dict(word="HELD" if held else "NOT HELD", mirror_z=vals)



# ------------------------------------------------------------------------------- gpu/ohm_ruler_night4.py (11-26)
# Its _z, _ruler, _direction, TAU, TAUS_BESIDE, READ_TABLE_C and READ_DE_VS_D are the fifth night's, character for
# character (the fifth night's file was made from this one), so score4 calls those.
READOUT_STRINGS = ("s00", "c00", "s01", "c01")
OR42 = dict(device="ibm_fez", drow=4, physical=(104, 102), t=4)     # owner 2026-11-25


def score4(build, answers, read, job_manifest, tau=W.TAU5, scores3=None):
    """scores4.json and qubits.csv's rows of the fourth night's form (four readout circuits, one pair of pairs; the
    11-26 night), gpu/ohm_ruler_night4.py cmd_score4, its calculation unchanged. Inputs as score5. Returns (scores4
    dict, qubits rows)."""
    s3 = scores3 if scores3 is not None else score3(build, answers, read, tau)
    b = build
    ans = answers["z"]
    strs, shots = b["strings"], b["shots"]
    man = job_manifest
    zz, mrec, rrec = {}, {}, {}
    for name, (rec, cc) in read.items():
        kind = rec.get("psfos_job", {}).get("kind")
        if kind not in ("user2d", "user2d_mirror", "user2d_smirror", "user2d_readout"):
            continue
        counts = cc[(rec["points"][0]["input"], "z")]
        if kind == "user2d_readout":
            rrec[rec["string"]] = (counts, rec["labels"], b["readout"]["positions"])
            continue
        if kind not in ("user2d", "user2d_mirror", "user2d_smirror"):
            continue
        tg = tag_of(name, rec)
        labels = b["items"][tg]["given_labels"]
        if kind == "user2d":
            zz[tg], _ = _z(counts, rec["labels"], labels, np.ones(len(labels)), [])
        else:
            mrec[(tg, kind)] = (counts, rec["labels"], labels)
    # the readout: e_q per chain position of the t = 4 cone (labels are the physical qubits, in position order)
    rpos = b["readout"]["positions"]
    ro_labels = b["readout"]["physical"]
    e_of, e2_of, var_e = {}, {}, {}
    for pair, (sn, cn) in enumerate((("s00", "c00"), ("s01", "c01"))):
        sig = np.array([1 - 2 * int(strs[sn][p]) for p in rpos], dtype=float)
        zs, _ = _z(rrec[sn][0], rrec[sn][1], ro_labels, sig, [])
        zc, _ = _z(rrec[cn][0], rrec[cn][1], ro_labels, sig, [])
        e = (zs - zc) / 2 * sig
        for i, p in enumerate(rpos):
            (e_of if pair == 0 else e2_of)[p] = float(e[i])
            if pair == 0:
                var_e[p] = float(((1 - zs[i] ** 2) + (1 - zc[i] ** 2)) / shots / 4)
    dev_rec = man.get("device", {})
    calib = (dev_rec.get("source") or {}).get("calibration_time", "") if isinstance(dev_rec.get("source"), dict) else ""
    drow = b["copy_of_F"]["drow"]
    res = dict(device=b["device"], calibration_time=calib, copy_drow=drow, tau=tau, cells={}, direction={},
               tau_beside={}, readout_pairs={}, tables={}, or4_2=None)
    rows = []
    mirror_by = {}
    for arm in ARMS:
        for t in b["cycles"]:
            key = f"{arm}_t{t}_L"
            s00 = tag(arm, t, "L", "s00")
            pos = b["items"][s00]["positions"]
            phys = b["items"][s00]["physical"]
            win = window(t)
            wi = [i for i, p in enumerate(pos) if p in win]
            ks = sorted(n[1:] for n in strs if n.startswith("s") and tag(arm, t, "L", n) in b["items"])
            K = len(ks)
            zex = lambda tg: np.array([ans[tg][str(lb)] for lb in b["items"][tg]["given_labels"]])
            Od = np.array([(zz[tag(arm, t, "L", "s" + k)] - zz[tag(arm, t, "L", "c" + k)]) / 2 for k in ks])
            Oe = np.array([(zex(tag(arm, t, "L", "s" + k)) - zex(tag(arm, t, "L", "c" + k))) / 2 for k in ks])
            T0 = np.array([sum(1 - 2 * int(strs["s" + k][p]) for p in pos) for k in ks], dtype=float)
            const = np.array([-(sum(int(strs["s" + k][p]) for p in win) - sum(int(strs["c" + k][p]) for p in win)) / 2
                              for k in ks])
            w_ex = -Oe[:, wi].sum(axis=1) / 2 + const
            Od_w = Od[:, wi].sum(axis=1)
            cell = dict(K=K)
            # the |0> mirror per qubit, the string mirrors' m_q per qubit
            cnt, rl, lb = mrec[(s00, "user2d_mirror")]
            zm, _ = _z(cnt, rl, lb, np.ones(len(lb)), [])
            mirror_by[key] = dict(zip(phys, zm.tolist()))
            sig = np.array([1 - 2 * int(strs["s00"][p]) for p in pos], dtype=float)
            cs, rls, lbs = mrec[(s00, "user2d_smirror")]
            cc_, rlc, lbc = mrec[(tag(arm, t, "L", "c00"), "user2d_smirror")]
            zsm, _ = _z(cs, rls, lbs, sig, [])
            zcm, _ = _z(cc_, rlc, lbc, sig, [])
            m = (zsm - zcm) / 2 * sig
            var_m = ((1 - zsm ** 2) + (1 - zcm ** 2)) / shots / 4
            e = np.array([e_of.get(p, float("nan")) for p in pos])
            ve = np.array([var_e.get(p, float("nan")) for p in pos])
            # (e): the readout on the window, once (no square root)
            ew = float(np.mean(e[wi]))
            if ew > 0:
                w_e = -(Od_w / ew) / 2 + const
                dwde = float(np.mean(Od_w) / (2 * ew ** 2))
                cell["e"] = dict(rho=ew, **_ruler(w_e, w_ex, K, (dwde ** 2) * float(np.sum(ve[wi])) / len(wi) ** 2))
            else:
                cell["e"] = dict(words=W.word(float("nan"), 0.0, K), note="readout mean not positive")
            # (de): per window qubit sqrt(m_q e_q)
            me = m[wi] * e[wi]
            if np.all(me > 0):
                rq = np.sqrt(me)
                w_de = -(Od[:, wi] / rq).sum(axis=1) / 2 + const
                O_mean = Od[:, wi].mean(axis=0)
                gm = O_mean * e[wi] / (4 * rq ** 3)
                ge = O_mean * m[wi] / (4 * rq ** 3)
                xv = float(np.sum(gm ** 2 * var_m[wi]) + np.sum(ge ** 2 * ve[wi]))
                cell["de"] = dict(rho_q=rq.tolist(), **_ruler(w_de, w_ex, K, xv))
            else:
                cell["de"] = dict(words=W.word(float("nan"), 0.0, K), note="m_q e_q not positive on the window")
            # (a') at each tau (0.3 judged, the others beside), with its direction
            if ruler_a_read(t, "L"):
                rho_a = Od.sum(axis=1) / T0
                use = [i for i in wi if np.sum(Oe[:, i] ** 2) >= UNIFORM_FLOOR * K]
                r_k = np.sum(Od[:, use] * Oe[:, use], axis=1) / np.sum(Oe[:, use] ** 2, axis=1)
                for tau_ in sorted(set(W.TAUS_BESIDE) | {tau}):
                    keep = [i for i in range(len(pos)) if i in wi or zm[i] >= tau_]
                    out = dict(kept=len(keep), of=len(pos), left_out=[pos[i] for i in range(len(pos)) if i not in keep])
                    if len(keep) < W.KEEP_FRACTION * len(pos) or np.any(Oe[:, keep].sum(axis=1) == 0):
                        out.update(words=dict(t="NOT READ", **{"2se": "NOT READ"}))
                    else:
                        rho_ap = Od[:, keep].sum(axis=1) / Oe[:, keep].sum(axis=1)
                        out.update(rho_mean=float(rho_ap.mean()), **_ruler(-(Od_w / rho_ap) / 2 + const, w_ex, K))
                        dl = r_k - rho_ap
                        out["direction"] = _direction(dl, K)
                    # (b') at this tau, from the |0> mirror over the kept qubits
                    mb = float(np.mean(zm[keep]))
                    _, se_b = _z(cnt, rl, lb, np.ones(len(lb)), keep)
                    out["b_prime"] = mirror_ruler(Od_w, const, w_ex, mb, se_b, K) if mb > 0 else None
                    if tau_ == tau:
                        cell["a_prime"] = {k: v for k, v in out.items() if k != "b_prime"}
                        res["direction"][key] = dict(judged_a_prime=out.get("direction"),
                                                     beside_a=_direction(r_k - rho_a, K))
                    res["tau_beside"].setdefault(key, {})[str(tau_)] = dict(
                        a_prime=out.get("words"), b_prime=(out["b_prime"] or {}).get("words"),
                        left_out=out["left_out"])
            # (de) against (d): beside reading row
            d3 = s3["cells"][key]["rulers"].get("d", {})
            if cell["de"].get("d") is not None and d3.get("d") is not None:
                cell["de_vs_d"] = "SMALLER" if abs(cell["de"]["d"]) < abs(d3["d"]) else "NOT SMALLER"
            # r per position (outside the window too) for qubits.csv
            uni = s3["uniform"].get(key, {})
            pool = uni.get("r_pool")
            VarZ = np.array([[(1 - zz[tag(arm, t, "L", pp + k)] ** 2) / shots for pp in "sc"] for k in ks])
            for i, p in enumerate(pos):
                den = float(np.sum(Oe[:, i] ** 2))
                rq_, se_ = (float("nan"), float("nan"))
                if den >= UNIFORM_FLOOR * K:
                    rq_ = float(np.sum(Od[:, i] * Oe[:, i]) / den)
                    se_ = math.sqrt(float(np.sum(Oe[:, i] ** 2 * (VarZ[:, 0, i] + VarZ[:, 1, i]) / 4))) / den
                # R LOW: r_q below the window's pooled r by more than 2 shot-noise SE (the lower side only; score3's
                # outlying positions, two-sided, stay in scores3.json)
                r_low = (pool is not None and math.isfinite(rq_) and se_ > 0 and rq_ - pool < -2 * se_)
                # R HIGH: the upper side, the same test (owner, 2026-11-26)
                r_high = (pool is not None and math.isfinite(rq_) and se_ > 0 and rq_ - pool > 2 * se_)
                rows.append(dict(device=b["device"], calibration_time=calib, copy_drow=drow, arm=arm, t=t,
                                 position=p, physical=phys[i], in_window=p in win, mirror_z=round(float(zm[i]), 3),
                                 m_q=round(float(m[i]), 3), r_q="" if not math.isfinite(rq_) else round(rq_, 3),
                                 e_q="" if p not in e_of else round(e_of[p], 3),
                                 left_out_at_tau=(p not in win and zm[i] < tau),
                                 MIRROR_LOW=bool(zm[i] < tau), R_LOW=bool(r_low), R_HIGH=bool(r_high)))
            res["cells"][key] = cell
            if t >= 3:
                res["tables"][key] = {r: W.READ_TABLE_C[(r, cell[r]["words"]["t"])] for r in ("e", "de", "a_prime")
                                      if r in cell}
    res["readout_pairs"] = {str(p): dict(e_s00c00=e_of[p], e_s01c01=e2_of[p], difference=e2_of[p] - e_of[p])
                            for p in rpos}
    res["or4_2"] = or4_2(b, mirror_by)
    return res, rows



def or4_2(b, mirror_by):
    """OR4-2 (declared on the owner's decision): on ibm_fez at copy drow 4, physical 104 and 102 sit below tau 0.3 on
    the t = 4 |0> mirror in all three arms. Another device or copy, or a qubit not on the t = 4 cone: NOT READ."""
    if b["device"] != OR42["device"] or b["copy_of_F"]["drow"] != OR42["drow"] or OR42["t"] not in b["cycles"]:
        return dict(word="NOT READ", why="another device or copy")
    vals = {}
    for arm in ARMS:
        mz = mirror_by[f"{arm}_t{OR42['t']}_L"]
        if any(q not in mz for q in OR42["physical"]):
            return dict(word="NOT READ", why="a qubit not on the t = 4 cone")
        vals[arm] = {str(q): mz[q] for q in OR42["physical"]}
    held = all(v < W.TAU5 for a_ in vals.values() for v in a_.values())
    return dict(word="HELD" if held else "NOT HELD", mirror_z=vals)


# ------------------------------------------------------------------------------- psf-os 0.3.3: the card
def tag_of(name, rec):
    """The user circuit's tag of a psf-os record (its `tag`, else the name without p2d_ and _floor / _mirror)."""
    if "tag" in rec:
        return rec["tag"]
    base = name[len("p2d_"):]
    for suf in ("_floor", "_mirror"):
        if base.endswith(suf):
            return base[: -len(suf)]
    return base


def z_values(counts, n):
    """<Z_k> for clbit k (k = position in the record's qubit list), and the shot-noise SE."""
    tot = float(sum(counts.values()))
    m = np.zeros(n)
    for key, c in counts.items():
        b = key.replace(" ", "")
        m += c * (1 - 2 * np.array([int(b[-1 - k]) for k in range(n)]))
    m /= tot
    return m, np.sqrt(np.maximum(1 - m ** 2, 0) / tot)


def flags(z_floor, z_mirror, labels, edges, k=5.0, margin=0.05):
    """The flag rule. z_floor, z_mirror: per qubit (same order as `labels`). Returns a dict with d, the line and the
    flagged qubits and edges. (psf-os's defaults, the ising2d patch's qubits and edges, are not moved: pass them.)"""
    labels = list(labels)
    d = np.asarray(z_floor, dtype=float) - np.asarray(z_mirror, dtype=float)
    med = float(np.median(d))
    sig = 1.4826 * float(np.median(np.abs(d - med)))
    line = med + max(k * sig, margin)
    bad = [labels[i] for i in range(len(labels)) if d[i] > line]
    bset = set(bad)
    return dict(d=[float(x) for x in d], median=med, sigma=sig, line=line, qubits=bad,
                edges=[list(e) for e in edges if e[0] in bset and e[1] in bset])


def card_of(read, answers=None, tag=None, sentinel=None):
    """The answer card of one user circuit (psf-os user2d.card, its calculation unchanged). read: as psf-os job.read
    returns it; answers: {label: exact <Z>} (any subset) or None; tag: which circuit of a batch job (None: the job must
    hold exactly one); sentinel: the ring sentinel's status, as psf-os sentinel.verdict gives it (written as given)."""
    got = {}
    labels = edges = None
    if tag is None:
        ts = {tag_of(n, r) for n, (r, _) in read.items() if r.get("psfos_job", {}).get("kind") == "user2d"}
        if len(ts) != 1:
            raise ValueError(f"the job holds {len(ts)} user circuits {sorted(ts)}: name one with tag=")
        tag = ts.pop()
    for name, (rec, cc) in read.items():
        kind = rec.get("psfos_job", {}).get("kind")
        if kind in ("user2d", "user2d_floor", "user2d_mirror") and tag_of(name, rec) == tag:
            p = rec["points"][0]
            z, se = z_values(cc[(p["input"], "z")], len(rec["labels"]))
            got[kind] = (z, se)
            labels = rec["labels"]
            if kind == "user2d":
                edges = [tuple(e) for e in rec["edges"]]
    return _card(tag, labels, edges, got["user2d"], got["user2d_floor"], got["user2d_mirror"], answers, sentinel)


def _card(tag, labels, edges, user, floor, mirror, answers, sentinel):
    """user2d.card's body: the card from the three (z, se) pairs."""
    (z, se), (z0, _), (zm, _) = user, floor, mirror
    n = len(labels)
    fl = flags(z0, zm, labels=labels, edges=edges)
    out = dict(tag=tag, sentinel=sentinel, labels=labels,
               M=float(z.mean()), M_two_se=float(2 * np.sqrt((se ** 2).sum()) / n),
               floor_mean=float(z0.mean()), mirror_mean=float(zm.mean()), mirror_flags=fl,
               qubits=[dict(q=q, z=float(z[k]), two_se=float(2 * se[k]), floor=float(z0[k]), mirror=float(zm[k]))
                       for k, q in enumerate(labels)])
    if answers:
        idx = [k for k, q in enumerate(labels) if str(q) in answers or q in answers]
        a = np.array([answers.get(str(labels[k]), answers.get(labels[k])) for k in idx], dtype=float)
        mz = z[idx]
        two_se = float(2 * np.sqrt((se[idx] ** 2).sum()) / len(idx))
        diff = float(mz.mean() - a.mean())
        out["answered"] = dict(qubits=len(idx), M=float(mz.mean()), two_se=two_se, M_exact=float(a.mean()),
                               difference=diff, difference_in_se=diff / (two_se / 2) if two_se else None,
                               mse=float(np.mean((mz - a) ** 2)))
        for k, v in zip(idx, a):
            out["qubits"][k]["exact"] = float(v)
    return out


def twin_row(z_twin, exact_twin):
    """entrance.score's twin row: the twin's verdict, r_twin, whether it reaches READ_LINE, with the caveat."""
    v = W.verdict(z_twin, exact_twin)
    # bool(): READ_LINE is a numpy float, so the comparison gives a numpy bool, which JSON does not take
    return dict(v, r_twin=v["r"], reaches_line=bool(v["r"] is not None and v["r"] >= W.READ_LINE),
                line=float(W.READ_LINE), caveat=W.CAVEAT)


def _by_qubit(values, measured):
    """Answers as {measured qubit: value}: a dict is taken as it is; a sequence is read in clbit order (value k for
    measured[k]; its length must be len(measured))."""
    if values is None or isinstance(values, dict):
        return values
    vals = list(values)
    if len(vals) != len(measured):
        raise ValueError(f"{len(vals)} answers for {len(measured)} measured qubits (a sequence is read in clbit order)")
    return {q: float(v) for q, v in zip(measured, vals)}


def card(manifest, counts, answers=None, label=None, twin_answers=None, sentinel=None, circuits=None):
    """The card of one user circuit from build.checks' plan and the counts (design section 4).

    manifest: build.checks' Plan, or its manifest (a list of entries: label, kind, of, measured, edges, ...); counts:
    {label: counts} of every circuit run (bit strings as a sampler returns them for the one classical register);
    answers: the user circuit's exact <Z>, as {measured qubit: value} (any subset) or a sequence in clbit order, or
    None; label: which user circuit (None: the manifest must hold exactly one); twin_answers: the twin's exact <Z> in
    either form, or None: then computed here from the twin circuit (psf_verify.build.twin.z_exact) when the circuits
    are at hand (a Plan, or circuits={label: circuit}); sentinel: written as given.

    The card's labels are the measured physical qubits in clbit order; the mirror's flagged edges come from the user
    entry's `edges`. The user circuit is judged (`verdict`: READS, AGREES, r, shrink and rest, psf_verify.words.verdict)
    only when answers are given (home's decision 7 of 2026-12-02); without them the card holds the checks alone. M is
    the plain mean of <Z>: on patterns whose mean is near 0 (alternating ones) it stays small whatever the shrink."""
    if hasattr(manifest, "manifest"):
        circuits = manifest.circuits if circuits is None else circuits
        manifest = manifest.manifest
    users = [e for e in manifest if e["kind"] == "user"]
    if label is None:
        if len(users) != 1:
            raise ValueError(f"the manifest holds {len(users)} user circuits: name one with label=")
        label = users[0]["label"]
    by = {(e["kind"], e.get("of") or e["label"]): e for e in manifest}
    u, f, m = by[("user", label)], by[("floor", label)], by[("zero_mirror", label)]
    labels = list(u["measured"])
    answers = _by_qubit(answers, labels)
    got = [z_values(counts[e["label"]], len(e["measured"])) for e in (u, f, m)]
    out = _card(label, labels, [tuple(x) for x in u.get("edges", [])], *got, answers, sentinel)
    if answers:
        q = {x["q"]: x for x in out["qubits"]}
        labs = [lab for lab in labels if "exact" in q[lab]]
        out["verdict"] = W.verdict([q[lab]["z"] for lab in labs], [q[lab]["exact"] for lab in labs])
    t = by.get(("twin", label))
    if t is not None:
        tw = _by_qubit(twin_answers, list(t["measured"]))
        if tw is None and circuits is not None and t["label"] in circuits:
            from psf_verify.build import twin as _twin
            tw = dict(zip(t["measured"], _twin.z_exact(circuits[t["label"]], list(t["measured"])).tolist()))
        if tw is not None:
            zt, _ = z_values(counts[t["label"]], len(t["measured"]))
            out["twin"] = twin_row(zt, [tw.get(str(q), tw.get(q)) for q in t["measured"]])
    return out
