from fractions import Fraction
from itertools import permutations
from pathlib import Path
import json,random,unittest
from captrace.engine import evaluate, InputError
EX=Path(__file__).resolve().parents[1]/'captrace_demo'
P=json.loads((EX/'policy.json').read_text()); E=json.loads((EX/'events.json').read_text())
SALE=E[0]; RETURN=E[3]

class TestCap(unittest.TestCase):
    def test_fixture(self):
        x=evaluate(P,E)
        self.assertEqual(x['unique_count'],8); self.assertEqual(x['replays'],{'RETURN-1':1})
        t={r['id']:r for r in x['trace']}
        self.assertEqual([r['delta_minor'] for r in x['trace']],[1000,800,1100,-249,700,-751,-122,122])
        self.assertEqual(t['RETURN-1']['cap_month'],'2026-12'); self.assertEqual(t['RETURN-1']['posting_month'],'2027-01')
        self.assertEqual(t['JAN-B']['cap_used_after'],1800)
        self.assertEqual([i['minor'] for i in x['origin_cap_used']],[800,1800])
        self.assertEqual([i['minor'] for i in x['posted_net_credit']],[1800,800])
    def test_zero_credit_is_known(self):
        self.assertEqual(evaluate({**P,'rate_bps':0},[SALE])['trace'][0]['delta_minor'],0)
    def test_shuffled_input_and_equivalent_offset(self):
        for seed in range(15):
            items=E.copy();random.Random(seed).shuffle(items)
            self.assertEqual(evaluate(P,E),evaluate(P,items))
        p={**SALE,'at':'2026-12-31T23:40:00+08:00'}
        self.assertEqual(evaluate(P,[p,SALE])['replays'],{'DEC-A':1})
    def test_conflicting_event_or_sequence(self):
        with self.assertRaisesRegex(InputError,'Conflicting'):evaluate(P,[SALE,{**SALE,'eligible_minor':7}])
        with self.assertRaisesRegex(InputError,'Ambiguous'):evaluate(P,[SALE,{**SALE,'id':'other'}])
    def test_missing_or_cross_account_sale(self):
        for bad in [{**RETURN,'account':'other'},{**RETURN,'at':'2020-04-05T00:00:00Z'}, {**RETURN,'original':'?'}]:
            with self.assertRaises(InputError):evaluate(P,[SALE,bad])
    def test_invalid_inputs(self):
        for change in [{'at':'2027-04-30T00:00:00'},{'eligible_minor':True},{'eligible_minor':1.20},{'currency':'EUR'},{'request_minor':-1},{'unknown':7}]:
            with self.assertRaises(InputError): evaluate(P,[{**SALE,**change}])
        with self.assertRaises(InputError):evaluate(P,[SALE,{**RETURN,'returned_base_minor':99999}])
    def test_partitions_against_fraction_oracle(self):
        # Independent oracle: total after each prefix from rational value, summed from immutable history.
        rng=random.Random(127)
        for seed in range(350):
            base=rng.randint(2,20000); request=rng.randint(0,base); a={**SALE,'eligible_minor':base,'request_minor':request}
            grant=min(request,1100,1800,int(Fraction(base,4))); n=0; events=[a]; cuts=[]
            while n<base:
                part=rng.randint(1,base-n);n+=part; cuts.append(part)
                events.append({**RETURN,'id':f'R{len(cuts)}','seq':len(cuts),'returned_base_minor':part})
            x=evaluate(P,events); cum=0
            for k,step in enumerate(x['trace'][1:],1):
                cum-=step['delta_minor']
                self.assertEqual(cum,int(Fraction(grant*sum(cuts[:k]),base)))
            self.assertEqual(cum,grant)
