from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from caller_claims.cli import _demo_data
from caller_claims.report import audit_report, render_demo
from caller_claims.wallet import wallet_pnl

claims, book, trades = _demo_data()
output=render_demo(audit_report(claims,book),wallet_pnl(trades,book))
(Path(__file__).parent/"demo_report.md").write_text(output+"\n",encoding="utf-8")
