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


def test_quality_is_not_fabricated():
    p = {"asof": "2026-11-27", "stocks": [
        {"ticker": "AAA", "name": "AAA", "sector": "Test", "momentum_score": 70, "momentum_label": "Strong"}
    ]}
    rows = module.build_rows(p, p, p, p, {"stocks": []})
    assert rows[0]["quality_score"] is None
    assert rows[0]["factor_coverage"] == 1


if __name__ == "__main__":
    test_percentile_rank()
    test_value_discount()
    test_quality_is_not_fabricated()
    print("Quant Factor tests: OK")
