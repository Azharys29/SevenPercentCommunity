#!/usr/bin/env python3
import importlib.util
from pathlib import Path

path = Path(__file__).with_name("build_quant_factors.py")
spec = importlib.util.spec_from_file_location("build_quant_factors", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_percentile_rank():
    assert module.percentile_rank([1, 2, 3]) == [0.0, 50.0, 100.0]
    assert module.percentile_rank([1, 1, 3]) == [25.0, 25.0, 100.0]
    assert module.percentile_rank([1, None, 3]) == [0.0, None, 100.0]
    assert module.percentile_rank([1, 2], higher_is_better=False) == [100.0, 0.0]


def test_value_discount():
    assert module.value_discount(20, 10) == 50.0
    assert module.value_discount(10, 15) == -50.0
    assert module.value_discount(0, 15) is None
    assert module.value_discount(None, 15) is None


def test_quality_missing_is_not_zero():
    p = {"asof": "2026-11-27", "stocks": [
        {"ticker": "AAA", "name": "AAA", "sector": "Industrials", "momentum_score": 70}
    ]}
    rows = module.build_rows(p, p, p, p, {"stocks": []})
    assert rows[0]["quality_score"] is None
    assert rows[0]["quality_status"] == "insufficient_history"


def test_quality_requires_three_years_and_three_metrics():
    base = {"ticker": "AAA", "name": "AAA", "sector": "Industrials",
            "momentum_score": 70, "rs_score": 65, "avg_pe_3y": 15, "current_pe": 10}
    hist = [{"year": y, "roe_pct": 12+y/100, "roic_pct": 9, "fcf_margin_pct": 6,
             "debt_to_equity": 0.4, "positive_fcf": True} for y in (2025, 2024, 2023)]
    rows = module.build_rows({"stocks":[base]}, {"stocks":[base]}, {"stocks":[base]},
                             {"stocks":[{"ticker":"AAA","price":1000,"volume":100}]},
                             {"stocks":[{"ticker":"AAA","quality_history":hist}]})
    assert rows[0]["quality_score"] == 50.0
    assert rows[0]["quality_status"] == "provider_data_unverified"


def test_financial_sector_not_scored():
    base = {"ticker":"AAA","name":"AAA","sector":"Financials","momentum_score":70}
    hist = [{"year":y,"roe_pct":10,"roic_pct":8,"fcf_margin_pct":5,"debt_to_equity":2,"positive_fcf":True} for y in (2025,2024,2023)]
    rows = module.build_rows({"stocks":[base]}, {"stocks":[base]}, {"stocks":[base]},
                             {"stocks":[]},{"stocks":[{"ticker":"AAA","quality_history":hist}]})
    assert rows[0]["quality_score"] is None
    assert rows[0]["quality_status"] == "unavailable_sector_model"


if __name__ == "__main__":
    test_percentile_rank()
    test_value_discount()
    test_quality_missing_is_not_zero()
    test_quality_requires_three_years_and_three_metrics()
    test_financial_sector_not_scored()
    print("Quant Factor tests: OK")
