"""Recount a POC report: do the report's cards follow from the manifest and counts written in the same report?

Author: The Architect. Workplace Claude, 2026-12-03 (home's instruction 2026-12-03f, item 1).

  python POC/check_report.py REPORT.json [--out COMMENT.md]
  python POC/check_report.py - < REPORT.json

REPORT.json is the report.json that POC/run_poc.py writes (it holds `manifest`, `counts`, `cards` and `versions`).
This script rebuilds each user circuit's card with psf_verify.recount.card from the report's `manifest` and `counts`
alone, and compares it with the report's `cards`: the words (READS, ...) exactly, whole numbers exactly, other numbers
to within 1.5e-4 (run_poc writes them rounded to 4 decimals), and the numbers that depend on the exact answers (the
`verdict` and `answered` rows) to within 2e-3, because the report holds those answers rounded to 4 decimals.

It writes Markdown (fit for a GitHub issue comment) to --out or to standard output, and exits with
  0  every card recounted the same,
  1  a card differs (which circuit, which number),
  2  the report cannot be read (what is missing, malformed, or of another psf-verify version).

What it checks and what it does not:
- It checks only that the report's numbers follow from the counts in the same report. It does not check that the
  counts came from a device, or from the device the report names.
- The exact answers (`exact` in a card's qubits) are taken from the report itself; they are not recomputed.
- The Clifford twin's row is not recounted: its exact answer comes from the twin circuit, which the report does not
  carry (this script opens no QPY file).

The input is not trusted: at most 5 MB, JSON only (no pickle, no QPY), its file name is never used, and every label
written to the output is reduced to letters, digits and . _ : - (at most 64 characters).
"""
import argparse
import json
import math
import re
import sys

MAX_BYTES = 5 << 20  # 5 MB
MAX_CIRCUITS = 1_000
MAX_QUBITS = 200
TOL = 1.5e-4
# Numbers that depend on the exact answers: the report holds those answers rounded to 4 decimals, so a recount built
# from them moves r, the ratio and the like by a few 1e-4 (seen on the sample report: 3e-4).
TOL_EXACT = 2e-3
EXACT_PATHS = ("card.verdict.", "card.answered.")
KINDS = {"user", "floor", "zero_mirror", "twin"}
MARKER = "<!-- psf-verify-poc-check -->"

SCOPE = ("This recount checks only that the numbers in the report follow from the counts written in the same report. "
         "It does not check that the counts came from a device, or from the device the report names. The exact "
         "answers are taken from the report as written, and the Clifford twin's row is not recounted (its exact "
         "answer needs the twin circuit, which the report does not carry).")


class Unreadable(Exception):
    """The report cannot be read; the message says what is missing or malformed."""


def safe(text, limit=64):
    """A label or key as it may appear in a public comment: letters, digits and . _ : - only."""
    s = re.sub(r"[^A-Za-z0-9._:-]", "?", str(text))
    return s[:limit] + ("..." if len(s) > limit else "")


def _reject_constant(name):
    raise ValueError(f"not a JSON number: {name}")


