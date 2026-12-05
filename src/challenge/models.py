"""Validated client policies and immutable account snapshots."""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

BPS = 10_000


def integer(value: int, name: str, minimum: int = 0, maximum: int | None = None) -> None:
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f'invalid {name}: {value!r}')


@dataclass(frozen=True, slots=True)
class ClientPolicy:
    client_id: str
    initial_cash_cents: int
    max_equity_bps: int
    max_position_bps: int
    min_cash_bps: int
    max_asset_risk: int
    allowed_assets: frozenset[str]
    objective: str

    def __post_init__(self):
        if not isinstance(self.client_id, str) or not self.client_id.strip():
            raise ValueError('invalid client ID')
        integer(self.initial_cash_cents, 'initial cash', 1)
        for name in ('max_equity_bps', 'max_position_bps', 'min_cash_bps'):
            integer(getattr(self, name), name, 0, BPS)
        integer(self.max_asset_risk, 'asset risk', 1, 5)
        if not isinstance(self.objective, str) or not self.objective.strip():
            raise ValueError('invalid objective')
        if not isinstance(self.allowed_assets, (list, tuple, set, frozenset)) or not all(isinstance(s, str) and s.strip() for s in self.allowed_assets):
            raise ValueError('invalid allowed assets')
        object.__setattr__(self, 'allowed_assets', frozenset(self.allowed_assets))


@dataclass(frozen=True, slots=True)
class Asset:
    symbol: str
    asset_class: str
    risk: int

    def __post_init__(self):
        if not isinstance(self.symbol, str) or not self.symbol.strip():
            raise ValueError('invalid symbol')
        if self.asset_class not in ('equity', 'bond', 'other'):
            raise ValueError('invalid asset class')
        integer(self.risk, 'risk', 1, 5)


@dataclass(frozen=True, slots=True)
class AccountSnapshot:
    client_id: str
    cash_cents: int
    holdings: Mapping[str, int]
    version: int = 0

    def __post_init__(self):
        if not isinstance(self.client_id, str) or not self.client_id.strip():
            raise ValueError('invalid client ID')
        integer(self.cash_cents, 'cash')
        integer(self.version, 'version')
        copied = dict(self.holdings)
        for symbol, quantity in copied.items():
            if not isinstance(symbol, str) or not symbol.strip():
                raise ValueError('invalid holding symbol')
            integer(quantity, 'quantity', 1)
        object.__setattr__(self, 'holdings', MappingProxyType(copied))

    def nav_cents(self, prices: Mapping[str, int]) -> int:
        total = self.cash_cents
        for symbol, quantity in self.holdings.items():
            price = prices[symbol]
            integer(price, 'price', 1)
            total += quantity * price
        return total
