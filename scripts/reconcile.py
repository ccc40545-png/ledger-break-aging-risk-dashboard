"""
reconcile.py
Break detection, aging, and risk classification engine.

Loads the two ledgers, finds every break (missing / amount / date / Dr-Cr),
ages each open break against today's date, tags a risk severity based on
notional size and age, and writes a single JSON payload the dashboard
renders directly (no server / live DB needed for the portfolio demo).
"""
import csv
import json
from datetime import date, datetime
from collections import defaultdict

TODAY = date(2026, 7, 20)
MATERIALITY_PCT = 0.005   # 0.5% amount-mismatch tolerance
HIGH_RISK_NOTIONAL = 2_000_000
AGING_BUCKETS = [(0, 2, "0-2 days"), (3, 5, "3-5 days"), (6, 10, "6-10 days"), (11, 9999, "10+ days")]


def load_csv(path):
    with open(path) as f:
        return {row["trade_id"]: row for row in csv.DictReader(f)}


def age_bucket(trade_date_str):
    d = date.fromisoformat(trade_date_str)
    age_days = (TODAY - d).days
    for lo, hi, label in AGING_BUCKETS:
        if lo <= age_days <= hi:
            return age_days, label
    return age_days, "10+ days"


def severity(notional, age_days):
    if notional >= HIGH_RISK_NOTIONAL and age_days > 5:
        return "High"
    if notional >= HIGH_RISK_NOTIONAL or age_days > 5:
        return "Medium"
    return "Low"


def main():
    rb = load_csv("data/risk_booking_system.csv")
    sf = load_csv("data/source_factory.csv")

    breaks = []

    all_ids = set(rb) | set(sf)
    for tid in all_ids:
        r, s = rb.get(tid), sf.get(tid)

        if r and not s:
            age_days, bucket = age_bucket(r["trade_date"])
            breaks.append(dict(trade_id=tid, asset_class=r["asset_class"], desk=r["desk"],
                                break_type="Missing in Source Factory", notional=float(r["notional"]),
                                trade_date=r["trade_date"], age_days=age_days, aging_bucket=bucket,
                                severity=severity(float(r["notional"]), age_days)))
        elif s and not r:
            age_days, bucket = age_bucket(s["trade_date"])
            breaks.append(dict(trade_id=tid, asset_class=s["asset_class"], desk=s["desk"],
                                break_type="Missing in Risk Book", notional=float(s["notional"]),
                                trade_date=s["trade_date"], age_days=age_days, aging_bucket=bucket,
                                severity=severity(float(s["notional"]), age_days)))
        elif r and s:
            notional_r, notional_s = float(r["notional"]), float(s["notional"])
            if abs(notional_r - notional_s) > MATERIALITY_PCT * notional_r:
                age_days, bucket = age_bucket(r["trade_date"])
                breaks.append(dict(trade_id=tid, asset_class=r["asset_class"], desk=r["desk"],
                                    break_type="Amount Mismatch",
                                    notional=round(abs(notional_r - notional_s), 2),
                                    trade_date=r["trade_date"], age_days=age_days, aging_bucket=bucket,
                                    severity=severity(abs(notional_r - notional_s), age_days),
                                    detail=f"Risk Book: {notional_r:,.2f} vs Factory: {notional_s:,.2f}"))
            if r["trade_date"] != s["trade_date"]:
                age_days, bucket = age_bucket(r["trade_date"])
                breaks.append(dict(trade_id=tid, asset_class=r["asset_class"], desk=r["desk"],
                                    break_type="Date Mismatch", notional=notional_r,
                                    trade_date=r["trade_date"], age_days=age_days, aging_bucket=bucket,
                                    severity=severity(notional_r, age_days),
                                    detail=f"Risk Book: {r['trade_date']} vs Factory: {s['trade_date']}"))
            if r["dr_cr"] != s["dr_cr"]:
                age_days, bucket = age_bucket(r["trade_date"])
                breaks.append(dict(trade_id=tid, asset_class=r["asset_class"], desk=r["desk"],
                                    break_type="Dr/Cr Flip", notional=notional_r,
                                    trade_date=r["trade_date"], age_days=age_days, aging_bucket=bucket,
                                    severity=severity(notional_r, age_days),
                                    detail=f"Risk Book: {r['dr_cr']} vs Factory: {s['dr_cr']}"))

    # ---- Aggregations for the dashboard ----
    total_trades = len(set(rb) | set(sf))
    matched_trades = total_trades - len({b["trade_id"] for b in breaks})

    by_type = defaultdict(lambda: {"count": 0, "notional": 0.0})
    for b in breaks:
        by_type[b["break_type"]]["count"] += 1
        by_type[b["break_type"]]["notional"] += b["notional"]

    by_asset_class = defaultdict(lambda: {"count": 0, "notional": 0.0})
    for b in breaks:
        by_asset_class[b["asset_class"]]["count"] += 1
        by_asset_class[b["asset_class"]]["notional"] += b["notional"]

    by_aging = defaultdict(lambda: {"count": 0, "notional": 0.0})
    for b in breaks:
        by_aging[b["aging_bucket"]]["count"] += 1
        by_aging[b["aging_bucket"]]["notional"] += b["notional"]

    by_severity = defaultdict(lambda: {"count": 0, "notional": 0.0})
    for b in breaks:
        by_severity[b["severity"]]["count"] += 1
        by_severity[b["severity"]]["notional"] += b["notional"]

    payload = {
        "as_of": TODAY.isoformat(),
        "kpi": {
            "total_trades": total_trades,
            "matched_trades": matched_trades,
            "match_rate_pct": round(100 * matched_trades / total_trades, 1),
            "open_breaks": len(breaks),
            "notional_at_risk": round(sum(b["notional"] for b in breaks), 2),
            "high_severity_breaks": by_severity.get("High", {}).get("count", 0),
        },
        "by_type": {k: {"count": v["count"], "notional": round(v["notional"], 2)} for k, v in by_type.items()},
        "by_asset_class": {k: {"count": v["count"], "notional": round(v["notional"], 2)} for k, v in by_asset_class.items()},
        "by_aging": {k: {"count": v["count"], "notional": round(v["notional"], 2)} for k, v in by_aging.items()},
        "by_severity": {k: {"count": v["count"], "notional": round(v["notional"], 2)} for k, v in by_severity.items()},
        "breaks": sorted(breaks, key=lambda b: (-{"High": 2, "Medium": 1, "Low": 0}[b["severity"]], -b["notional"])),
    }

    with open("data/reconciliation_output.json", "w") as f:
        json.dump(payload, f, indent=2)

    print(f"Total trades: {total_trades} | Matched: {matched_trades} ({payload['kpi']['match_rate_pct']}%)")
    print(f"Open breaks: {len(breaks)} | Notional at risk: {payload['kpi']['notional_at_risk']:,.2f}")
    print(f"High severity breaks: {payload['kpi']['high_severity_breaks']}")


if __name__ == "__main__":
    main()
