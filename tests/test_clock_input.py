import unittest
from captrace.engine import evaluate,InputError
from test_captrace import P,E
class ClockInput(unittest.TestCase):
    def test_offsets_have_valid_fields_and_known_basis(self):
        for value in ['2026-08-03T09:00:00-00:00','2026-08-03T09:00:00+12:70','2026-08-03T09:00:00+24:00']:
            with self.assertRaises(InputError):evaluate(P,[{**E[0],'at':value}])
    def test_policy_currency_is_text(self):
        with self.assertRaises(InputError):evaluate({**P,'currency':[]},[])
