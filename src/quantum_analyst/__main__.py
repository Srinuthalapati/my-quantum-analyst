from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analysis import analyze_company
from .config import REPORTS_DIR, WATCHLIST_PATH, bootstrap_files, load_config, load_watchlist
from .data_sources import AlphaVantageClient, CacheStore, SecClient
from .reporting import write_reports
from .security import SecureHttpClient


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quantum_analyst",
        description="Local-first quantum stock research assistant.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init", help="Create local watchlist and working directories.")

    analyze_parser = subparsers.add_parser("analyze", help="Analyze the configured watchlist.")
    analyze_parser.add_argument(
        "--watchlist",
        type=Path,
        default=WATCHLIST_PATH,
        help="Path to the watchlist JSON file.",
    )
    analyze_parser.add_argument(
        "--offline",
        action="store_true",
        help="Do not make network requests. Use cached data only.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config()
    http = SecureHttpClient(user_agent=config.user_agent)

    if args.command == "init":
        created = bootstrap_files(http)
        if created:
            print("Initialized:")
            for path in created:
                print(" - %s" % path)
        else:
            print("Project files already exist.")
        return 0

    bootstrap_files(http)
    cache = CacheStore()
    sec = SecClient(http=http, cache=cache)
    quotes = AlphaVantageClient(
        http=http,
        cache=cache,
        api_key=config.alpha_vantage_api_key,
    )

    results = []
    for symbol in load_watchlist(args.watchlist):
        ticker = symbol["ticker"].upper()
        category = symbol.get("category", "unclassified")
        cik = sec.lookup_cik(ticker, offline=args.offline)
        submissions = sec.get_submissions(cik, offline=args.offline) if cik else None
        facts = sec.get_company_facts(cik, offline=args.offline) if cik else None
        quote = quotes.normalize_quote(quotes.get_quote(ticker, offline=args.offline))
        results.append(
            analyze_company(
                ticker=ticker,
                category=category,
                cik=cik,
                submissions=submissions,
                company_facts=facts,
                quote=quote,
            )
        )

    markdown_path = REPORTS_DIR / "latest_report.md"
    json_path = REPORTS_DIR / "latest_report.json"
    write_reports(results, markdown_path=markdown_path, json_path=json_path)
    print("Wrote report to %s" % markdown_path)
    print("Wrote structured output to %s" % json_path)
    if not config.alpha_vantage_api_key:
        print("Alpha Vantage key not set. Quote data was skipped where unavailable.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

