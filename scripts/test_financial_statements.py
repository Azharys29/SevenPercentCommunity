#!/usr/bin/env python3
"""Deterministic tests for Financial Statement Intelligence extraction."""
import pandas as pd
from build_financial_statements import extract_periods, find_row


def test_period_extraction_preserves_currency_and_periods():
    frame = pd.DataFrame({
        "2025-12-31": [1000, 250, 100],
        "2024-12-31": [900, 220, 90],
    }, index=["Total Revenue", "Gross Profit", "Net Income"])
    rows = extract_periods(frame, "income")
    assert rows[0]["period_end"] == "2025-12-31"
    assert rows[0]["fiscal_year"] == 2025
    assert rows[0]["metrics"]["revenue"] == 1000
    assert rows[0]["metrics"]["gross_profit"] == 250
    assert rows[0]["metrics"]["net_income"] == 100
    assert rows[0]["raw_line_items"]["Total Revenue"] == 1000


def test_missing_metrics_remain_null():
    frame = pd.DataFrame({"2025-03-31": [100]}, index=["Total Revenue"])
    rows = extract_periods(frame, "income")
    assert rows[0]["metrics"]["revenue"] == 100
    assert rows[0]["metrics"]["net_income"] is None


def test_statement_alias_lookup():
    frame = pd.DataFrame({"2025-12-31": [75]}, index=["Stockholders Equity"])
    row = find_row(frame, ["Stockholders Equity", "Total Equity Gross Minority Interest"])
    assert row.iloc[0] == 75


if __name__ == "__main__":
    test_period_extraction_preserves_currency_and_periods()
    test_missing_metrics_remain_null()
    test_statement_alias_lookup()
    print("Financial Statement Intelligence tests: PASS")
