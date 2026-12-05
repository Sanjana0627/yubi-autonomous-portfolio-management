"""Coordinate autonomous agents; the execution gateway remains authoritative."""
from .agents import MarketAgent, AllocationAgent, RiskAgent
from .compliance import Trade, portfolio_errors


class Orchestrator:
    def __init__(self, manager, execution):
        self.manager = manager
        self.execution = execution
        self.market = MarketAgent()
        self.allocation = AllocationAgent()
        self.risk = RiskAgent()

    def rebalance(self, day, history, client_ids=None):
        if not history:
            raise ValueError('empty market history')
        prices = dict(history[-1])
        try:
            signals = self.market.signals(history, self.execution.assets)
        except (ValueError, TypeError, ArithmeticError):
            return [], {i: ("invalid_market_data",) for i in (self.manager.ids() if client_ids is None else client_ids)}
        receipts = []
        issues = {}
        for client_id in self.manager.ids() if client_ids is None else client_ids:
            policy = self.manager.policy(client_id)
            account = self.manager.snapshot(client_id)
            try:
                targets = self.allocation.targets(policy, self.execution.assets, prices, signals)
                changes = self.risk.proposals(account, targets, prices)
                for symbol, quantity in changes:
                    account = self.manager.snapshot(client_id)
                    qty = self.risk.safe_quantity(policy, account, symbol, quantity,
                        self.execution.assets, prices, self.execution.fee_bps)
                    if not qty:
                        continue
                    order = Trade(f'{day}:{client_id}:{account.version}:{symbol}', client_id,
                                  symbol, qty, account.version)
                    receipts.append(self.execution.execute(order, prices))
                remaining = portfolio_errors(policy, self.manager.snapshot(client_id),
                                             self.execution.assets, prices)
                if remaining:
                    issues[client_id] = remaining
            except (KeyError, ValueError, TypeError, ArithmeticError):
                issues[client_id] = ('invalid_market_or_account_data',)
        return receipts, issues
