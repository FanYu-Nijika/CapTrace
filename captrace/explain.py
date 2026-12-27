"""Tie the result of a specified synthetic replay to exactly the local rule evidence."""
import argparse,hashlib,json,sys
from pathlib import Path
from .engine import evaluate, read_json
DEMO=Path(__file__).resolve().parents[1]/'captrace_demo'


def decision(event,config=None,events=None,proof=None):
    config=config or DEMO/'policy.json';events=events or DEMO/'events.json';proof=proof or DEMO/'proof'
    result=evaluate(read_json(config),read_json(events))
    found=next((r for r in result['trace'] if r['id']==event),None)
    if not found:raise ValueError('No such event in these input files')
    index=read_json(proof/'index.json')
    pinned={'stateRoot':index['stateRoot'],'byteSha256':index['byteSha256']}
    byte_hash=hashlib.sha256((proof/'skills.v5').read_bytes()).hexdigest()
    if byte_hash!=pinned['byteSha256']:
        raise ValueError('Saved evidence does not match the downloaded byte pin. Rerun the official offline verifier.')
    def cite(rule):
        info=next(x for x in index['queries'] if x['rule']==rule)
        check=read_json(proof/f'{rule}.verify.json');pointer=read_json(proof/f'{rule}.cite.json')
        bundle=read_json(proof/f'{rule}.receipt.json');body=bundle['receipt']
        source=(DEMO/'cards'/rule/'SKILL.md').read_text(encoding='utf8').rstrip('\n')
        digest=hashlib.sha256(source.encode('utf8')).hexdigest()
        first=body['queryResult']['hits'][0]
        if (not check.get('ok') or not check.get('redactedCaller') or check['decision']!='allow'
            or check['integrity']!='record-and-replay' or info['receipt']!=check['receiptId'] or body['receiptId']!=check['receiptId']
            or any(check.get(k)!=value or body.get(k)!=value for k,value in pinned.items())
            or pointer['pack']!=pinned or bundle['pack']!=pinned
            or info['rank']!=1 or info['objectId']!=first['objectId'] or info['query']!=body['query']
            or digest!=info['sourceSha256']):
            raise ValueError('Saved evidence does not match the local index or rule text. Rerun the official offline verifier.')
        return {'rule':rule, 'receipt':check['receiptId'],'object':info['objectId'],
                'source_sha256':digest, 'official_bundle_pointer':pointer['bundleSha256'],'file':rule+'.receipt.json'}
    limiting=','.join(found['binding'])
    if found['kind']=='sale':
        meaning=f"The credit grant is {found['delta_minor']} minor units, limited by {limiting}."
    else:
        meaning=(f"This return reverses {-found['delta_minor']} minor units. Its posting appears in {found['posting_month']}; "
                 f"quota is restored in {found['cap_month']}. These are different accounting views.")
    rules=list(found['rules'])
    if event in result['replays']: rules.append('event-order')
    return {'event':event,'answer':meaning,'computed_from_input':found,'identical_transport_replays':result['replays'].get(event,0),
            'sources':[cite(r) for r in rules], 'evidence_mode':'pack byte and rule/citation consistency checked locally; official results are saved replay output, not a new official replay', 'boundary':'Numbers are local computation; receipts demonstrate retrieval of policy text only.'}


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('event')
    ap.add_argument('--policy',type=Path);ap.add_argument('--events',type=Path);ap.add_argument('--proof',type=Path)
    a=ap.parse_args()
    try:print(json.dumps(decision(a.event,a.policy,a.events,a.proof),indent=2))
    except (OSError,KeyError,IndexError,ValueError,StopIteration,TypeError) as e: print('Not answered:',e,file=sys.stderr);return 2
    return 0
if __name__=='__main__':raise SystemExit(main())
