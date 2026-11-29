#!/usr/bin/env python3
"""Build transparent cross-sectional factor snapshots from SPC data."""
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


def safe_average(values):
    vals = [number(x) for x in values]
    vals = [x for x in vals if x is not None]
    return sum(vals) / len(vals) if vals else None


def build_rows(momentum, relative, value_gap, display, dividend=None):
    dividend = dividend or {"stocks": []}
    maps = {}
    sources = {
        "momentum": momentum, "relative": relative, "value": value_gap,
        "display": display, "dividend": dividend,
    }
    for key, payload in sources.items():
        maps[key] = {x.get("ticker"): x for x in payload.get("stocks", []) if x.get("ticker")}

    tickers = sorted(set().union(*(set(x) for x in maps.values())))
    raw = []
    for ticker in tickers:
        m, r, v = (maps[k].get(ticker, {}) for k in ("momentum", "relative", "value"))
        d, div = maps["display"].get(ticker, {}), maps["dividend"].get(ticker, {})
        raw.append({
            "ticker": ticker,
            "name": m.get("name") or r.get("name") or v.get("name") or d.get("name") or ticker,
            "sector": m.get("sector") or r.get("sector") or v.get("sector") or d.get("sector") or "—",
            "momentum_raw": number(m.get("momentum_score")),
            "relative_strength_raw": number(r.get("rs_score")),
            "value_discount_pct": value_discount(v.get("avg_pe_3y"), v.get("current_pe")),
            "current_pe": number(v.get("current_pe")), "avg_pe_3y": number(v.get("avg_pe_3y")),
            "eps_growth_pct": number(v.get("eps_growth")), "beta": number(d.get("beta")),
            "daily_traded_value": number(d.get("price")) * number(d.get("volume"))
                if number(d.get("price")) is not None and number(d.get("volume")) is not None else None,
            "price": number(d.get("price")) or number(m.get("price")),
            "return_1m": number(d.get("return_1m")), "return_ytd": number(d.get("return_ytd")),
            "momentum_label": m.get("momentum_label"), "signal": m.get("signal"), "strength": m.get("strength"),
            "quality_history": div.get("quality_history") or [],
            "quality_data": div.get("quality_data") or {},
        })

    specs = [
        ("momentum_score", "momentum_raw", True),
        ("relative_strength_score", "relative_strength_raw", True),
        ("value_score", "value_discount_pct", True),
        ("defensive_beta_score", "beta", False),
        ("activity_score", "daily_traded_value", True),
    ]
    for out_key, raw_key, higher in specs:
        for row, rank in zip(raw, percentile_rank([x[raw_key] for x in raw], higher)):
            row[out_key] = rank

    for row in raw:
        row["factor_coverage"] = sum(row[k] is not None for k in (
            "momentum_score", "relative_strength_score", "value_score",
            "defensive_beta_score", "activity_score"))
        row["quality_score"] = None
        row["quality_status"] = "insufficient_history"

    # A distinct bank/insurer quality model is required; debt and FCF ratios
    # are not directly comparable with non-financial issuers.
    eligible = []
    metrics = {k: [] for k in ("roe", "roic", "fcf_margin", "debt_to_equity", "fcf_consistency")}
    for row in raw:
        hist = row["quality_history"]
        if row["sector"] == "Financials":
            row["quality_status"] = "unavailable_sector_model"
            continue
        if len(hist) < 3:
            row["quality_status"] = "insufficient_history"
            continue
        recent = hist[:5]
        raw_metrics = {
            "roe": safe_average([x.get("roe_pct") for x in recent]),
            "roic": safe_average([x.get("roic_pct") for x in recent]),
            "fcf_margin": safe_average([x.get("fcf_margin_pct") for x in recent]),
            "debt_to_equity": safe_average([x.get("debt_to_equity") for x in recent]),
            "fcf_consistency": (
                sum(x.get("positive_fcf") is True for x in recent) /
                sum(x.get("positive_fcf") is not None for x in recent) * 100
            ) if any(x.get("positive_fcf") is not None for x in recent) else None,
        }
        row["quality_raw"] = raw_metrics
        row["quality_periods"] = len(recent)
        eligible.append(row)
        for key, value in raw_metrics.items():
            metrics[key].append(value)

    rank_keys = {
        "roe": "quality_roe_score", "roic": "quality_roic_score",
        "fcf_margin": "quality_fcf_score", "debt_to_equity": "quality_leverage_score",
        "fcf_consistency": "quality_fcf_consistency_score",
    }
    ranked = {
        key: percentile_rank(values, higher_is_better=(key != "debt_to_equity"))
        for key, values in metrics.items()
    }
    for i, row in enumerate(eligible):
        scores = []
        for metric, out_key in rank_keys.items():
            score = ranked[metric][i]
            row[out_key] = score
            if score is not None:
                scores.append(score)
        row["quality_score"] = round(sum(scores) / len(scores), 1) if len(scores) >= 3 else None
        row["quality_status"] = "provider_data_unverified" if row["quality_score"] is not None else "insufficient_metric_coverage"

    raw.sort(key=lambda x: (x["momentum_score"] is None, -(x["momentum_score"] or 0), x["ticker"]))
    for i, row in enumerate(raw, 1):
        row["rank_momentum"] = i if row["momentum_score"] is not None else None
    return raw


