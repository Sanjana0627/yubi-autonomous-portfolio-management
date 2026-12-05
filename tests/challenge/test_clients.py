import unittest
from dataclasses import replace
from src.challenge.models import Asset, AccountSnapshot
from src.challenge.client_manager import ClientManager, sample_policies


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.assets = [Asset('BOND', 'bond', 1), Asset('STOCK', 'equity', 4)]
        self.policies = list(sample_policies(self.assets))
        self.manager = ClientManager(self.policies)

    def test_fifty_accounts(self):
        self.assertEqual(len(self.manager), 50)
        self.assertEqual(len(set(self.manager.ids())), 50)

    def test_initial_cash(self):
        for p in self.policies:
            s = self.manager.snapshot(p.client_id)
            self.assertEqual(s.nav_cents({}), p.initial_cash_cents)
            self.assertFalse(s.holdings)

    def test_isolation_and_immutability(self):
        a, b = (self.manager.snapshot(k) for k in self.manager.ids()[:2])
        self.assertIsNot(a.holdings, b.holdings)
        with self.assertRaises(TypeError):
            a.holdings['BOND'] = 1
        holdings = {'BOND': 2}
        snapshot = AccountSnapshot('x', 100, holdings)
        holdings['BOND'] = 10
        self.assertEqual(snapshot.nav_cents({'BOND': 50}), 200)

    def test_duplicate_client(self):
        with self.assertRaises(ValueError):
            ClientManager([self.policies[0]] * 2)

    def test_dynamic_count(self):
        self.assertEqual(len(ClientManager(sample_policies(self.assets, 500))), 500)

    def test_invalid_values(self):
        for value in (-1, 0, True, float('nan')):
            with self.assertRaises(ValueError):
                replace(self.policies[0], initial_cash_cents=value)
        with self.assertRaises(ValueError):
            replace(self.policies[0], max_equity_bps=10001)

    def test_missing_or_invalid_price(self):
        s = AccountSnapshot('x', 100, {'BOND': 2})
        with self.assertRaises(KeyError):
            s.nav_cents({})
        with self.assertRaises(ValueError):
            s.nav_cents({'BOND': 0})

    def test_profile_specific_restrictions(self):
        self.assertNotIn('STOCK', self.policies[0].allowed_assets)
        self.assertIn('STOCK', self.policies[4].allowed_assets)
