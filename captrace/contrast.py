"""Private synthetic counterfactual lab. Never executes payments or applies alternative rules.
The slow auditor rebuilds credit and return balances from immutable historical prefixes.
"""
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from fractions import Fraction
from pathlib import Path
import argparse,json,sys
from .engine import evaluate,read_json
DEMO=Path(__file__).resolve().parents[1]/'captrace_demo'
MODES={'policy':'Original documented policy','per_return':'Round each return separately',
       'posting_month':'Release quota in posting month','uncapped_return':'Reverse the uncapped base rate'}


def audited(raw,config,mode='policy'):
    """An independent test calculator, only for prevalidated, small synthetic fixtures."""
    if mode not in MODES: raise ValueError('Unknown comparison model')
    if len(raw)>512: raise ValueError('This quadratic small-fixture demonstrator is limited to 512 events')
    fixed=timezone(timedelta(minutes=config['offset_minutes']))
    identity={};source=[]
    for orig in raw:
        e={**orig,'at':datetime.fromisoformat(orig['at'].replace('Z','+00:00')).astimezone(timezone.utc)}
        if e['id'] not in identity: source.append(e);identity[e['id']]=e
        elif identity[e['id']]!=e: raise ValueError('Conflicting event; no demonstration')
    source.sort(key=lambda e:(e['at'],e['seq'],e['id']))
    journal=[];grants={};parts=defaultdict(list)
    for e in source:
        m=e['at'].astimezone(fixed);post=f'{m.year:04d}-{m.month:02d}';acct=e['account']
        if e['kind']=='sale':
            bucket=post;base=e['eligible_minor']
            already=sum(entry['delta_minor'] for entry in journal if (entry['account'],entry['bucket'])==(acct,bucket))
            grant=min(e['request_minor'],config['order_cap_minor'],int(Fraction(base*config['rate_bps'],10000)),
                      max(0,config['month_cap_minor']-already))
            grants[e['id']]=(acct,bucket,base,grant)
            d=grant
        else:
            orig=e['original'];owner,origin,base,grant=grants[orig]
            if acct!=owner:raise ValueError('Cross-account original')
            bucket=post if mode=='posting_month' else origin
            before=sum(parts[orig]);part=e['returned_base_minor'];after=before+part;parts[orig].append(part)
            if not 0<after<=base:raise ValueError('Return exceeds original base')
            if mode=='per_return': d=-int(Fraction(grant*part,base))
            elif mode=='uncapped_return':
                d=-(int(Fraction(after*config['rate_bps'],10000))-int(Fraction(before*config['rate_bps'],10000)))
            else:
                d=-(int(Fraction(grant*after,base))-int(Fraction(grant*before,base)))
        journal.append({'id':e['id'],'account':acct,'posting':post,'bucket':bucket,'delta_minor':d})
    return journal


def contrast(config,raw):
    if not isinstance(raw,list) or len(raw)>512:raise ValueError('Small fixture required: no more than 512 events')
    production=evaluate(config,raw)
    live=[{'id':e['id'],'account':e['account'],'posting':e['posting_month'],'bucket':e['cap_month'],'delta_minor':e['delta_minor']}
          for e in production['trace']]
    truth=audited(raw,config)
    if truth!=live:raise AssertionError('Adapters disagree; do not use these results')
    outputs={}
    for mode, label in MODES.items():
        if mode=='policy':continue
        obs=audited(raw,config,mode)
        ds=[{'id':a['id'],'expected_delta_minor':a['delta_minor'],'hypothetical_delta_minor':b['delta_minor'],
             'expected_bucket':a['bucket'],'hypothetical_bucket':b['bucket']} for a,b in zip(truth,obs) if a!=b]
        outputs[mode]={'meaning':label,'changed_events':len(ds),'first_witness':ds[0] if ds else None,'all_witnesses':ds,
                       'final_net_difference_minor':sum(z['delta_minor'] for z in obs)-sum(z['delta_minor'] for z in truth)}
    return {'purpose':'Counterfactual lab only; every alternative is intentionally contrary to the fictional policy.',
            'currency':config['currency'],'accepted_input_rows':len(raw),'unique_events':len(live),
            'compared_with_independent_rational_oracle':True,'experiments':outputs}


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--policy',type=Path,default=DEMO/'policy.json');ap.add_argument('--events',type=Path,default=DEMO/'events.json')
    a=ap.parse_args()
    try:
        print(json.dumps(contrast(read_json(a.policy),read_json(a.events)),indent=2));return 0
    except (OSError,ValueError,OverflowError) as e:
        print('No comparison:',e,file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
