"""A tiny JSON-over-HTTP client on urllib, with a swappable transport so tests never touch the network."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable

Transport = Callable[[str, dict, dict, float], dict]


class HTTPError(RuntimeError):
    """The remote service failed or could not be reached."""


def urllib_transport(url: str, headers: dict, payload: dict, timeout: float) -> dict:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST")
    request.add_header("Content-Type", "application/json")
    request.add_header("User-Agent", "atiende")
    for key, value in headers.items():
        request.add_header(key, value)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8") or "{}"
    except urllib.error.HTTPError as exc:
        raise HTTPError(f"{url} answered HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HTTPError(f"could not reach {url}: {exc}") from exc
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return {"raw": body}
