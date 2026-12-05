"""Exact integer portfolio checks; no rounding at policy boundaries."""
from dataclasses import dataclass
from .models import AccountSnapshot, Asset, ClientPolicy, BPS, integer
from .suitability import suitability_errors


@dataclass(frozen=True, slots=True)
class Trade:
    order_id: str
    client_id: str
    symbol: str
    quantity: int  # positive buy, negative sell
    expected_version: int

    def __post_init__(self):
        for name in ('order_id', 'client_id', 'symbol'):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'invalid {name}')
        if type(self.quantity) is not int or self.quantity == 0:
            raise ValueError('invalid quantity')
        integer(self.expected_version, 'version')


def portfolio_errors(policy: ClientPolicy, account: AccountSnapshot, assets, prices):
    if account.client_id != policy.client_id:
        return ('client_mismatch',)
    nav = account.nav_cents(prices)
    if nav <= 0:
        return ('nonpositive_nav',)
    errors = []
    equity = 0
    for symbol, qty in sorted(account.holdings.items()):
        asset = assets[symbol]
        value = qty * prices[symbol]
        errors.extend(suitability_errors(policy, asset, qty))
        if value * BPS > nav * policy.max_position_bps:
            errors.append('position_limit:' + symbol)
        if asset.asset_class == 'equity':
            equity += value
    if equity * BPS > nav * policy.max_equity_bps:
        errors.append('equity_limit')
    if account.cash_cents * BPS < nav * policy.min_cash_bps:
        errors.append('cash_floor')
    return tuple(errors)


def evaluate_trade(policy, account, trade, assets, prices, fee_bps=0):
    """Return (candidate, reasons). Never modify the input account."""
    try:
        integer(fee_bps, 'fee bps', 0, BPS)
        if trade.client_id != account.client_id or policy.client_id != account.client_id:
            return None, ('client_mismatch',)
        if trade.expected_version != account.version:
            return None, ('stale_version',)
        asset = assets[trade.symbol]
        if asset.symbol != trade.symbol:
            return None, ('asset_mismatch',)
        price = prices[trade.symbol]
        integer(price, 'price', 1)
        reasons = suitability_errors(policy, asset, trade.quantity)
        if reasons:
            return None, reasons
        holdings = dict(account.holdings)
        qty = holdings.get(trade.symbol, 0) + trade.quantity
        if qty < 0:
            return None, ('insufficient_holdings',)
        if qty:
            holdings[trade.symbol] = qty
        else:
            holdings.pop(trade.symbol, None)
        fee = (abs(trade.quantity) * price * fee_bps + BPS - 1) // BPS
        cash = account.cash_cents - trade.quantity * price - fee
        if cash < 0:
            return None, ('insufficient_cash',)
        candidate = AccountSnapshot(account.client_id, cash, holdings, account.version + 1)
        # A missing price for any existing position prevents valuation, even on a full sale.
        before_nav = account.nav_cents(prices)
        errors = portfolio_errors(policy, candidate, assets, prices)
        if candidate.nav_cents(prices) != before_nav - fee:
            return None, ('accounting_mismatch',)
        return (None, errors) if errors else (candidate, ())
    except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
        return None, ('invalid_market_or_order_data',)
