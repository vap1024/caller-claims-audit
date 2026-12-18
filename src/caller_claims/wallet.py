"""FIFO realised and marked-to-book wallet PnL."""
from collections import defaultdict, deque
from .model import Trade

def wallet_pnl(trades, book):
    lots=defaultdict(deque); realised=0.0
    ordered=sorted(trades, key=lambda t:t.ts)
    for i,t in enumerate(ordered):
        if not isinstance(t, Trade): raise ValueError(f"record {i}: expected Trade")
        q=lots[t.asset]
        if t.side == "buy": q.append([t.amount,t.price])
        else:
            available=sum(x[0] for x in q)
            if t.amount > available+1e-12: raise ValueError(f"record {i} amount: sell exceeds open position")
            remaining=t.amount
            while remaining > 1e-12:
                lot=q[0]; closed=min(remaining,lot[0]); realised+=(t.price-lot[1])*closed
                lot[0]-=closed; remaining-=closed
                if lot[0] <= 1e-12: q.popleft()
    positions={}; unrealised=0.0; unpriced=False
    for asset,q in lots.items():
        amount=sum(x[0] for x in q)
        if amount <= 1e-12: continue
        cost=sum(a*p for a,p in q)/amount
        positions[asset]={"amount":amount,"average_cost":cost}
        mark=book.last(asset)
        if mark is None: unpriced=True
        else: unrealised+=(mark-cost)*amount
    if unpriced: unrealised_value=None
    else: unrealised_value=unrealised
    return {"realised_pnl":realised,"unrealised_pnl":unrealised_value,"total_pnl":None if unpriced else realised+unrealised,"open_positions":positions,"trade_count":len(trades),"unpriced_holdings":unpriced}
