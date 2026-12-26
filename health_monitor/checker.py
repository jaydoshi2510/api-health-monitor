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
                   expected_status: int = 200, opener=None,
                   expected_text: str | None = None) -> CheckResult:
    """GET a URL and report status + latency. `opener` is injectable for tests.

    When expected_text is set, a matching status code is not enough:
    the response body must also contain that text. This catches the
    common case where a load balancer or error page returns 200 while
    the real application behind it is down.
    """
    open_fn = opener or urllib.request.urlopen
    request = urllib.request.Request(url, headers={"User-Agent": "api-health-monitor/1.0"})
    start = time.perf_counter()
    try:
        with open_fn(request, timeout=timeout) as response:
            status = response.getcode()
            body = response.read(65536) if expected_text else b""
        latency = (time.perf_counter() - start) * 1000
        if status != expected_status:
            return CheckResult(name, url, False, status, round(latency, 1),
                               error=f"status {status}, expected {expected_status}")
        if expected_text and expected_text not in body.decode("utf-8", "ignore"):
            return CheckResult(name, url, False, status, round(latency, 1),
                               error=f"expected text not found: {expected_text!r}")
        return CheckResult(name, url, True, status, round(latency, 1))
    except urllib.error.HTTPError as exc:  # server responded, but with an error code
        latency = (time.perf_counter() - start) * 1000
        return CheckResult(name, url, exc.code == expected_status, exc.code,
                           round(latency, 1), error=f"HTTP {exc.code}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return CheckResult(name, url, False, None, None, error=str(exc))
