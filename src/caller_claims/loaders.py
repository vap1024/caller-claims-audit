"""Strict JSON and CSV input loaders."""
import csv, json
from .model import Claim, Trade
from .prices import PriceBook

def _json(path):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, UnicodeError, json.JSONDecodeError) as e: raise ValueError(f"{path}: {e}") from None

def _rows(path):
    try:
        with open(path, newline="", encoding="utf-8") as f: return list(csv.DictReader(f))
    except (OSError, UnicodeError, csv.Error) as e: raise ValueError(f"{path}: {e}") from None

def _record(obj, cls, i, fields):
    if not isinstance(obj, dict): raise ValueError(f"record {i}: expected object")
    try: return cls(**{k: obj[k] for k in fields if k in obj})
    except (TypeError, ValueError) as e: raise ValueError(f"record {i}: {e}") from None

def load_claims(path):
    if str(path).lower().endswith(".csv"):
        raw=_rows(path); data=[]
        for i,r in enumerate(raw):
            for k in ("claim_id","caller","asset","direction","called_at","entry_price"):
                if k not in r or r[k] is None: raise ValueError(f"record {i} {k}: missing CSV column or cell")
            for k in ("called_at", "entry_price", "claimed_return_pct"):
                if k in r and r[k] != "":
                    try: r[k]=int(r[k]) if k == "called_at" else float(r[k])
                    except (TypeError, ValueError): raise ValueError(f"record {i} {k}: invalid number") from None
            if r.get("claimed_return_pct") == "": r["claimed_return_pct"]=None
            data.append(r)
    else: data=_json(path)
    if not isinstance(data, list): raise ValueError("claims: expected a list")
    return [_record(x, Claim, i, ("claim_id","caller","asset","direction","called_at","entry_price","claimed_return_pct")) for i,x in enumerate(data)]

def load_trades(path):
    data=_json(path)
    if not isinstance(data, list): raise ValueError("trades: expected a list")
    return [_record(x, Trade, i, ("ts","asset","side","amount","price")) for i,x in enumerate(data)]

def load_prices(path):
    if str(path).lower().endswith(".csv"):
        series={}
        for i,r in enumerate(_rows(path)):
            from pathlib import Path
            asset=r.get("asset") or Path(path).stem.upper()
            try: point=[int(r["ts"]), float(r["price"])]
            except (TypeError, ValueError, KeyError): raise ValueError(f"record {i}: ts/price: missing column/cell or invalid number") from None
            series.setdefault(asset, []).append(point)
    else: series=_json(path)
    if not isinstance(series, dict): raise ValueError("prices: expected an object")
    return PriceBook(series)
