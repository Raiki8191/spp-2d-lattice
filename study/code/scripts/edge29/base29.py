import sys
sys.path.insert(0,'scripts/edge27')
from analysis27 import *
from build import java,execute
R=Path('output/edge29-fractal-q/20261228-135948')
F=R/'raw'; H=R/'validation'; T=R/'aggregated'
for k in ['raw','config','validation','logs','reports','aggregated','figures','share']:(R/k).mkdir(parents=True,exist_ok=True)
t0=dt.datetime.fromisoformat('2026-12-28T13:59:48+09:00').timestamp()
deadline=t0+5*3600-180
U=[0,100,500,600,1000,5000,10000]
targets={1024:300,512:1100,256:2000,128:5000,64:10000,32:10000}
def prior():
 return {j[0]:j for j in [*old.plan(),*prev.jobs(),*new().values()]}
def plan29():
 js=prior();c=Counter((l,round(q*10000)) for i,l,q,*_ in js.values())
 for ix,(l,n) in enumerate(targets.items()):
    for g in range(n//10):
        for h,u in enumerate(U):
            if g+c[l,u]>=n//10:continue
            yield f'Y{l}q{u:05}_{g:03}',l,u/10000,279100000000000+100*(ix*10000+h*1000+g),10
def locate(i):return F/(i+'.zip') if i.startswith('Y') else path(i)
def check():
 from manage import fingerprint
 assert json.loads((D/'frozen.json').read_text())==fingerprint()
 x=sp.check_output(java+['spp.Check27'],text=True)
 print(x,flush=True);(H/'forward.txt').write_text(x)
 js=prior();ys=list(plan29());allj=[*js.values(),*ys]
 assert len(js)==16280 and len(set(j[0] for j in allj))==len(allj)==len(set(j[3]%(2**48) for j in allj)) and all(j[3]%100==0 and j[3]<2**48 for j in allj)
 hashes=dict(pd.read_csv(D/'inventory.csv')[['id','sha256']].values)
 rows=[]
 for i,j in js.items():
    _,l,q,s,n,*_=j;u=round(q*10000)
    if i not in hashes and i[0]!='W' and u not in U:continue
    p=path(i);sha=digest(p)
    if i in hashes:assert sha==hashes[i]
    a,b=read(p,j)
    rows.append([i,l,u,s,n,sha,sum(int(r['position'])>1 for r in a)])
 z=pd.DataFrame(rows,columns='id L u seed n sha256 interior'.split())
 assert z[z.id.isin(legacy_ids|set(new()))].n.sum()==98800
 print(z[z.u.isin(U)].groupby(['L','u']).n.sum().unstack())
 z.to_csv(H/'old.csv',index=False)
 pd.DataFrame(ys,columns='id L q seed n'.split()).to_csv(R/'config/plan.csv',index=False)
 atomic(H/'passed.json',dict(old=int(z.n.sum()),new=len(ys)*10,time=stamp(time.time()),start=stamp(t0),cutoff=stamp(deadline),**mem()))
if __name__=='__main__':
 legacy_ids=set(legacy())
 check()
