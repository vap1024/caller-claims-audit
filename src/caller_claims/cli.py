"""Command line interface."""
import argparse, sys
from pathlib import Path
from .loaders import load_claims, load_prices, load_trades
from .report import audit_report, json_text, render_demo
from .wallet import wallet_pnl

def _demo_data():
    base=Path(__file__).resolve().parents[2]/"examples"
    if not base.exists(): base=Path(__file__).resolve().parent/"demo_data"
    claims=load_claims(base/"claims.json"); book=load_prices(base/"prices.json"); trades=load_trades(base/"wallet_trades.json")
    return claims,book,trades

def main(argv=None):
    p=argparse.ArgumentParser(prog="caller-claims"); sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("audit"); a.add_argument("--claims",required=True); a.add_argument("--prices",required=True); a.add_argument("--claim-horizon",type=int,default=604800); a.add_argument("--tolerance",type=float,default=5.0)
    w=sub.add_parser("wallet"); w.add_argument("--trades",required=True); w.add_argument("--prices",required=True)
    sub.add_parser("demo")
    args=p.parse_args(argv)
    try:
        if args.command=="audit": print(json_text(audit_report(load_claims(args.claims),load_prices(args.prices),args.claim_horizon,args.tolerance)),end="")
        elif args.command=="wallet": print(json_text(wallet_pnl(load_trades(args.trades),load_prices(args.prices))),end="")
        else:
            claims,book,trades=_demo_data(); print(render_demo(audit_report(claims,book),wallet_pnl(trades,book)),end="\n")
    except (ValueError, TypeError, OSError, LookupError) as e:
        print(f"error: {e}",file=sys.stderr); return 2
    return 0

if __name__ == "__main__": raise SystemExit(main())
