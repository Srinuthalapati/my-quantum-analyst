from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from .data_sources import pull_fact_series


@dataclass
class AnalysisResult:
    ticker: str
    category: str
    company_name: str
    cik: Optional[str]
    score: int
    summary: str
    price_snapshot: Optional[Dict[str, Any]]
    metrics: Dict[str, Optional[float]]
    red_flags: List[str]
    positives: List[str]
    latest_10k: Optional[str]
    latest_10q: Optional[str]


def analyze_company(
    ticker: str,
    category: str,
    cik: Optional[str],
    submissions: Optional[Dict[str, Any]],
    company_facts: Optional[Dict[str, Any]],
    quote: Optional[Dict[str, Any]],
) -> AnalysisResult:
    company_name = (
        (submissions or {}).get("name")
        or (company_facts or {}).get("entityName")
        or ticker
    )
    latest_10k = _latest_filing_date(submissions, "10-K")
    latest_10q = _latest_filing_date(submissions, "10-Q")

    revenues = _latest_two_values(company_facts, "us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax")
    if not revenues:
        revenues = _latest_two_values(company_facts, "us-gaap", "SalesRevenueNet")
    gross_profit = _latest_two_values(company_facts, "us-gaap", "GrossProfit")
    cash = _latest_single_value(company_facts, "us-gaap", "CashAndCashEquivalentsAtCarryingValue")
    market_cap = _latest_single_value(company_facts, "dei", "EntityCommonStockSharesOutstanding")
    price = (quote or {}).get("price")
    implied_market_cap = None
    if price is not None and market_cap is not None:
        implied_market_cap = price * market_cap

    revenue_growth = _growth_rate(revenues)
    gross_profit_growth = _growth_rate(gross_profit)
    price_to_sales = None
    if implied_market_cap and revenues and revenues[0][1]:
        annualized_revenue = revenues[0][1]
        if annualized_revenue > 0:
            price_to_sales = implied_market_cap / annualized_revenue

    filing_freshness_days = _filing_freshness_days(latest_10q or latest_10k)
    score, positives, red_flags = _score_company(
        filing_freshness_days=filing_freshness_days,
        revenue_growth=revenue_growth,
        gross_profit_growth=gross_profit_growth,
        cash=cash,
        annual_revenue=revenues[0][1] if revenues else None,
        price_to_sales=price_to_sales,
        quote_change_percent=(quote or {}).get("change_percent"),
    )

    summary = _compose_summary(
        company_name=company_name,
        score=score,
        category=category,
        revenue_growth=revenue_growth,
        price_to_sales=price_to_sales,
        filing_freshness_days=filing_freshness_days,
    )

    return AnalysisResult(
        ticker=ticker,
        category=category,
        company_name=company_name,
        cik=cik,
        score=score,
        summary=summary,
        price_snapshot=quote,
        metrics={
            "revenue_growth_pct": revenue_growth,
            "gross_profit_growth_pct": gross_profit_growth,
            "cash_usd": cash,
            "shares_outstanding": market_cap,
            "implied_market_cap_usd": implied_market_cap,
            "price_to_sales": price_to_sales,
            "filing_freshness_days": filing_freshness_days,
        },
        red_flags=red_flags,
        positives=positives,
        latest_10k=latest_10k,
        latest_10q=latest_10q,
    )


