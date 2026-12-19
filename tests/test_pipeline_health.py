import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from python import pipeline_health as health


class HealthTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(health, 'ROOT', self.root))
        self.enterContext(patch.object(health, '_now', return_value=datetime.fromisoformat('2026-12-20T14:00:00-05:00')))
        self.report = self.root / 'outputs/metrics/pipeline_health.json'

    def put(self, name, text, day=18):
        path = self.root / 'outputs/markets' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        stamp = datetime.fromisoformat(f'2026-12-{day:02}T18:00:00-05:00').timestamp()
        os.utime(path, (stamp, stamp))

    def test_report_replaced_atomically(self):
        self.report.parent.mkdir(parents=True)
        self.report.write_text('old')
        with self.report.open() as previous:
            issues, metrics = health.run_health()
            self.assertEqual(previous.read(), 'old')
        self.assertEqual(json.loads(self.report.read_text()), metrics)
        self.assertEqual(metrics['issues'], issues)

    def test_failed_replace_keeps_prior_report(self):
        self.report.parent.mkdir(parents=True)
        self.report.write_text('old')
        with patch.object(os, 'replace', side_effect=PermissionError):
            issues, _ = health.run_health()
        self.assertIn('report', ' '.join(issues))
        self.assertEqual(self.report.read_text(), 'old')
        self.assertEqual(list(self.report.parent.iterdir()), [self.report])

    def test_daily_freshness_uses_content_and_completed_weekdays(self):
        paths = ['cache/alternative_data_daily', 'cache/alt_data2_daily', 'cache/google_trends_daily',
                 'cache/spy_gex_daily', '../features/markets/spy_features', 'spy_trade_log', 'pnl_ledger_daily']
        for day in ('2026-12-01', '2026-12-18'):
            for path in paths:
                self.put(path + '.csv', f'date,value\n2026-11-30,\n{day},1\n')
            issues, metrics = health.run_health()
            for path in paths:
                name = Path(path).name
                self.assertEqual(any(name + ' stale' in i for i in issues), day.endswith('01'), issues)
                source = metrics['sources'][name]
                self.assertEqual(source['rows'], 2)
                self.assertEqual(source['latest_observation'], day)
                self.assertEqual(source['missing_rates']['value'], 0.5)
                for key in ('mtime', 'producer', 'consumers', 'expected_interval', 'last_change'):
                    self.assertTrue(source[key])
                self.assertIn('lag_weekdays', source)
        self.assertFalse(any('report' in i for i in issues))

    def test_latest_earnings_missing_even_when_date_advances(self):
        self.put('../features/markets/spy_features.csv', 'date,earnings_season_flag\n2026-12-17,0\n2026-12-18,NaN\n')
        issues, metrics = health.run_health()
        for key in ('days_to_earnings_season', 'earnings_season_flag'):
            self.assertIn(key, ' '.join(issues))
        self.assertEqual(metrics['sources']['spy_features']['missing_rates']['days_to_earnings_season'], 1)

    def test_approval_flat_despite_changing_other_fields(self):
        data = 'date,pres_approval,x\n2026-09-01,42,0\n2026-09-02,43,1\n2026-12-18,43.0,2\n'
        self.put('cache/alt_data2_daily.csv', data)
        issues, metrics = health.run_health()
        self.assertIn('pres_approval frozen', ' '.join(issues))
        self.assertEqual(metrics['sources']['alt_data2_daily']['approval_last_change'], '2026-09-02')
        self.put('cache/alt_data2_daily.csv', data.replace('43.0', '44'))
        self.assertNotIn('pres_approval frozen', ' '.join(health.run_health()[0]))

    def test_snapshot_freshness_not_last_trade_time(self):
        for day in (4, 18):
            self.put('alpaca_fills_cache.csv', 'id,activity_type,transaction_time,symbol,qty,price,side\n1,FILL,2026-12-01T16:01:00Z,SPY,1,1,buy\n', day)
            self.put('pnl_ledger.csv', 'strategy,last_fill,fills\nSPY autopilot,2026-12-01,1\n', day)
            issues, metrics = health.run_health()
            for key in ('alpaca_fills_cache', 'pnl_ledger'):
                self.assertEqual(key + ' stale' in ' '.join(issues), day == 4)
                self.assertEqual(metrics['sources'][key]['rows'], 1)

    def trial(self, rows, count=None, local=None):
        self.put('mm_rl_trial_marker.json', json.dumps({'symbol': 'SOXL', 'trial_start_utc': '2026-12-01T14:30:00Z'}))
        self.put('alpaca_fills_cache.csv', 'id,activity_type,symbol,transaction_time,side,qty,price\n' +
                 ''.join(f'{i},FILL,SOXL,{stamp},{side},1,{price}\n' for i, stamp, side, price in rows))
        self.put('mm_fills_log_SOXL.csv', 'activity_id,symbol,filled_at,side,qty,filled_avg_price\n' +
                 ''.join(f'{i},SOXL,{stamp},{side},1,{price}\n' for i, stamp, side, price in (rows if local is None else local)))
        ledger = 'strategy,last_fill,fills\nSPY autopilot,2026-12-01,1\n'
        if count is not None:
            ledger += f'SOXL RL trial,2026-12-18,{count}\n'
        self.put('pnl_ledger.csv', ledger)
        return health.run_health()

    def test_dropped_trial_only_counts_post_marker(self):
        rows = [('old', '2026-12-01T14:29:59Z', 'sell', 10), ('new', '2026-12-01T14:30:00.001Z', 'buy', 20)]
        for count in (None, 0, 1):
            issues, metrics = self.trial(rows, count)
            self.assertEqual('SOXL ledger' in ' '.join(issues), count != 1)
            self.assertEqual(metrics['trial']['broker_fills'], 1)

    def test_missing_local_by_activity_id_not_net_count(self):
        rows = [('a', '2026-12-18T15:00:00Z', 'buy', 30), ('b', '2026-12-18T15:00:01Z', 'sell', 30)]
        issues, metrics = self.trial(rows, 2, [rows[1], ('c', *rows[0][1:])])
        self.assertIn('missing 1 local', ' '.join(issues))
        self.assertEqual(metrics['trial']['missing_local_fills'], 1)
        self.assertNotIn('missing 1 local', ' '.join(self.trial(rows, 2)[0]))

    def test_broker_fifo_loss_stop_even_if_local_incomplete(self):
        rows = [('a', '2026-12-01T15:00:00Z', 'sell', 50), ('b', '2026-12-01T15:01:00Z', 'buy', 200)]
        issues, metrics = self.trial(rows[::-1], 2, [])
        self.assertIn('SOXL trial STOP', ' '.join(issues))
        self.assertEqual(metrics['trial']['worst_day'], -150)
        self.assertEqual(metrics['trial']['breaches'], ['daily loss'])

    def test_cumulative_and_duration_stops(self):
        rows = []
        for day in range(1, 11):
            rows.extend([(str(day)+'a', f'2026-12-{day:02}T15:00:00Z', 'buy', 40),
                         (str(day)+'b', f'2026-12-{day:02}T15:01:00Z', 'sell', 10)])
        _, metrics = self.trial(rows, 20)
        self.assertEqual(set(metrics['trial']['breaches']), {'cumulative loss', '10 fill days'})
        self.assertEqual(metrics['trial']['realized'], -300)

    def test_cli_nonzero_when_inputs_missing(self):
        with patch('builtins.print'):
            self.assertEqual(health.main(), 1)

    def test_short_sale_is_a_sell(self):
        rows = [('a', '2026-12-01T15:00:00Z', 'sell_short', 50), ('b', '2026-12-01T15:01:00Z', 'buy', 45)]
        self.assertEqual(self.trial(rows, 2)[1]['trial']['realized'], 5)

    def test_stale_broker_contents_when_local_ahead(self):
        rows = [('a', '2026-12-01T15:00:00Z', 'buy', 50)]
        issues, _ = self.trial(rows, 1, rows + [('b', '2026-12-18T16:00:00Z', 'sell', 50)])
        self.assertIn('alpaca_fills_cache stale', ' '.join(issues))

    def test_intraday_local_fills_not_yet_due_in_evening_cache(self):
        rows = [('a', '2026-12-17T15:00:00Z', 'buy', 50)]
        with patch.object(health, '_now', return_value=datetime.fromisoformat('2026-12-18T14:00:00-05:00')):
            issues, _ = self.trial(rows, 1, rows + [('b', '2026-12-18T16:00:00Z', 'sell', 50)])
            self.assertNotIn('alpaca_fills_cache stale', ' '.join(issues))