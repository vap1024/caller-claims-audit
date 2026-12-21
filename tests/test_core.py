import json
from pathlib import Path

import pytest

from caller_claims import Claim, PriceBook, Trade, evaluate_claim, wallet_pnl
from caller_claims.loaders import load_claims, load_prices
from caller_claims.report import summarise


def claim(asset="AAA", direction="long", called=0, entry=100, claimed=None, name="x"):
    return Claim(name, "caller", asset, direction, called, entry, claimed)


def test_price_lookup_exact_timestamp():
    assert PriceBook({"AAA": [[10, 2], [20, 3]]}).lookup("AAA", 20) == 3


def test_price_lookup_between_points_uses_prior_tick():
    assert PriceBook({"AAA": [[10, 2], [20, 3]]}).lookup("AAA", 19) == 2


def test_price_lookup_before_first_fails():
    with pytest.raises(LookupError):
        PriceBook({"AAA": [[10, 2]]}).lookup("AAA", 9)


def test_long_return_sign():
    assert evaluate_claim(claim(), PriceBook({"AAA": [[10, 110]]}), horizons=(10,)).horizons["10"]["return_pct"] == pytest.approx(10)


def test_short_return_sign():
    assert evaluate_claim(claim(direction="short"), PriceBook({"AAA": [[10, 110]]}), horizons=(10,)).horizons["10"]["return_pct"] == pytest.approx(-10)


def test_flat_is_not_win_or_loss():
    s = summarise([evaluate_claim(claim(), PriceBook({"AAA": [[10, 100]]}), horizons=(10,))])["10"]
    assert (s["flat"], s["wins"], s["losses"]) == (1, 0, 0)


def test_insufficient_data_in_denominator_excluded_from_statistics():
    book = PriceBook({"AAA": [[10, 110]], "LATE": [[100, 90]]})
    ok = evaluate_claim(claim(), book, horizons=(10,))
    # At T=10 AAA resolves to 110, hence +10%; LATE has no tick at or before T=10.
    missing = evaluate_claim(claim(asset="LATE", entry=100), book, horizons=(10,))
    s = summarise([ok, missing])["10"]
    assert s["claims_total"] == 2 and s["evaluated"] == 1 and s["insufficient_data"] == 1
    assert s["mean_pct"] == pytest.approx(10)


def test_stale_price_is_evaluated_not_insufficient():
    e = evaluate_claim(claim(), PriceBook({"AAA": [[0, 100], [10, 110]]}), horizons=(20,))
    # T=20 uses the ts=10 tick (110): (110/100 - 1)*100 = +10%.
    assert e.horizons["20"]["return_pct"] == pytest.approx(10)
    assert e.horizons["20"]["status"] == "evaluated"


def test_hit_rate_none_when_zero_evaluated():
    s = summarise([evaluate_claim(claim(asset="MISSING"), PriceBook({}), horizons=(10,))])["10"]
    assert s["hit_rate"] is None


def test_statistics_known_sample_independent_percentiles():
    book = PriceBook({"AAA": [[0, 100], [1, 90], [2, 100], [3, 110], [4, 130]]})
    evaluations = [evaluate_claim(claim(called=i-1, name=str(i)), book, horizons=(1,)) for i in range(1, 5)]
    s = summarise(evaluations)["1"]
    # Returns are -10, 0, 10, 30. Mean=7.5, median=5. Linear p10 at .3=-7; p90 at 2.7=24.
    assert s["mean_pct"] == pytest.approx(7.5)
    assert s["median_pct"] == pytest.approx(5)
    assert s["p10_pct"] == pytest.approx(-7)
    assert s["p90_pct"] == pytest.approx(24)


def test_discrepancy_beyond_tolerance():
    assert evaluate_claim(claim(claimed=20), PriceBook({"AAA": [[10, 110]]}), horizons=(10,), claim_horizon=10, discrepancy_tolerance_pct=5).discrepancy_status == "discrepancy"


def test_short_discrepancy_uses_realised_short_return():
    e = evaluate_claim(claim(direction="short", claimed=-10), PriceBook({"AAA": [[10, 90]]}), horizons=(10,), claim_horizon=10, discrepancy_tolerance_pct=5)
    assert e.discrepancy_status == "discrepancy"


