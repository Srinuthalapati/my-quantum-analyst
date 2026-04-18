from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import List

from .security import SecureHttpClient


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
REPORTS_DIR = PROJECT_ROOT / "reports"
WATCHLIST_PATH = DATA_DIR / "watchlist.json"
SAMPLE_WATCHLIST_PATH = DATA_DIR / "watchlist.sample.json"


DEFAULT_WATCHLIST = {
    "metadata": {
        "name": "Quantum Computing Research Universe",
        "currency": "USD",
        "notes": (
            "Editable watchlist covering pure-play and enabling-platform names. "
            "Tags are intentionally conservative and should be reviewed by the user."
        ),
    },
    "symbols": [
        {"ticker": "IONQ", "category": "pure_play_quantum"},
        {"ticker": "RGTI", "category": "pure_play_quantum"},
        {"ticker": "QBTS", "category": "pure_play_quantum"},
        {"ticker": "QUBT", "category": "pure_play_quantum"},
        {"ticker": "IBM", "category": "platform_enabler"},
        {"ticker": "HON", "category": "industrial_enabler"},
        {"ticker": "GOOGL", "category": "cloud_enabler"},
        {"ticker": "MSFT", "category": "cloud_enabler"},
        {"ticker": "AMZN", "category": "cloud_enabler"},
        {"ticker": "NVDA", "category": "compute_enabler"},
    ],
}


@dataclass
class AppConfig:
    user_agent: str
    alpha_vantage_api_key: str


def load_config() -> AppConfig:
    user_agent = os.environ.get(
        "QUANTUM_ANALYST_USER_AGENT",
        "QuantumAnalyst/0.1 personal research tool contact=local-user@example.com",
    )
    return AppConfig(
        user_agent=user_agent,
        alpha_vantage_api_key=os.environ.get("ALPHA_VANTAGE_API_KEY", "").strip(),
    )


def bootstrap_files(client: SecureHttpClient) -> List[Path]:
    created: List[Path] = []
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    if not SAMPLE_WATCHLIST_PATH.exists():
        client.ensure_private_file(
            SAMPLE_WATCHLIST_PATH,
            json.dumps(DEFAULT_WATCHLIST, indent=2) + "\n",
        )
        created.append(SAMPLE_WATCHLIST_PATH)

    if not WATCHLIST_PATH.exists():
        client.ensure_private_file(
            WATCHLIST_PATH,
            json.dumps(DEFAULT_WATCHLIST, indent=2) + "\n",
        )
        created.append(WATCHLIST_PATH)

    return created


def load_watchlist(path: Path) -> List[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload["symbols"]

