"""An order-of-events model for earned purchase credits and partial returns.
All values integer minor units; never touches payments or a provider account.
"""
from collections import Counter
from datetime import datetime, timezone, timedelta
import json
import re

CORE = {'id','at','seq','account','kind','currency'}
SIDE = {'sale':{'eligible_minor','request_minor'}, 'return':{'original','returned_base_minor'}}
TOKEN = re.compile(r'[A-Za-z0-9_.-]{1,80}\Z')
STAMP = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)\Z')


class InputError(ValueError): pass


def number(v, key, low=0, high=10**14):
    if type(v) is not int or not low <= v <= high:
        raise InputError(f'{key}: expected integer in {low}..{high}')
    return v


def token(v,key):
    if type(v) is not str or TOKEN.fullmatch(v) is None: raise InputError(f'{key}: invalid token')
    return v


def read_json(path):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d: raise InputError(f'Duplicate JSON key: {k}')
            d[k]=v
        return d
    if path.stat().st_size > 12_000_000: raise InputError('Input too large; use fewer than 12 MB')
    return json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)


def policy(x):
    required={'currency','offset_minutes','rate_bps','order_cap_minor','month_cap_minor'}
    if type(x) is not dict or set(x)!=required: raise InputError('Unexpected policy fields')
    if not isinstance(x['currency'], str) or x['currency'] not in {'SGD','USD','CNY','EUR'}: raise InputError('This example supports four two-decimal currencies')
    number(x['offset_minutes'],'offset_minutes',-12*60,14*60)
    number(x['rate_bps'],'rate_bps',0,10000)
    for k in ('order_cap_minor','month_cap_minor'): number(x[k],k)
    return dict(x)


def normalize(raw,cur):
    if type(raw) is not dict or not isinstance(raw.get('kind'),str) or raw['kind'] not in SIDE:
        raise InputError('Unrecognized event kind')
    if set(raw)!=CORE|SIDE[raw['kind']]: raise InputError('Missing or unexpected event fields')
    e=dict(raw)
    for k in ('id','account'): token(e[k],k)
    if e['currency']!=cur: raise InputError('Mixed or unknown currency: process one policy currency per run')
    number(e['seq'],'seq',0,10**9)
    s=e['at']
    if type(s) is not str or not STAMP.fullmatch(s): raise InputError('Explicit RFC3339 timestamp with UTC offset required')
    if not s.endswith('Z') and (s.endswith('-00:00') or int(s[-5:-3])>23 or int(s[-2:])>=60):
        raise InputError('Offset is unknown or invalid')
    try: e['at']=datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(timezone.utc)
    except (ValueError,OverflowError) as exc: raise InputError(f'Invalid timestamp: {s}') from exc
    if e['kind']=='sale':
        number(e['eligible_minor'],'eligible_minor',1); number(e['request_minor'],'request_minor')
    else:
        token(e['original'],'original'); number(e['returned_base_minor'],'returned_base_minor',1)
    return e


def sequence(raw,cur):
    if type(raw) is not list or len(raw)>25000: raise InputError('Expected a list of at most 25,000 events')
    unique,slots,replays={},set(),Counter()
    for i,item in enumerate(raw,1):
        try: e=normalize(item,cur)
        except InputError as exc: raise InputError(f'Input record {i}: {exc}') from exc
        identity=e['id']
        if identity in unique:
            if unique[identity]!=e: raise InputError(f'Conflicting event identity: {identity}')
            replays[identity]+=1; continue
        slot=e['account'],e['at'],e['seq']
        if slot in slots: raise InputError('Ambiguous causal order for same account and instant; unique source sequence required')
        unique[identity]=e; slots.add(slot)
    return sorted(unique.values(),key=lambda e:(e['at'],e['seq'],e['id'])),dict(sorted(replays.items()))


def evaluate(config,raw):
    config=policy(config); currency=config['currency']; events,replays=sequence(raw,currency)
    tz=timezone(timedelta(minutes=config['offset_minutes']))
    balances,posted,sales,trace=Counter(),Counter(),{},[]
    for e in events:
        account=e['account']; 
        try: period=e['at'].astimezone(tz).strftime('%Y-%m')
        except OverflowError as exc: raise InputError('Offset moves date outside supported years') from exc
        refs=[]; limits={}
        if e['kind']=='sale':
            origin=period; current=balances[account,origin]
            limits={'requested':e['request_minor'], 'ratio_floor':e['eligible_minor']*config['rate_bps']//10000,
                    'order_cap':config['order_cap_minor'],'origin_month_remaining':config['month_cap_minor']-current}
            change=min(limits.values())
            refs=['grant-guard']; actions=[k for k,v in limits.items() if v==change]
            sales[e['id']]={'account':account,'period':origin,'base':e['eligible_minor'],'grant':change,'returned':0,'released':0}
        else:
            sale=sales.get(e['original'])
            if not sale or sale['account']!=account: raise InputError('Original sale missing, in the future, or belongs to another account')
            origin=sale['period']
            newbase=sale['returned']+e['returned_base_minor']
            if newbase>sale['base']: raise InputError('Cumulative returns exceed original eligible base')
            newrelease=sale['grant']*newbase//sale['base']
            change=-(newrelease-sale['released'])
            limits={'original_grant':sale['grant'],'original_base':sale['base'],'cumulative_returned_base':newbase,'cumulative_released':newrelease}
            refs=['refund-carry','origin-bucket'];actions=['cumulative_original_grant']
            sale['returned'],sale['released']=newbase,newrelease
        before=balances[account,origin]; balances[account,origin]+=change
        after=balances[account,origin]
        if not 0<=after<=config['month_cap_minor']: raise AssertionError('Cap invariant failed')
        posted[account,period]+=change
        trace.append(dict(id=e['id'],kind=e['kind'],account=account,posting_month=period,cap_month=origin,
             at_utc=e['at'].isoformat(),delta_minor=change,cap_used_before=before,cap_used_after=after,
             limits=limits,binding=actions,rules=refs))
    if sum(posted.values())!=sum(balances.values()): raise AssertionError('Two ledger views do not conserve signed credits')
    def bucket(c): return [{'account':a,'month':m,'minor':n} for (a,m),n in sorted(c.items())]
    return {'model':'captrace-demo/1','currency':currency,'input_count':len(raw),'unique_count':len(events),
            'replays':replays,'trace':trace,'origin_cap_used':bucket(balances),'posted_net_credit':bucket(posted)}
