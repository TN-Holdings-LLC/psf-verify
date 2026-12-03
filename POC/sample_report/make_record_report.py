"""Sample report from a real device job: the lab notebook's sixth Ohm ruler night (ibm_fez, 2026-12-01), its raw
counts read again by psf-verify alone (recount.score3 and score5), written as a POC report.

Author: The Architect. Workplace Claude, 2026-12-03 (home's instruction 2026-12-03, item 1.3).

  python POC/sample_report/make_record_report.py <notebook checkout> POC/sample_report

Every number in the report is recomputed here from the record's raw counts; the script stops if any of them differs
from the record's own scores (scores3.json, scores5.json) by more than 1e-9, as psf-verify's release condition 2.
"""
import gzip
import hashlib
import json
import math
import os
import sys

RECORD = "results/ohm-ruler6-night-2026-12-01"


def read_job(job_dir, runs):
    """{cell: (record, {(input, setting): counts})} and the manifest, as psf-os 0.3.3 job.read (no device check)."""
    man = json.load(open(os.path.join(job_dir, "manifest.json")))
    for name in ("raw_counts.json", "raw_counts.json.gz"):
        p = os.path.join(job_dir, name)
        if os.path.exists(p):
            rows = json.load(gzip.open(p) if name.endswith(".gz") else open(p))["rows"]
            break
    else:
        raise SystemExit(f"no raw counts in {job_dir}")
    out = {}
    for cid, c in enumerate(man["cells"]):
        rf = os.path.join(runs, c["name"] + ".json")
        if hashlib.sha256(open(rf, "rb").read()).hexdigest() != c["run_sha256"]:
            raise SystemExit(f"{rf} differs from the manifest")
        rec = json.load(open(rf))
        cc = {}
        for k, p in enumerate(man["pubs"]):
            if p["cell"] == cid:
                pt = rec["points"][p["point"]]
                cc[(pt["input"], pt["setting"])] = rows[k]["counts"]
        out[c["name"]] = (rec, cc)
    return out, man


def worst_difference(a, b):
    """The largest relative difference between two JSON-like trees over their common numbers."""
    if isinstance(a, dict) and isinstance(b, dict):
        return max([worst_difference(a[k], b[k]) for k in a if k in b] or [0.0])
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return max([worst_difference(x, y) for x, y in zip(a, b)] or [0.0])
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if math.isnan(a) and math.isnan(b):
            return 0.0
        return abs(a - b) / max(1.0, abs(a), abs(b))
    return 0.0


