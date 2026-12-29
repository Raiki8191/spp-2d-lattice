"""Local eligibility and sealed-input checks, no production work."""
from common import *
import gate
W=O/'after38'
Z=W/'edge37_after38'
H=Path('output/edge38/20261229-0226')
EXPORT=Path('output/edge32-export/20261228-222108')
def original():
 for path,h in js(O/'seal.json').items():assert sha(Path(path))==h,path
 assert js(B/'early_complete.json')['frozen']==sha(B/'FROZEN.json')
def validate_old():
 original()
 for name in ('ols_pairs.csv','ols_summary.csv'):
  assert list(rows(Z/'baseline'/name))==list(rows(W/'old'/name)),name
 # independent candidate_rows comes from check_local.py, following edge35's history.
 old={r['run']:r for r in rows(W/'lineage/candidate_rows.csv')}
 assert len(old)==47070 and sum(r['edge32']=='True' for r in old.values())==28000
 refs=list(rows(O/'reuse.csv'));assert len(refs)==4707
 expected=iter(rows(O/'existing.csv'))
 events={r['run']:r for r in rows(Z/'event_checks.csv')}
 counts=collections.Counter()
 used=set()
 for ix,x in enumerate(refs):
  if ix%100==0:light();time.sleep(.04)
  i=x['id'];p=Path(x['path']);l=int(x['L']);q=float(x['q']);seed=int(x['seed'])
  assert p==dirs[i[0]]/(i+'.zip') and i[0] in 'EXWY' and x['sha']==sha(p)
  with zipfile.ZipFile(p) as z:data=list(csv.DictReader(io.StringIO(z.read('stats.csv').decode('utf-8-sig'))))
  check(data,i,l,seed)
  assert i not in used;used.add(i)
  for y in data:
   r=next(expected);a=old.pop(y['run'])
   assert r['run']==y['run'] and r['graph']==a['block']==i and x['sha']==a['sha256']
   assert int(r['N'])==int(r['C'])==l*l and int(r['L'])==l and float(r['q'])==q
   for k in fields+['rm','rp','mass_seed','order_seed','time_seed']:
    assert float(y[k])==float(r[k]),(i,k)
    if k in a:assert float(y[k])==float(a[k])
   if y['run'] in events:
    u=events.pop(y['run'])
    for k in ['k','length','J','J_request','within']:
     assert abs(float(u[k])-float(y['position' if k=='within' else k]))<1e-12
   counts[l,q]+=1
 assert not events and not old and next(expected,None) is None
 jobs={}
 for p in [D/'inventory.csv',X/'plan.csv',D/'plan.csv',Q/'config/plan.csv',V/'plan.csv']:
  for r in rows(p):
   info=int(r['L']),int(r['q10000']) if 'q10000' in r else round(float(r['q'])*10000),int(r['seed'])
   assert jobs.setdefault(r['id'],info)==info
 found=set()
 for k in 'EXWY':
  for p in dirs[k].glob('*.zip'):
   l,u,s=jobs[p.stem]
   if l in sizes and u in qs:found.add(p.stem)
 assert found==used
 seeds=[v[2]%(2**48) for v in jobs.values()]
 add=collections.Counter();planned={}
 for r in rows(O/'plan.csv'):
  i=r['id'];l=int(r['L']);q=float(r['q']);seed=int(r['seed'])
  assert i not in jobs and i not in planned and int(r['n'])==10
  planned[i]=dict(L=l,q=q,seed=seed,cap=0,n=10)
  seeds.append(seed%(2**48));add[l,q]+=10
 seeds.sort();assert min(b-a for a,b in zip(seeds,seeds[1:]))>=100
 assert len(planned)==7193 and sum(counts.values())==47070
 assert len(counts)==len(list(rows(Z/'plan28.csv')))==28
 for r in rows(Z/'plan28.csv'):
  key=int(r['L']),float(r['q'])
  assert counts[key]==int(r['candidate']) and counts[key]+add[key]==int(r['target'])==(2000 if key[0]==512 else 5000)
 assert all(float(r['extra'])>.1 or float(r['edge29extra'])>.1 for r in rows(O/'timing.csv'))
 atomic(W/'manifest.json',dict(reused=47070,added=71930,checks_passed=True,jobs=planned))
 print('source IDs, all observations, global seed slots, targets and reference OLS/KS matched',flush=True)
def previous():
 # guard() validates edge31, edge32, edge29; redirect its receipt, never write edge38 markers.
 saveO=gate.O
 try:
  gate.O=W
  gate.guard()
 finally:gate.O=saveO
def tiny():
 from manager import launch,send,readone,close
 p=launch();mid=tie=diff=replay=0
 try:
  for h in range(35):
   x=dict(id='test'+str(h),L=8,q=qs[h%7]/10000,seed=120000+h*100)
   sig=send(p,x,0);a=[readone(p,x,j) for j in range(10)]
   check(a,x['id'],8,x['seed'])
   mid+=sum(int(y['position'])>1 for y in a);tie+=sum(int(y['ties'])>1 for y in a)
   diff+=sum(y['J']!=y['J_request'] for y in a)
   assert send(p,x,8)==sig and [readone(p,x,j) for j in [8,9]]==a[8:]
  for x in rows(O/'reuse.csv'):
   if x['L']=='64' and x['id'].endswith('_000'):
    send(p,x,0)
    with zipfile.ZipFile(x['path']) as z:a=list(csv.DictReader(io.StringIO(z.read('stats.csv').decode())))
    for j in range(10):
     y=readone(p,x,j)
     assert all(float(y[k])==float(a[j][k]) for k in fields)
     replay+=1
 finally:close(p)
 result=dict(middle=mid,tie=tie,different=diff,small=350,replay64=replay,KS=True)
 assert result==js(O/'checks.json')
 print(result,flush=True)
 return result
if __name__=='__main__':
 light();previous();validate_old();light();r=tiny()
 atomic(W/'preflight.json',dict(at=stamp(),checks=r,workerExit=0,manifest=sha(W/'manifest.json'),frozen=sha(B/'FROZEN.json')))
