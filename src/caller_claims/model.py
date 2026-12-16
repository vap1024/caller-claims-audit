"""Validated records used by the auditor."""
from dataclasses import dataclass
import math

def _text(value, field):
    if not isinstance(value, str) or not value.strip(): raise ValueError(f"{field}: expected non-empty string")
    return value

def _number(value, field, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value): raise ValueError(f"{field}: expected finite number")
    if positive and value <= 0: raise ValueError(f"{field}: expected positive number")
    return float(value)

def _timestamp(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0: raise ValueError(f"{field}: expected integer timestamp >= 0")
    return value

@dataclass(frozen=True)
class Claim:
    claim_id: str
    caller: str
    asset: str
    direction: str
    called_at: int
    entry_price: float
    claimed_return_pct: float | None = None
    def __post_init__(self):
        for name in ("claim_id", "caller", "asset"): _text(getattr(self, name), name)
        if self.direction not in ("long", "short"): raise ValueError("direction: expected 'long' or 'short'")
        _timestamp(self.called_at, "called_at"); _number(self.entry_price, "entry_price", True)
        if self.claimed_return_pct is not None: _number(self.claimed_return_pct, "claimed_return_pct")

@dataclass(frozen=True)
class Trade:
    ts: int
    asset: str
    side: str
    amount: float
    price: float
    def __post_init__(self):
        _timestamp(self.ts, "ts"); _text(self.asset, "asset")
        if self.side not in ("buy", "sell"): raise ValueError("side: expected 'buy' or 'sell'")
        _number(self.amount, "amount", True); _number(self.price, "price", True)
