"""Deterministic summaries and demo rendering."""
import json, statistics
from .evaluate import evaluate_claim

def percentile(values, p):
    xs=sorted(values)
    if not xs: return None
    pos=(len(xs)-1)*p; lo=int(pos); hi=min(lo+1,len(xs)-1); return xs[lo]+(xs[hi]-xs[lo])*(pos-lo)

def summarise(evaluations):
    horizons=sorted({h for e in evaluations for h in e.horizons},key=int); result={}
    for h in horizons:
        vals=[e.horizons[h]["return_pct"] for e in evaluations if e.horizons[h]["return_pct"] is not None]
        n=len(vals); insufficient=len(evaluations)-n
        result[h]={"claims_total":len(evaluations),"evaluated":n,"insufficient_data":insufficient,"wins":sum(x>0 for x in vals),"losses":sum(x<0 for x in vals),"flat":sum(x==0 for x in vals),"hit_rate":sum(x>0 for x in vals)/n if n else None,"mean_pct":statistics.mean(vals) if n else None,"median_pct":statistics.median(vals) if n else None,"p10_pct":percentile(vals,.1),"p90_pct":percentile(vals,.9),"discrepancies":sum(e.discrepancy_status=="discrepancy" for e in evaluations),"discrepancy_unknown":sum(e.discrepancy_status=="unknown" for e in evaluations)}
    return result

def audit_report(claims, book, claim_horizon=604800, tolerance=5.0):
    ev=[evaluate_claim(c,book,claim_horizon=claim_horizon,discrepancy_tolerance_pct=tolerance) for c in claims]
    ev.sort(key=lambda e:(e.caller,e.called_at,e.claim_id)); callers={}
    for e in ev: callers.setdefault(e.caller,[]).append(e)
    return {"claims":[e.to_dict() for e in ev],"callers":{k:summarise(v) for k,v in sorted(callers.items())},"overall":summarise(ev)}

def render_demo(audit, wallet):
    lines=["# Synthetic caller claims audit", "", "All values below use synthetic inputs. Percentages and PnL are rendered to two decimals.", "", "## Caller summary", "", "| Caller | Horizon | Evaluated / total | Hit rate | Mean return |", "|---|---:|---:|---:|---:|"]
    for caller, horizons in audit["callers"].items():
        for h,s in horizons.items():
            hit="—" if s["hit_rate"] is None else "%.2f%%" % (s["hit_rate"]*100)
            mean="—" if s["mean_pct"] is None else "%.2f%%" % s["mean_pct"]
            lines.append(f"| {caller} | {int(h)//86400}d | {s['evaluated']} / {s['claims_total']} | {hit} | {mean} |")
    unreal="unpriced" if wallet["unrealised_pnl"] is None else "%.2f" % wallet["unrealised_pnl"]
    total="unpriced" if wallet["total_pnl"] is None else "%.2f" % wallet["total_pnl"]
    lines += ["", "## Wallet", "", "- Realised PnL: %.2f" % wallet["realised_pnl"], f"- Unrealised PnL: {unreal}", f"- Total PnL: {total}", f"- Trades: {wallet['trade_count']}", ""]
    return "\n".join(lines)

def json_text(obj): return json.dumps(obj, indent=2, sort_keys=True, allow_nan=False)+"\n"