def build_payload(momentum, relative, value_gap, display, dividend=None):
    rows = build_rows(momentum, relative, value_gap, display, dividend)
    coverage = {
        key: sum(x[f"{key}_score"] is not None for x in rows)
        for key in ("momentum", "relative_strength", "value", "defensive_beta", "activity", "quality")
    }
    return {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "asof": {"momentum": momentum.get("asof"), "relative_strength": relative.get("asof"),
                 "value_gap": value_gap.get("asof"), "display": display.get("asof"),
                 "fundamentals": (dividend or {}).get("generated")},
        "universe": "KOMPAS100", "universe_count": len(rows), "factor_coverage": coverage,
        "methodology": {
            "ranking": "Tie-aware cross-sectional percentile 0-100 within available KOMPAS100 rows",
            "momentum": "Existing SPC Momentum Score",
            "relative_strength": "Existing SPC Relative Strength Score",
            "value": "(3Y average P/E - current P/E) / 3Y average P/E; historical discount, not intrinsic value",
            "defensive_beta": "Inverse cross-sectional beta percentile; beta is market sensitivity, not total volatility",
            "activity": "Price x latest reported volume; one-session traded-value proxy, not average liquidity",
            "quality": "Average cross-sectional percentiles of 3-5Y ROE, ROIC, FCF margin, inverse debt/equity and positive-FCF consistency; >=3 annual periods and >=3 available metrics. Financials excluded pending sector-specific model. Yahoo statement data is provider-derived and unverified until issuer filings are cross-checked.",
            "composite": "Not calculated: source dates and factor coverage differ; missing factors are not zero",
        },
        "notes": [
            "Factor scores are relative ranks, not probabilities of return.",
            "Value score does not establish fair value.",
            "Defensive beta is a market-sensitivity proxy, not realized volatility.",
            "Activity uses one reported volume snapshot, not sustained liquidity.",
            "Quality is provider-derived and must be checked against issuer/IDX filings; financials are not scored pending a separate model.",
        ],
        "stocks": rows,
    }


def main():
    names = ("momentum", "relative-strength", "value-gap", "display")
    payloads = [json.loads((DATA / f"{name}.json").read_text(encoding="utf-8")) for name in names]
    div_path = DATA / "dividend-intelligence.json"
    dividend = json.loads(div_path.read_text(encoding="utf-8")) if div_path.exists() else {"stocks": []}
    payload = build_payload(*payloads, dividend)
    out = DATA / "quant-factors.json"
    out.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"Quant Factors: {payload['universe_count']} rows; coverage {payload['factor_coverage']}")


if __name__ == "__main__":
    main()
