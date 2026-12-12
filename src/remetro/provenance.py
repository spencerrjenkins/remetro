"""Provenance-tracked downloads.

Every external file used by the pipeline is fetched through :func:`fetch`, which
records URL, SHA-256, byte size, retrieval time and license in
``data/manifest.lock.json``.  Re-runs reuse the cached copy; ``verify_manifest``
detects silent upstream changes.  This replaces v1's ad-hoc ``requests.get`` calls
(no checksums, no licenses, cached HTTP payloads of unknown vintage).
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path

import requests

from . import paths

log = logging.getLogger(__name__)
USER_AGENT = "remetro/2.0 (open-source transit research; +https://github.com/spencerrjenkins/remetro)"


def sha256_of(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(chunk):
            h.update(block)
    return h.hexdigest()


def _load_manifest() -> dict:
    if paths.MANIFEST.exists():
        return json.loads(paths.MANIFEST.read_text())
    return {"files": {}}


def _save_manifest(m: dict) -> None:
    paths.MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    m["files"] = dict(sorted(m["files"].items()))
    paths.MANIFEST.write_text(json.dumps(m, indent=1) + "\n")


def record(dest: Path, url: str, license: str, description: str, local_source: str | None = None) -> dict:
    m = _load_manifest()
    rel = str(dest.relative_to(paths.ROOT))
    entry = {
        "url": url,
        "sha256": sha256_of(dest),
        "bytes": dest.stat().st_size,
        "retrieved_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "license": license,
        "description": description,
    }
    if local_source:
        entry["copied_from_local"] = local_source
    m["files"][rel] = entry
    _save_manifest(m)
    return entry


class _LegacyCipherAdapter(requests.adapters.HTTPAdapter):
    """Also offers RSA-key-exchange AES-GCM, the only suite some agency servers speak (NCTD)
    and which current OpenSSL leaves out by default.  Certificates are still verified."""

    def init_poolmanager(self, *a, **kw):
        ctx = requests.packages.urllib3.util.ssl_.create_urllib3_context()
        ctx.set_ciphers("DEFAULT:AES256-GCM-SHA384:AES128-GCM-SHA256")
        ctx.load_default_certs()
        return super().init_poolmanager(*a, **{**kw, "ssl_context": ctx})


def fetch(
    url: str,
    dest: Path,
    *,
    license: str,
    description: str,
    local_candidates: tuple[Path, ...] = (),
    force: bool = False,
    retries: int = 4,
    timeout: int = 300,
) -> Path:
    """Download ``url`` to ``dest`` (or copy a local candidate) and record provenance."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not force:
        m = _load_manifest()
        if str(dest.relative_to(paths.ROOT)) not in m["files"]:
            record(dest, url, license, description)
        return dest
    for cand in local_candidates:
        if cand.exists():
            log.info("using local copy %s", cand)
            shutil.copy2(cand, dest)
            record(dest, url, license, description, local_source=str(cand))
            return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    session = requests.Session()
    for attempt in range(1, retries + 1):
        try:
            log.info("GET %s", url)
            with session.get(url, stream=True, timeout=timeout, headers={"User-Agent": USER_AGENT}) as r:
                r.raise_for_status()
                with tmp.open("wb") as fh:
                    for block in r.iter_content(1 << 20):
                        fh.write(block)
            tmp.replace(dest)
            record(dest, url, license, description)
            return dest
        except (requests.RequestException, OSError) as exc:
            log.warning("download failed (%s/%s) %s: %s", attempt, retries, url, exc)
            if isinstance(exc, requests.ConnectionError):
                session.mount("https://", _LegacyCipherAdapter())
            time.sleep(2**attempt)
    raise RuntimeError(f"could not download {url}")


def verify_manifest() -> list[str]:
    """Return a list of problems (missing files or checksum mismatches)."""
    problems = []
    for rel, entry in _load_manifest()["files"].items():
        p = paths.ROOT / rel
        if not p.exists():
            problems.append(f"missing: {rel}")
        elif sha256_of(p) != entry["sha256"]:
            problems.append(f"checksum mismatch: {rel}")
    return problems
