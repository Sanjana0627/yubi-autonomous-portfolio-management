import unittest
from src.challenge.benchmark import adversarial_gateway, percentile, scenario

class BenchmarkTests(unittest.TestCase):
    def test_random_attacks(self):
        r=adversarial_gateway(17,700)
        self.assertEqual(r['unexpected_outcomes'],0)
        self.assertGreater(r['rejected'],0)
        self.assertGreater(r['approved'],0)
        self.assertEqual(r['attempts'],r['approved']+r['rejected'])
    def test_seed_reproducibility(self):
        a=adversarial_gateway(99,100); b=adversarial_gateway(99,100)
        for key in ('approved','rejected','scenario_counts','unexpected_outcomes'): self.assertEqual(a[key],b[key])
    def test_percentile(self):
        self.assertEqual(percentile([1000,2000,3000,4000],.5),2)
        self.assertEqual(percentile([1000,2000,3000,4000],.99),4)
    def test_unseen_scenario(self):
        r=scenario(123,7)
        self.assertEqual(r['audit_failures'],0)
        self.assertEqual(r['account_day_evaluations'],7*r['days'])