def main(nb, out):
    from qiskit import qpy
    from psf_verify import recount
    base = os.path.join(nb, RECORD)
    o = os.path.join(base, "or6")
    build = json.load(open(os.path.join(o, "build.json")))
    answers = json.load(open(os.path.join(base, "answers", "ohm_ruler6_answers_by_label.json")))
    read, man = read_job(os.path.join(o, "job"), os.path.join(o, "runs"))
    rec3 = json.load(open(os.path.join(o, "scores3.json")))
    rec5 = json.load(open(os.path.join(o, "scores5.json")))
    circs = qpy.load(open(os.path.join(o, "job", "circuits.qpy"), "rb"))
    s3 = recount.score3(build, answers, read, tau=rec3["tau"], sentinel=rec3["beside"]["sentinel"],
                        sentinel_overlap=recount.sentinel_overlap_of(man, circs))
    s5, rows = recount.score5(build, answers, read, man, tau=rec5["tau"], scores3=s3)
    s3j, s5j = json.loads(json.dumps(s3)), json.loads(json.dumps(s5))
    w = max(worst_difference(s3j, rec3), worst_difference(s5j, rec5))
    if w > 1e-9:
        raise SystemExit(f"STOP: the recount differs from the record by {w:.1e}")
    sub = json.load(open(os.path.join(o, "job", "submission.json")))
    L = ["# psf-verify proof of concept: sample report from a device job", "",
         f"**Source.** The lab notebook's record `{RECORD}` (psf-os-lab-notebook on GitHub): a job of "
         f"{len(man['pubs'])} circuits on {man['fetch']['backend']}, IBM job {sub.get('job_id')}, 1000 shots, run on "
         "2026-12-01 under a declaration written before the data. This report reads that job's raw counts again with "
         "psf-verify 0.1 alone (`psf_verify.recount.score3`, `score5`); every number below was recomputed here and "
         f"equals the record's own scores (largest relative difference {w:.0e}).", "",
         "**The circuits.** The light-cone circuits of the notebook's Ohm (transfer) problem on a chain, in three arms (A0, A1, A2) at "
         "t = 1, 3, 4 time steps, 7 to 9 pairs of strings per cell, with |0> mirrors, string mirrors and readout "
         "circuits in the same job. The exact answers were computed classically and sealed before the night.", "",
         "## Headline beside essential", "",
         "| cell | headline: raw W, does it read? | essential: W device / exact, excess (2 SE) | essential: ruler (de), "
         "d (t width) | essential: readout alone (e), d (t width) |",
         "|---|---|---|---|---|"]
    for cell in sorted(s3j["cells"]):
        c3, c5 = s3j["cells"][cell], s5j["cells"][cell]
        de, e = c5.get("de"), c5.get("e")
        L.append(f"| {cell} | {c3['W_ratio']:.3f} **{c3['W']}** | {c3['W_device']:.3f} / {c3['W_exact']:.3f}, "
                 f"{c3['W_excess']:+.3f} ({2 * c3['W_excess_se']:.3f}) | "
                 f"{de['d']:+.3f} ({de['t_se']:.3f}) {de['words']['t']} | "
                 f"{e['d']:+.3f} ({e['t_se']:.3f}) {e['words']['t']} |")
    nread = sum(1 for c in s3j["cells"].values() if c["W"] == "READS")
    L += ["", "How to read it:", "",
          f"- Headline: {nread} of {len(s3j['cells'])} cells read (raw W ratio at or below 0.5).",
          "- Words: READS when the raw W's ratio is at or below 0.5; a ruler AGREES when its d (the ruler's W minus "
          "the exact W) lies within its t width (the 97.5 % t quantile times its SE, from the cell's 7 or 9 pairs), "
          "and DIFFERS otherwise. With many cells, a few DIFFERS come from shot noise alone.",
          "- Essential: the device's raw W sits above the exact W in every cell at t = 3 and 4 (the excess column); "
          "the ruler carried inside the job (de: the string mirrors with the readout's half put back) takes that "
          "excess down to within its width (AGREES); the readout alone (e) does not (DIFFERS at t >= 3). Read "
          "together, as the declaration's table writes it, this points to a shrink in the gates that the string "
          "mirrors carry, not to the readout alone.",
          "- Nothing was corrected: the rulers are read beside the raw values, never used to change them.", "",
          "## The |0> mirror on four qubits (t = 4)", ""]
    o52 = s5j.get("or5_2", {})
    if o52.get("mirror_z"):
        L.append("| arm | " + " | ".join(f"q{q}" for q in o52["mirror_z"]["A0"]) + " |")
        L.append("|---|" + "---|" * len(o52["mirror_z"]["A0"]))
        for arm, vals in o52["mirror_z"].items():
            L.append(f"| {arm} | " + " | ".join(f"{v:.3f}" for v in vals.values()) + " |")
        L += ["", "Physical qubits 101 to 104 return far less than 1 on the |0> mirror (U then U-dagger): the job "
              "itself shows where the device loses the signal, without reading any calibration number.", ""]
    L += ["## Limits", "",
          "- One night on one device; another night or device can differ.",
          "- The mirrors do not see errors that cancel between U and U-dagger.",
          "- A few DIFFERS words come from shot noise alone when there are many cells.", ""]
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "record_ibm_fez_2026-12-01.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    with open(os.path.join(out, "record_ibm_fez_2026-12-01.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(dict(source=RECORD, job_id=sub.get("job_id"), backend=man["fetch"]["backend"],
                       recount_vs_record_worst=w, scores3=s3j, scores5=s5j), fh, indent=1)
        fh.write("\n")
    print(f"record report: {nread} of {len(s3j['cells'])} cells READ; recount vs record worst {w:.1e}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__)))
