"""Construct and genuinely replay a private four-card Knolo V5 demonstration.
No server port, publishing, remote model, login, memory export, or private inputs.
Usage: python captrace_demo/verify_pack.py --deps /path/to/node_modules --output fresh_dir
"""
from __future__ import annotations
import argparse, hashlib, json, os, queue, shutil, subprocess, tempfile, threading
from pathlib import Path
LOCAL=Path(__file__).resolve().parent
QUERIES={
 'grant-guard':'How are requested credit, basis points, order ceiling and unused monthly quota combined?',
 'refund-carry':'How are tiny partial returns rounded against the actual historical grant without losing a unit?',
 'origin-bucket':'Which month regains quota headroom when a sale is returned in a later posting month?',
 'event-order':'What happens to an ambiguous source sequence or conflicting replay at the same instant?',
}
def save(path,v): path.write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n',encoding='utf8')

class MCP:
    def __init__(self, cmd, cwd, env):
        self.p=subprocess.Popen(cmd,cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                bufsize=1,text=True,encoding='utf8')
        self.queue=queue.Queue(); self.id=0
        def recv():
            try:
                for line in self.p.stdout:
                    try: self.queue.put(json.loads(line))
                    except ValueError: self.queue.put({'invalid_line':line[:100]})
            finally:self.queue.put({'terminal':True})
        threading.Thread(target=recv,daemon=True).start()
    def send(self,method,params,notify=False):
        msg={'jsonrpc':'2.0','method':method,'params':params}
        if not notify: self.id+=1; msg['id']=self.id
        self.p.stdin.write(json.dumps(msg)+'\n'); self.p.stdin.flush()
        if notify:return
        for _ in range(25):
            try: obj=self.queue.get(timeout=14)
            except queue.Empty as exc: raise RuntimeError(f'MCP timed out: {method}') from exc
            if obj.get('terminal'):raise RuntimeError('MCP exited: '+self.p.stderr.read()[:700])
            if obj.get('id')!=self.id: continue
            if 'error' in obj:raise RuntimeError(f'MCP {method}: {obj["error"]}')
            return obj['result']
        raise RuntimeError('Too many unexpected protocol messages')
    def tool(self,name,arguments):
        response=self.send('tools/call',{'name':name,'arguments':arguments})
        if response.get('isError'):raise RuntimeError(f'{name} failed: '+str(response.get('content'))[:650])
        return response['structuredContent']
    def start(self):
        self.send('initialize',{'protocolVersion':'2025-11-25','capabilities':{},
           'clientInfo':{'name':'CapTrace offline reader','version':'1.0'}})
        self.send('notifications/initialized',{},True)
    def close(self):
        self.p.stdin.close()
        try:self.p.wait(timeout=4)
        except subprocess.TimeoutExpired:self.p.terminate();self.p.wait(timeout=4)


