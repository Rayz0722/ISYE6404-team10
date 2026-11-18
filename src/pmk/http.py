"""Small HTTP helper: retries, polite rate limiting, and an on-disk JSON cache.

Caching every response under data/raw/ makes reruns fast and lets the report
be reproduced from exactly the data that was downloaded.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from . import config

_SESSION: requests.Session | None = None
_LAST_CALL = 0.0
MIN_INTERVAL_S = 0.15  # stay well under public rate limits


def session() -> requests.Session:
    global _SESSION
    if _SESSION is None:
        s = requests.Session()
        retry = Retry(
            total=5,
            backoff_factor=1.0,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET",),
        )
        s.mount("https://", HTTPAdapter(max_retries=retry))
        s.headers["User-Agent"] = "isye6404-pmk-project/0.1"
        _SESSION = s
    return _SESSION


def _cache_path(url: str, params: dict | None) -> Path:
    key = url + "?" + urlencode(sorted((params or {}).items()), doseq=True)
    digest = hashlib.sha1(key.encode()).hexdigest()[:20]
    host = url.split("/")[2].split(".")[0]
    return config.RAW / host / f"{digest}.json"


def get_json(url: str, params: dict | None = None, use_cache: bool = True):
    """GET a JSON endpoint, returning the parsed body (cached on disk)."""
    global _LAST_CALL
    path = _cache_path(url, params)
    if use_cache and path.exists():
        return json.loads(path.read_text())

    wait = MIN_INTERVAL_S - (time.monotonic() - _LAST_CALL)
    if wait > 0:
        time.sleep(wait)
    resp = session().get(url, params=params, timeout=30)
    _LAST_CALL = time.monotonic()
    resp.raise_for_status()
    body = resp.json()

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body))
    return body
