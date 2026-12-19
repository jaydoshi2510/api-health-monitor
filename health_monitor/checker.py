"""HTTP endpoint checking using only the standard library."""
from __future__ import annotations

import time
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class CheckResult:
    name: str
    url: str
    ok: bool
    status_code: int | None
    latency_ms: float | None
    error: str | None = None


def check_endpoint(name: str, url: str, timeout: float = 10.0,
                   expected_status: int = 200, opener=None) -> CheckResult:
    """GET a URL and report status + latency. `opener` is injectable for tests."""
    open_fn = opener or urllib.request.urlopen
    request = urllib.request.Request(url, headers={"User-Agent": "api-health-monitor/1.0"})
    start = time.perf_counter()
    try:
        with open_fn(request, timeout=timeout) as response:
            status = response.getcode()
        latency = (time.perf_counter() - start) * 1000
        return CheckResult(name, url, status == expected_status, status, round(latency, 1))
    except urllib.error.HTTPError as exc:  # server responded, but with an error code
        latency = (time.perf_counter() - start) * 1000
        return CheckResult(name, url, exc.code == expected_status, exc.code,
                           round(latency, 1), error=f"HTTP {exc.code}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return CheckResult(name, url, False, None, None, error=str(exc))
