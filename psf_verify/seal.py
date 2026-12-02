"""Sealing the answers: the answers by label and their hash, moved unchanged.

Moved from the lab notebook (psf-os-lab-notebook 00269efa), gpu/ohm_ruler_night.py (7ef4ebef) cmd_answers and
cmd_build, and gpu/ohm_ruler_night3.py (ab9c3349) cmd_build3: the part that seals, not the part that computes the
answers (the exact <Z> by free fermions or tensor networks stays in the notebook). The notebook writes the answers
file with json.dump(..., sort_keys=True) (by chain position) and the answers by label with json.dump(..., indent=1,
sort_keys=True), and prints the sha256 of the file's bytes; here the same text is returned, not written.
"""
from __future__ import annotations

__all__ = ["by_label", "answers_text", "by_label_text", "sha256_text"]

import hashlib
import json


def by_label(z_by_position, items):
    """{tag: {str(physical label): <Z>}}: the answers per chain position (z_by_position[tag], in the order of the
    item's positions) put on the item's given labels (build.json items[tag]["given_labels"])."""
    return {tg: {str(lb): v for lb, v in zip(w["given_labels"], z_by_position[tg])} for tg, w in items.items()}


def answers_text(meta, z, rulers):
    """The answers file by chain position, as cmd_answers writes it."""
    return json.dumps(dict(meta=meta, z=z, rulers=rulers), sort_keys=True)


def by_label_text(meta, z_by_label, rulers):
    """The answers by label, as cmd_build and cmd_build3 write it (the sealed file the scores read)."""
    return json.dumps(dict(meta=meta, z=z_by_label, rulers=rulers), indent=1, sort_keys=True)


def sha256_text(text):
    """sha256 (hex) of the text's UTF-8 bytes: the hash the notebook prints for the file it wrote."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
