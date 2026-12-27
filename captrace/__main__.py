import argparse, json, sys
from pathlib import Path
from .engine import evaluate, read_json


def main():
    ap=argparse.ArgumentParser(description='Evaluate a local, fictional loyalty-credit policy; no posting or payment.')
    ap.add_argument('policy',type=Path);ap.add_argument('events',type=Path);ap.add_argument('out',type=Path)
    ns=ap.parse_args()
    try:
        result=evaluate(read_json(ns.policy),read_json(ns.events))
        with ns.out.open('x',encoding='utf8') as f: json.dump(result,f,ensure_ascii=False,indent=2); f.write('\n')
    except (OSError,ValueError) as e: print(str(e),file=sys.stderr); return 2
    print(f"{result['unique_count']} unique events. Open the output to see rule-bound decisions. Nothing posted.");return 0

if __name__=='__main__': raise SystemExit(main())
