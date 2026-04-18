from __future__ import annotations

import json
import ssl
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen


ALLOWED_HOSTS = frozenset(
    {
        "data.sec.gov",
        "www.sec.gov",
        "www.alphavantage.co",
    }
)


class SecurityError(RuntimeError):
    """Raised when a network operation violates local policy."""


@dataclass
class SecureHttpClient:
    user_agent: str
    timeout_seconds: int = 15
    sec_min_interval_seconds: float = 0.2

    def __post_init__(self) -> None:
        self._ssl_context = ssl.create_default_context()
        self._last_sec_call_ts = 0.0

    def get_json(
        self,
        base_url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        url = self._build_url(base_url, params or {})
        response_text = self.get_text(url, headers=headers)
        return json.loads(response_text)

    def get_text(
        self,
        url: str,
        headers: Optional[Dict[str, str]] = None,
    ) -> str:
        parsed = urlparse(url)
        if parsed.scheme != "https":
            raise SecurityError("Only HTTPS endpoints are allowed.")
        if parsed.hostname not in ALLOWED_HOSTS:
            raise SecurityError(
                "Host '%s' is not allowlisted." % (parsed.hostname or "<unknown>")
            )
        if parsed.hostname == "data.sec.gov":
            self._respect_sec_rate_limit()

        merged_headers = {
            "User-Agent": self.user_agent,
            "Accept": "application/json, text/plain;q=0.8",
        }
        if headers:
            merged_headers.update(headers)

        request = Request(url=url, headers=merged_headers, method="GET")
        try:
            with urlopen(
                request,
                timeout=self.timeout_seconds,
                context=self._ssl_context,
            ) as response:
                return response.read().decode("utf-8")
        except HTTPError as exc:
            raise RuntimeError("HTTP error %s for %s" % (exc.code, url)) from exc
        except URLError as exc:
            raise RuntimeError("Network error for %s: %s" % (url, exc.reason)) from exc

    def ensure_private_file(self, path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        try:
            path.chmod(0o600)
        except OSError:
            # Some filesystems may not support POSIX modes.
            pass

    def _respect_sec_rate_limit(self) -> None:
        elapsed = time.time() - self._last_sec_call_ts
        if elapsed < self.sec_min_interval_seconds:
            time.sleep(self.sec_min_interval_seconds - elapsed)
        self._last_sec_call_ts = time.time()

    @staticmethod
    def _build_url(base_url: str, params: Dict[str, Any]) -> str:
        if not params:
            return base_url
        return "%s?%s" % (base_url, urlencode(params))

