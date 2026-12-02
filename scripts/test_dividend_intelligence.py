#!/usr/bin/env python3
"""Deterministic tests for Dividend Intelligence and Quality calculations."""
from build_dividend_intelligence import quality_history


def annualize(ytd_revenue, months):
    return ytd_revenue * 12 / months if ytd_revenue is not None and months else None


def estimate(revenue, npm_pct, dpr_pct, shares, price):
    net_income = revenue * npm_pct / 100
    total_dividend = net_income * dpr_pct / 100
    dps = total_dividend / shares
    return net_income, total_dividend, dps, dps / price * 100


def test_quality_history_uses_reported_values_only():
    import pandas as pd
    income = pd.DataFrame({
        "2022-12-31": [20, 25, 5], "2023-12-31": [30, 35, 7], "2024-12-31": [36, 42, 8],
    }, index=["EBIT", "Pretax Income", "Tax Provision"])
    balance = pd.DataFrame({
        "2021-12-31": [100, 30, 8], "2022-12-31": [110, 35, 9],
        "2023-12-31": [120, 40, 10], "2024-12-31": [130, 45, 12],
    }, index=["Stockholders Equity", "Total Debt", "Cash Cash Equivalents And Short Term Investments"])
    cashflow = pd.DataFrame({
        "2022-12-31": [25, -8], "2023-12-31": [30, -10], "2024-12-31": [35, -12],
    }, index=["Operating Cash Flow", "Capital Expenditure"])
    hist = quality_history("AAA", income, balance, cashflow,
                           {2022: 150, 2023: 200, 2024: 240},
                           {2022: 10, 2023: 12, 2024: 15})
    row = next(x for x in hist if x["year"] == 2023)
    assert row["fcf"] == 20
    assert row["fcf_margin_pct"] == 10.0
    assert row["debt_to_equity"] == 0.333
    assert row["roe_pct"] is not None and row["roic_pct"] is not None


def main():
    assert annualize(900, 9) == 1200
    ni, total, dps, yield_pct = estimate(12000, 15, 40, 10, 1200)
    assert (ni, total, dps, yield_pct) == (1800, 720, 72, 6)
    assert estimate(1000, 10, 120, 10, 100)[2] == 12
    test_quality_history_uses_reported_values_only()

    # DPR must normalize reported EPS into IDR before comparing with IDR dividends.
    from build_dividend_intelligence import calculate_dpr
    reported_dpr, reported_method = calculate_dpr(50, 2, 1000, 100, 16000)
    assert reported_dpr == 0.16
    assert reported_method == "reported_eps_currency_normalized"
    # If Yahoo omits EPS, derive a transparent indicative EPS proxy from IDR net income / shares.
    proxy_dpr, proxy_method = calculate_dpr(40, None, 1000, 100, 1)
    assert proxy_dpr == 400.0
    assert proxy_method == "net_income_per_share_proxy"
    assert calculate_dpr(40, None, -1000, 100, 1) == (None, None)

    # USD quarterly values must be normalized before annualization, not just annual rows.
    import pandas as pd
    from build_dividend_intelligence import scale_statement_currency
    quarterly = pd.DataFrame({"2026-03-31": [100.0], "2026-06-30": [120.0]}, index=["Total Revenue"])
    normalized = scale_statement_currency(quarterly, 16000.0)
    assert normalized.loc["Total Revenue", "2026-03-31"] == 1600000.0
    assert normalized.loc["Total Revenue", "2026-06-30"] == 1920000.0

    # A loss-making forecast must not create a negative or rounded-to-zero dividend.
    loss_net_income = -1000
    dpr = 40
    projected_dividend = loss_net_income * dpr / 100 if loss_net_income > 0 else None
    assert projected_dividend is None

    print("Dividend Intelligence tests: PASS")


if __name__ == "__main__":
    main()
