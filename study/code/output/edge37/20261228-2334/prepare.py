from common import *
jobs={}
for p in [D/'inventory.csv',X/'plan.csv',D/'plan.csv',Q/'config/plan.csv',V/'plan.csv']:
 for x in rows(p):
  i=x['id'];v=(int(x['L']),int(x['q10000']) if 'q10000' in x else round(float(x['q'])*10000),int(x['seed']))
  assert jobs.setdefault(i,v)==v
for k in 'EXWY':
 assert all(p.stem in jobs for p in dirs[k].glob('*.zip'))
orig={x['run']:x for x in rows(A/'original.csv') if int(x['L']) in sizes}
assert len(orig)==28000
stats=[];sources=[];new=[];summary=[]
for l in sizes:
 for u in qs:
  ct=collections.Counter();q=u/10000
  for i,(L,t,s) in sorted(jobs.items()):
   if (L,t)!=(l,u):continue
   p=dirs[i[0]]/(i+'.zip')
   if not p.exists():assert i[0]=='Y';continue
   with zipfile.ZipFile(p) as z:
    data=list(csv.DictReader(io.StringIO(z.read('stats.csv').decode())))
   check(data,i,l,s)
   base=0
   for x in data:
    y=orig.pop(x['run'],None)
    if y:
     assert (not q or y['graph']==i) and float(y['q'])==q and int(y['L'])==l,(i,l,q,y)
     for k in fields:assert float(y[k])==float(x[k]),(k,y,x)
     base+=1
    stats.append(record(x,i,l,q))
   sources.append(dict(id=i,L=l,q=q,seed=s,path=str(p),sha=sha(p),n=10,edge32=base))
   ct[i[0]]+=10
  n=sum(ct.values());target=2000 if l==512 else 5000
  assert 1000<=n<=target
  summary.append(dict(q=q,L=l,existing=n,add=target-n,target=target,graphs=target//10 if q else 1,**{k:ct[k] for k in 'EXWY'}))
  for j in range((target-n)//10):
   i=f'H37L{l}q{u:05}_{j:03}';s=37000000000000+len(new)*100
   assert i not in jobs
   new.append(dict(id=i,L=l,q=q,seed=s,n=10))
assert not orig and len(stats)+10*len(new)==119000 and len(set(x['run'] for x in stats))==len(stats)
seeds=sorted([v[2]%2**48 for v in jobs.values()]+[v['seed'] for v in new])
assert min(b-a for a,b in zip(seeds,seeds[1:]))>=100
save(O/'reuse.csv',sources);save(O/'existing.csv',stats);save(O/'plan.csv',new);save(O/'counts.csv',summary)
timing=[]
for l in sizes:
 times=[]
 for folder in [E,X]:
  for line in (folder/'production/progress.log').read_text().splitlines():
   x=line.split()
   if int(x[2])==l and round(float(x[3])*10000) in qs:times.append([float(x[k]) for k in (5,9)])
 old=sum(t-m for t,m in times);cost=sum(m for t,m in times)
 y=[x for x in rows(Q/'aggregated/timing.csv') if int(x['L'])==l and round(float(x['q'])*10000) in qs]
 base=sum(float(x['wall'])-float(x['mass']) for x in y)
 timing.append(dict(L=l,blocks=len(times),noMass=old/len(times),extra=cost/old,edge29blocks=len(y),edge29extra=sum(float(x['mass']) for x in y)/base if base else '',seconds=max(old/len(times),base/max(len(y),1))))
save(O/'timing.csv',timing)
print(len(stats),len(new),timing,mem())


