"""Chronological, offline market replay with daily account monitoring."""
import csv
import random
from datetime import date, timedelta
from .models import Asset, integer
from .client_manager import ClientManager, sample_policies
from .execution import ExecutionEngine
from .orchestrator import Orchestrator
from .compliance import portfolio_errors


def sample_market(seed=42, start=date(2023,1,1), end=date(2025,1,1)):
    """Synthetic weekday data, not historical prices or an exchange calendar."""
    rng = random.Random(seed)
    assets = (Asset('BND','bond',1), Asset('GOV','bond',1), Asset('IGB','bond',2),
              Asset('GLD','other',3), Asset('SPY','equity',4), Asset('QQQ','equity',5))
    prices = {a.symbol: 10000 for a in assets}
    rows = []
    day = start
    while day < end:
        if day.weekday() < 5:
            for a in assets:
                change = rng.randint(-12*a.risk, 12*a.risk) + 2
                prices[a.symbol] = max(1, prices[a.symbol]*(10000+change)//10000)
            rows.append((day, dict(prices)))
        day += timedelta(days=1)
    return assets, rows


def load_market(path, assets):
    """Wide CSV: date, followed by ticker columns containing integer cents."""
    symbols = {a.symbol for a in assets}
    with open(path, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)) or set(reader.fieldnames) != symbols | {'date'}:
            raise ValueError('CSV columns must match asset universe plus date')
        return [(date.fromisoformat(row['date']), {s:int(row[s]) for s in symbols}) for row in reader]


def simulate(assets, rows, manager=None, fee_bps=5, rebalance_every=5):
    integer(rebalance_every, 'rebalance interval', 1)
    assets = tuple(assets)
    manager = ClientManager(sample_policies(assets)) if manager is None else manager
    execution = ExecutionEngine(manager, assets, fee_bps)
    orchestrator = Orchestrator(manager, execution)
    history, daily, issues = [], [], []
    previous = None
    approved = rejected = 0
    for index, (day, raw_prices) in enumerate(rows):
        if type(day) is not date or (previous is not None and day <= previous):
            raise ValueError('market dates must be strictly increasing')
        previous = day
        prices = dict(raw_prices)
        if set(prices) != set(execution.assets):
            raise ValueError(f'incomplete or unknown price columns on {day}')
        for price in prices.values():
            integer(price, 'price', 1)
        # The current close is used for execution; signals use prior closes only.
        prior = history[-21:]
        before = {i:portfolio_errors(manager.policy(i), manager.snapshot(i), execution.assets, prices) for i in manager.ids()}
        flagged = [i for i, reasons in before.items() if reasons]
        selected = manager.ids() if index % rebalance_every == 0 else flagged
        if selected:
            # Existing orchestrator expects execution prices as the last row.
            # Supply signals from past observations through a small adapter.
            market = orchestrator.market
            class PriorSignals:
                def signals(self, _history, universe):
                    return market.signals(prior, universe)
            orchestrator.market = PriorSignals()
            try:
                receipts, _ = orchestrator.rebalance(day.isoformat(), [prices], selected)
            finally:
                orchestrator.market = market
            approved += sum(r.approved for r in receipts)
            rejected += sum(not r.approved for r in receipts)
        history.append(prices)
        for i in manager.ids():
            account = manager.snapshot(i)
            after = portfolio_errors(manager.policy(i), account, execution.assets, prices)
            if before[i] or after:
                issues.append({'date':day.isoformat(),'client_id':i,'before':before[i],'after':after})
            daily.append({'date':day.isoformat(),'client_id':i,'nav_cents':account.nav_cents(prices),'cash_cents':account.cash_cents,'version':account.version})
    if not daily:
        raise ValueError('empty market replay')
    return {'clients':len(manager),'days':len(history),'start':daily[0]['date'],'end':daily[-1]['date'],
            'account_day_evaluations':len(daily),'approved_trades':approved,'rejected_trades':rejected,
            'pre_rebalance_breach_observations':sum(bool(x['before']) for x in issues),
            'unresolved_breach_observations':sum(bool(x['after']) for x in issues),
            'issues':issues,'daily':daily}, execution
