from common import *
jobs={};groups=collections.defaultdict(list)
for p in [D/'inventory.csv',X/'plan.csv',D/'plan.csv',Q/'config/plan.csv']:
 for x in rows(p):
  i=x['id'];v=(int(x['L']),int(x['q10000']) if 'q10000' in x else round(float(x['q'])*10000),int(x['seed']))
  assert jobs.setdefault(i,v)==v
for i,(l,u,s) in jobs.items():
 p=dirs[i[0]]/(i+'.zip')
 if p.exists() and l in Lset:groups[l,u].append((i,p,s))
assert len({s for _,_,s in jobs.values()})==len(jobs)
info=[];plan=[];anchors=[];p0={};seen=set()
for l in Lset:
 for u in sorted({u for _,u,_ in jobs.values()}):
  batch=sorted(groups[l,u]);total=0;history=0;start=0;num=0
  for ix,(i,p,s) in enumerate(batch):
   if u not in main+extra:continue
   data,mass=get(p);check(data,i,l,s)
   for x in data:
    assert x['run'] not in seen;seen.add(x['run'])
    total+=int(x['k'])-1
    history+=x['run'] in mass
   start+=i in mass
   if ix>=10:continue
   assert (i in mass or u==0)
   if u in main:
    plan.append(dict(id=i,L=l,u=u,seed=s,path=str(p),hash=sha(p)))
   for j,x in enumerate(data):
    for phase,key in [('init',i),('jump',x['run'])]:
     if phase=='init' and j:continue
     if key not in mass:continue
     y=mass[key]
     assert int(y['k'])==(0 if phase=='init' else int(x['k'])-1)
     if phase=='jump':assert int(y['G'])==float(x['Pm'])*l*l
     shell=[int(v.split(':')[0]) for v in y['shell_cumulative'].split()]
     assert sum(shell)==int(y['G'])*64 and shell[0]==64
     ell=sum(j*v for j,v in enumerate(shell))/(sum(shell)-64)
     assert abs(ell-float(y['ell']))<1e-9
     anchors.append(dict(id=i,L=l,u=u,phase=phase,run=key,G=y['G'],ell=ell,k=y['k'],shell=' '.join(map(str,shell))))
     num+=1
  if u==0:p0[l]=dict(n=len(batch)*10,sumK=total,p0=total/(len(batch)*10*2*l*l))
  info.append(dict(L=l,q=u/10000,available=len(batch)*10,init64=start,jump64=history,anchorRows=num,replay=100 if u in main else 0,source=''.join(sorted(set(i[0] for i,p,s in batch))),scope='main' if u in main else 'supp' if u in extra else 'inventory only'))
save(F[2]/'inventory.csv',info);save(F[2]/'plan.csv',plan);save(F[2]/'anchors.csv',anchors);atomic(F[2]/'p0.json',p0)
print(len(plan),len(anchors),p0,mem())
assert len(plan)==500 and all(x['available']>=100 for x in info if x['scope']=='main')