def test_discrepancy_tolerance_is_strict():
    book = PriceBook({"AAA": [[10, 110]]})
    equal = evaluate_claim(claim(claimed=15), book, horizons=(10,), claim_horizon=10, discrepancy_tolerance_pct=5)
    beyond = evaluate_claim(claim(claimed=15.000001), book, horizons=(10,), claim_horizon=10, discrepancy_tolerance_pct=5)
    assert equal.discrepancy_status == "ok"
    assert beyond.discrepancy_status == "discrepancy"


def test_discrepancy_within_tolerance():
    assert evaluate_claim(claim(claimed=12), PriceBook({"AAA": [[10, 110]]}), horizons=(10,), claim_horizon=10, discrepancy_tolerance_pct=5).discrepancy_status == "ok"


def test_discrepancy_unknown_when_claim_horizon_unavailable():
    assert evaluate_claim(claim(claimed=0), PriceBook({"AAA": [[100, 110]]}), horizons=(10,), claim_horizon=10).discrepancy_status == "unknown"


def test_discrepancy_not_claimed():
    assert evaluate_claim(claim(), PriceBook({"AAA": [[10, 110]]}), horizons=(10,)).discrepancy_status == "not_claimed"


def test_custom_claim_horizon_checked_outside_reported_horizons():
    e = evaluate_claim(claim(claimed=20), PriceBook({"AAA": [[30, 120]]}), horizons=(10,), claim_horizon=30, discrepancy_tolerance_pct=5)
    assert set(e.horizons) == {"10"} and e.discrepancy_status == "ok"


def test_fifo_full_close():
    b = PriceBook({"AAA": [[0, 110]]})
    result = wallet_pnl([Trade(1, "AAA", "buy", 2, 100), Trade(2, "AAA", "sell", 2, 110)], b)
    assert result["realised_pnl"] == pytest.approx(20)
    assert result["open_positions"] == {}


def test_fifo_partial_close_consumes_oldest_lot_first():
    b = PriceBook({"AAA": [[0, 130]]})
    trades = [Trade(1, "AAA", "buy", 2, 100), Trade(2, "AAA", "buy", 1, 120), Trade(3, "AAA", "sell", 2.5, 130)]
    result = wallet_pnl(trades, b)
    # FIFO: 2*(130-100) + .5*(130-120) = 65; newest-first would produce 75.
    assert result["realised_pnl"] == pytest.approx(65)
    assert result["open_positions"]["AAA"]["amount"] == pytest.approx(.5)
    assert result["open_positions"]["AAA"]["average_cost"] == pytest.approx(120)


def test_sell_exceeds_position_raises():
    with pytest.raises(ValueError, match="amount"):
        wallet_pnl([Trade(1, "AAA", "sell", 1, 2)], PriceBook({}))


def test_unpriced_holdings_have_none_unrealised_and_total():
    r = wallet_pnl([Trade(1, "BBB", "buy", 1, 2)], PriceBook({"AAA": [[0, 1]]}))
    assert r["unpriced_holdings"] and r["total_pnl"] is None and r["unrealised_pnl"] is None


def test_open_position_average_cost():
    r = wallet_pnl([Trade(1, "AAA", "buy", 2, 100), Trade(2, "AAA", "buy", 1, 130)], PriceBook({"AAA": [[0, 110]]}))
    assert r["open_positions"]["AAA"]["average_cost"] == pytest.approx(110)


def test_loader_rejects_boolean_number():
    with pytest.raises(ValueError, match="entry_price"):
        Claim("x", "c", "a", "long", 0, True)


def test_loader_rejects_string_number():
    with pytest.raises(ValueError, match="entry_price"):
        Claim("x", "c", "a", "long", 0, "3")


def test_loader_rejects_duplicate_timestamps_with_record():
    with pytest.raises(ValueError, match=r"AAA\[1\].ts"):
        PriceBook({"AAA": [[1, 2], [1, 3]]})


def test_loader_rejects_out_of_order_timestamps_with_record():
    with pytest.raises(ValueError, match=r"AAA\[1\].ts"):
        PriceBook({"AAA": [[2, 2], [1, 3]]})


def test_loader_rejects_bad_direction_with_field():
    with pytest.raises(ValueError, match="direction"):
        Claim("x", "c", "a", "up", 0, 2)


