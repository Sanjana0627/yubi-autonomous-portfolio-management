"""Daily aggregate NAV metrics; no external cash flows in the simulation."""
from collections import defaultdict
from statistics import mean, stdev
from math import sqrt
from datetime import date


def calculate_metrics(report, execution, rows):
    totals=defaultdict(int)
    for r in report['daily']: totals[r['date']]+=r['nav_cents']
    days=sorted(totals); initial=sum(execution._manager.policy(i).initial_cash_cents for i in execution._manager.ids())
    values=[initial]+[totals[d] for d in days]
    returns=[b/a-1 for a,b in zip(values,values[1:])]
    vol=stdev(returns) if len(returns)>1 else 0
    peak=initial; drawdown=0
    for v in values:
        peak=max(peak,v); drawdown=min(drawdown,v/peak-1)
    years=(date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days/365.25
    first=rows[0][1]; last=rows[-1][1]
    return {'initial_nav_cents':initial,'final_nav_cents':values[-1],'total_return':values[-1]/initial-1,'cagr':(values[-1]/initial)**(1/years)-1 if years>0 else None,'annualized_volatility':vol*sqrt(252),'sharpe_zero_risk_free':mean(returns)/vol*sqrt(252) if vol else None,'max_drawdown':drawdown,'unconstrained_equal_weight_buy_hold_return':mean(last[s]/first[s]-1 for s in first),'annualization_days':252}
