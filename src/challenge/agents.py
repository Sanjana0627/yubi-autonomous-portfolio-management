"""Deterministic agents: market signals, allocation, risk-aware proposals."""
from fractions import Fraction
from .models import BPS, integer
from .compliance import Trade, evaluate_trade


class MarketAgent:
    def signals(self, history, assets):
        """Only observations supplied up to the decision date are used."""
        result = {}
        for symbol in sorted(assets):
            prices = [row[symbol] for row in history[-21:] if symbol in row]
            for price in prices:
                integer(price, 'price', 1)
            if len(prices) < 2:
                result[symbol] = Fraction(0)
                continue
            changes = [Fraction(b-a, a) for a,b in zip(prices, prices[1:])]
            momentum = Fraction(prices[-1]-prices[0], prices[0])
            mean = sum(changes, Fraction(0))/len(changes)
            dispersion = sum((abs(r-mean) for r in changes), Fraction(0))/len(changes)
            result[symbol] = momentum - 2*dispersion
        return result


class AllocationAgent:
    def targets(self, policy, assets, prices, signals):
        """Greedy bounded allocation with buffers for fees and price drift."""
        budget = max(0, BPS-policy.min_cash_bps-200)
        equity = max(0, policy.max_equity_bps-200)
        cap = max(0, policy.max_position_bps-200)
        eligible = [a for a in assets.values() if a.symbol in prices
                    and a.symbol in policy.allowed_assets and a.risk <= policy.max_asset_risk]
        # Higher momentum and lower dispersion earn priority; risk breaks ties.
        eligible.sort(key=lambda a: (-signals.get(a.symbol, 0), a.risk, a.symbol))
        targets = {}
        for asset in eligible:
            weight = min(cap, budget, equity if asset.asset_class == 'equity' else BPS)
            if weight > 0:
                targets[asset.symbol] = weight
                budget -= weight
                if asset.asset_class == 'equity':
                    equity -= weight
        return targets


class RiskAgent:
    def proposals(self, account, targets, prices, min_trade_cents=1000):
        """Produce sell-first signed share changes from actual marked holdings."""
        nav = account.nav_cents(prices)
        changes = []
        for symbol in sorted(set(account.holdings) | set(targets)):
            price = prices[symbol]
            integer(price, 'price', 1)
            desired = nav * targets.get(symbol, 0) // (BPS * price)
            delta = desired - account.holdings.get(symbol, 0)
            if delta and (abs(delta)*price >= min_trade_cents or desired == 0):
                changes.append((symbol, delta))
        return sorted(changes, key=lambda item: (item[1]>0, item[0]))

    def safe_quantity(self, policy, account, symbol, quantity, assets, prices, fee_bps):
        """Preflight the exact gateway rules; shrink buys by binary search.

        A compliant starting portfolio yields monotone buy feasibility for
        these constraints. Sells are checked as proposed, not blindly executed.
        """
        def valid(qty):
            trade = Trade('preflight', account.client_id, symbol, qty, account.version)
            candidate, _ = evaluate_trade(policy, account, trade, assets, prices, fee_bps)
            return candidate is not None
        if valid(quantity):
            return quantity
        if quantity < 0:
            return 0
        lo, hi = 0, quantity-1
        while lo < hi:
            mid = (lo+hi+1)//2
            if valid(mid):
                lo = mid
            else:
                hi = mid-1
        return lo if lo and valid(lo) else 0