def load(data):
    """The report from raw bytes: size, JSON, an object at the top."""
    if len(data) > MAX_BYTES:
        raise Unreadable(f"the input is {len(data)} bytes; the limit is {MAX_BYTES} (5 MB)")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Unreadable("the input is not UTF-8 text (only a JSON report is read)") from None
    try:
        rep = json.loads(text, parse_constant=_reject_constant)
    except (ValueError, RecursionError) as e:
        where = f" (line {e.lineno}, column {e.colno})" if hasattr(e, "lineno") else ""
        raise Unreadable(f"the input is not valid JSON{where}") from None
    if not isinstance(rep, dict):
        raise Unreadable("the report is not a JSON object")
    return rep


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def validate(rep, installed_version):
    """The parts a recount needs, checked for shape; returns (manifest, counts, cards, notes)."""
    missing = [k for k in ("manifest", "counts", "cards", "versions") if k not in rep]
    if missing:
        raise Unreadable("missing key(s): " + ", ".join(f"`{k}`" for k in missing))
    man, counts, cards, versions = rep["manifest"], rep["counts"], rep["cards"], rep["versions"]
    if not isinstance(versions, dict) or not isinstance(versions.get("psf_verify"), str):
        raise Unreadable("`versions.psf_verify` is missing or not a string")
    theirs = versions["psf_verify"]
    notes = []
    if theirs.split(".")[:2] != installed_version.split(".")[:2]:
        raise Unreadable(f"the report was written by psf-verify {safe(theirs, 20)}; this recount runs "
                         f"{safe(installed_version, 20)} (a different minor version: cards may be built differently)")
    if theirs != installed_version:
        notes.append(f"The report was written by psf-verify {safe(theirs, 20)}; this recount runs "
                     f"{safe(installed_version, 20)} (same minor version).")
    if not isinstance(man, list) or not man:
        raise Unreadable("`manifest` is not a non-empty list")
    if len(man) > MAX_CIRCUITS:
        raise Unreadable(f"`manifest` has {len(man)} entries; the limit is {MAX_CIRCUITS}")
    labels = set()
    for i, e in enumerate(man):
        if not isinstance(e, dict):
            raise Unreadable(f"manifest entry {i} is not an object")
        for k in ("label", "kind", "measured"):
            if k not in e:
                raise Unreadable(f"manifest entry {i} has no `{k}`")
        if not isinstance(e["label"], str) or not e["label"]:
            raise Unreadable(f"manifest entry {i}: `label` is not a non-empty string")
        lab = safe(e["label"])
        if e["label"] in labels:
            raise Unreadable(f"manifest label `{lab}` appears twice")
        labels.add(e["label"])
        if e["kind"] not in KINDS:
            raise Unreadable(f"manifest entry `{lab}`: unknown kind `{safe(e['kind'], 20)}`")
        if e["kind"] != "user" and not isinstance(e.get("of"), str):
            raise Unreadable(f"manifest entry `{lab}`: `of` (its user circuit) is missing")
        m = e["measured"]
        if not isinstance(m, list) or not m or len(m) > MAX_QUBITS or not all(_is_int(q) and q >= 0 for q in m):
            raise Unreadable(f"manifest entry `{lab}`: `measured` is not a list of qubit numbers (1 to {MAX_QUBITS})")
        if len(set(m)) != len(m):
            raise Unreadable(f"manifest entry `{lab}`: `measured` names a qubit twice")
        edges = e.get("edges", [])
        if not isinstance(edges, list) or not all(isinstance(p, list) and len(p) == 2 and all(_is_int(q) for q in p)
                                                  for p in edges):
            raise Unreadable(f"manifest entry `{lab}`: `edges` is not a list of qubit pairs")
    users = [e for e in man if e["kind"] == "user"]
    if not users:
        raise Unreadable("the manifest holds no user circuit")
    have = {(e["kind"], e.get("of")) for e in man}
    for u in users:
        for kind in ("floor", "zero_mirror"):
            if (kind, u["label"]) not in have:
                raise Unreadable(f"the manifest has no {kind.replace('_', ' ')} for `{safe(u['label'])}`")
    if not isinstance(counts, dict):
        raise Unreadable("`counts` is not an object")
    for e in man:
        lab = safe(e["label"])
        c = counts.get(e["label"])
        if not isinstance(c, dict) or not c:
            raise Unreadable(f"no counts for `{lab}`")
        n = len(e["measured"])
        for bits, k in c.items():
            if len(bits) != n or set(bits) - {"0", "1"}:
                raise Unreadable(f"counts of `{lab}`: a key is not a string of {n} bits")
            if not _is_int(k) or k < 0:
                raise Unreadable(f"counts of `{lab}`: a count is not a whole number of at least 0")
    if not isinstance(cards, dict):
        raise Unreadable("`cards` is not an object")
    for lab, card in cards.items():
        if not isinstance(card, dict):
            raise Unreadable(f"the card of `{safe(lab)}` is not an object")
    return man, counts, cards, notes


def answers_of(card):
    """The exact <Z> the report's card was built with, {qubit: value}, or None."""
    qs = card.get("qubits")
    if not isinstance(qs, list):
        return None
    out = {}
    for x in qs:
        if isinstance(x, dict) and _is_int(x.get("q")) and isinstance(x.get("exact"), (int, float)) \
                and not isinstance(x.get("exact"), bool):
            out[x["q"]] = float(x["exact"])
    return out or None


