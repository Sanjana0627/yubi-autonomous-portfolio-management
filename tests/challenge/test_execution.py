import unittest
from concurrent.futures import ThreadPoolExecutor
from src.challenge.models import Asset, ClientPolicy
from src.challenge.client_manager import ClientManager
from src.challenge.compliance import Trade, portfolio_errors
from src.challenge.execution import ExecutionEngine


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.assets = [Asset('BND','bond',1), Asset('SPY','equity',4), Asset('BAD','other',5)]
        self.manager = ClientManager([ClientPolicy(i,100000,2000,3000,1000,4,{'SPY','BND'},'balanced') for i in ('A','B')])
        self.engine = ExecutionEngine(self.manager,self.assets,10)
        self.prices = {'BND':1000,'SPY':1000,'BAD':1000}

    def order(self, symbol='BND', qty=10, version=0, order_id='1', client='A'):
        return self.engine.execute(Trade(order_id,client,symbol,qty,version),self.prices)

    def test_buy_sell_and_fees(self):
        r = self.order()
        self.assertTrue(r.approved)
        self.assertEqual(r.after.cash_cents,89990)
        self.assertEqual(r.after.nav_cents(self.prices),99990)
        r = self.order(qty=-10,version=1,order_id='2')
        self.assertTrue(r.approved)
        self.assertEqual(r.after.cash_cents,99980)
        self.assertEqual(dict(r.after.holdings),{})

    def test_restricted_and_risk(self):
        r = self.order('BAD')
        self.assertFalse(r.approved)
        self.assertIn('restricted_asset',r.reasons)
        self.assertIn('unsuitable_risk',r.reasons)

    def test_equity_boundary_with_fee(self):
        self.assertIn('equity_limit',self.order('SPY',20).reasons)
        self.assertTrue(self.order('SPY',19,order_id='2').approved)

    def test_position_limit(self):
        self.assertIn('position_limit:BND',self.order(qty=30).reasons)

    def test_cash_and_short(self):
        self.assertIn('insufficient_cash',self.order(qty=101).reasons)
        self.assertIn('insufficient_holdings',self.order(qty=-1,order_id='2').reasons)

    def test_duplicate_and_conflict(self):
        a=self.order(); b=self.order()
        self.assertEqual(a,b)
        self.assertFalse(self.order(qty=11).approved)
        self.assertEqual(self.manager.snapshot('A').version,1)
        self.assertEqual(len(self.engine.receipts('A')),1)

    def test_stale(self):
        self.order()
        self.assertIn('stale_version',self.order(order_id='2').reasons)

    def test_isolation(self):
        self.order()
        self.assertEqual(self.manager.snapshot('B').cash_cents,100000)
        self.assertEqual(self.manager.snapshot('B').version,0)

    def test_bad_price(self):
        for j, price in enumerate((0,-1,True,1.5,float('nan'))):
            self.prices['BND']=price
            self.assertFalse(self.order(order_id=str(j)).approved)
        self.assertEqual(self.manager.snapshot('A').version,0)

    def test_missing_price(self):
        self.order()
        del self.prices['BND']
        self.assertFalse(self.order('SPY',1,1,'2').approved)
        self.assertEqual(self.manager.snapshot('A').version,1)

    def test_concurrent_orders(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            receipts=list(pool.map(lambda i:self.order(order_id=str(i)),range(30)))
        self.assertEqual(sum(r.approved for r in receipts),1)
        self.assertEqual(self.manager.snapshot('A').version,1)

    def test_unknown_client(self):
        self.assertFalse(self.order(client='UNKNOWN').approved)

    def test_invalid_quantity(self):
        for q in (0,True,1.5):
            with self.assertRaises(ValueError): Trade('1','A','BND',q,0)

    def test_no_mutation_after_rejection(self):
        before=self.manager.snapshot('A')
        self.order(qty=1000)
        self.assertIs(before,self.manager.snapshot('A'))

    def test_market_drift_detected(self):
        self.assertTrue(self.order('SPY',19).approved)
        self.prices['SPY']=2000
        self.assertIn('equity_limit',portfolio_errors(self.manager.policy('A'),self.manager.snapshot('A'),self.engine.assets,self.prices))
        self.assertTrue(self.order('SPY',-10,1,'2').approved)
