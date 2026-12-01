#!/usr/bin/env python3
"""Build a traceable annual and quarterly financial-statement snapshot.

Yahoo Finance is an ingestion convenience, not an authoritative filing source.
Values are preserved in reported statement currency; no silent FX conversion.
"""
import datetime as dt
import json
import math
import time
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent.parent
UNIVERSE = ROOT / "universe.csv"
OUT = ROOT / "data/financial-statements.json"
IDX_URL = "https://www.idx.id/id/perusahaan-tercatat/laporan-keuangan-dan-tahunan"

ALIASES = {
    "income": {
        "revenue": ["Total Revenue", "Operating Revenue", "Revenue"],
        "cost_of_revenue": ["Cost Of Revenue", "Cost of Revenue"],
        "gross_profit": ["Gross Profit"],
        "operating_income": ["Operating Income"],
        "ebit": ["EBIT"],
        "pretax_income": ["Pretax Income", "Income Before Tax"],
        "tax_expense": ["Tax Provision", "Income Tax Expense"],
        "net_income": ["Net Income", "Net Income Continuous Operations"],
        "net_income_common": ["Net Income Common Stockholders"],
        "basic_eps": ["Basic EPS"],
        "diluted_eps": ["Diluted EPS"],
        "interest_expense": ["Interest Expense", "Interest Expense Non Operating"],
        "depreciation_amortization": ["Reconciled Depreciation", "Depreciation And Amortization"],
    },
    "balance": {
        "cash": ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents", "Cash"],
        "receivables": ["Accounts Receivable", "Receivables"],
        "inventory": ["Inventory"],
        "current_assets": ["Current Assets"],
        "total_assets": ["Total Assets"],
        "current_liabilities": ["Current Liabilities"],
        "total_liabilities": ["Total Liabilities Net Minority Interest", "Total Liabilities"],
        "total_debt": ["Total Debt"],
        "long_term_debt": ["Long Term Debt"],
        "equity": ["Stockholders Equity", "Total Stockholder Equity", "Total Equity Gross Minority Interest"],
    },
    "cashflow": {
        "operating_cash_flow": ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"],
        "capital_expenditure": ["Capital Expenditure", "Capital Expenditures"],
        "investing_cash_flow": ["Investing Cash Flow", "Cash Flow From Continuing Investing Activities"],
        "financing_cash_flow": ["Financing Cash Flow", "Cash Flow From Continuing Financing Activities"],
        "dividends_paid": ["Cash Dividends Paid"],
        "depreciation_amortization": ["Depreciation And Amortization", "Depreciation Amortization Depletion"],
    },
}
STATEMENT_GETTERS = {
    "annual": {"income": "get_income_stmt", "balance": "get_balance_sheet", "cashflow": "get_cashflow"},
    "quarterly": {"income": "get_income_stmt", "balance": "get_balance_sheet", "cashflow": "get_cashflow"},
}


def number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def find_row(frame, aliases):
    if frame is None or frame.empty:
        return None
    index = {str(label).strip().lower().replace(" ", "").replace("_", ""): label for label in frame.index}
    for alias in aliases:
        key = alias.lower().replace(" ", "").replace("_", "")
        if key in index:
            return frame.loc[index[key]]
    return None


def extract_periods(frame, statement_type, max_periods=20):
    """Return canonical metrics plus provider labels, retaining the original currency."""
    if frame is None or frame.empty:
        return []
    periods = []
    columns = []
    for column in frame.columns:
        try:
            date = pd.Timestamp(column)
            columns.append((date, column))
        except Exception:
            continue
    for date, column in sorted(columns, key=lambda item: item[0], reverse=True)[:max_periods]:
        metrics = {}
        for key, aliases in ALIASES[statement_type].items():
            row = find_row(frame, aliases)
            metrics[key] = number(row.get(column)) if row is not None else None
        raw = {}
        for label in frame.index:
            value = number(frame.loc[label, column])
            if value is not None:
                raw[str(label)] = value
        periods.append({
            "period_end": date.strftime("%Y-%m-%d"),
            "fiscal_year": date.year,
            "fiscal_quarter": (date.month - 1) // 3 + 1,
            "metrics": metrics,
            "raw_line_items": raw,
        })
    return periods


