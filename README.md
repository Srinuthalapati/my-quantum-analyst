# Quantum Analyst

`Quantum Analyst` is a local-first Python tool for researching quantum-computing-related public companies on a Mac. It is intentionally conservative:

- No brokerage connectivity
- No order placement
- No credential persistence
- Read-only market and SEC data collection
- Research output with risk flags instead of "just buy this" commands

This is a personal research assistant, not a fiduciary or registered investment adviser.

## Security-first design

- Secrets are read from environment variables only.
- The HTTP client uses an allowlist so it only talks to `data.sec.gov`, `www.sec.gov`, and `www.alphavantage.co`.
- Requests use timeouts, a custom `User-Agent`, and modest SEC-friendly pacing.
- The tool stores only watchlists, cached public data, and generated reports on disk.
- Generated config and watchlist files are created with owner-only permissions where supported.
- There is no automatic trading, browser automation, shell execution, or plugin loading.

## What it does

- Tracks a quantum-related watchlist
- Pulls SEC company submissions and XBRL company facts
- Optionally pulls quote data from Alpha Vantage
- Scores each company on research heuristics such as:
  - filing freshness
  - revenue trend
  - gross profit trend
  - cash runway proxy
  - valuation pressure proxy
  - price momentum
- Produces a Markdown and JSON report

## Quick start

```bash
cd /Users/srinuthalapati/Documents/Codex/2026-04-18-can-you-help-me-build-a
python3 -m venv .venv
source .venv/bin/activate
./quantum-analyst init
./quantum-analyst analyze
```

If you want quote data, add an Alpha Vantage key to your shell before running:

```bash
export ALPHA_VANTAGE_API_KEY="your_key_here"
PYTHONPATH=src python3 -m quantum_analyst analyze
```

If no quote key is present, the tool still works and produces a fundamentals-heavy report from SEC data.

## Commands

```bash
./quantum-analyst init
./quantum-analyst analyze
./quantum-analyst analyze --watchlist /path/to/watchlist.json
./quantum-analyst analyze --offline
PYTHONPATH=src python3 -m quantum_analyst init
PYTHONPATH=src python3 -m quantum_analyst analyze
PYTHONPATH=src python3 -m quantum_analyst analyze --watchlist /path/to/watchlist.json
PYTHONPATH=src python3 -m quantum_analyst analyze --offline
```

## Files

- `data/watchlist.sample.json`: sample universe
- `data/watchlist.json`: your editable watchlist after `init`
- `data/cache/`: cached public API responses
- `reports/latest_report.md`: latest human-readable report
- `reports/latest_report.json`: structured output

## Notes on investing use

- This tool is designed to support disciplined research, not replace judgment.
- Quantum-related equities can be highly volatile, speculative, and dilution-prone.
- Treat the score as a screening aid, not a buy/sell order.
- Review SEC filings, cash burn, concentration risk, and position sizing before acting.
