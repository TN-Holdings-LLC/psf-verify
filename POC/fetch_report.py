"""Take a POC report out of a GitHub issue body, for .github/workflows/poc_check.yml.

Author: The Architect. Workplace Claude, 2026-12-03 (home's instruction 2026-12-03f, item 3).

  ISSUE_BODY=... python POC/fetch_report.py --out report.json

The issue body comes from the environment variable ISSUE_BODY (never from the command line or a shell expansion).
1. If the body holds a link that starts with https://github.com/user-attachments/files/ (an attached file), the first
   such link is fetched: https only; redirects followed only to GitHub's own hosts (ALLOWED_HOSTS); at most 5 MB;
   60 s per request; only inside GitHub Actions (or with PSF_VERIFY_ALLOW_FETCH=1). Nothing else in the body is fetched, and the attachment's file name is not used.
2. Otherwise the first ```json block of the body is taken.
The bytes are written to --out as they are; POC/check_report.py then reads them (5 MB, JSON only). Exit 0 when a
report was found, 2 with a one-line reason on standard output when not.
"""
import argparse
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

MAX_BYTES = 5 << 20  # 5 MB
ATTACHMENT = re.compile(r"https://github\.com/user-attachments/files/\d+/[A-Za-z0-9._%-]+")
JSON_BLOCK = re.compile(r"```json[ \t]*\r?\n(.*?)\r?\n```", re.S)
# GitHub serves attachments from github.com and redirects to its storage. The storage host names below are a guess
# (not measured from the workplace, which does not reach GitHub): home checks them on the first real issue.
ALLOWED_HOSTS = ("github.com", "objects.githubusercontent.com")
ALLOWED_SUFFIXES = (".githubusercontent.com",)
ALLOWED_S3 = re.compile(r"^github-production-user-asset-[a-z0-9]+\.s3\.amazonaws\.com$")


def host_allowed(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme != "https" or not p.hostname:
        return False
    h = p.hostname.lower()
    return h in ALLOWED_HOSTS or h.endswith(ALLOWED_SUFFIXES) or bool(ALLOWED_S3.match(h))


class _Redirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not host_allowed(newurl):
            raise urllib.error.HTTPError(newurl, code, "redirect to a host outside GitHub refused", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def network_allowed():
    """Fetching runs only inside GitHub Actions (or with PSF_VERIFY_ALLOW_FETCH=1), so that a local test or a dry run
    of the workflow on a machine that must not reach GitHub never opens a connection."""
    return os.environ.get("GITHUB_ACTIONS") == "true" or os.environ.get("PSF_VERIFY_ALLOW_FETCH") == "1"


def fetch(url):
    if not network_allowed():
        raise ValueError("fetching is off outside GitHub Actions (set PSF_VERIFY_ALLOW_FETCH=1 to allow)")
    if not host_allowed(url):
        raise ValueError("not a GitHub attachment link")
    opener = urllib.request.build_opener(_Redirects)
    req = urllib.request.Request(url, headers={"User-Agent": "psf-verify-poc-check"})
    with opener.open(req, timeout=60) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("the attached file is larger than 5 MB")
    return data


def find(body):
    """(bytes, where) of the report in an issue body, or (None, reason)."""
    m = ATTACHMENT.search(body)
    if m:
        try:
            return fetch(m.group(0)), "the attached file"
        except (OSError, ValueError) as e:
            return None, f"the attached file could not be fetched ({type(e).__name__})"
    m = JSON_BLOCK.search(body)
    if m:
        return m.group(1).encode("utf-8"), "the JSON block in the issue"
    return None, "no attached report.json and no ```json block in the issue"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    body = os.environ.get("ISSUE_BODY", "")
    if len(body) > 2 * MAX_BYTES:
        print("the issue body is too long")
        return 2
    data, where = find(body)
    if data is None:
        print(where)
        return 2
    with open(a.out, "wb") as fh:
        fh.write(data)
    print(f"report taken from {where} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
