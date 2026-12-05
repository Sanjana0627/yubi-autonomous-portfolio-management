"""Read-only account directory; execution will own future state transitions."""
import json
from pathlib import Path
from typing import Iterable
from .models import ClientPolicy, AccountSnapshot, Asset, integer


class ClientManager:
    def __init__(self, policies: Iterable[ClientPolicy]):
        self._policies = {}
        self._accounts = {}
        for policy in policies:
            if not isinstance(policy, ClientPolicy):
                raise ValueError('invalid policy')
            key = policy.client_id
            if key in self._policies:
                raise ValueError(f'duplicate client: {key}')
            self._policies[key] = policy
            self._accounts[key] = AccountSnapshot(key, policy.initial_cash_cents, {})
        if not self._accounts:
            raise ValueError('no clients')

    def __len__(self):
        return len(self._accounts)

    def ids(self):
        return tuple(sorted(self._accounts))

    def policy(self, client_id):
        return self._policies[client_id]

    def snapshot(self, client_id):
        return self._accounts[client_id]

    @classmethod
    def from_json(cls, path):
        rows = json.loads(Path(path).read_text(encoding='utf-8'))
        if not isinstance(rows, list):
            raise ValueError('expected list of policies')
        return cls(ClientPolicy(**row) for row in rows)


def sample_policies(assets: Iterable[Asset], count: int = 50):
    """Illustrative profiles, not a fixed evaluator input or decision lookup table."""
    integer(count, 'client count', 1)
    assets = tuple(assets)
    if not assets or len({a.symbol for a in assets}) != len(assets):
        raise ValueError('empty or duplicate asset universe')
    for i in range(count):
        tier = i % 5 + 1
        yield ClientPolicy(
            client_id=f'CLIENT_{i+1:03d}',
            initial_cash_cents=5_000_000 + 100_000 * i,
            max_equity_bps=1500 * tier,
            max_position_bps=1500 + 500 * tier,
            min_cash_bps=500 + 200 * (5-tier),
            max_asset_risk=tier,
            allowed_assets=frozenset(a.symbol for a in assets if a.risk <= tier),
            objective=('preservation', 'income', 'balanced', 'growth', 'aggressive')[tier-1],
        )
