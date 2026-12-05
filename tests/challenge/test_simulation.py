import unittest
from datetime import date
from src.challenge.simulation import sample_market, simulate

class SimulationTests(unittest.TestCase):
    def test_two_years(self):
        assets, rows = sample_market()
        report, execution = simulate(assets, rows)
        self.assertEqual(report['clients'],50)
        self.assertEqual(report['account_day_evaluations'],50*len(rows))
        self.assertGreater(report['approved_trades'],50)
        self.assertEqual(report['approved_trades'],sum(r.approved for i in execution._manager.ids() for r in execution.receipts(i)))
    def test_deterministic(self):
        a,r = sample_market(end=date(2023,2,1))
        self.assertEqual(simulate(a,r)[0],simulate(a,r)[0])
    def test_dates(self):
        a,r = sample_market(end=date(2023,1,5))
        with self.assertRaises(ValueError): simulate(a,list(reversed(r)))
    def test_invalid_price(self):
        a,r = sample_market(end=date(2023,1,5))
        r[0][1][a[0].symbol]=0
        with self.assertRaises(ValueError): simulate(a,r)
    def test_missing_price(self):
        a,r = sample_market(end=date(2023,1,5))
        del r[0][1][a[0].symbol]
        with self.assertRaises(ValueError): simulate(a,r)
    def test_prefix_causality(self):
        a,r = sample_market(end=date(2023,2,1))
        short=simulate(a,r[:10])[0]
        long=simulate(a,r)[0]
        self.assertEqual(short['daily'],long['daily'][:len(short['daily'])])
    def test_market_drift_reported(self):
        a,r = sample_market(end=date(2023,1,5))
        r[1][1]['BND'] *= 10
        report,_=simulate(a,r)
        self.assertGreater(report['pre_rebalance_breach_observations'],0)
