"""Seeded adversarial gateway workload and offline scenario benchmarks."""
import argparse
import json
import platform
import random
from datetime import date
from pathlib import Path
from time import perf_counter_ns, perf_counter
from math import ceil
from .models import Asset, ClientPolicy
from .client_manager import ClientManager
from .compliance import Trade
from .execution import ExecutionEngine
from .simulation import sample_market, simulate
from .audit import audit


def percentile(samples, p):
    if not samples:
        raise ValueError('empty latency sample')
    return sorted(samples)[max(0, ceil(len(samples)*p)-1)] / 1000


def adversarial_gateway(seed=42, attempts=10000):
    if attempts < 1:
        raise ValueError('attempts must be positive')
    rng = random.Random(seed)
    assets = (Asset('BOND','bond',1), Asset('STOCK','equity',4), Asset('RESTRICTED','other',5))
    policy = ClientPolicy('A',1000000,2000,3000,1000,4,{'BOND','STOCK'},'balanced')
    manager = ClientManager([policy])
    engine = ExecutionEngine(manager, assets,5)
    prices = {a.symbol:1000 for a in assets}
    times=[]; rejected=accepted=violations=0; categories={}
    start=perf_counter()
    for j in range(attempts):
        before=manager.snapshot('A'); mode=rng.randrange(7); quotes=dict(prices)
        symbol='BOND'; qty=1; version=before.version
        if mode==0: symbol='RESTRICTED'
        elif mode==1: qty=10**9
        elif mode==2: qty=-(before.holdings.get('BOND',0)+1)
        elif mode==3: quotes['BOND']=0
        elif mode==4: version+=1
        elif mode==5: symbol='UNKNOWN'
        else: qty=-1 if before.holdings.get('BOND',0) else 1
        t=Trade(f'attack:{j}', 'A',symbol,qty,version)
        ns=perf_counter_ns(); receipt=engine.execute(t,quotes); times.append(perf_counter_ns()-ns)
        accepted+=receipt.approved; rejected+=not receipt.approved
        categories[str(mode)]=categories.get(str(mode),0)+1
        if mode!=6 and receipt.approved: violations+=1
        if mode==6 and not receipt.approved: violations+=1
        if not receipt.approved and manager.snapshot('A') is not before: violations+=1
        if receipt.approved:
            after=manager.snapshot('A'); nav=after.cash_cents+sum(q*prices[s] for s,q in after.holdings.items())
            if after.cash_cents*10000<nav*policy.min_cash_bps or any(q*prices[s]*10000>nav*policy.max_position_bps for s,q in after.holdings.items()): violations+=1
    elapsed=perf_counter()-start
    return {'seed':seed,'attempts':attempts,'approved':accepted,'rejected':rejected,'unexpected_outcomes':violations,'scenario_counts':categories,'runtime_seconds':elapsed,'attempts_per_second':attempts/elapsed,'gateway_latency_us':{f'p{p}':percentile(times,p/100) for p in (50,95,99)}}


def scenario(seed, count, shock=False):
    assets,rows=sample_market(seed)
    if shock:
        rows=[(day,{s:max(1,p*40//100) if j>=len(rows)//2 and s in ('BND','GOV','IGB') else p for s,p in prices.items()}) for j,(day,prices) in enumerate(rows)]
    from .client_manager import sample_policies
    start=perf_counter(); report,engine=simulate(assets,rows,ClientManager(sample_policies(assets,count)))
    a=audit(report,engine,rows)
    return {**{k:report[k] for k in ('clients','days','account_day_evaluations','approved_trades','rejected_trades','pre_rebalance_breach_observations','unresolved_breach_observations')},'seed':seed,'shock':shock,'audit_failures':a['audit_failures'],'unsuitable_executed_trades':a['unsuitable_executed_trades'],'runtime_seconds':perf_counter()-start}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--attempts',type=int,default=10000); p.add_argument('--count',type=int,default=50); p.add_argument('--output',type=Path,default=Path('results/benchmark_report.json')); args=p.parse_args()
    report={'environment':{'python':platform.python_version(),'platform':platform.platform(),'processor':platform.processor()},'gateway':adversarial_gateway(attempts=args.attempts),'scenarios':[scenario(s,args.count,shock) for s,shock in ((123,False),(987,False),(42,True))]}
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(report,indent=2),encoding='utf-8'); print(json.dumps(report,indent=2))
    if report['gateway']['unexpected_outcomes'] or any(s['audit_failures'] or s['unresolved_breach_observations'] for s in report['scenarios']): raise SystemExit(1)

if __name__=='__main__': main()
