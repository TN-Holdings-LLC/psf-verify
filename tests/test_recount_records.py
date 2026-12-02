"""The recount re-scores the records from their raw counts alone and gives the recorded scores (design section 5.2
and 5.4; readback part, 2026-12-02): every number to 1e-9 (as the notebook's reproduce.py: |a - b| <= 1e-9 x
max(1, |a|, |b|)) and every word the same. The lab notebook is read from PSF_VERIFY_NOTEBOOK; skipped without it.

The job is read here as psf-os job.read reads it (manifest cells and pubs, raw counts, each run's json checked against
the manifest's sha256), without psf-os. What the recount does not compute is taken from the record and named:
  scores3's beside.sentinel   psf-os sentinel.verdict's status (the ring sentinel's own scorer, not moved)
"""
import csv
import gzip
import hashlib
import json
import math
import os

import pytest

NB = os.environ.get("PSF_VERIFY_NOTEBOOK")
pytestmark = pytest.mark.skipif(not NB, reason="PSF_VERIFY_NOTEBOOK is not set")

# night: (folder, job folder, answers by label, the scorer of the readout rulers: None, "4" (score4) or "5" (score5))
NIGHTS = {
    "ohm-ruler3-night-2026-11-25": ("results/ohm-ruler3-night-2026-11-25", "or3", "ohm_ruler3_answers_by_label.json", None),
    "ohm-ruler4-night-2026-11-26": ("results/ohm-ruler4-night-2026-11-26", "or4", "ohm_ruler4_answers_by_label.json", "4"),
    "ohm-ruler5-night-2026-11-27": ("results/ohm-ruler5-night-2026-11-27", "or5", "ohm_ruler5_answers_by_label.json", "5"),
    "ohm-ruler7-night-2026-11-30": ("results/ohm-ruler7-night-2026-11-30", "or7", "ohm_ruler7_answers_by_label.json", "5"),
    "ohm-ruler6-night-2026-12-01": ("results/ohm-ruler6-night-2026-12-01", "or6", "ohm_ruler6_answers_by_label.json", "5"),
}


def _sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_job(job_dir, runs):
    """{cell: (record, {(input, setting): counts})}, as psf-os 0.3.3 job.read (its device check left out)."""
    man = json.load(open(os.path.join(job_dir, "manifest.json")))
    for name in ("raw_counts.json", "raw_counts.json.gz"):
        p = os.path.join(job_dir, name)
        if os.path.exists(p):
            rows = json.load(gzip.open(p) if name.endswith(".gz") else open(p))["rows"]
            break
    else:
        raise FileNotFoundError(f"no raw counts in {job_dir}")
    out = {}
    for cid, c in enumerate(man["cells"]):
        rf = os.path.join(runs, c["name"] + ".json")
        assert _sha256_file(rf) == c["run_sha256"], f"{rf} differs from the manifest"
        rec = json.load(open(rf))
        cc = {}
        for k, p in enumerate(man["pubs"]):
            if p["cell"] == cid:
                pt = rec["points"][p["point"]]
                cc[(pt["input"], pt["setting"])] = rows[k]["counts"]
        out[c["name"]] = (rec, cc)
    return out, man


def differences(a, b, path="", out=None, tally=None):
    """Every place where a and b differ (numbers to 1e-9 relative to max(1, |a|, |b|); strings, booleans and None
    exactly), and a tally of the numbers and the strings compared."""
    out = [] if out is None else out
    tally = {"numbers": 0, "words": 0} if tally is None else tally
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                out.append(f"{path}/{k} missing on one side")
            else:
                differences(a[k], b[k], f"{path}/{k}", out, tally)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path} length {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            differences(x, y, f"{path}[{i}]", out, tally)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        tally["numbers"] += 1
        both_nan = isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b)
        if not both_nan and not abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b)):
            out.append(f"{path}: {a} != {b}")
    else:
        if isinstance(a, str):
            tally["words"] += 1
        if a != b:
            out.append(f"{path}: {a!r} != {b!r}")
    return out, tally


def _plain(x):
    """Through JSON, as the notebook wrote it."""
    return json.loads(json.dumps(x))