def plain(o):
    """The card as run_poc writes it into report.json (numbers rounded to 4 decimals)."""
    import numpy as np
    if isinstance(o, dict):
        return {str(k): plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [plain(v) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return round(float(o), 4)
    return o


def compare(want, got, path, out, limit=40):
    """Differences between the recounted card (want) and the reported one (got), as (path, recounted, reported)."""
    if len(out) >= limit:
        return
    if isinstance(want, dict):
        if not isinstance(got, dict):
            out.append((path, "an object", _show(got)))
            return
        for k in want:
            if k not in got:
                out.append((f"{path}.{k}", _show(want[k]), "missing"))
            else:
                compare(want[k], got[k], f"{path}.{k}", out, limit)
        for k in got:
            if k not in want:
                out.append((f"{path}.{safe(k, 32)}", "not in the recount", _show(got[k])))
    elif isinstance(want, list):
        if not isinstance(got, list) or len(got) != len(want):
            out.append((path, f"a list of {len(want)}", _show(got)))
            return
        for i, (a, b) in enumerate(zip(want, got)):
            compare(a, b, f"{path}[{i}]", out, limit)
    elif isinstance(want, bool) or want is None or isinstance(want, str):
        if got != want or type(got) is not type(want):
            out.append((path, _show(want), _show(got)))
    elif isinstance(want, int) and not isinstance(got, float):
        if got != want or isinstance(got, bool):
            out.append((path, _show(want), _show(got)))
    else:
        tol = TOL_EXACT if path.startswith(EXACT_PATHS) else TOL
        ok = isinstance(got, (int, float)) and not isinstance(got, bool) and math.isfinite(float(got)) \
            and abs(float(got) - float(want)) <= tol
        if not ok:
            out.append((path, _show(want), _show(got)))


def _show(x):
    if isinstance(x, bool) or x is None:
        return str(x).lower() if x is not None else "null"
    if isinstance(x, (int, float)):
        return f"{x:.4f}" if isinstance(x, float) else str(x)
    if isinstance(x, str):
        return safe(x, 40)
    return "an object" if isinstance(x, dict) else "a list" if isinstance(x, list) else "?"


class NotInstalled(Exception):
    """psf-verify itself cannot be imported in this Python."""


NOT_INSTALLED = ("psf-verify is not installed in this Python: install it with "
                 "`pip install git+https://github.com/TN-Holdings-LLC/psf-verify@v0.1.0` (or `pip install .` in a clone)")


def recount(rep):
    """(code, lines): 0 the same, 1 differs, 2 unreadable."""
    try:
        import psf_verify
        from psf_verify import recount as rc
    except ImportError as e:
        name = getattr(e, "name", None) or ""
        if name == "psf_verify" or name.startswith("psf_verify."):
            raise NotInstalled() from None
        raise  # a missing dependency of an installed psf-verify stays an unexpected error
    installed = psf_verify.__version__
    man, counts, cards, notes = validate(rep, installed)
    users = [e["label"] for e in man if e["kind"] == "user"]
    lines, results = [], {}
    for lab in sorted(set(cards) - set(users)):
        results[lab] = ("differs", [("card", "no such user circuit in the manifest", "a card")])
    shots = rep.get("shots")
    for lab in users:
        if lab not in cards:
            results[lab] = ("differs", [("card", "a card", "missing")])
            continue
        reported = cards[lab]
        try:
            card = plain(rc.card(man, counts, answers=answers_of(reported), label=lab))
        except (KeyError, ValueError, TypeError, IndexError, ZeroDivisionError) as e:
            raise Unreadable(f"the card of `{safe(lab)}` cannot be rebuilt from the manifest and counts "
                             f"({type(e).__name__})") from None
        diffs = []
        if _is_int(shots):
            for e in man:
                if e["label"] == lab or e.get("of") == lab:
                    total = sum(counts[e["label"]].values())
                    if total != shots:
                        diffs.append((f"shots of {safe(e['label'])}", str(total) + " in the counts",
                                      str(shots) + " in the report"))
        got = {k: v for k, v in reported.items() if k != "twin"}
        compare(card, got, "card", diffs)
        results[lab] = ("differs" if diffs else "same", diffs)
    code = 1 if any(r[0] == "differs" for r in results.values()) else 0
    word = {0: "RECOUNT MATCHES", 1: "RECOUNT DIFFERS"}[code]
    lines += [f"**{word}**", ""]
    lines += [f"psf-verify {safe(installed, 20)} rebuilt the card of each user circuit from the report's `manifest` "
              "and `counts`, and compared it with the report's `cards`.", ""]
    lines += notes + ([""] if notes else [])
    lines += ["| circuit | recount | twin row |", "|---|---|---|"]
    for lab in sorted(results):
        status, diffs = results[lab]
        tw = ("not recounted: the reported twin row is not checked at all"
              if isinstance(cards.get(lab), dict) and "twin" in cards[lab] else "none")
        lines.append(f"| `{safe(lab)}` | {'the same' if status == 'same' else f'differs ({len(diffs)})'} | {tw} |")
    lines.append("")
    for lab in sorted(results):
        status, diffs = results[lab]
        if status == "differs":
            lines += [f"Differences in `{safe(lab)}` (recounted against reported; at most 40 shown):", "",
                      "| where | recounted | reported |", "|---|---|---|"]
            lines += [f"| `{p}` | {a} | {b} |" for p, a, b in diffs]
            lines.append("")
    return code, lines


def run(data):
    """(exit code, Markdown) for the raw bytes of a report."""
    head = [MARKER, "### psf-verify recount", ""]
    try:
        code, lines = recount(load(data))
    except Unreadable as e:
        code, lines = 2, ["**RECOUNT NOT POSSIBLE**", "", f"The report could not be read: {e}.", ""]
    except NotInstalled:
        code, lines = 2, ["**RECOUNT NOT POSSIBLE**", "", NOT_INSTALLED + ".", ""]
    except Exception as e:  # the input is not trusted: any other failure is reported, not raised
        code, lines = 2, ["**RECOUNT NOT POSSIBLE**", "",
                          f"The recount stopped on an unexpected error ({type(e).__name__}).", ""]
    tail = ["#### What this checks", "", SCOPE, ""]
    return code, "\n".join(head + lines + tail)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report", help="report.json, or - for standard input")
    ap.add_argument("--out", help="write the Markdown here instead of standard output")
    a = ap.parse_args(argv)
    if a.report == "-":
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        with open(a.report, "rb") as fh:
            data = fh.read(MAX_BYTES + 1)
    code, md = run(data)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(md + "\n")
    else:
        sys.stdout.write(md + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
