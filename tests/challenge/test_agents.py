import unittest
from src.challenge.models import Asset
from src.challenge.client_manager import ClientManager, sample_policies
from src.challenge.execution import ExecutionEngine
from src.challenge.compliance import portfolio_errors
from src.challenge.agents import MarketAgent, AllocationAgent, RiskAgent
from src.challenge.orchestrator import Orchestrator


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.assets = [Asset('EQ','equity',4), Asset('BD','bond',1), Asset('BD2','bond',1), Asset('ALT','other',3)]
        self.manager = ClientManager(sample_policies(self.assets))
        self.execution = ExecutionEngine(self.manager, self.assets, 10)
        self.orch = Orchestrator(self.manager, self.execution)
        self.prices = {'EQ':10000,'BD':9000,'BD2':7000,'ALT':12000}
        self.history = [{k:v-100 for k,v in self.prices.items()}, self.prices]

    def test_signals_respond_to_data(self):
        a = MarketAgent()
        self.assertGreater(a.signals(self.history,self.execution.assets)['EQ'],0)
        self.assertLess(a.signals(list(reversed(self.history)),self.execution.assets)['EQ'],0)

    def test_policy_specific_targets(self):
        a = AllocationAgent()
        low = a.targets(self.manager.policy('CLIENT_001'),self.execution.assets,self.prices,{'EQ':1})
        high = a.targets(self.manager.policy('CLIENT_005'),self.execution.assets,self.prices,{'EQ':1})
        self.assertNotIn('EQ',low)
        self.assertIn('EQ',high)
        self.assertLessEqual(sum(high.values()),9500)

    def test_all_fifty_trade(self):
        receipts, issues = self.orch.rebalance('day1',self.history)
        self.assertFalse(issues)
        self.assertEqual(len({r.trade.client_id for r in receipts if r.approved}),50)
        self.assertTrue(all(r.approved for r in receipts))

    def test_every_portfolio_compliant(self):
        self.orch.rebalance('day1',self.history)
        for i in self.manager.ids():
            self.assertFalse(portfolio_errors(self.manager.policy(i),self.manager.snapshot(i),self.execution.assets,self.prices))

    def test_subset_isolated(self):
        self.orch.rebalance('day1',self.history,['CLIENT_001'])
        self.assertGreater(self.manager.snapshot('CLIENT_001').version,0)
        self.assertEqual(self.manager.snapshot('CLIENT_002').version,0)

    def test_sell_first(self):
        self.orch.rebalance('day1',self.history,['CLIENT_005'])
        changes = RiskAgent().proposals(self.manager.snapshot('CLIENT_005'),{'ALT':1000},self.prices)
        self.assertEqual(changes,sorted(changes,key=lambda item:(item[1]>0,item[0])))

    def test_missing_held_price_blocks_account(self):
        self.orch.rebalance('day1',self.history,['CLIENT_001'])
        before = self.manager.snapshot('CLIENT_001')
        p = dict(self.prices); p.pop(next(iter(before.holdings)))
        receipts, issues = self.orch.rebalance('day2',[p],['CLIENT_001'])
        self.assertFalse(receipts)
        self.assertIn('CLIENT_001',issues)
        self.assertEqual(before,self.manager.snapshot('CLIENT_001'))

    def test_determinism(self):
        self.orch.rebalance('day1',self.history)
        second = ClientManager(sample_policies(self.assets))
        Orchestrator(second,ExecutionEngine(second,self.assets,10)).rebalance('day1',self.history)
        self.assertEqual([self.manager.snapshot(i) for i in self.manager.ids()], [second.snapshot(i) for i in second.ids()])

    def test_gateway_is_mandatory(self):
        from unittest.mock import patch
        with patch.object(self.execution,'execute',wraps=self.execution.execute) as execute:
            receipts,_ = self.orch.rebalance('day1',self.history,['CLIENT_005'])
            self.assertGreater(execute.call_count,0)
            self.assertEqual(execute.call_count,len(receipts))
