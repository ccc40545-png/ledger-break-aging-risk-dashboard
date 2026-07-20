"""
Generates two synthetic ledgers representing:
  - risk_booking_system.csv : the firm's internal risk book (Controllers' system of record)
  - source_factory.csv      : the upstream trade/settlement "factory" feed

The two should agree trade-for-trade. To simulate real reconciliation work,
~15% of records are deliberately perturbed (missing, amount mismatch,
date mismatch, or Dr/Cr sign flip) so the reconciliation script has
genuine breaks to detect, classify, and age.
"""
import csv
import random
from datetime import date, timedelta

random.seed(42)

ASSET_CLASSES = [
    "Equities",
    "Fixed Income",
    "Bank Loans - Par",
    "Bank Loans - Distressed",
    "Bank Loans - Trade Claims",
    "Derivatives - Swaps",
    "Derivatives - Options",
]

DESKS = ["Cash Equities", "Rates", "Loan Servicing", "Credit Trading", "Structured Products"]
CURRENCIES = ["USD", "EUR", "GBP", "INR"]

TODAY = date(2026, 7, 20)
START = TODAY - timedelta(days=25)

N_TRADES = 260
BREAK_RATE = 0.16

rows = []
for i in range(1, N_TRADES + 1):
    trade_id = f"TRD{i:05d}"
    trade_date = START + timedelta(days=random.randint(0, 25))
    asset_class = random.choice(ASSET_CLASSES)
    desk = random.choice(DESKS)
    ccy = random.choice(CURRENCIES)
    notional = round(random.uniform(50_000, 8_500_000), 2)
    side = random.choice(["Dr", "Cr"])
    rows.append({
        "trade_id": trade_id,
        "trade_date": trade_date.isoformat(),
        "asset_class": asset_class,
        "desk": desk,
        "currency": ccy,
        "notional": notional,
        "dr_cr": side,
    })

risk_book = [dict(r) for r in rows]
source_factory = [dict(r) for r in rows]

break_log = []
n_breaks = int(N_TRADES * BREAK_RATE)
break_trade_ids = random.sample([r["trade_id"] for r in rows], n_breaks)

break_types = ["missing_in_factory", "missing_in_riskbook", "amount_mismatch", "date_mismatch", "dr_cr_flip"]

for idx, tid in enumerate(break_trade_ids):
    btype = break_types[idx % len(break_types)]
    rb = next(r for r in risk_book if r["trade_id"] == tid)
    sf = next(r for r in source_factory if r["trade_id"] == tid)

    if btype == "missing_in_factory":
        source_factory.remove(sf)
    elif btype == "missing_in_riskbook":
        risk_book.remove(rb)
    elif btype == "amount_mismatch":
        delta = round(rb["notional"] * random.uniform(0.001, 0.04), 2)
        sf["notional"] = round(sf["notional"] + delta * random.choice([1, -1]), 2)
    elif btype == "date_mismatch":
        d = date.fromisoformat(sf["trade_date"]) + timedelta(days=random.choice([1, 2, 3]))
        sf["trade_date"] = d.isoformat()
    elif btype == "dr_cr_flip":
        sf["dr_cr"] = "Dr" if sf["dr_cr"] == "Cr" else "Cr"

    break_log.append({"trade_id": tid, "injected_break_type": btype})

fieldnames = ["trade_id", "trade_date", "asset_class", "desk", "currency", "notional", "dr_cr"]

with open("data/risk_booking_system.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    for r in sorted(risk_book, key=lambda x: x["trade_id"]):
        w.writerow(r)

with open("data/source_factory.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    for r in sorted(source_factory, key=lambda x: x["trade_id"]):
        w.writerow(r)

with open("data/_injected_breaks_answer_key.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["trade_id", "injected_break_type"])
    w.writeheader()
    w.writerows(break_log)

print(f"risk_booking_system.csv: {len(risk_book)} rows")
print(f"source_factory.csv: {len(source_factory)} rows")
print(f"Injected breaks: {len(break_log)}")
