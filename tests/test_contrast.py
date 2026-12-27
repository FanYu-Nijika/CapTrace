"""Check an independent prefix-sum/Fraction journal against the optimized implementation."""
import random,unittest
from datetime import datetime,timezone,timedelta
from captrace.contrast import contrast,audited
from captrace.engine import evaluate,InputError
from test_captrace import P,E

def gen(seed, steps=45):
    rng=random.Random(seed); initial=datetime(2026,12,31,6,0,tzinfo=timezone.utc)
    p={**P,'rate_bps':rng.choice([0,1333,2500,9999,10000]),'offset_minutes':rng.choice([-480,0,330,480,840]),
       'month_cap_minor':rng.randrange(0,3000),'order_cap_minor':rng.randrange(0,1350)}
    items=[];remaining={}
    for j in range(steps):
        a=rng.choice(('ALPHA','BRAVO','CHARLIE'))
        e={'at':(initial+timedelta(hours=j*2)).isoformat(),'seq':j,'account':a,'currency':'SGD','id':f'E{j:02d}'}
        eligible=[k for (acct,k),bal in remaining.items() if acct==a and bal>0]
        if eligible and rng.random()<.52:
            original=rng.choice(eligible);bal=remaining[a,original];part=rng.choice([1,bal,rng.randint(1,bal)])
            e.update(kind='return',original=original,returned_base_minor=part);remaining[a,original]-=part
        else:
            b=rng.randint(1,15000);remaining[a,e['id']]=b
            e.update(kind='sale',eligible_minor=b,request_minor=rng.choice([0,rng.randint(1,2500),b]))
        items.append(e)
        if rng.random()<.06: items.append(e.copy())
    rng.shuffle(items)
    return p,items

class TestContrast(unittest.TestCase):
    def test_mutants_honestly_disagree(self):
        x=contrast(P,E)['experiments']
        a=x['per_return']['first_witness'];self.assertEqual((a['id'],a['expected_delta_minor'],a['hypothetical_delta_minor']),('RETURN-2',-751,-750))
        b=x['posting_month']; first=b['first_witness'];self.assertEqual((first['id'],first['expected_bucket'],first['hypothetical_bucket']),('RETURN-1','2026-12','2027-01'))
        coupled=next(z for z in b['all_witnesses'] if z['id']=='JAN-B');self.assertEqual((coupled['expected_delta_minor'],coupled['hypothetical_delta_minor']),(700,949))
        c=x['uncapped_return']['all_witnesses']; j=next(z for z in c if z['id']=='RETURN-3')
        self.assertEqual((j['expected_delta_minor'],j['hypothetical_delta_minor']),(-122,-250))
    def test_many_households_prefixes(self):
        for seed in range(168):
            p,raw=gen(seed);a=evaluate(p,raw)['trace'];b=audited(raw,p)
            self.assertEqual([(e['id'],e['posting_month'],e['cap_month'],e['delta_minor']) for e in a],
                             [(e['id'],e['posting'],e['bucket'],e['delta_minor']) for e in b],f'seed {seed}')
    def test_limit_and_input_conflict(self):
        with self.assertRaises(ValueError):contrast(P,[E[0]]*513)
        with self.assertRaises(InputError):contrast(P,[E[0],{**E[0],'request_minor':0}])
    def test_minimal_policy_has_no_witness(self):
        x=contrast(P,[E[0]])['experiments']
        self.assertTrue(all(d['first_witness'] is None and d['changed_events']==0 for d in x.values()))
