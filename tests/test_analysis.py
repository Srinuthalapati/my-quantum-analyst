import unittest

from quantum_analyst.analysis import analyze_company


class AnalysisTests(unittest.TestCase):
    def test_analyze_company_scores_and_flags(self) -> None:
        submissions = {
            "name": "Example Quantum",
            "filings": {
                "recent": {
                    "form": ["10-Q", "8-K", "10-K"],
                    "filingDate": ["2026-03-01", "2026-02-10", "2025-12-31"],
                }
            },
        }
        company_facts = {
            "entityName": "Example Quantum",
            "facts": {
                "us-gaap": {
                    "RevenueFromContractWithCustomerExcludingAssessedTax": {
                        "units": {
                            "USD": [
                                {"form": "10-K", "fy": 2025, "end": "2025-12-31", "val": 120.0},
                                {"form": "10-K", "fy": 2024, "end": "2024-12-31", "val": 80.0},
                            ]
                        }
                    },
                    "GrossProfit": {
                        "units": {
                            "USD": [
                                {"form": "10-K", "fy": 2025, "end": "2025-12-31", "val": 60.0},
                                {"form": "10-K", "fy": 2024, "end": "2024-12-31", "val": 40.0},
                            ]
                        }
                    },
                    "CashAndCashEquivalentsAtCarryingValue": {
                        "units": {"USD": [{"end": "2025-12-31", "val": 250.0}]}
                    },
                },
                "dei": {
                    "EntityCommonStockSharesOutstanding": {
                        "units": {"shares": [{"end": "2025-12-31", "val": 10.0}]}
                    }
                },
            },
        }
        quote = {
            "price": 10.0,
            "change_percent": 3.0,
            "latest_trading_day": "2026-04-17",
            "volume": 1000.0,
        }

        result = analyze_company(
            ticker="EXQ",
            category="pure_play_quantum",
            cik="0000000001",
            submissions=submissions,
            company_facts=company_facts,
            quote=quote,
        )

        self.assertGreaterEqual(result.score, 60)
        self.assertEqual(result.company_name, "Example Quantum")
        self.assertEqual(result.metrics["revenue_growth_pct"], 50.0)
        self.assertTrue(result.positives)


if __name__ == "__main__":
    unittest.main()
