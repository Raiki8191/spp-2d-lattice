from pathlib import Path
import os,sys,csv,hashlib,json,zipfile,collections,ctypes,shutil,time
K=ctypes.windll.kernel32;K.SetPriorityClass(K.GetCurrentProcess(),0x40)
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
O=Path(__file__).resolve().parents[1];os.chdir(O.parents[2])
D=Path('output/edge27-volume/20261227-010649');F=D/'final-6274f55';R=D/'review27'
T=Path('output/edge30-collapse/20261228-153011');I=T.parent/'20261228-161713-Fig3'
E=Path('output/edge25');X=Path('output/edgeplus')
Q=[0,.01,.05,.06,.07,.10,1];LS=[128,256,512,1024]
def rows(p):return csv.DictReader(open(p,encoding='utf-8-sig',newline=''))
def sha(p):return hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
def dump(p,ds):
 with open(O/p,'w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=list(ds[0]));w.writeheader();w.writerows(ds)
def chain():
 hashes={}
 for p,h in [*json.loads((D/'frozen.json').read_text()).items(),*json.loads((T/'inputs.json').read_text()).items()]:
    if p=='legacy':continue
    assert sha(p)==h,p
    hashes[p]=h
 def combine(files,initial=b''):
    h=hashlib.sha256(initial)
    for p in sorted(files):h.update(p.read_bytes())
    return h.hexdigest()
 sig=combine([*Path('scripts/edge25').glob('*.py'),*Path('scripts/edge25').glob('*.java'),*(E/'classes').rglob('*.class'),*Path('app/src/main/java/spp').glob('*.java'),Path('scripts/method1/MethodOne.java'),Path('scripts/dec17/Trial.java'),Path('scripts/dec17/ExactFinder.java'),E/'conditions.csv'])
 assert sig==(E/'production/fingerprint').read_text()==json.loads((D/'frozen.json').read_text())['legacy']
 assert combine([*Path('scripts/edgeplus').glob('*.py'),*[X/p for p in ['plan.csv','seedcheck.json','original/structure.csv','original/distance.csv.gz','original/profiles.csv.gz','conditions.csv','estimate.json']],E/'analysis-1bdd5492/trials.csv.gz'],sig.encode())==(X/'production/fingerprint').read_text()
 for p in [*I.glob('PNG/*.png'),*T.glob('*.csv*'),*Path('scripts/edge30').glob('*.py'),*Path('tmp/edge25ref').glob('*.c')]:hashes[str(p)]=sha(p)
 (O/'hashes.json').write_text(json.dumps(hashes,indent=2))
 plans={r.get('id',r.get('batch')):r for p in [E/'conditions.csv',X/'plan.csv',D/'plan.csv'] for r in rows(p)}
 sample={r['run']:r for r in rows(T/'sample.csv')}
 inv={r['id']:r['sha256'] for r in rows(D/'inventory.csv')}
 jobs=[];seeds=set();seen=set();summary=collections.Counter();traces=[];files=[];a={}
 for r in rows(F/'trials.csv'):
    l=int(r['L']);q=float(r['q']);n=l*l
    if q not in Q or r['cap']!='64':continue
    i=r['block'];run=r['run'];s=sample[run];j=plans[i];seed=int(j['seed'])
    assert run not in seen and r['primary']=='True' and r['state']=='B' and i==run[:-2]
    seen.add(run)
    assert l==int(j['L'])==int(s['L']) and q==float(s['q'])==(float(j['q']) if 'q' in j else int(j['q10000'])/10000)
    assert int(s['N'])==n and r['graph']==s['graph']==(i if q else i[:-3]+'000')
    if i not in a:
        p={'E':E,'X':X,'W':D}[i[0]]/'production'/(i+'.zip')
        assert r['hist']==str(p)+'!mass.csv'
        h=sha(p)
        if i in inv:assert h==inv[i]
        with zipfile.ZipFile(p) as z:
            a={i:{t['run']:t for t in csv.DictReader(z.read('stats.csv').decode().splitlines())}}
            assert len(a[i])==10
            if l>=128:files.append(dict(block=i,path=str(p),sha256=h,entries=' '.join(z.namelist())))
        for val in (seed,seed+99):
            assert val%2**48 not in seeds;seeds.add(val%2**48)
    u=a[i][run];assert int(u['graph_seed'])==seed
    for b,key in enumerate(['pair','path','time','mass','order'],1):
        val=int(u[key+'_seed']);assert val==seed+10*int(run[-1])+b and val%2**48 not in seeds;seeds.add(val%2**48)
    for key in 'k J Pm Pp Sm Sp rm rp J_request length position ties graph_seed pair_seed path_seed mass_seed time_seed order_seed success_index tc rewired accepted'.split():
        assert float(r[key])==float(u[key]) and (key not in s or float(s[key])==float(u[key]))
    m,p,d,req=(float(u[x]) for x in ['Pm','Pp','J','J_request'])
    assert m-p==d<=req and d<=m/2 and int(r['M'])==m*n and float(r['rm'])*2*n==int(u['k'])-1
    rec=dict(L=l,q=q,graph=r['graph'],run=run,**{k:u[k] for k in 'graph_seed pair_seed path_seed k ties J J_request Pm Pp Sm Sp position length tc success_index rewired accepted'.split()})
    traces.append(rec)
    if l>=128:jobs.append(rec);summary[l,q]+=1
 assert len(seen)==len(sample)==36400 and len(jobs)==22400 and len(files)==2240 and all(summary[l,q]==(200 if l==1024 else 1000) for l in LS for q in Q)
 dump('sources.csv',files);dump('original.csv',traces)
 with open(O/'jobs.txt','w') as f:
    for t in jobs:print(t['run'],t['L'],t['q'],t['graph_seed'],t['pair_seed'],file=f)
 print(len(jobs),len(seeds),len(files),collections.Counter(i['run'][0] for i in jobs),sum(i['J']!=i['J_request'] for i in jobs))
if __name__=='__main__':chain()
