"""Fingerprint the PSL sources that were selected for one answer."""
from hashlib import sha256
import json


def record_psl(sources, name, content):
    sources.append({
        "name": name,
        "sha256": sha256(content.encode("utf-8")).hexdigest() if content else None,
    })


def psl_revision(sources):
    canonical = json.dumps(sources, sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode("utf-8")).hexdigest()
