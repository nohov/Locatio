"""Polite, cached HTTP for all scrapers.

- Disk cache in ``.cache/http`` (gitignored): reruns resume for free.
- Per-host minimum interval between live requests (thread-safe).
- Retries 429/5xx with backoff, honouring Retry-After.
- ``impersonate=True`` uses curl_cffi Chrome TLS for sites that block plain clients.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import random
import threading
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / ".cache" / "http"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 Locatio-research"
)
DEFAULT_INTERVAL = 0.5   # seconds between live requests to one host

_host_locks: dict[str, threading.Lock] = {}
_host_next: dict[str, float] = {}
_host_interval: dict[str, float] = {}
_meta_lock = threading.Lock()
_local = threading.local()


class FetchError(RuntimeError):
    def __init__(self, url: str, status: int | None, msg: str = ""):
        super().__init__(f"{status} {url} {msg}".strip())
        self.url, self.status = url, status


def set_interval(host: str, seconds: float) -> None:
    """Override the politeness interval for one host, e.g. set_interval("devpost.com", 0.25)."""
    _host_interval[host] = seconds


def _wait_turn(host: str) -> None:
    with _meta_lock:
        lock = _host_locks.setdefault(host, threading.Lock())
    with lock:
        now = time.monotonic()
        wait = _host_next.get(host, 0.0) - now
        if wait > 0:
            time.sleep(wait)
        _host_next[host] = time.monotonic() + _host_interval.get(host, DEFAULT_INTERVAL)


def _session(impersonate: bool):
    attr = "cffi" if impersonate else "req"
    s = getattr(_local, attr, None)
    if s is None:
        if impersonate:
            from curl_cffi import requests as cr
            s = cr.Session(impersonate="chrome")
        else:
            s = requests.Session()
            s.headers["User-Agent"] = UA
        setattr(_local, attr, s)
    return s


def _cache_path(key: str) -> Path:
    h = hashlib.sha256(key.encode()).hexdigest()
    return CACHE_DIR / h[:2] / f"{h}.gz"


def fetch(
    url: str,
    *,
    params: dict | None = None,
    method: str = "GET",
    json_body: dict | list | None = None,
    headers: dict | None = None,
    impersonate: bool = False,
    use_cache: bool = True,
    max_age: float | None = None,
    retries: int = 5,
    timeout: float = 30,
) -> str:
    """Return the response body text. Raises FetchError on 4xx (except 429) or exhausted retries.

    404s are cached as FetchError too, so dead pages are not refetched.
    ``max_age`` (seconds) refetches cache entries older than that.
    """
    if params:
        url = url + ("&" if "?" in url else "?") + urlencode(params, doseq=True)
    key = json.dumps([method, url, json_body], sort_keys=True)
    cp = _cache_path(key)
    if use_cache and cp.exists() and (max_age is None or time.time() - cp.stat().st_mtime < max_age):
        with gzip.open(cp, "rt", encoding="utf-8") as f:
            cached = json.load(f)
        if cached["status"] >= 400:
            raise FetchError(url, cached["status"], "(cached)")
        return cached["body"]

    host = urlsplit(url).hostname or ""
    hdrs = {"Accept-Language": "en-US,en;q=0.9"}
    if headers:
        hdrs.update(headers)
    delay = 2.0
    last: FetchError | None = None
    for attempt in range(retries + 1):
        _wait_turn(host)
        try:
            r = _session(impersonate).request(
                method, url, json=json_body, headers=hdrs, timeout=timeout
            )
        except Exception as e:  # network error: retry
            last = FetchError(url, None, repr(e))
        else:
            if r.status_code == 429 or r.status_code >= 500:
                last = FetchError(url, r.status_code)
                ra = r.headers.get("Retry-After")
                if ra and ra.isdigit():
                    delay = max(delay, float(ra))
            else:
                body = r.text
                if use_cache and (r.status_code < 400 or r.status_code in (404, 410)):
                    cp.parent.mkdir(parents=True, exist_ok=True)
                    tmp = cp.with_suffix(".tmp")
                    with gzip.open(tmp, "wt", encoding="utf-8") as f:
                        json.dump({"url": url, "status": r.status_code, "body": body}, f)
                    tmp.replace(cp)
                if r.status_code >= 400:
                    raise FetchError(url, r.status_code)
                return body
        if attempt < retries:
            time.sleep(delay + random.uniform(0, delay / 2))
            delay = min(delay * 2, 120)
    assert last is not None
    raise last


def fetch_json(url: str, **kw):
    return json.loads(fetch(url, **kw))
