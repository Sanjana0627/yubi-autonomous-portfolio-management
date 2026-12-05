"""Offline Stage 4 command-line entry point."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from .audit import audit
from .metrics import calculate_metrics
from .models import Asset
from .client_manager import ClientManager, sample_policies
from .simulation import sample_market, load_market, simulate


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--count',type=int,default=50)
    p.add_argument('--assets',type=Path)
    p.add_argument('--market-data',type=Path)
    p.add_argument('--clients',type=Path)
    p.add_argument('--output',type=Path,default=Path('results/challenge'))
    args = p.parse_args()
    if bool(args.assets) != bool(args.market_data):
        p.error('--assets and --market-data must be supplied together')
    if args.assets:
        assets = tuple(Asset(**a) for a in json.loads(args.assets.read_text(encoding='utf-8')))
        rows = load_market(args.market_data, assets)
    else:
        assets, rows = sample_market(args.seed)
    manager = ClientManager.from_json(args.clients) if args.clients else ClientManager(sample_policies(assets,args.count))
    t = perf_counter()
    report, execution = simulate(assets,rows,manager)
    report['runtime_seconds'] = perf_counter()-t
    audit_start = perf_counter()
    report['audit'] = audit(report, execution, rows)
    report['metrics'] = calculate_metrics(report, execution, rows)
    report['audit_metrics_seconds'] = perf_counter()-audit_start
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'simulation_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (args.output/'audit_report.json').write_text(json.dumps(report['audit'],indent=2),encoding='utf-8')
    (args.output/'metrics_report.json').write_text(json.dumps(report['metrics'],indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('daily','issues')},indent=2))

    if report['audit']['audit_failures'] or report['unresolved_breach_observations']:
        raise SystemExit(1)

if __name__ == '__main__':
    main()
