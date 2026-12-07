"""POC/check_report.py and POC/fetch_report.py: the sample report recounts the same (0); a changed count differs (1);
a report without its manifest cannot be read (2); input limits; the issue body is read without fetching other hosts.
Author: The Architect (2026-12-03)."""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
POC = os.path.join(HERE, "..", "POC")
SAMPLE = os.path.join(POC, "sample_report", "simulated_ising12", "report.json")


def _mod(name):
    sys.path.insert(0, POC)
    try:
        return __import__(name)
    finally:
        sys.path.remove(POC)


def _sample():
    with open(SAMPLE, encoding="utf-8") as fh:
        return json.load(fh)


def _run(rep):
    return _mod("check_report").run(json.dumps(rep).encode("utf-8"))


def test_sample_recounts_the_same():
    code, md = _run(_sample())
    assert code == 0, md
    assert "RECOUNT MATCHES" in md
    assert "does not check that the counts came from a device" in md


def test_one_changed_count_differs():
    rep = _sample()
    c = rep["counts"]["ising12_floor"]
    top = max(c, key=c.get)
    other = next(k for k in c if k != top)
    c[top] -= 1  # move one shot from one outcome to another: the floor's numbers change, the shots do not
    c[other] += 1
    code, md = _run(rep)
    assert code == 1, md
    assert "RECOUNT DIFFERS" in md and "`ising12`" in md


def test_no_manifest_cannot_be_read():
    rep = _sample()
    del rep["manifest"]
    code, md = _run(rep)
    assert code == 2, md
    assert "RECOUNT NOT POSSIBLE" in md and "`manifest`" in md


def test_other_words_and_shots_differ():
    rep = copy.deepcopy(_sample())
    rep["cards"]["ising12"]["verdict"]["reads"] = "DOES NOT READ"
    assert _run(rep)[0] == 1
    rep = _sample()
    rep["shots"] = 999
    code, md = _run(rep)
    assert code == 1 and "shots of" in md


def test_input_limits():
    cr = _mod("check_report")
    assert cr.run(b"\x80\x81")[0] == 2
    assert cr.run(b"[1, 2]")[0] == 2
    assert cr.run(b'{"a": NaN}')[0] == 2
    assert cr.run(b" " * (cr.MAX_BYTES + 1))[0] == 2
    rep = _sample()
    rep["versions"]["psf_verify"] = "0.2.0"
    code, md = _run(rep)
    assert code == 2 and "different minor version" in md
    rep = _sample()
    rep["manifest"][0]["label"] = "x`|@user<b>"
    rep["counts"]["x`|@user<b>"] = rep["counts"].pop("ising12")
    code, md = _run(rep)
    assert "@user" not in md and "<b>" not in md and "x`|" not in md


def test_fetch_takes_only_github_attachments_or_a_json_block():
    fr = _mod("fetch_report")
    assert fr.host_allowed("https://github.com/user-attachments/files/1/report.json")
    assert not fr.host_allowed("http://github.com/user-attachments/files/1/report.json")
    assert not fr.host_allowed("https://example.com/report.json")
    assert not fr.host_allowed("https://github.com.example.com/x")
    body = "see https://example.com/report.json\n```json\n{\"a\": 1}\n```\n"
    data, where = fr.find(body)
    assert data == b'{"a": 1}' and "JSON block" in where
    assert fr.find("nothing here")[0] is None


def test_twin_row_said_unchecked_and_doubled_qubit_unreadable():
    code, md = _run(_sample())
    assert "the reported twin row is not checked at all" in md
    rep = _sample()
    m = rep["manifest"][0]["measured"]
    m[1] = m[0]
    code, md = _run(rep)
    assert code == 2 and "names a qubit twice" in md
    rep = _sample()
    rep["shots"] = 999
    code, md = _run(rep)
    assert "| `shots of ising12` |" in md and "shots of `" not in md  # no nested backticks


def test_cost_of_checking_key_is_read_or_ignored():
    rep = _sample()
    sys.path.insert(0, POC)
    try:
        import run_poc
    finally:
        sys.path.remove(POC)
    rep["cost_of_checking"] = run_poc.cost_of_checking(1, 4, rep["shots"])
    code, md = _run(rep)
    assert code == 0, md
    c = rep["cost_of_checking"]
    assert (c["circuits_added"], c["times_the_user_circuits"], c["shots_added"]) == (3, 4.0, 3000)
    assert (c["seconds_with_checks"], c["seconds_without_checks"]) == (3.7, 2.9)
    line = run_poc.cost_line(c)
    assert "3 circuits added" in line and "4 times your 1" in line and "3 000 shots" in line


def test_psf_verify_not_installed_is_said_plainly(monkeypatch):
    """With psf_verify unimportable, the answer names the missing package and how to install it; the exit stays 2."""
    import builtins
    mod = _mod("check_report")
    real = builtins.__import__

    def fake(name, *args, **kwargs):
        if name == "psf_verify" or name.startswith("psf_verify."):
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        return real(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake)
    code, md = mod.run(json.dumps(_sample()).encode("utf-8"))
    assert code == 2, md
    assert "RECOUNT NOT POSSIBLE" in md
    assert "psf-verify is not installed in this Python" in md
    assert "pip install git+https://github.com/TN-Holdings-LLC/psf-verify@v0.1.0" in md
    assert "unexpected error" not in md
