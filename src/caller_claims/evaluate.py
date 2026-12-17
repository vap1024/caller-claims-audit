"""Claim horizon evaluation."""
from dataclasses import asdict, dataclass
from .model import Claim

@dataclass(frozen=True)
class Evaluation:
    claim_id: str
    caller: str
    asset: str
    direction: str
    called_at: int
    horizons: dict
    discrepancy_status: str
    def to_dict(self): return asdict(self)

def evaluate_claim(claim: Claim, book, horizons=(86400, 604800, 2592000), claim_horizon=604800, discrepancy_tolerance_pct=5.0):
    results={}
    for h in horizons:
        try:
            exit_price=book.lookup(claim.asset, claim.called_at+h)
            ret=(exit_price/claim.entry_price-1)*100 if claim.direction == "long" else (1-exit_price/claim.entry_price)*100
            results[str(h)]={"return_pct": ret, "status":"evaluated"}
        except LookupError: results[str(h)]={"return_pct":None,"status":"insufficient_data"}
    if claim.claimed_return_pct is None: status="not_claimed"
    else:
        try:
            price=book.lookup(claim.asset, claim.called_at+claim_horizon)
            actual=(price/claim.entry_price-1)*100 if claim.direction == "long" else (1-price/claim.entry_price)*100
        except LookupError: status="unknown"
        else: status="discrepancy" if abs(claim.claimed_return_pct-actual) > discrepancy_tolerance_pct else "ok"
    return Evaluation(claim.claim_id,claim.caller,claim.asset,claim.direction,claim.called_at,results,status)
