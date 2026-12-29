"""Validation-only matched replays on 64x64 graph; never opens the 512 replay worker."""
import csv
import gzip
import json
import os
import time
import hashlib
import copy
import engine41 as e

H=e.ROOT/'output/edge38/20261229-0226'
D=next(H.glob('03_*'))
F=e.ROOT/'output/edge40-fine-q/20261229-1358'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def test_pair():
    with next(H.glob('02_*/plan.csv')).open(encoding='utf-8-sig') as f:
        x=next(r for r in csv.DictReader(f) if r['id']=='E64q00500_000')
    assert int(x['L'])==64
    sealed=json.loads((F/'seal40.json').read_bytes())
    for base in (F/'Distance38.java',*(F/'classes').rglob('*.class')):
        rel=base.relative_to(F)
        assert sha(e.HERE/rel)==sha(base)==sealed[str(rel)]
    assert sha(e.HERE/'Distance38.java')==sha(H/'Distance38.java')
    assert sha(e.HERE/'ref41.json')==sha(F/'p0.json')
    old,_=e.anchors(x['path'],x['hash'])
    checks=[]
    p=e.launch(test=True)
    try:
        for j in (0,1):
            run=old[j]['run']
            with gzip.open(D/(run+'.json.gz'),'rt',encoding='utf8') as f:
                previous=json.load(f)
            assert previous['origin']=='production'
            baseline=e.extract(previous)
            assert e.validate(baseline,x,j,old[j])
            measured=e.measure(p,x,j,old[j])
            for k,v in baseline.items():
                assert measured[k]==v,(run,k)
            checks.append(dict(run=run,edge=measured['best'],position=int(old[j]['position']),
                               length=int(old[j]['length']),stateCount=len(measured['states']),
                               observed=len(measured['loc']),beforeAfter=len(measured['cross']),
                               **{k:measured[k] for k in ('seconds','java','spp','bfs','heap')}))
            bad=copy.deepcopy(measured)
            bad['loc']['jump']+=1
            try:
                e.validate(bad,x,j,old[j])
                raise AssertionError('post jump mislabel accepted')
            except ValueError:
                pass
            bad=copy.deepcopy(measured)
            bad['states'][str(bad['loc']['P90'])]['ell']+=1.
            try:
                e.validate(bad,x,j,old[j])
                raise AssertionError('bad ell accepted')
            except ValueError:
                pass
    finally:
        code=e.close(p)
    assert code==0
    assert any(1<c['position']<c['length'] for c in checks)
    assert any(float(old[j]['J'])<float(old[j]['J_request']) for j in (0,1))
    print(json.dumps(dict(L=64,q=.05,replay=checks,exit=code,java=p.log.name),indent=2))
    return dict(L=64,q=.05,replay=checks,exit=code,java=p.log.name,
                compared='all selected integer totals, pair counts, values, seeds and both sides of crossings vs edge38; replay edge and request checked against original stats',
                measuredAt=e.now(),mismatches=0,testOnly=True)

if __name__=='__main__':
    result=test_pair()
    out=e.HERE/'preflight41'/('engine-'+str(time.time_ns())+'.json')
    with out.open('x',encoding='utf8') as f:
        json.dump(result,f,indent=2)
