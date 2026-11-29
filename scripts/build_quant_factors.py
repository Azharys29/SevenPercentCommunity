#!/usr/bin/env python3
"""Build cross-sectional factor snapshots from existing SPC datasets only.

Scores are percentile ranks within the current KOMPAS100 snapshot.
No blended recommendation score is produced because source dates and
factor definitions differ. Quality remains unavailable until consistent
multi-year issuer fundamentals are wired into the terminal.
"""
import datetime as dt
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def percentile_rank(values, higher_is_better=True):
    """Tie-aware 0-100 cross-sectional percentile; missing values stay None."""
    clean = [number(v) for v in values]
    valid = [v for v in clean if v is not None]
    out = []
    for value in clean:
        if value is None:
            out.append(None)
            continue
        less = sum(v < value for v in valid)
        equal = sum(v == value for v in valid)
        rank = (less + (equal - 1) / 2) / max(len(valid) - 1, 1) * 100
        if len(valid) == 1:
            rank = 50.0
        if not higher_is_better:
            rank = 100 - rank
        out.append(round(max(0, min(100, rank)), 1))
    return out


def value_discount(avg_pe, current_pe):
    avg_pe, current_pe = number(avg_pe), number(current_pe)
    if avg_pe is None or current_pe is None or avg_pe <= 0 or current_pe <= 0:
        return None
    return round((avg_pe - current_pe) / avg_pe * 100, 2)


def build_rows(momentum, relative, value_gap, display, dividend=None):
    dividend = dividend or {"stocks": []}\n    maps = {}
    for key, payload in (
        ("momentum", momentum), ("relative", relative),
        ("value", value_gap), ("display", display)
    ):
        rows = payload.get("stocks", [])
        if key == "display":
            maps[key] = {x.get("ticker"): x for x in rows if x.get("ticker")}
        else:
            maps[key] = {x.get("ticker"): x for x in rows if x.get("ticker")}

    tickers = sorted(set(maps["momentum"]) | set(maps["relative"]) |
                     set(maps["value"]) | set(maps["display"]))
    raw = []
    for ticker in tickers:
        m = maps["momentum"].get(ticker, {})
        r = maps["relative"].get(ticker, {})
        v = maps["value"].get(ticker, {})
        d = maps["display"].get(ticker, {})\n        div = maps["dividend"].get(ticker, {})
        raw.append({
            "ticker": ticker,
            "name": m.get("name") or r.get("name") or v.get("name") or d.get("name") or ticker,
            "sector": m.get("sector") or r.get("sector") or v.get("sector") or d.get("sector") or "—",
            "momentum_raw": number(m.get("momentum_score")),
            "relative_strength_raw": number(r.get("rs_score")),
            "value_discount_pct": value_discount(v.get("avg_pe_3y"), v.get("current_pe")),
            "current_pe": number(v.get("current_pe")),
            "avg_pe_3y": number(v.get("avg_pe_3y")),
            "eps_growth_pct": number(v.get("eps_growth")),
            "beta": number(d.get("beta")),
            "daily_traded_value": (
                number(d.get("price")) * number(d.get("volume"))
                if number(d.get("price")) is not None and number(d.get("volume")) is not None
                else None
            ),
            "price": number(d.get("price")) or number(m.get("price")),
            "return_1m": number(d.get("return_1m")),
            "return_ytd": number(d.get("return_ytd")),
            "momentum_label": m.get("momentum_label"),
            "signal": m.get("signal"),
            "strength": m.get("strength"),\n            "quality_history": div.get("quality_history") or [],\n            "quality_data": div.get("quality_data") or {},
        })

    factor_specs = [
        ("momentum_score", "momentum_raw", True),
        ("relative_strength_score", "relative_strength_raw", True),
        ("value_score", "value_discount_pct", True),
        ("defensive_beta_score", "beta", False),
        ("activity_score", "daily_traded_value", True),
    ]
    for output_key, raw_key, higher in factor_specs:
        ranks = percentile_rank([row[raw_key] for row in raw], higher)
        for row, rank in zip(raw, ranks):
            row[output_key] = rank

    for row in raw:
        row["factor_coverage"] = sum(
            row[key] is not None for key in (
                "momentum_score", "relative_strength_score", "value_score",
                "defensive_beta_score", "activity_score"
            )
        )
        # Quality is deliberately null: the current data pack does not yet
        # contain a consistent, audited multi-year ROE/ROIC, leverage and FCF set.
        row["quality_score"] = None

    raw.sort(key=lambda x: (
        x["momentum_score"] is None,
        -(x["momentum_score"] or 0),
        x["ticker"]
    ))
    for i, row in enumerate(raw, 1):
        row["rank_momentum"] = i if row["momentum_score"] is not None else None
    return raw


def build_payload(momentum, relative, value_gap, display):
    rows = build_rows(momentum, relative, value_gap, display)
    factors = {
        "momentum": sum(x["momentum_score"] is not None for x in rows),
        "relative_strength": sum(x["relative_strength_score"] is not None for x in rows),
        "value": sum(x["value_score"] is not None for x in rows),
        "defensive_beta": sum(x["defensive_beta_score"] is not None for x in rows),
        "activity": sum(x["activity_score"] is not None for x in rows),
        "quality": sum(x["quality_score"] is not None for x in rows),
    }
    return {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "asof": {
            "momentum": momentum.get("asof"),
            "relative_strength": relative.get("asof"),
            "value_gap": value_gap.get("asof"),
            "display": display.get("asof"),
        },
        "universe": "KOMPAS100",
        "universe_count": len(rows),
        "factor_coverage": factors,
        "methodology": {
            "ranking": "Tie-aware cross-sectional percentile 0-100 within available KOMPAS100 rows",
            "momentum": "Existing SPC Momentum Score",
            "relative_strength": "Existing SPC Relative Strength Score",
            "value": "(3Y average P/E - current P/E) / 3Y average P/E; positive means discount to own historical average, not intrinsic undervaluation",
            "defensive_beta": "Inverse cross-sectional beta percentile; beta is market sensitivity, not total volatility",
            "activity": "Price x latest reported volume; single-snapshot traded-value proxy, not average liquidity",
            "quality": "Average cross-sectional percentiles of 3-5Y ROE, ROIC, FCF margin, inverse debt/equity and positive-FCF consistency; requires >=3 annual periods and >=3 available metrics. Financials excluded pending bank-specific model. Yahoo statement data is provider-derived and unverified until issuer filings are cross-checked.",
            "composite": "Not calculated: source dates and factor coverage differ; do not interpret missing factors as zero",
        },
        "notes": [
            "Factor scores are relative ranks, not probabilities of return.",
            "Value score compares current P/E with historical average P/E and does not establish fair value.",
            "Defensive beta score is a relative market-sensitivity proxy, not realized volatility.",
            "Activity score uses one reported volume snapshot and must not be treated as sustained liquidity.",
            "Quality is a provider-data diagnostic, not an audited score; verify annual statements against issuer/IDX filings. Financial-sector issuers are not scored pending a bank/insurer-specific model.",
        ],
        "stocks": rows,
    }


def main():
    names = ("momentum", "relative-strength", "value-gap", "display")
    payloads = [json.loads((DATA / f"{name}.json").read_text(encoding="utf-8")) for name in names]
    payload = build_payload(*payloads)
    out = DATA / "quant-factors.json"
    out.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"Quant Factors: {payload['universe_count']} rows; coverage {payload['factor_coverage']}")


if __name__ == "__main__":
    main()