def recount_night(key):
    from qiskit import qpy

    from psf_verify import recount
    folder, sub, ans_name, ro = NIGHTS[key]
    base = os.path.join(NB, folder)
    out = os.path.join(base, sub)
    build = json.load(open(os.path.join(out, "build.json")))
    answers = json.load(open(os.path.join(base, "answers", ans_name)))
    read, man = read_job(os.path.join(out, "job"), os.path.join(out, "runs"))
    rec3 = json.load(open(os.path.join(out, "scores3.json")))
    circs = qpy.load(open(os.path.join(out, "job", "circuits.qpy"), "rb"))
    s3 = recount.score3(build, answers, read, tau=rec3["tau"], sentinel=rec3["beside"]["sentinel"],
                        sentinel_overlap=recount.sentinel_overlap_of(man, circs))
    res = dict(scores3=(_plain(s3), rec3))
    if ro:
        rec5 = json.load(open(os.path.join(out, f"scores{ro}.json")))
        fn = recount.score5 if ro == "5" else recount.score4
        s5, rows = fn(build, answers, read, man, tau=rec5["tau"], scores3=s3)
        res[f"scores{ro}"] = (_plain(s5), rec5)
        res["qubits"] = ([{k: str(v) for k, v in r.items()} for r in rows],
                         list(csv.DictReader(open(os.path.join(out, "qubits.csv"), encoding="utf-8"))))
    return res


@pytest.mark.parametrize("key", sorted(NIGHTS))
def test_recount_gives_the_recorded_scores(key):
    res = recount_night(key)
    bad = {}
    for part, (mine, rec) in res.items():
        d, tally = differences(mine, rec)
        assert tally["numbers"] + tally["words"] > 0
        if d:
            bad[part] = d[:5]
    assert not bad, bad


def _card_records():
    """(record folder, user answers, twin answers) of the twin-2026-11-13 jobs."""
    return {"hub": ("results/twin-2026-11-13/ibm_marrakesh_hub", "hub_hub_ans.json", "hub_hub_ans_twin.json"),
            "xx": ("results/twin-2026-11-13/ibm_marrakesh_xx", "xx_xx_ans.json", "xx_xx_ans_twin.json")}


@pytest.mark.parametrize("key", ["hub", "xx"])
def test_card_and_twin_rows_give_twin_scores(key):
    """twin-2026-11-13: the card (floor and mirror means) and the verdicts of the user circuit and its twin, as
    gpu/twin_score.py wrote them (its verdict keys are a subset of psf-os entrance.verdict's)."""
    from psf_verify import recount, words
    folder, ua, ta = _card_records()[key]
    base = os.path.join(NB, folder)
    ua = json.load(open(os.path.join(NB, "results/twin-2026-11-13/answers", ua)))
    ta = json.load(open(os.path.join(NB, "results/twin-2026-11-13/answers", ta)))
    read, _ = read_job(os.path.join(base, "job"), os.path.join(base, "runs"))
    rec = json.load(open(os.path.join(base, "twin_scores.json")))["pairs"]
    mine = {}
    for tag in sorted(ta):
        c = recount.card_of(read, ua.get(tag), tag=tag)
        labels = zt = None
        for name, (r, cc) in read.items():
            if r.get("psfos_job", {}).get("kind") == "user2d_twin" and recount.tag_of(name, r) == tag:
                labels = r["labels"]
                zt, _ = recount.z_values(cc[(r["points"][0]["input"], "z")], len(labels))
        q = {x["q"]: x for x in c["qubits"]}
        u = words.verdict([q[lab]["z"] for lab in labels], [q[lab]["exact"] for lab in labels])
        t = recount.twin_row(zt, [ta[tag][str(lab)] for lab in labels])
        keys = ("mse", "mean_square", "reads", "agrees", "r")
        mine[tag] = dict(user={k: u[k] for k in keys}, twin={k: t[k] for k in keys}, r_diff=t["r"] - u["r"],
                         twin_line=bool(t["reaches_line"]),
                         line_matches=bool(t["reaches_line"] == (u["reads"] == "READS")),
                         floor=c["floor_mean"], mirror=c["mirror_mean"])
    d, tally = differences(_plain(mine), rec)
    assert tally["numbers"] > 0 and not d, d[:5]