def get_statement(ticker, statement, frequency):
    getter = getattr(ticker, STATEMENT_GETTERS[frequency][statement])
    try:
        return getter(freq="yearly" if frequency == "annual" else "quarterly")
    except Exception:
        return pd.DataFrame()


def build_company(symbol, metadata):
    ticker = yf.Ticker(symbol + ".JK")
    try:
        info = ticker.info or {}
    except Exception:
        info = {}
    financial_currency = str(info.get("financialCurrency") or info.get("financialCurrencyCode") or "").strip().upper() or None
    quote_currency = str(info.get("currency") or "").strip().upper() or None
    reports = {}
    for frequency in ("annual", "quarterly"):
        reports[frequency] = {}
        for statement in ("income", "balance", "cashflow"):
            frame = get_statement(ticker, statement, frequency)
            reports[frequency][statement] = extract_periods(frame, statement)
    available = sum(bool(reports[f][s]) for f in reports for s in reports[f])
    return {
        "ticker": symbol,
        "name": str(metadata.get("name") or symbol),
        "sector": str(metadata.get("sector") or "Lainnya"),
        "currency": {
            "financial_statement": financial_currency,
            "quote": quote_currency,
            "normalized_currency": None,
            "conversion_status": "not_converted_preserve_reported_currency",
        },
        "reports": reports,
        "coverage": {
            "statement_sets_available": available,
            "expected_statement_sets": 6,
            "annual_income_periods": len(reports["annual"]["income"]),
            "annual_balance_periods": len(reports["annual"]["balance"]),
            "annual_cashflow_periods": len(reports["annual"]["cashflow"]),
            "quarterly_income_periods": len(reports["quarterly"]["income"]),
            "quarterly_balance_periods": len(reports["quarterly"]["balance"]),
            "quarterly_cashflow_periods": len(reports["quarterly"]["cashflow"]),
        },
        "source": "Yahoo Finance via yfinance",
        "source_status": "provider_data_unverified",
        "official_validation_url": IDX_URL,
    }


def main():
    universe = pd.read_csv(UNIVERSE, dtype=str).fillna("")
    if "indices" in universe.columns:
        universe = universe[universe["indices"].str.upper().str.contains("KOMPAS100", na=False)]
    rows, errors = [], []
    for _, row in universe.iterrows():
        symbol = str(row.get("ticker", "")).strip().upper()
        if not symbol:
            continue
        try:
            rows.append(build_company(symbol, {"name": row.get("name"), "sector": row.get("sector")}))
        except Exception as exc:
            errors.append({"ticker": symbol, "error": str(exc)[:180]})
            rows.append({
                "ticker": symbol, "name": row.get("name") or symbol, "sector": row.get("sector") or "Lainnya",
                "currency": {"financial_statement": None, "quote": None, "normalized_currency": None, "conversion_status": "unavailable"},
                "reports": {f: {s: [] for s in ("income", "balance", "cashflow")} for f in ("annual", "quarterly")},
                "coverage": {"statement_sets_available": 0, "expected_statement_sets": 6},
                "source": "Yahoo Finance via yfinance", "source_status": "unavailable",
                "official_validation_url": IDX_URL,
            })
        time.sleep(0.08)
    payload = {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "universe": "KOMPAS100",
        "universe_count": len(rows),
        "source": "Yahoo Finance via yfinance",
        "source_status": "provider_data_unverified",
        "official_validation_url": IDX_URL,
        "currency_policy": "Financial statement values are preserved in their reported statement currency. Quote currency is stored separately and is never used to infer statement currency. No implicit FX conversion is performed.",
        "period_policy": "Annual and quarterly provider periods are stored separately. Quarterly values are preserved as reported and are not assumed to be standalone quarters or YTD without source validation.",
        "errors": errors,
        "stocks": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUT.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    temporary.replace(OUT)
    print(f"Financial Statements: {len(rows)} issuers; {len(errors)} fetch errors; {OUT.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
