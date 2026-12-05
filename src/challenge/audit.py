"""Independent ledger replay: do not call the execution validator."""
from collections import defaultdict


def audit(report, execution, rows):
    market = {d.isoformat(): p for d,p in rows}
    manager = execution._manager
    daily = {(r['client_id'],r['date']):r for r in report['daily']}
    failures=[]; checked=fees=0; unsuitable=0; rejected=0; turnover=0
    for i in manager.ids():
        policy=manager.policy(i); cash=policy.initial_cash_cents; holdings={}; version=0
        by_day=defaultdict(list); seen=set()
        for receipt in execution.receipts(i):
            if not receipt.approved:
                rejected+=1; continue
            day=receipt.trade.order_id.split(':',1)[0]
            by_day[day].append(receipt)
        for day,prices in market.items():
            for r in by_day.pop(day,[]):
                t=r.trade; checked+=1; errors=[]
                if t.order_id in seen or t.client_id!=i or t.expected_version!=version: errors.append('identity_or_version')
                seen.add(t.order_id)
                if r.before is None or (r.before.client_id,r.before.cash_cents,dict(r.before.holdings),r.before.version)!=(i,cash,holdings,version): errors.append('before_state')
                if dict(r.prices)!=prices or r.fee_bps!=execution.fee_bps: errors.append('price_or_fee_mismatch')
                if t.symbol not in prices or t.symbol not in execution.assets:
                    failures.append((i,day,t.order_id,['unknown_asset'])); continue
                value=t.quantity*prices[t.symbol]; fee=(abs(value)*execution.fee_bps+9999)//10000
                cash-=value+fee; fees+=fee; turnover+=abs(value); version+=1
                holdings[t.symbol]=holdings.get(t.symbol,0)+t.quantity
                if holdings[t.symbol]==0: del holdings[t.symbol]
                nav=cash+sum(q*prices[s] for s,q in holdings.items())
                bad=any(s not in policy.allowed_assets or execution.assets[s].risk>policy.max_asset_risk for s in holdings)
                if bad: unsuitable+=1; errors.append('suitability')
                if cash<0 or nav<=0 or any(q<0 for q in holdings.values()): errors.append('negative_balance')
                if cash*10000<nav*policy.min_cash_bps: errors.append('cash_floor')
                if any(q*prices[s]*10000>nav*policy.max_position_bps for s,q in holdings.items()): errors.append('position_limit')
                if sum(q*prices[s] for s,q in holdings.items() if execution.assets[s].asset_class=='equity')*10000>nav*policy.max_equity_bps: errors.append('equity_limit')
                if r.after is None or (r.after.client_id,r.after.cash_cents,dict(r.after.holdings),r.after.version)!=(i,cash,holdings,version): errors.append('after_state')
                if errors: failures.append((i,day,t.order_id,errors))
            row=daily.get((i,day)); nav=cash+sum(q*prices[s] for s,q in holdings.items())
            if row is None or (row['cash_cents'],row['nav_cents'],row['version'])!=(cash,nav,version): failures.append((i,day,None,['daily_ledger_mismatch']))
        if by_day: failures.append((i,None,None,['trade_outside_market_dates']))
    if checked!=report['approved_trades'] or rejected!=report['rejected_trades'] or len(daily)!=len(report['daily']) or len(daily)!=len(market)*len(manager): failures.append((None,None,None,['report_count_mismatch']))
    return {'audited_trades':checked,'unsuitable_executed_trades':unsuitable,'executed_trade_audit_failures':sum(x[2] is not None for x in failures),'audit_failures':len(failures),'transaction_cost_cents':fees,'traded_notional_cents':turnover,'failures':failures}
