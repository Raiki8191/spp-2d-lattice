import csv,json,zipfile,sys,math
from pathlib import Path
import numpy as np,pandas as pd
from PIL import Image
sys.path.insert(0,'scripts/edge25')
import run
old=Path('output/edge25')
p=old/'production'
a=old/'analysis-1bdd5492'
out=Path('output/edgeplus')
out.mkdir(exist_ok=True)
progress=json.loads((p/'progress.json').read_text())
assert run.signature()==(p/'fingerprint').read_text()
assert progress['stage']=='complete' and progress['completed']==76000 and set(progress['conditions'].values())=={1000}
assert not (p/'errors.log').stat().st_size
jobs=list(run.plan())
assert {x.stem for x in p.glob('*.zip')}=={j[0] for j in jobs} and not list(p.glob('*.part'))
rows=[];seeds=set();hist=0
for j in sorted(jobs):
 name,l,q,seed,rep,*_=j
 f=p/(name+'.zip')
 with zipfile.ZipFile(f) as z:
    assert z.testzip() is None
    data=list(csv.DictReader(z.read('stats.csv').decode().splitlines()))
    assert len(data)==10
    for s in (seed,seed+99):
        assert s not in seeds;seeds.add(s)
    expected={}
    for i,r in enumerate(data):
        assert r['run']==name+'_'+str(i) and int(r['graph_seed'])==seed
        for h,k in enumerate(['pair','path','time','mass','order'],1):
            s=int(r[k+'_seed']);assert s==seed+10*i+h and s not in seeds;seeds.add(s)
        for k,v in r.items():
            if k=='run':continue
            if k.startswith(('reverse_','shuffle_')) and (i or not name.endswith('_000')):assert v=='';continue
            assert math.isfinite(float(v))
        n=l*l
        assert 1/n<=float(r['Pp'])<float(r['Pm'])<=1 and float(r['Pm'])-float(r['Pp'])==float(r['J'])<=float(r['J_request'])
        assert 1<=int(r['ties'])<=2*n and int(r['removed'])==2*n and 0<=float(r['rm'])*2*n==int(r['k'])-1<float(r['rp'])*2*n==int(r['k'])<=2*n
        assert all(0<=float(r[t])<=n for t in ('Sm','Sp'))
        assert int(r['t_end'])==int(r['accepted'])+int(r['failures'])>=int(r['tc'])==int(r['previous_t'])+1>int(r['last_success'])>=0
        assert 1<=int(r['success_index'])<=int(r['accepted'])<=2*n and 1<=int(r['position'])<=int(r['length'])<=int(r['max_path_length'])
        assert 0<=int(r['rewired'])==2*n*float(r['q_real'])<=2*n
        expected[r['run']]=(int(r['k'])-1,int(float(r['Pm'])*n))
        rows.append(dict(q=q,L=l,**r))
    if q or name.endswith('_000'):expected[name]=(0,None)
    seen=set()
    for r in csv.DictReader(z.read('mass.csv').decode().splitlines()):
        k,g=expected[r['run']];b=int(r['sources']);G=int(r['G'])
        assert int(r['k'])==k and g in (None,G) and b in (32,64) and 0<=int(r['inside'])<=int(r['shortcuts'])<=2*n-k
        v=np.fromstring(r['shell_cumulative'].replace(':',' '),sep=' ',dtype=np.int64).reshape(-1,2)
        assert v[0,0]==b and np.array_equal(v[:,0].cumsum(),v[:,1]) and v[-1,1]==b*G and len(v)==int(r['maxdist'])+1
        assert math.isclose(float(r['ell']),np.arange(len(v))@v[:,0]/(b*(G-1)))
        seen.add((r['run'],b));hist+=1
    assert len(seen)==len(expected)*2
    arr=np.frombuffer(z.read('curves'),'>f8')
    assert len(arr)==4097*5+513*3 and np.isfinite(arr).all()
    assert np.all(np.diff(arr[:4097])<=0) and np.all(np.diff(arr[-1539:-1026])>=0)
    assert np.isclose(arr[2*4097+2048],sum(float(r['Pp']) for r in data))
    if name.endswith('_000'):assert len(z.read('before.bin'))==20*n
d=pd.DataFrame(rows).set_index('run').sort_index().replace('',np.nan).astype(float)
ref=pd.read_csv(a/'trials.csv.gz').set_index('run').sort_index()
assert d.index.is_unique and d.index.equals(ref.index) and len(d)==76000
np.testing.assert_allclose(d,ref[d.columns],rtol=1e-12,atol=1e-12,equal_nan=True)
assert len(d.groupby(['q','L']))==76 and d.groupby(['q','L']).size().eq(1000).all()
assert all(len(set(v.graph))==int(100 if q else 1) for (q,l),v in ref.groupby(['q','L']))
cols='Pm Pp Sm Sp J tc t_end rm rp J_request'.split()
g=d.groupby(['q','L'])
m=g[cols].mean();m['width']=g.rp.std()
np.testing.assert_allclose(m,pd.read_csv(a/'means.csv').set_index(['q','L']).sort_index()[m.columns],atol=1e-12,rtol=1e-11)
f=pd.read_csv(a/'exponents.csv')
assert ((f.low<=f.estimate)&(f.estimate<=f.high)).all()
for r in f.itertuples():
 v=m.loc[r.q].loc[r.Lmin:r.Lmax]
 ex=dict(zip(v.columns,np.polyfit(np.log(v.index.to_numpy()**2),np.log(v),1)[0]))
 for k in ['Pm','Pp','J','J_request','width']:ex[k]*=-1
 for k in 'mp':ex['hyper_'+k]=2*ex['P'+k]+ex['S'+k]
 if r.metric.startswith('shift'):
    x,y=np.diff(v[r.metric[-2:]]);value=-math.log(y/x,4)
 else:value=ex[r.metric]
 assert abs(value-r.estimate)<1e-10
for file in a.glob('*.png'):
 with Image.open(file) as im:im.verify()
 assert b'%%EOF' in file.with_suffix('.pdf').read_bytes()[-128:]
assert len(list(a.glob('*.png')))==78
report=dict(trials=len(d),archives=len(jobs),histograms=hist,seeds=len(seeds),fits=len(f),figure_pairs=78,within_request=int((d.position>1).sum()),ties=int((d.ties>1).sum()),elapsed=progress['elapsed'])
print(report)
(out/'audit.json').write_text(json.dumps(report,indent=2))
