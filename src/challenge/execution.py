"""In-memory atomic execution, with per-account locking and immutable receipts."""
from dataclasses import dataclass
from threading import RLock
from types import MappingProxyType
from .models import AccountSnapshot, Asset, integer
from .compliance import Trade, evaluate_trade


@dataclass(frozen=True, slots=True)
class Receipt:
    trade: Trade
    approved: bool
    reasons: tuple[str, ...]
    before: AccountSnapshot | None
    after: AccountSnapshot | None
    prices: tuple[tuple[str, int], ...]
    fee_bps: int


class ExecutionEngine:
    def __init__(self, manager, assets, fee_bps=0):
        integer(fee_bps, 'fee bps', 0, 10000)
        assets = tuple(assets)
        if not assets or any(not isinstance(a, Asset) for a in assets) or len({a.symbol for a in assets}) != len(assets):
            raise ValueError('invalid asset universe')
        self.assets = MappingProxyType({a.symbol: a for a in assets})
        self.fee_bps = fee_bps
        self._manager = manager
        self._locks = {i: RLock() for i in manager.ids()}
        self._receipts = {i: {} for i in manager.ids()}

    def execute(self, trade: Trade, prices):
        if not isinstance(trade, Trade):
            raise ValueError('invalid trade type')
        if trade.client_id not in self._locks:
            return Receipt(trade, False, ('unknown_client',), None, None, (), self.fee_bps)
        with self._locks[trade.client_id]:
            book = self._receipts[trade.client_id]
            before = self._manager.snapshot(trade.client_id)
            if trade.order_id in book:
                old = book[trade.order_id]
                # Replay returns original receipt without applying the order again.
                if old.trade == trade:
                    return old
                return Receipt(trade, False, ('duplicate_order_conflict',), before, before, (), self.fee_bps)
            try:
                frozen_prices = dict(prices)
                for symbol, price in frozen_prices.items():
                    if not isinstance(symbol, str):
                        raise ValueError('invalid symbol')
                    integer(price, 'price', 1)
                price_record = tuple(sorted(frozen_prices.items()))
                candidate, reasons = evaluate_trade(self._manager.policy(trade.client_id), before, trade, self.assets, frozen_prices, self.fee_bps)
            except (TypeError, ValueError, KeyError, AttributeError, ArithmeticError):
                candidate, reasons, price_record = None, ('invalid_market_or_order_data',), ()
            receipt = Receipt(trade, candidate is not None, reasons, before, candidate if candidate is not None else before, price_record, self.fee_bps)
            if candidate is not None:
                self._manager._accounts[trade.client_id] = candidate
            book[trade.order_id] = receipt
            return receipt

    def receipts(self, client_id):
        with self._locks[client_id]:
            return tuple(self._receipts[client_id].values())
