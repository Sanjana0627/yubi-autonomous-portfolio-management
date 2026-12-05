"""Generate a standalone, offline HTML dashboard from actual simulation reports."""
import argparse
import json
from collections import defaultdict
from html import escape
from pathlib import Path


def render(report, benchmark=None, label='Simulation'):
    m, a = report['metrics'], report['audit']
    daily = defaultdict(int)
    clients = {}
    for row in report['daily']:
        daily[row['date']] += row['nav_cents']
        clients[row['client_id']] = row
    values = sorted(daily.items())
    if not values:
        raise ValueError('No daily valuations in report')
    lo, hi = min(v for _,v in values), max(v for _,v in values)
    span = max(1, hi-lo)
    points = ' '.join(f'{70+820*i/max(1,len(values)-1):.2f},{245-210*(v-lo)/span:.2f}' for i,(_,v) in enumerate(values))
    money = lambda cents: f'${cents/100:,.2f}'
    pct = lambda value: f'{value:.2%}'
    def cards(items):
        return '<div class="grid">'+''.join(f'<div class="tile"><small>{escape(str(k))}</small><strong>{escape(str(v))}</strong></div>' for k,v in items)+'</div>'
    def table(headers, rows):
        return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{escape(str(x))}</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{escape(str(x))}</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>'
    safety = 'PASS — observed checks' if not (a['audit_failures'] or a['unsuitable_executed_trades'] or report['unresolved_breach_observations']) else 'FAIL — investigate violations'
    body = cards([('Client accounts',report['clients']),('Market sessions',report['days']),('Account-day evaluations',f"{report['account_day_evaluations']:,}"),('Audited trades',f"{a['audited_trades']:,}"),('Initial capital',money(m['initial_nav_cents'])),('Final capital',money(m['final_nav_cents'])),('Total return',pct(m['total_return'])),('Sharpe (zero risk-free)',f"{m['sharpe_zero_risk_free']:.3f}"),('CAGR',pct(m['cagr'])),('Maximum drawdown',pct(m['max_drawdown'])),('Annualized volatility',pct(m['annualized_volatility'])),('Transaction costs',money(a['transaction_cost_cents']))])
    chart = f'<svg viewBox="0 0 940 280" role="img" aria-label="Aggregate daily portfolio value"><path d="M70 35V245H890" stroke="#64748b" fill="none"/><polyline points="{points}" fill="none" stroke="#0e7490" stroke-width="2.5"/><text x="70" y="25">{money(hi)}</text><text x="70" y="263">{money(lo)} · {escape(values[0][0])}</text><text x="890" y="263" text-anchor="end">{escape(values[-1][0])}</text></svg>'
    safety_cards=cards([('Unsuitable executed trades',a['unsuitable_executed_trades']),('Audit failures',a['audit_failures']),('Market-driven breach observations',report['pre_rebalance_breach_observations']),('Unresolved breach observations',report['unresolved_breach_observations']),('Rejected proposals',report['rejected_trades']),('Simulation + audit seconds',f"{report['runtime_seconds']+report['audit_metrics_seconds']:.3f}")])
    bench=''
    if benchmark:
        g=benchmark['gateway']; lat=g['gateway_latency_us']
        bench='<h2>Adversarial benchmark (separate workload)</h2>'+cards([('Requests',g['attempts']),('Rejected',g['rejected']),('Unexpected outcomes',g['unexpected_outcomes']),('Requests/sec',f"{g['attempts_per_second']:,.0f}"),('P50 µs',lat['p50']),('P95 µs',lat['p95']),('P99 µs',lat['p99'])])+table(['Seed','Shock','Observed breaches','Unresolved','Audit failures'],[(s['seed'],s['shock'],s['pre_rebalance_breach_observations'],s['unresolved_breach_observations'],s['audit_failures']) for s in benchmark['scenarios']])
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Autonomous Portfolio Manager</title><style>body{{font:15px system-ui,sans-serif;background:#f1f5f9;color:#14243b;margin:0}}main{{max-width:1100px;margin:auto;padding:28px}}header{{background:#14243b;color:white;padding:26px;border-radius:12px}}h1{{margin:0;font-size:28px}}h2{{margin-top:30px;font-size:20px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}}.tile,section{{background:white;border:1px solid #dbe4ed;border-radius:10px;padding:16px}}small{{display:block;color:#52657b}}strong{{display:block;font-size:22px;margin-top:7px;overflow-wrap:anywhere}}svg{{width:100%;font-size:12px}}.scroll{{overflow:auto;max-height:440px;background:white}}table{{width:100%;border-collapse:collapse;text-align:left}}td,th{{padding:10px;border-bottom:1px solid #e2e8f0}}th{{position:sticky;top:0;background:#e2e8f0}}p{{line-height:1.5}}input{{padding:10px;margin-bottom:10px;width:240px}}footer{{color:#52657b;margin-top:25px}}</style><main><header><h1>Autonomous Portfolio Manager</h1><p>{escape(label)} · {escape(report['start'])} to {escape(report['end'])} · {escape(safety)}</p></header><h2>Portfolio overview</h2>{body}<h2>Aggregate daily net asset value</h2><section>{chart}<p>Unconstrained equal-weight buy-and-hold return: {pct(m['unconstrained_equal_weight_buy_hold_return'])}. This benchmark does not share client restrictions.</p></section><h2>Compliance and independent audit</h2>{safety_cards}{bench}<h2>Client accounts — final snapshot</h2><input id="search" placeholder="Filter client ID" aria-label="Filter client ID">{table(['Client ID','Final NAV','Cash','Account version'],[(k,money(v['nav_cents']),money(v['cash_cents']),v['version']) for k,v in sorted(clients.items())])}<footer>Generated from simulation JSON. No live brokerage execution. Market-driven breaches are distinct from unsuitable executed trades. Results apply to the tested scenarios.</footer></main><script>document.getElementById('search').addEventListener('input',function(){{const q=this.value.toLowerCase();document.querySelectorAll('table:last-of-type tbody tr');const tables=document.querySelectorAll('table');for(const r of tables[tables.length-1].tBodies[0].rows)r.hidden=!r.cells[0].textContent.toLowerCase().includes(q);}});</script></html>'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path,default=Path('results/historical/simulation_report.json'))
    p.add_argument('--benchmark',type=Path,default=Path('results/benchmark_report.json'))
    p.add_argument('--output',type=Path,default=Path('results/dashboard.html'))
    p.add_argument('--label',default='Simulation (see source report)')
    args=p.parse_args()
    report=json.loads(args.report.read_text(encoding='utf-8'))
    benchmark=json.loads(args.benchmark.read_text(encoding='utf-8')) if args.benchmark.exists() else None
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(render(report,benchmark,args.label),encoding='utf-8')
    print(f'Dashboard written: {args.output.resolve()}')

if __name__=='__main__': main()
