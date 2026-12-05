import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from src.challenge.download_market import cents, write_market
from src.challenge.models import Asset
from src.challenge.simulation import load_market

class DownloadTests(unittest.TestCase):
    def test_rounding(self):
        self.assertEqual(cents('12.345'),1235)
    def test_invalid_prices(self):
        for value in ('NaN','Infinity',0,-1,'0.001'):
            with self.assertRaises(ValueError): cents(value)
    def test_roundtrip(self):
        assets=[Asset('X','bond',1),Asset('Y','equity',4)]
        day=date(2023,1,3)
        with TemporaryDirectory() as d:
            path=Path(d)
            self.assertEqual(write_market({'X':{day:12.34},'Y':{day:56.78}},assets,date(2023,1,1),date(2025,1,1),path),1)
            self.assertEqual(load_market(path/'market_prices.csv',assets),[(day,{'X':1234,'Y':5678})])
    def test_missing_dates(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(ValueError): write_market({'X':{date(2023,1,3):1},'Y':{}},[Asset('X','bond',1),Asset('Y','bond',1)],date(2023,1,1),date(2025,1,1),Path(d))