def build(deps, dest):
    deps=deps.resolve();dest=dest.resolve()
    if dest.exists():raise FileExistsError('Choose a fresh output directory; refusing to overwrite')
    box=deps/'@knolo/box/bin/knolo-box.mjs'; cli=deps/'@knolo/cli/bin/knolo.mjs'; mcp=deps/'@knolo/mcp/bin/knolo-mcp.mjs'
    if not all(p.is_file() for p in (box,cli,mcp)):raise FileNotFoundError('Expected @knolo/box, @knolo/cli and @knolo/mcp in node_modules')
    node=shutil.which('node')
    if not node:raise FileNotFoundError('A Node 20+ runtime is needed for this optional reproduction.')
    with tempfile.TemporaryDirectory() as d:
        base=Path(d); pub=base/'publisher'; rec=base/'receiver'; artifacts=base/'proof'
        for p in [pub,rec,artifacts]:p.mkdir()
        (pub/'managed').mkdir(); (rec/'audit').mkdir()
        (pub/'skills').mkdir()
        for card in QUERIES:
            p=pub/'skills'/card;p.mkdir();shutil.copy(LOCAL/'cards'/card/'SKILL.md',p/'SKILL.md')
        def env_for(cwd):
            env={'HOME':str(cwd),'PATH':str(Path(node).parent)+os.pathsep+os.defpath,'LANG':'C.UTF-8','TZ':'UTC',
                 'USERPROFILE':str(cwd),'XDG_CONFIG_HOME':str(cwd/'xdg-config'),'XDG_CACHE_HOME':str(cwd/'xdg-cache')}
            # Windows needs these OS markers, never pass tokens, API keys or login paths.
            for key in ['SYSTEMROOT','WINDIR','COMSPEC','PATHEXT']:
                if key in os.environ:env[key]=os.environ[key]
            return env
        def run(exe,args,cwd):
            r=subprocess.run([node,str(exe),*map(str,args)],cwd=cwd,env=env_for(cwd),capture_output=True,text=True,timeout=35)
            if r.returncode: raise RuntimeError(f'{exe.name} {args[0]} failed: {r.stderr[:800]}')
            return json.loads(r.stdout) if r.stdout.strip() else {}
        run(box,['init','--config','box.json','--skills',pub/'skills','--managed-skills',pub/'managed','--agent','captrace-publisher'],pub)
        run(box,['build','--config','box.json'],pub)
        home=pub/'.knolo/box';pins=json.loads((home/'pins.json').read_text())['scopes']
        if set(pins)!= {'skills'}:raise RuntimeError('Unexpected scope; refusing to make a pack')
        pin=pins['skills'];shutil.copy(home/'skills.v5',rec/'skills.v5');shutil.copy(home/'policy.json',rec/'policy.json')
        real=run(cli,['verify','skills.v5'],rec);assert real['verified'] and real['stateRoot']==pin['stateRoot']
        run(cli,['mount','add','sha256:'+pin['sha256'],'--path',rec/'skills.v5','--policy',rec/'policy.json',
                 '--config',rec/'knolo-mcp.json','--id','skills','--agent','captrace-reader','--audit-dir',rec/'audit'],rec)
        session=MCP([node,str(mcp),'--config',str(rec/'knolo-mcp.json')],rec,env_for(rec));result=[]
        try:
            session.start()
            vs=session.tool('knolo_verify',{'imageId':'skills'})['results'][0];assert vs['valid'] and vs['stateRoot']==pin['stateRoot']
            status=session.tool('knolo_status',{});assert len(status['mounts'])==1
            for card,query in QUERIES.items():
                ans=session.tool('knolo_search',{'query':query,'imageIds':['skills']})
                hits=ans['hits']
                if not hits:raise RuntimeError('No hit for '+card)
                h=hits[0]
                doc=session.tool('knolo_get',{'imageId':'skills','objectId':h['objectId'],'stateRoot':h['stateRoot']})
                source=(pub/'skills'/card/'SKILL.md').read_text(encoding='utf8').rstrip('\n')
                retrieved=doc['content'].rstrip('\n')
                metadata,sep,body=retrieved.partition('\n\n')
                if not sep or metadata.splitlines()!=[f'source: skills/{card}/SKILL.md', 'locator: lines 1-3'] or body!=source:
                    raise RuntimeError(f'Retrieved body or reported source locator differs for {card}; refusing the proof')
                retrieved=body
                source_hash=hashlib.sha256(retrieved.encode('utf8')).hexdigest()
                receipt=ans['receipts'][0]['receiptId']; out=f'{card}.receipt.json'
                run(cli,['receipt','export',receipt,'--config','knolo-mcp.json','--out',out,'--redact'],rec)
                verified=run(cli,['receipt','verify',out,'--pack','skills.v5'],rec)
                cited=run(cli,['receipt','cite',out,'--pack','skills.v5'],rec)
                if not verified.get('ok'):raise RuntimeError(f'Replay rejected for {card}')
                bundle=json.loads((rec/out).read_text())
                if bundle.get('redacted',{}).get('caller') is not True and not verified.get('redactedCaller'):raise RuntimeError('Caller redaction is not proven')
                shutil.copy(rec/out,artifacts/out)
                save(artifacts/f'{card}.verify.json',verified);save(artifacts/f'{card}.cite.json',cited)
                result.append({'rule':card,'query':query,'rank':1,'objectId':h['objectId'],'receipt':receipt,'sourceSha256':source_hash,
                               'verified':True,'integrity':verified.get('integrity'),'decision':verified.get('decision')})
            negative=session.tool('knolo_search',{'query':'chrysoberyl astrophotometry spectroheliograph','imageIds':['skills']})
            if negative['hits']: raise RuntimeError('Out-of-domain negative control returned hits')
        finally:session.close()
        shutil.copy(rec/'skills.v5',artifacts/'skills.v5');shutil.copy(rec/'policy.json',artifacts/'policy.json')
        versions={x:json.loads((deps/x/'package.json').read_text())['version'] for x in ('@knolo/box','@knolo/cli','@knolo/mcp','@knolo/core')}
        report={'private_demo_only':True,'scope':'skills only','byteSha256':pin['sha256'],'stateRoot':pin['stateRoot'],
                'verified_sources':len(result),'negative_control_hits':0,'versions':versions,'queries':result,
                'meaning':'Official local record/replay and exact rule-text match. Neither authenticates financial subject matter nor payout.'}
        save(artifacts/'index.json',report)
        # No temporary home, host path, customer data or credentials should occur in receipts.
        for p in artifacts.glob('*.json'):
            s=p.read_text()
            if str(base) in s or str(deps) in s:raise RuntimeError('Build path remained in '+p.name)
        shutil.copytree(artifacts,dest)
        return report

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--deps',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True);a=ap.parse_args();r=build(a.deps,a.output)
    print(json.dumps({k:r[k] for k in ('byteSha256','stateRoot','verified_sources','negative_control_hits')},indent=2))
