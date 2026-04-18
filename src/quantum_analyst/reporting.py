from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Iterable, List

from .analysis import AnalysisResult


def write_reports(results: Iterable[AnalysisResult], markdown_path: Path, json_path: Path) -> None:
    result_list: List[AnalysisResult] = sorted(results, key=lambda item: item.score, reverse=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(render_markdown(result_list), encoding="utf-8")
    json_path.write_text(
        json.dumps(
            {
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "results": [asdict(item) for item in result_list],
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def render_markdown(results: List[AnalysisResult]) -> str:
    lines = [
        "# Quantum Analyst Report",
        "",
        "This report is a research aid, not investment advice.",
        "",
    ]
    for item in results:
        lines.extend(
            [
                "## %s - %s" % (item.ticker, item.company_name),
                "",
                "- Score: %s/100" % item.score,
                "- Category: %s" % item.category,
                "- Latest 10-K: %s" % (item.latest_10k or "n/a"),
                "- Latest 10-Q: %s" % (item.latest_10q or "n/a"),
                "- Summary: %s" % item.summary,
            ]
        )
        if item.price_snapshot:
            lines.extend(
                [
                    "- Price snapshot: $%s on %s (%s%%)" % (
                        _fmt(item.price_snapshot.get("price")),
                        item.price_snapshot.get("latest_trading_day") or "n/a",
                        _fmt(item.price_snapshot.get("change_percent")),
                    ),
                ]
            )
        lines.append("- Key metrics:")
        for key, value in item.metrics.items():
            lines.append("  - %s: %s" % (key, _fmt(value)))
        lines.append("- Positives:")
        if item.positives:
            for positive in item.positives:
                lines.append("  - %s" % positive)
        else:
            lines.append("  - none")
        lines.append("- Red flags:")
        if item.red_flags:
            for flag in item.red_flags:
                lines.append("  - %s" % flag)
        else:
            lines.append("  - none")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def _fmt(value: object) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return "%.2f" % value
    return str(value)

