"""Repeatable A-F demonstrations. All expected outcomes are asserted."""
import argparse
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path
from scripts.common import offline,EVM
from fedtrace.federation import launch_clinics, aggregate, evaluate
from fedtrace.canonical import model_hash
from fedtrace.ledger import Unavailable, body
from fedtrace.service import Service
from fedtrace.identity import sign,identity


def run(root,scenario='all'):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    results={}
    s=Service(root/'workflow')
    s.run(rounds=2,epochs=3,poison=True,experiment='scenario'+uuid.uuid4().hex)
    exp=workflow=s.store.get('job')['config']['experiment']
    if scenario in ('all','A'):
        d=s.infer();assert s.verify(d['id'])['valid']
        tree=s.ledger.provenance(d['id'])
        results['A']={'decision':d['id'],'verified':True,'provenance':tree}
    if scenario in ('all','B'):
        d=s.infer();p=s.store.path(d['path']);p.write_bytes(p.read_bytes()+b' ')
        assert s.verify(d['id'])['state']=='tampered'
        results['B']=s.verify(d['id'])
    if scenario in ('all','C'):
        deployed=s.store.get('deployed');w=s.store.load_model(deployed['path']);next(iter(w.values())).flat[0]+=7
        s.store.save_model('unanchored.npz',w);s.store.put('deployed',{**deployed,'path':'unanchored.npz'})
        try:
            s.infer()
            raise AssertionError('uncertified model accepted')
        except ValueError as e:assert str(e)=='uncertified_model'
        finally:s.store.put('deployed',deployed)
        results['C']={'refused':True,'reason':'uncertified_model'}
    if scenario in ('all','D'):
        workers=s.store.get(exp+':r1:workers');updates=[s.store.load_model(w['artifact']) for w in workers]
        counts=[w['envelope']['body']['samples'] for w in workers]
        c,parent=s.store.get('job')['config'],s.store.load_model(exp+'/root.npz')
        _,_,rejected=aggregate(parent,updates,counts,c,'robust');replay_weights,all_,_=aggregate(parent,updates,counts,c,'fedavg')
        assert 2 in rejected and all_==[0,1,2]
        # A second model event on the same logical key replays EXACT anchored updates and parent.
        original=s.ledger.get(exp+':r1:model')['body']
        s.store.save_model(exp+'/r1/fedavg-replay.npz',replay_weights)
        replay=body('model',exp+':r1:fedavg-replay','server',exp,1,key=exp+':model',hash=model_hash(replay_weights),
                    parent=original['parent'],accepted=[w['envelope']['body']['id'] for w in workers],rejected={},strategy='fedavg',configuration={'model':c['model'],'dimensions':c['dimensions'],'replay_of':original['id'],'same_updates':True},
                    metrics=evaluate(replay_weights,c))
        s.outbox.enqueue(sign(replay,identity(s.store.home,'server')),[w['envelope']['body']['id'] for w in workers]);s.outbox.flush(force=True)
        assert s.outbox.confirmed(replay['id'])
        results['D']={'same_update_hashes':[model_hash(u,'update') for u in updates], 'robust_rejected':rejected,'fedavg_accepted':all_, 'robust_model':original['id'],'fedavg_model':replay['id'],
                      'robust_auc':original['metrics']['test']['auc'],'fedavg_auc':replay['metrics']['test']['auc']}
    if scenario in ('all','E'):
        home=root/'outage';o=Service(home);exp='outage'+uuid.uuid4().hex
        job=o.configure(rounds=1,epochs=2,experiment=exp);o.outbox.flush(force=True)
        workers=launch_clinics(home,job['config'],1,job['parent'],job['parent_path'])
        o.store.put(exp+':r1:workers',workers)
        with offline(o):
            o.advance(force=True)
            assert o.store.get('job')['phase']=='contributions' and not o.store.get('deployed')
            pending_before=[r['id'] for r in o.outbox.rows() if r['state']=='pending'];assert len(pending_before)==3
            # A real new interpreter reopens durable state while the ledger is still offline.
            subprocess.run([sys.executable,'-m','fedtrace.cli','resume','--home',str(home)],check=True,capture_output=True)
            assert [r['id'] for r in o.outbox.rows() if r['state']=='pending']==pending_before
        o=Service(home);o.advance(force=True)
        assert o.store.get('job')['state']=='complete'
        d=o.infer();assert o.verify(d['id'])['valid']
        mine=lambda:[r for r in o.ledger.records() if r['body']['experiment']==exp]
        count=len(mine());o.outbox.flush(force=True);assert len(mine())==count==6
        results['E']={'pending_survived_restart':pending_before,'records_after_replay':count,'no_duplicates':True,'provenance':o.ledger.provenance(d['id'])}
    if EVM and scenario in ('all','F'):
        # Four QBFT validators tolerate one crash. Two crashes must stop certification, not corrupt it.
        from scripts.network import compose,ready
        f=Service(root/'consensus');exp='consensus'+uuid.uuid4().hex
        f.configure(rounds=1,epochs=2,experiment=exp)
        first=f.ledger.w3.provider.endpoint_uri
        try:
            compose('stop','validator-1')
            assert f.advance(force=True)['state']=='complete'
            fallback=f.ledger.w3.provider.endpoint_uri;assert fallback!=first
            compose('stop','validator-2')
            pending=f.infer();assert pending['state']=='pending'
            try:
                f.infer()
                raise AssertionError('prediction certified without consensus')
            except Unavailable:halted=True
        finally:compose('start','validator-1','validator-2')
        start=time.time()
        while not ready():
            assert time.time()-start<180,'consensus did not recover'
            time.sleep(1)
        recovery=time.time()-start
        f.outbox.flush(force=True);assert f.verify(pending['id'])['valid']
        mine=[r['body']['id'] for r in f.ledger.records() if r['body']['experiment']==exp];assert len(mine)==len(set(mine))==6
        results['F']={'one_validator_down':{'round':'complete','endpoint':fallback},'two_validators_down':{'decision':'pending','predictions_refused':halted},
                      'recovery_seconds':round(recovery,1),'records_after_recovery':len(mine),'no_duplicates':True}
    if EVM:
        w3=s.ledger.w3
        results['evm']={**s.ledger.network(),
                        'transactions':[dict(record=r['body']['id'],kind=r['body']['kind'],round=r['body']['round'],tx=r['receipt']['id'],
                                             block=r['receipt']['block'],gas_used=w3.eth.get_transaction_receipt(r['receipt']['id']).gasUsed)
                                        for r in s.ledger.records() if r['body']['experiment']==workflow]}
    return results


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--scenario',choices=['all','A','B','C','D','E','F'],default='all');parser.add_argument('--home',default='runtime/scenarios/'+uuid.uuid4().hex)
    args=parser.parse_args();results=run(args.home,args.scenario)
    path=Path('reports/scenarios-evm.json' if EVM else 'reports/scenarios.json');path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Verified scenarios: '+', '.join(results)+'; evidence: '+str(path))


if __name__=='__main__':main()
