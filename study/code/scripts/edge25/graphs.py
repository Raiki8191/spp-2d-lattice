"""Verify or recover Dec22 initial graph bytes using the original local generator."""
import csv,hashlib,json,zipfile,subprocess as sp,sys,math,concurrent.futures as cf
from pathlib import Path
base=Path('output/dec22-additional')
old=base/'reduced7100'
an=old/'analysis-969d4c4a081f4972ba90b5b0c52b54b5'
record=Path('output/edge25/graphs.csv')
def rows(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check():
 plan=rows(old/'plan7100.csv')
 runs=rows(an/'runs.csv')
 r={x['run_id']:x for x in runs}
 assert len(plan)==len(runs)==len(r)==len(set(x['run_id'] for x in plan))==7100
 graphs={}
 for x in plan:
    y=r[x['run_id']]
    folder=base/'production/runs'/x['graph_id']
    d=folder/'initial';p=d/'graph.bin'
    if p not in graphs:
        assert p.resolve()==Path.cwd()/p and p.stat().st_size==9*int(x['M'])
        h=digest(p)
        assert json.loads((d/'manifest.json').read_text())==[int(x['graph_seed']),x['q'],h,digest(d/'stats.csv')]
        graphs[p]=[str(p),x['L'],x['q'],x['graph_seed'],h,p.stat().st_size]
    with zipfile.ZipFile(folder/(x['run_id']+'.zip')) as z:
        identity=json.loads(z.read('id.json'))
        assert all(v==str(identity[k])==y[k] for k,v in x.items())
        assert identity['graph_sha256']==graphs[p][4]
        stats=next(csv.DictReader(z.read('stats.csv').decode().splitlines()))
        for k in ['delta_P_max','P_before','P_after','S_before','S_after','accepted','r_before','r_after']:
            assert math.isclose(float(stats[k]),float(y[k]),abs_tol=1e-12,rel_tol=1e-12)
 assert len(graphs)==1000
 for a in rows(an/'summary.csv'):
    if a['metric'] in ('delta_P_max','P_before','P_after','S_before','S_after'):
        group={}
        for y in runs:
            if float(y['q'])==float(a['q']) and y['L']==a['L']:group.setdefault(y['graph_id'],[]).append(float(y[a['metric']]))
        assert len(group)==100 and math.isclose(sum(sum(v)/len(v) for v in group.values())/100,float(a['mean']),abs_tol=1e-12)
 return list(graphs.values())
def process(part):
 with sp.Popen(['java','-Xmx1800m','-XX:+UseSerialGC','-cp','output/edge25/restore','spp.Recreate'],stdin=sp.PIPE,stdout=sp.PIPE,text=True) as p:
    for path,l,q,seed,h,b in part:
        if action=='restore' and Path(path).exists():
            assert digest(Path(path))==h
            continue
        print(l,q,seed,h,path if action=='restore' else '',file=p.stdin,flush=True)
        assert p.stdout.readline().strip()==h,path
    p.stdin.close()
    assert p.wait()==0
if __name__=='__main__':
 action=sys.argv[1]
 assert not sys.flags.optimize and action in ['verify','restore']
 if action=='verify':data=check()
 else:data=[list(v.values()) for v in rows(record)]
 print('validated',len(data),flush=True)
 with cf.ThreadPoolExecutor(3) as pool:list(pool.map(process,[data[i::3] for i in range(3)]))
 if action=='verify':
    with record.open('x',newline='') as f:
        w=csv.writer(f);w.writerow('path L q seed sha256 bytes'.split());w.writerows(data)
 print('PASS',len(data))
