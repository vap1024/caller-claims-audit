# Caller Claims Audit

An offline Python library and command line tool that audits recorded trading-call claims against a local price book. It answers: if every recorded call had been followed, what would the selected horizon returns have been?

All included examples are synthetic. The tool does not fetch data or contact external services.

## The three ideas

1. **Claims and price book.** Claims carry the entry price as recorded by the collector. For a requested time, the price book returns the final point whose timestamp is at or before that time. A lookup before the first point has no result.
2. **Horizon evaluation.** Returns are signed according to long or short direction. Every loaded claim remains in each summary denominator, including claims without a price at a horizon. Summary statistics use evaluated claims only. Percentiles use linear interpolation at position `(n - 1) * p`, equivalent to the common linear sample percentile method.
3. **Wallet PnL.** Public trades are matched FIFO by asset. Open lots are marked at the asset's final recorded price.

## Install and use

Requires Python 3.11 or newer. Install with `pip install .` and use the `caller-claims` command from any working directory.

```text
caller-claims audit --claims examples/claims.json --prices examples/prices.json
caller-claims audit --claims claims.csv --prices prices.csv --claim-horizon 604800 --tolerance 5
caller-claims wallet --trades examples/wallet_trades.json --prices examples/prices.json
caller-claims demo
```

Audit results are JSON on stdout. Input errors are reported to stderr with exit status 2; a completed audit exits 0 regardless of performance.

## Library use

```python
from caller_claims import Claim, PriceBook, evaluate_claim, wallet_pnl

book = PriceBook({"AAA": [[0, 100], [86400, 105]]})
claim = Claim("sample", "caller-a", "AAA", "long", 0, 100)
result = evaluate_claim(claim, book)
```

The public API also includes `Trade`, `audit_report`, and `summarise`.

## Input formats

Claims JSON is a list of objects with `claim_id`, `caller`, `asset`, `direction`, `called_at`, `entry_price`, and optional nullable `claimed_return_pct`. Claims CSV uses those same column names. Price JSON is an object mapping assets to arrays of `[ts, price]`. Price CSV has `asset,ts,price` columns. Wallet trades JSON is a list of objects with `ts`, `asset`, `side`, `amount`, and `price`. Timestamps are nonnegative integers; prices and amounts are positive finite numbers. Boolean and string numeric values are rejected.

## Demo

`python examples/run_demo.py` regenerates `examples/demo_report.md`. Rendering uses two decimal places for percentages and money and contains no clock-dependent data.

## Failure log / limitations

- Entry prices are taken as recorded. The tool cannot prove a claim was really posted at that time.
- Price lookup uses the last tick at or before the horizon, so thin series can stale-price an exit.
- FIFO is one accounting choice, not the only one.
- Fees, funding, and slippage are not modelled.
- Wallet analysis covers only trades the caller chose to make public.
- A price series must be strictly increasing; malformed input is rejected as a whole.