def _latest_filing_date(submissions: Optional[Dict[str, Any]], form_name: str) -> Optional[str]:
    recent = ((submissions or {}).get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    dates = recent.get("filingDate") or []
    for idx, form in enumerate(forms):
        if form == form_name and idx < len(dates):
            return dates[idx]
    return None


def _latest_two_values(
    company_facts: Optional[Dict[str, Any]],
    taxonomy: str,
    concept: str,
) -> List[Tuple[str, float]]:
    series = pull_fact_series(company_facts or {}, taxonomy, concept)
    filtered = []
    for item in series:
        if item.get("form") not in {"10-K", "10-Q", "20-F"}:
            continue
        if item.get("val") is None or item.get("fy") is None:
            continue
        period_key = item.get("end") or str(item.get("fy"))
        filtered.append((period_key, float(item["val"])))
    filtered.sort(key=lambda item: item[0], reverse=True)

    unique: List[Tuple[str, float]] = []
    seen = set()
    for period_key, value in filtered:
        if period_key in seen:
            continue
        seen.add(period_key)
        unique.append((period_key, value))
        if len(unique) == 2:
            break
    return unique


def _latest_single_value(
    company_facts: Optional[Dict[str, Any]],
    taxonomy: str,
    concept: str,
) -> Optional[float]:
    series = pull_fact_series(company_facts or {}, taxonomy, concept)
    cleaned = []
    for item in series:
        if item.get("val") is None:
            continue
        end = item.get("end") or item.get("fy")
        cleaned.append((str(end), float(item["val"])))
    cleaned.sort(key=lambda item: item[0], reverse=True)
    return cleaned[0][1] if cleaned else None


def _growth_rate(values: List[Tuple[str, float]]) -> Optional[float]:
    if len(values) < 2:
        return None
    current = values[0][1]
    previous = values[1][1]
    if previous == 0:
        return None
    return ((current - previous) / abs(previous)) * 100.0


def _filing_freshness_days(date_text: Optional[str]) -> Optional[float]:
    if not date_text:
        return None
    filing_date = datetime.fromisoformat(date_text).replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - filing_date).days


def _score_company(
    filing_freshness_days: Optional[float],
    revenue_growth: Optional[float],
    gross_profit_growth: Optional[float],
    cash: Optional[float],
    annual_revenue: Optional[float],
    price_to_sales: Optional[float],
    quote_change_percent: Optional[float],
) -> Tuple[int, List[str], List[str]]:
    score = 50
    positives: List[str] = []
    red_flags: List[str] = []

    if filing_freshness_days is not None and filing_freshness_days < 150:
        score += 8
        positives.append("Recent SEC filing coverage is available.")
    else:
        score -= 8
        red_flags.append("Filing freshness is weaker than ideal for active monitoring.")

    if revenue_growth is not None:
        if revenue_growth > 20:
            score += 12
            positives.append("Revenue trend is improving materially.")
        elif revenue_growth < -10:
            score -= 14
            red_flags.append("Revenue trend is deteriorating.")

    if gross_profit_growth is not None and gross_profit_growth > 15:
        score += 8
        positives.append("Gross profit trend is supportive.")

    if cash is not None and annual_revenue is not None:
        if cash > annual_revenue:
            score += 8
            positives.append("Balance-sheet cash exceeds the latest reported revenue base.")
        elif cash < annual_revenue * 0.25:
            score -= 10
            red_flags.append("Cash buffer appears thin relative to the revenue base.")

    if price_to_sales is not None:
        if price_to_sales > 40:
            score -= 12
            red_flags.append("Valuation pressure looks elevated on a price-to-sales basis.")
        elif price_to_sales < 10:
            score += 5
            positives.append("Price-to-sales is less stretched than many speculative peers.")

    if quote_change_percent is not None:
        if abs(quote_change_percent) > 12:
            score -= 5
            red_flags.append("Recent price movement suggests elevated volatility.")
        elif quote_change_percent > 2:
            score += 3
            positives.append("Short-term price action is constructive.")

    score = max(0, min(100, score))
    return score, positives, red_flags


def _compose_summary(
    company_name: str,
    score: int,
    category: str,
    revenue_growth: Optional[float],
    price_to_sales: Optional[float],
    filing_freshness_days: Optional[float],
) -> str:
    fragments = [
        "%s scores %s/100" % (company_name, score),
        "category=%s" % category,
    ]
    if revenue_growth is not None:
        fragments.append("revenue_growth=%.1f%%" % revenue_growth)
    if price_to_sales is not None:
        fragments.append("price_to_sales=%.1f" % price_to_sales)
    if filing_freshness_days is not None:
        fragments.append("filings_age=%sd" % int(filing_freshness_days))
    return "; ".join(fragments)

