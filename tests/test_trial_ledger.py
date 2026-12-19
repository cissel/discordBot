import csv
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from python import pnlLedger as ledger


START = "2026-11-17T14:30:00Z"
TRIAL = "SOXL RL trial"


def fill(i, symbol="SOXL", side="buy", price=10, ts=START):
    return dict(id=str(i), activity_type="FILL", symbol=symbol, transaction_time=ts,
                side=side, qty="1", price=str(price))


class TrialLedger(unittest.TestCase):
    def report(self, acts, positions=None, marker_text=None):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = root / "marker.json"
            marker.write_text(marker_text or '{"symbol":"SOXL","trial_start_utc":"2026-11-17T09:30:00-05:00"}')
            output = io.StringIO()
            with patch.multiple(ledger, TRIAL_MARKER=marker,
                                LEDGER_CSV=root / "ledger", DAILY_CSV=root / "daily",
                                HISTORY_CSV=root / "history", alpaca_headers=lambda: {},
                                refresh_fills=lambda h: (acts, 0), get_positions=lambda h: positions or {},
                                get_account=lambda h: {"equity": "1000"},
                                daily_closes=lambda *a: {START[:10]: 12}), redirect_stdout(output):
                ledger.main(["--no-chart"])
            with (root / "ledger").open() as f:
                rows = {r["strategy"]: r for r in csv.DictReader(f)}
            return rows, output.getvalue()

    def test_posted_fees_follow_trade_day_and_instrument(self):
        def fee(kind, usd):
            return dict(id="20261117000000000::" + kind, activity_type="FEE",
                        transaction_time=("2026-11-17T21:32:00Z" if kind in ("OCC", "ORF")
                                          else "2026-11-18T01:05:00Z"),
                        sub_type=kind, net_amount=usd)

        rows, _ = self.report([
            fill(1, side="sell"), fill(2, "SPY", "sell"),
            fill(3, "TQQQ", "sell", ts="2026-11-17T14:29:00Z"),
            fill(4, "SPY261120P00700000", "sell"), fill(5, "AAPL", ts="2026-11-11T14:30:00Z"),
            fee("CAT", -3), fee("REG", -6), fee("OCC", -1), fee("ORF", -1),
        ])
        self.assertEqual(float(rows[TRIAL]["fees"]), -3)
        self.assertEqual(float(rows["SPY autopilot"]["fees"]), -3)
        self.assertEqual(float(rows["Vol book (IC)"]["fees"]), -2)
        self.assertEqual(float(rows["legacy/manual"]["fees"]), 0)

    def test_option_settlement_fees_dont_leak_to_trial(self):
        rows, _ = self.report([fill(1, side="sell"), fill(2, "SPY261120P00700000", "sell"),
                               *[dict(id=str(i), activity_type="FEE", transaction_time=START,
                                      sub_type=kind, net_amount=-1)
                                 for i, kind in enumerate(("ORF", "TAF", "REG"), 3)]])
        self.assertEqual(float(rows[TRIAL]["fees"]), 0)
        self.assertEqual(float(rows["Vol book (IC)"]["fees"]), -3)

    def test_guard_flags_uncovered_fills_and_positions_not_old_history(self):
        rows, text = self.report([fill(1, "GME", ts="2026-10-19T15:00:00Z"),
                                  fill(2, "TQQQ"), fill(3, "SPY"), fill(4)],
                                 {"ETH/USD": {"qty": "0.2"}, "SOXL": {"qty": "1"}})
        self.assertIn("WARNING", text)
        warning = text.split("WARNING")[1].splitlines()[0]
        self.assertIn("TQQQ", warning)
        self.assertIn("ETH/USD", warning)
        self.assertNotIn("GME", warning)
        self.assertNotIn("SOXL", warning)
        self.assertEqual(set(rows), {TRIAL, "SPY autopilot"})

    def test_invalid_marker_warns_without_attributing_soxl(self):
        rows, text = self.report([fill(1), fill(2, "SPY")], marker_text="{}")
        self.assertEqual(set(rows), {"SPY autopilot"})
        self.assertIn("WARNING: SOXL trial marker", text)

    def test_dropped_only_cache_still_warns(self):
        rows, text = self.report([fill(1, "GME")])
        self.assertFalse(rows)
        self.assertIn("WARNING: unaccounted dropped-symbol activity: GME", text)

    def test_unmatched_fee_does_not_prevent_trial_reporting(self):
        rows, _ = self.report([fill(1), dict(id="2", activity_type="FEE", transaction_time=START,
                                             sub_type="REG", net_amount=-1)])
        self.assertEqual(float(rows[TRIAL]["fees"]), 0)
        self.assertEqual(float(rows["legacy/manual"]["fees"]), -1)

    def test_only_trial_fills_in_separate_report_row(self):
        rows, text = self.report([
            fill(1, ts="2026-11-17T14:29:59.999999Z", price=100),
            fill(2), fill(3, side="sell", price=11), fill(4), fill(5, "SPY"),
        ], {"SOXL": {"qty": "1"}})
        self.assertEqual(set(rows), {TRIAL, "SPY autopilot"})
        row = rows[TRIAL]
        self.assertEqual(row["fills"], "3")
        self.assertEqual(float(row["realized"]), 1)
        self.assertEqual(float(row["unrealized"]), 2)
        self.assertEqual(row["inventory"], "1 SOXL")
        self.assertIn(TRIAL, text.split("LIVE TOTAL")[1])
        self.assertIn("1 SOXL", text)
        self.assertEqual(text.split("LIVE TOTAL")[1].splitlines()[0].split(),
                         ["1", "0.00", "0.00", "0.00", "0.00"])