def test_loader_rejects_bad_side_with_field():
    with pytest.raises(ValueError, match="side"):
        Trade(0, "a", "hold", 1, 2)


def test_loader_rejects_missing_required_field_with_record_and_field(tmp_path):
    path = tmp_path / "claims.json"
    path.write_text(json.dumps([{"claim_id": "x", "caller": "c", "asset": "a", "direction": "long", "called_at": 0}]))
    with pytest.raises(ValueError, match=r"record 0:.*entry_price"):
        load_claims(path)


def test_claims_csv_loader_round_trip(tmp_path):
    path = tmp_path / "claims.csv"
    path.write_text("claim_id,caller,asset,direction,called_at,entry_price,claimed_return_pct\nx,c,AAA,long,0,100,12.5\n")
    c = load_claims(path)[0]
    assert (c.claim_id, c.entry_price, c.claimed_return_pct) == ("x", 100, 12.5)


def test_prices_csv_loader(tmp_path):
    path = tmp_path / "prices.csv"
    path.write_text("asset,ts,price\nAAA,0,100\nAAA,10,110\n")
    assert load_prices(path).lookup("AAA", 10) == 110


def test_cli_audit_exit_zero(capsys):
    from caller_claims.cli import main
    root = Path(__file__).resolve().parents[1]
    assert main(["audit", "--claims", str(root / "examples/claims.json"), "--prices", str(root / "examples/prices.json")]) == 0
    assert '"claims_total": 6' in capsys.readouterr().out


def test_cli_wallet_exit_zero_expected_pnl(capsys):
    from caller_claims.cli import main
    root = Path(__file__).resolve().parents[1]
    assert main(["wallet", "--trades", str(root / "examples/wallet_trades.json"), "--prices", str(root / "examples/prices.json")]) == 0
    assert json.loads(capsys.readouterr().out)["realised_pnl"] == pytest.approx(65)


def test_cli_malformed_input_exit_two_without_traceback(tmp_path, capsys):
    from caller_claims.cli import main
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    root = Path(__file__).resolve().parents[1]
    assert main(["audit", "--claims", str(bad), "--prices", str(root / "examples/prices.json")]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error:") and "Traceback" not in err


@pytest.mark.parametrize("prices", ['{"AAA": 5}', '{"AAA": null}'])
def test_cli_rejects_non_list_price_series(tmp_path, capsys, prices):
    from caller_claims.cli import main
    root = Path(__file__).resolve().parents[1]
    bad = tmp_path / "prices.json"
    bad.write_text(prices)
    assert main(["audit", "--claims", str(root / "examples/claims.json"), "--prices", str(bad)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error:") and "Traceback" not in err


def test_cli_rejects_short_claim_csv_row(tmp_path, capsys):
    from caller_claims.cli import main
    root = Path(__file__).resolve().parents[1]
    bad = tmp_path / "claims.csv"
    bad.write_text("claim_id,caller,asset,direction,called_at,entry_price,claimed_return_pct\nx,c,AAA,long\n")
    assert main(["audit", "--claims", str(bad), "--prices", str(root / "examples/prices.json")]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error:") and "Traceback" not in err


def test_cli_rejects_short_prices_csv_row(tmp_path, capsys):
    from caller_claims.cli import main
    root = Path(__file__).resolve().parents[1]
    bad = tmp_path / "prices.csv"
    bad.write_text("asset,ts,price\nAAA,0\n")
    assert main(["audit", "--claims", str(root / "examples/claims.json"), "--prices", str(bad)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error:") and "Traceback" not in err


def test_cli_demo_equals_committed_report(capsys):
    from caller_claims.cli import main
    root = Path(__file__).resolve().parents[1]
    assert main(["demo"]) == 0
    assert capsys.readouterr().out == (root / "examples/demo_report.md").read_text()


def test_run_demo_reproduces_report_byte_for_byte(tmp_path):
    root = Path(__file__).resolve().parents[1]
    before = (root / "examples/demo_report.md").read_bytes()
    import subprocess, sys
    subprocess.run([sys.executable, str(root / "examples/run_demo.py")], check=True, cwd=root)
    assert (root / "examples/demo_report.md").read_bytes() == before
