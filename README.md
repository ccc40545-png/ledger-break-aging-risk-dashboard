# Ledger Break Aging & Risk Dashboard

A reconciliation engine and risk dashboard that mirrors the core control
function of a Controllers reconciliations desk: compare a firm's internal
**risk booking system** against an upstream **source factory** feed, find
every trade that doesn't agree, classify *why* it doesn't agree, age each
open break, and surface the ones carrying the most risk first.

Built as a portfolio project to demonstrate SQL, Python, and dashboard/data
visualization skills applied directly to a reconciliation and ledger
validation use case.

## Why this project

Reconciliation is not just "do the two numbers match" — it's identifying
*which* trades are missing on which side, *which* breaks are amount, date,
or Dr/Cr driven, *how long* each has been open, and *how much notional* is
sitting at risk while it stays unresolved. This project builds that full
pipeline end to end on realistic synthetic data.

## What it does

1. **Generates two ledgers** (`scripts/generate_data.py`) — a risk booking
   system and a source factory feed that should agree trade-for-trade
   across 260 trades spanning Equities, Fixed Income, Bank Loans (Par,
   Distressed, Trade Claims), and Derivatives (Swaps, Options). ~16% of
   records are deliberately perturbed to create realistic breaks.

2. **Reconciles via SQL** (`sql/`) — schema plus a query set that finds
   trades missing on each side, amount mismatches beyond a materiality
   tolerance, date mismatches, and Dr/Cr sign flips (the same root-cause
   pattern behind a classic opening-balance reconciliation error).

3. **Classifies and ages breaks in Python** (`scripts/reconcile.py`) —
   every open break is aged against the current date into buckets (0-2,
   3-5, 6-10, 10+ days) and tagged a risk severity (High/Medium/Low) based
   on notional size and age, then exported as a single JSON payload.

4. **Visualizes it** (`dashboard/index.html`) — an interactive dashboard
   showing match rate, notional at risk, breaks by asset class, breaks by
   aging bucket, breaks by type, breaks by severity, and a prioritized open
   break queue — the "transparency into key risk indicators" view a
   Controllers desk actually works from day to day.

## Tech stack

SQL (SQLite) · Python (csv, no external dependencies) · HTML/CSS/JS ·
Chart.js

## Repo structure

```
data/       risk_booking_system.csv, source_factory.csv, reconciliation_output.json
sql/        schema + reconciliation query set
scripts/    generate_data.py, reconcile.py
dashboard/  index.html (open directly in a browser, or serve via GitHub Pages)
```

## Run it yourself

```bash
python3 scripts/generate_data.py     # regenerate the sample ledgers
python3 scripts/reconcile.py         # rebuild data/reconciliation_output.json
python3 -c "import json; d=json.load(open('data/reconciliation_output.json')); \
  import shutil; \
  open('dashboard/data.js','w').write('const RECON_DATA = ' + json.dumps(d) + ';')"
# then open dashboard/index.html in a browser
```

## Sample output (current data)

- 260 trades, 85.4% straight-through match rate
- 38 open breaks, ~$112M notional at risk
- Break types: missing in factory, missing in risk book, amount mismatch,
  date mismatch, Dr/Cr flip

## Note on data

All trade data is synthetic and randomly generated for demonstration
purposes; it does not represent any real institution's books.
