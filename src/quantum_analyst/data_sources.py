from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import CACHE_DIR
from .security import SecureHttpClient


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class CacheStore:
    root: Path = CACHE_DIR

    def get_json(self, key: str, max_age_hours: int) -> Optional[Dict[str, Any]]:
        path = self._path(key)
        if not path.exists():
            return None
        payload = json.loads(path.read_text(encoding="utf-8"))
        fetched_at = datetime.fromisoformat(payload["fetched_at"])
        age_seconds = (datetime.now(timezone.utc) - fetched_at).total_seconds()
        if age_seconds > max_age_hours * 3600:
            return None
        return payload["data"]

    def put_json(self, key: str, data: Dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        payload = {"fetched_at": utc_now_iso(), "data": data}
        self._path(key).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _path(self, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self.root / ("%s.json" % digest)


@dataclass
class SecClient:
    http: SecureHttpClient
    cache: CacheStore

    SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK%s.json"
    TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
    COMPANY_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json"

    def lookup_cik(self, ticker: str, offline: bool = False) -> Optional[str]:
        cache_key = "sec:ticker-map"
        ticker_map = self.cache.get_json(cache_key, max_age_hours=24)
        if ticker_map is None and not offline:
            ticker_map = self.http.get_json(self.TICKERS_URL)
            self.cache.put_json(cache_key, ticker_map)
        if ticker_map is None:
            return None

        normalized = ticker.upper().strip()
        for item in ticker_map.values():
            if item.get("ticker", "").upper() == normalized:
                cik = str(item["cik_str"]).zfill(10)
                return cik
        return None

    def get_submissions(self, cik: str, offline: bool = False) -> Optional[Dict[str, Any]]:
        cache_key = "sec:submissions:%s" % cik
        submissions = self.cache.get_json(cache_key, max_age_hours=12)
        if submissions is None and not offline:
            submissions = self.http.get_json(self.SUBMISSIONS_URL % cik)
            self.cache.put_json(cache_key, submissions)
        return submissions

    def get_company_facts(self, cik: str, offline: bool = False) -> Optional[Dict[str, Any]]:
        cache_key = "sec:companyfacts:%s" % cik
        facts = self.cache.get_json(cache_key, max_age_hours=12)
        if facts is None and not offline:
            facts = self.http.get_json(self.COMPANY_FACTS_URL % cik)
            self.cache.put_json(cache_key, facts)
        return facts


@dataclass
class AlphaVantageClient:
    http: SecureHttpClient
    cache: CacheStore
    api_key: str

    QUOTE_URL = "https://www.alphavantage.co/query"

    def get_quote(self, ticker: str, offline: bool = False) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            return None
        cache_key = "alphavantage:quote:%s" % ticker.upper()
        quote = self.cache.get_json(cache_key, max_age_hours=6)
        if quote is None and not offline:
            quote = self.http.get_json(
                self.QUOTE_URL,
                params={
                    "function": "GLOBAL_QUOTE",
                    "symbol": ticker.upper(),
                    "apikey": self.api_key,
                },
            )
            self.cache.put_json(cache_key, quote)
        return quote

    def normalize_quote(self, payload: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not payload:
            return None
        quote = payload.get("Global Quote") or {}
        if not quote:
            return None
        return {
            "price": _safe_float(quote.get("05. price")),
            "change_percent": _safe_percent(quote.get("10. change percent")),
            "volume": _safe_float(quote.get("06. volume")),
            "latest_trading_day": quote.get("07. latest trading day"),
        }


def _safe_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_percent(value: Any) -> Optional[float]:
    if isinstance(value, str) and value.endswith("%"):
        value = value[:-1]
    return _safe_float(value)


def pull_fact_series(
    company_facts: Dict[str, Any],
    taxonomy: str,
    concept: str,
) -> List[Dict[str, Any]]:
    facts = (((company_facts or {}).get("facts") or {}).get(taxonomy) or {}).get(concept) or {}
    units = facts.get("units") or {}
    if "USD" in units:
        return units["USD"]
    if "USD/shares" in units:
        return units["USD/shares"]
    first_key = next(iter(units.keys()), None)
    return units.get(first_key, [])