def test_card_from_a_manifest_equals_the_record_card():
    """recount.card (a step-3 manifest and counts by label) gives the same card as card_of (psf-os's records) on the
    twin-2026-11-13 hub job, the twin row included."""
    from psf_verify import recount
    folder, ua, ta = _card_records()["hub"]
    base = os.path.join(NB, folder)
    ua = json.load(open(os.path.join(NB, "results/twin-2026-11-13/answers", ua)))
    ta = json.load(open(os.path.join(NB, "results/twin-2026-11-13/answers", ta)))
    read, _ = read_job(os.path.join(base, "job"), os.path.join(base, "runs"))
    for tag in sorted(ta):
        ref = recount.card_of(read, ua.get(tag), tag=tag)
        manifest, counts = [], {}
        kinds = {"user2d": "user", "user2d_floor": "floor", "user2d_mirror": "zero_mirror", "user2d_twin": "twin"}
        for name, (r, cc) in read.items():
            k = kinds.get(r.get("psfos_job", {}).get("kind"))
            if k and recount.tag_of(name, r) == tag:
                lab = tag if k == "user" else f"{tag}_{k}"
                e = dict(label=lab, kind=k, of=None if k == "user" else tag, measured=list(r["labels"]))
                if k == "user":
                    e["edges"] = [list(x) for x in r["edges"]]
                manifest.append(e)
                counts[lab] = cc[(r["points"][0]["input"], "z")]
        got = recount.card(manifest, counts, answers=ua.get(tag), twin_answers=ta[tag])
        assert got["twin"]["r_twin"] is not None
        assert got["verdict"]["reads"] in ("READS", "DOES NOT READ")
        got.pop("twin")
        got.pop("verdict")
        d, _ = differences(_plain(got), _plain(ref))
        assert not d, d[:5]


def test_os2d_flags_from_the_raw_counts():
    """os2d-2026-11-04 (an ising2d / mirror2d job, not a user2d one): the floor (theta_x 0, mean over t), the mirror per
    t and its mean, and the flag rule's d, median, sigma, line and flagged qubits, from the raw counts, as
    gpu/os2d_score.py wrote them. The flagged edges need psf-os ising2d's patch edges (not in the record): checked
    only to join two flagged qubits."""
    import numpy as np

    from psf_verify import recount
    base = os.path.join(NB, "results/os2d-2026-11-04")
    rec = json.load(open(os.path.join(base, "scores.json")))
    qubits = json.load(open(os.path.join(NB, "results/p6-answers-2026-11-04/answers_cpu.json")))["qubits"]
    read, _ = read_job(os.path.join(base, "V", "job"), os.path.join(base, "V", "runs"))
    floor_by_t, mirror_by_t = {}, {}
    for name, (r, cc) in read.items():
        job = r.get("psfos_job", {})
        if job.get("kind") == "ising2d" and float(job.get("theta_x", 0.53)) == 0.0:
            for p in r["points"]:
                floor_by_t[p["t"]] = recount.z_values(cc[(p["input"], "z")], len(qubits))[0].tolist()
        if job.get("kind") == "mirror2d":
            for p in r["points"]:
                mirror_by_t[p["t"]] = recount.z_values(cc[(p["input"], "z")], len(qubits))[0].tolist()
    z0 = np.mean([floor_by_t[t] for t in sorted(floor_by_t)], axis=0)
    zm = np.mean([mirror_by_t[t] for t in sorted(mirror_by_t)], axis=0)
    fl = recount.flags(z0, zm, labels=qubits, edges=[])
    mine = dict(floor=z0.tolist(), mirror_mean=zm.tolist(), mirror_by_t={str(t): v for t, v in mirror_by_t.items()},
                flags={k: v for k, v in fl.items() if k != "edges"})
    ref = dict(floor=rec["floor"], mirror_mean=rec["mirror_mean"], mirror_by_t=rec["mirror_by_t"],
               flags={k: v for k, v in rec["flags"].items() if k != "edges"})
    d, tally = differences(_plain(mine), ref)
    assert tally["numbers"] > 0 and not d, d[:5]
    flagged = set(fl["qubits"])
    assert all(a in flagged and b in flagged for a, b in rec["flags"]["edges"])


