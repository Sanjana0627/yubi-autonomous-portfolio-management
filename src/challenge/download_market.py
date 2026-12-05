"""Optional online acquisition; the simulator itself runs offline."""
import argparse
import csv
import json
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from .models import Asset

DEFAULT_ASSETS = (
    Asset('BND','bond',2), Asset('SHY','bond',1), Asset('TLT','bond',3),
    Asset('HYG','bond',4), Asset('GLD','other',3), Asset('SPY','equity',4),
    Asset('QQQ','equity',5), Asset('VTI','equity',4),
    Asset('VXUS','equity',4), Asset('VNQ','other',4),
)

def cents(value):
    n = Decimal(str(value))
    if not n.is_finite() or n <= 0:
        raise ValueError('invalid price')
    result = int((n*100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    if result <= 0:
        raise ValueError('price rounds to zero')
    return result

def write_market(series, assets, start, end, output):
    symbols = [a.symbol for a in assets]
    if not symbols or len(set(symbols)) != len(symbols) or set(series) != set(symbols):
        raise ValueError('invalid asset universe')
    days = sorted(series[symbols[0]])
    if not days or any(set(series[s]) != set(days) for s in symbols):
        raise ValueError('missing or mismatched trading dates; no forward filling')
    if days[0] < start or days[-1] >= end:
        raise ValueError('dates outside requested interval')
    rows = [[d.isoformat(), *(cents(series[s][d]) for s in symbols)] for d in days]
    output.mkdir(parents=True, exist_ok=True)
    with (output/'market_prices.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['date', *symbols]); w.writerows(rows)
    (output/'assets.json').write_text(json.dumps([{'symbol':a.symbol,'asset_class':a.asset_class,'risk':a.risk} for a in assets],indent=2), encoding='utf-8')
    return len(rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--start',type=date.fromisoformat,default=date(2023,1,1))
    p.add_argument('--end',type=date.fromisoformat,default=date(2025,1,1))
    p.add_argument('--output',type=Path,default=Path('data/historical'))
    p.add_argument('--assets',type=Path)
    a=p.parse_args()
    if a.end <= a.start: p.error('end must follow start')
    import yfinance as yf
    assets=tuple(Asset(**x) for x in json.loads(a.assets.read_text(encoding='utf-8'))) if a.assets else DEFAULT_ASSETS
    series={}
    for asset in assets:
        print('Downloading',asset.symbol,flush=True)
        frame=yf.Ticker(asset.symbol).history(start=a.start.isoformat(),end=a.end.isoformat(),auto_adjust=True,actions=False)
        if frame.empty: raise ValueError(f'No historical data for {asset.symbol}')
        series[asset.symbol]={t.date():v for t,v in frame['Close'].items()}
        if len(series[asset.symbol]) != len(frame): raise ValueError('duplicate dates')
    count=write_market(series,assets,a.start,a.end,a.output)
    meta={'source':'Yahoo Finance via yfinance','yfinance_version':yf.__version__,'retrieved_utc':datetime.now(timezone.utc).isoformat(),'start':a.start.isoformat(),'end_exclusive':a.end.isoformat(),'rows':count,'price_type':'adjusted close, rounded to integer cents; total-return proxy, not literal execution prices','risk_scores':'illustrative configurable policy classifications'}
    (a.output/'provenance.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    print(json.dumps(meta,indent=2))
if __name__=='__main__': main()
