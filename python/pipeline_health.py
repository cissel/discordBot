"""Local-only pipeline audit. No trading imports, API calls or notifications."""
import csv
import json
import os
from collections import deque
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from itertools import groupby
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ET = ZoneInfo('America/New_York')


def _now():
    return datetime.now(ET)


# Weekday grace covers a market holiday; Trends is fetched less often and
# shifted +2 business days by buildSpyFeatures. GEX publishes after close.
DAILY = {
    'cache/alternative_data_daily': ('fetchAlternativeData.py', 'buildSpyFeatures.py', 1),
    'cache/alt_data2_daily': ('fetchAlternativeData2.py / fetchAltData2.py', 'buildSpyFeatures.py', 1),
    'cache/google_trends_daily': ('fetchGoogleTrends.py', 'buildSpyFeatures.py', 4),
    'cache/spy_gex_daily': ('fetchGexDaily.py', 'buildSpyFeatures.py', 2),
    '../features/markets/spy_features': ('buildSpyFeatures.py', 'predictSpy.py', 1),
    'spy_trade_log': ('tradeSpy.py', 'spyModelWatchdog.py', 1),
    'pnl_ledger_daily': ('pnlLedger.py', 'pnlLedgerChart.R', 1),
}


def _source(path, producer, consumer, lag, sources, interval='weekday'):
    info = sources[path.stem] = dict(producer=producer, consumers=[consumer],
        expected_interval=interval, lag_weekdays=lag, rows=0, latest_observation=None,
        mtime=None, last_change=None, missing_rates={})
    info['mtime'] = datetime.fromtimestamp(path.stat().st_mtime, ET).isoformat()
    return info


def _due(now):
    # Expect the day's final outputs only after the evening ledger run.
    due = now.date() - timedelta(days=int(now.hour < 19))
    while due.weekday() >= 5:
        due -= timedelta(days=1)
    return due


def _freshness(info, name, day, now, issues):
    due = _due(now)
    weeks, extra = divmod(max(0, (due - day).days), 7)
    age = weeks * 5 + sum((due - timedelta(days=i)).weekday() < 5 for i in range(extra))
    info['age_weekdays'] = age
    if age > info['lag_weekdays']:
        issues.append(f"{name} stale ({day}); check {info['producer']}")


def _daily(path, info, now, issues):
    with path.open(newline='') as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader)
        index = header.index('date')
        rows = sorted((date.fromisoformat(row[index]), row) for row in reader if row)
    day, latest = rows[-1]
    info.update(rows=len(rows), latest_observation=str(day))
    _freshness(info, path.stem, day, now, issues)
    recent = rows[-21:]
    info['missing_window_rows'] = len(recent)
    for i, field in enumerate(header):
        if i != index:
            missing = sum(_empty(row[i]) for _, row in recent)
            info['missing_rates'][field] = round(missing / len(recent), 4)
    previous = None
    for stamp, row in rows:
        values = row[:index] + row[index+1:]
        if values != previous:
            info['last_change'] = str(stamp)
            previous = values

    if path.stem in ('spy_features', 'alt_data2_daily'):
        missing_fields = []
        for field in ('earnings_season_flag', 'days_to_earnings_season'):
            if field not in header or _empty(latest[header.index(field)]):
                missing_fields.append(field)
                info['missing_rates'].setdefault(field, 1.0)
        if missing_fields:
            issues.append(f"{path.stem} {day} missing {', '.join(missing_fields)}; check alt_data2 join")

    if path.stem == 'alt_data2_daily':
        if 'pres_approval' not in header or _empty(latest[header.index('pres_approval')]):
            issues.append('alt_data2_daily missing pres_approval; check polling input')
            return
        col = header.index('pres_approval')
        previous, changed = None, day
        for stamp, row in rows:
            if not _empty(row[col]) and float(row[col]) != previous:
                changed, previous = stamp, float(row[col])
        info['approval_last_change'] = str(changed)
        if (day - changed).days >= 45:
            issues.append(f'pres_approval frozen since {changed}; review alt_data2 polling anchors')


def _empty(value):
    return value.strip().lower() in ('', 'na', 'nan', 'none', 'null', 'n/a')


