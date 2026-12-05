import unittest
from datetime import date
from dataclasses import replace
from src.challenge.simulation import sample_market, simulate
from src.challenge.audit import audit
from src.challenge.metrics import calculate_metrics

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.assets,self.rows=sample_market(end=date(2023,2,1))
        self.report,self.engine=simulate(self.assets,self.rows)
    def test_replay(self):
        a=audit(self.report,self.engine,self.rows)
        self.assertEqual(a['audit_failures'],0)
        self.assertEqual(a['audited_trades'],self.report['approved_trades'])
        self.assertGreater(a['transaction_cost_cents'],0)
    def test_corrupt_daily(self):
        self.report['daily'][0]['cash_cents']+=1
        self.assertGreater(audit(self.report,self.engine,self.rows)['audit_failures'],0)
    def test_corrupt_receipt(self):
        book=next(b for b in self.engine._receipts.values() if b)
        key=next(iter(book)); book[key]=replace(book[key],prices=())
        self.assertGreater(audit(self.report,self.engine,self.rows)['executed_trade_audit_failures'],0)
    def test_count_mismatch(self):
        self.report['approved_trades']+=1
        self.assertGreater(audit(self.report,self.engine,self.rows)['audit_failures'],0)
    def test_metrics(self):
        m=calculate_metrics(self.report,self.engine,self.rows)
        self.assertAlmostEqual(m['total_return'],m['final_nav_cents']/m['initial_nav_cents']-1)
        self.assertLessEqual(m['max_drawdown'],0)
        self.assertGreaterEqual(m['annualized_volatility'],0)