def test_seal_rebuilds_the_answers_by_label():
    """ohm-ruler3-night-2026-11-25 keeps both answers files: the answers by label, rebuilt from the answers by chain
    position and build.json's items, are the sealed file byte for byte."""
    from psf_verify import seal
    base = os.path.join(NB, "results/ohm-ruler3-night-2026-11-25")
    pos = json.load(open(os.path.join(base, "answers", "ohm_ruler_answers_L9.json")))
    build = json.load(open(os.path.join(base, "or3", "build.json")))
    sealed = os.path.join(base, "answers", "ohm_ruler3_answers_by_label.json")
    z = seal.by_label(pos["z"], build["items"])
    text = seal.by_label_text(pos["meta"], z, pos["rulers"])
    assert seal.sha256_text(text) == _sha256_file(sealed)
    assert seal.sha256_text(seal.answers_text(pos["meta"], pos["z"], pos["rulers"])) == _sha256_file(
        os.path.join(base, "answers", "ohm_ruler_answers_L9.json"))



def _hub_manifest(tag):
    """A step-3 manifest, counts and the twin circuit for one user circuit of the twin-2026-11-13 hub job."""
    import gzip as _gz
    import io as _io

    from qiskit import qpy

    from psf_verify import recount
    base = os.path.join(NB, "results/twin-2026-11-13/ibm_marrakesh_hub")
    read, _ = read_job(os.path.join(base, "job"), os.path.join(base, "runs"))
    manifest, counts, circuits = [], {}, {}
    kinds = {"user2d": "user", "user2d_floor": "floor", "user2d_mirror": "zero_mirror", "user2d_twin": "twin"}
    for name, (r, cc) in read.items():
        k = kinds.get(r.get("psfos_job", {}).get("kind"))
        if k and recount.tag_of(name, r) == tag:
            lab = tag if k == "user" else f"{tag}_{k}"
            m = r["mapping"] if isinstance(r["mapping"], dict) else json.loads(r["mapping"].replace("'", '"'))
            phys = [int(m[str(q)] if str(q) in m else m[q]) for q in r["labels"]]
            e = dict(label=lab, kind=k, of=None if k == "user" else tag, measured=list(r["labels"]), physical=phys)
            manifest.append(e)
            counts[lab] = cc[(r["points"][0]["input"], "z")]
            if k == "twin":
                path = os.path.join(base, "runs", name + ".qpy")
                circuits[lab] = (qpy.load(open(path, "rb")) if os.path.exists(path) else
                                 qpy.load(_io.BytesIO(_gz.open(path + ".gz").read())))[0]
    return manifest, counts, circuits


def test_card_answers_as_a_sequence_and_the_twin_computed_here():
    """Home's decisions 6 and 7 of 2026-12-02 on the twin-2026-11-13 hub job: answers given in clbit order equal the
    same answers by qubit; without twin_answers the card computes the twin's exact <Z> from the twin circuit and gets
    the record's twin answers; without answers the card holds no verdict."""
    from psf_verify import recount
    ua = json.load(open(os.path.join(NB, "results/twin-2026-11-13/answers/hub_hub_ans.json")))
    ta = json.load(open(os.path.join(NB, "results/twin-2026-11-13/answers/hub_hub_ans_twin.json")))
    tag = sorted(ta)[0]
    manifest, counts, circuits = _hub_manifest(tag)
    u = next(e for e in manifest if e["kind"] == "user")
    by_q = {q: ua[tag][str(q)] for q in u["measured"]}
    seq = [ua[tag][str(q)] for q in u["measured"]]
    a = recount.card(manifest, counts, answers=by_q, twin_answers=ta[tag])
    b = recount.card(manifest, counts, answers=seq, twin_answers=ta[tag])
    d, _ = differences(_plain(a), _plain(b))
    assert not d, d[:5]
    # the twin circuit acts on physical qubits: the twin's measured labels are mapped to them for z_exact
    t = next(e for e in manifest if e["kind"] == "twin")
    mine = [dict(e, measured=e["physical"]) if e["kind"] == "twin" else e for e in manifest]
    counts_t = dict(counts)
    c = recount.card(mine, counts_t, answers=by_q, circuits=circuits)
    exact = [ta[tag][str(q)] for q in t["measured"]]
    from psf_verify.build import twin as tw
    here = tw.z_exact(circuits[t["label"]], t["physical"]).tolist()
    assert max(abs(x - y) for x, y in zip(here, exact)) < 1e-9
    d, _ = differences(_plain(c["twin"]), _plain(a["twin"]))
    assert not d, d[:5]
    n = recount.card(manifest, counts, twin_answers=ta[tag])
    assert "verdict" not in n and "answered" not in n and "twin" in n
    with pytest.raises(ValueError, match="clbit order"):
        recount.card(manifest, counts, answers=seq[:-1])