def _timestamp(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError('expected offset')
    return stamp.astimezone(ET)


def _snapshot(path, info, now, issues, start):
    fills = {}
    recorded = 0
    local = path.stem == 'mm_fills_log_SOXL'
    if not local:
        _freshness(info, path.stem, date.fromisoformat(info['mtime'][:10]), now, issues)
    ledger = path.stem == 'pnl_ledger'
    latest = ''
    missing = 0
    with path.open(newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        field = 'last_fill' if ledger else ('filled_at' if local else 'transaction_time')
        for row in reader:
            info['rows'] += 1
            if not ledger and row.get('activity_type', 'FILL') != 'FILL':
                continue
            stamp = row[field]
            if ledger:
                if 'SOXL' in row['strategy'].upper():
                    recorded += int(row['fills'])
            elif start and row['symbol'] == 'SOXL':
                when = _timestamp(stamp)
                if when >= start:
                    ident = row['activity_id' if local else 'id']
                    if local:
                        fills[ident] = when
                        latest = max(latest, stamp)
                        continue
                    price = Decimal(row['price'])
                    qty = Decimal(row['qty'])
                    side = row['side']
                    if not ident or side not in ('buy', 'sell', 'sell_short') or not (0 < qty < 1e12 and 0 < price < 1e12):
                        raise ValueError('invalid fill')
                    fills[ident] = (when, qty if side == 'buy' else -qty, price)
            if _empty(stamp):
                missing += 1
            else:
                latest = max(latest, stamp)
    if not info['rows'] and not local:
        raise ValueError('empty snapshot')
    info.update(latest_observation=latest or None, last_change=latest or None,
                missing_rates={field: missing / max(1, info['rows'])})
    return recorded if ledger else fills


def _fifo(rows):
    """Realized dollars before fees, including partial closes and reversals."""
    lots = deque()
    pnl = Decimal(0)
    for _, qty, price in rows:
        while qty and lots and (lots[0][0] > 0) != (qty > 0):
            held, cost = lots.popleft()
            closed = held if abs(held) <= abs(qty) else -qty
            pnl += closed * (price - cost)
            qty += closed
            if held != closed:
                lots.appendleft((held - closed, cost))
        if qty:
            lots.append((qty, price))
    return pnl


def _stops(fills, trial, issues):
    rows = sorted(fills.values(), key=lambda r: r[0])
    daily = [_fifo(group) for _, group in groupby(rows, key=lambda r: r[0].date())]
    worst = min(daily, default=0)
    breaches = []
    if worst <= -150:
        breaches.append('daily loss')
    realized = _fifo(rows)
    if realized <= -300:
        breaches.append('cumulative loss')
    if len(daily) >= 10:
        breaches.append('10 fill days')
    trial.update(worst_day=float(worst), realized=float(realized), fill_days=len(daily), breaches=breaches)
    if breaches:
        issues.append(f"SOXL trial STOP ({', '.join(breaches)}); review mmRlTrialMonitor.py")


def run_health() -> tuple[list[str], dict]:
    """Return alerts and the JSON-ready report. Run off the Discord event loop.

    Daily missing rates use the latest 21 rows. Snapshot freshness uses mtime
    (quiet accounts need not trade); last_change there is the latest fill.
    Stops use broker-cache FIFO before fees, resetting lots for each day only
    for the daily limit, matching the trial monitor's window definitions.
    """
    now = _now()
    issues = []
    metrics = {'generated_at': now.isoformat(), 'issues': issues, 'sources': {}}
    markets = ROOT / 'outputs/markets'
    for key, spec in DAILY.items():
        path = markets / (key + '.csv')
        try:
            info = _source(path, *spec, metrics['sources'])
            _daily(path, info, now, issues)
        except (OSError, ValueError, IndexError, StopIteration, csv.Error) as exc:
            issues.append(f'{path.stem} unreadable ({type(exc).__name__}); check {spec[0]}')
    snapshots = {}
    trial = metrics['trial'] = {}
    start = None
    try:
        marker = json.loads((markets / 'mm_rl_trial_marker.json').read_text())
        if marker['symbol'] != 'SOXL':
            raise ValueError('unexpected symbol')
        start = _timestamp(marker['trial_start_utc'])
        trial['start'] = start.isoformat()
    except (OSError, TypeError, ValueError, KeyError):
        issues.append('Check mm_rl_trial_marker.json; SOXL trial unavailable')
    for name, producer, consumer, interval in [
        ('alpaca_fills_cache', 'pnlLedger.py', 'pnlLedger.py', 'weekday'),
        ('pnl_ledger', 'pnlLedger.py', 'P&L dashboard', 'weekday'),
        ('mm_fills_log_SOXL', 'marketMaker.py', 'mmRlTrialMonitor.py', 'per fill'),
    ]:
        path = markets / (name + '.csv')
        try:
            info = _source(path, producer, consumer, 1, metrics['sources'], interval)
            snapshots[name] = _snapshot(path, info, now, issues, start)
        except (OSError, TypeError, ValueError, InvalidOperation, KeyError, AttributeError, csv.Error) as exc:
            issues.append(f'{name} unreadable ({type(exc).__name__}); check {producer}')
    broker = snapshots.get('alpaca_fills_cache')
    recorded = snapshots.get('pnl_ledger')
    if start and broker is not None:
        _stops(broker, trial, issues)
        trial.update(broker_fills=len(broker), ledger_fills=recorded)
        if recorded is not None and len(broker) > recorded:
            issues.append(f'SOXL ledger missing {len(broker)-recorded}/{len(broker)} trial fills; check pnlLedger.py attribution')
        local = snapshots.get('mm_fills_log_SOXL')
        if local is not None:
            due = _due(now)
            last_due = max((t for t in local.values() if t.date() <= due), default=None)
            if last_due and (not broker or last_due > max(r[0] for r in broker.values())):
                issues.append('alpaca_fills_cache stale vs newer local SOXL fills; check pnlLedger.py refresh')
            missing = sum(ident not in local for ident in broker)
            trial.update(local_fills=len(local), missing_local_fills=missing)
            if missing:
                issues.append(f'SOXL missing {missing} local trial fills; reconcile activity IDs with broker cache')
    report = ROOT / 'outputs/metrics/pipeline_health.json'
    try:
        report.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile('w', dir=report.parent, delete_on_close=False) as tmp:
            json.dump(metrics, tmp, allow_nan=False, indent=2)
            tmp.close()
            os.replace(tmp.name, report)
    except (OSError, ValueError) as exc:
        issues.append(f'Health report write failed: {type(exc).__name__}')
    return issues, metrics


def main():
    issues, _ = run_health()
    for issue in issues:
        print(issue)
    return int(bool(issues))


if __name__ == '__main__':
    raise SystemExit(main())
