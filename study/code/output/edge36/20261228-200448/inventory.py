from common import *
jobs={};seen=set();oldgraph=[];groups=collections.defaultdict(list);results=[]
for p in [D/'inventory.csv',X/'plan.csv',D/'plan.csv',Q/'config/plan.csv']:
 for x in rows(p):
  i=x['id'];v=(int(x['L']),int(x['q10000']) if 'q10000' in x else round(float(x['q'])*10000),int(x['seed']))
  if i in jobs:assert jobs[i]==v
  jobs[i]=v
assert len(jobs)==16280+15240
def slots(s):
 for x in [0,99]+[10*r+j for r in range(10) for j in range(1,6)]:
  k=(s+x)%(2**48)
  assert k not in seen,(k,s)
  seen.add(k)
for l,u,s in jobs.values():slots(s)
for x in plan():
 assert x['id'] not in jobs;slots(x['seed'])
save(O/'plan.csv',plan())
for i,(l,u,s) in jobs.items():
 p=dirs[i[0]]/(i+'.zip')
 if not p.exists():
  assert i.startswith('Y');continue
 if 500<=u<=700:groups[l,u].append((i,p,s))
 if l==1024:
  with zipfile.ZipFile(p) as z:a=next(csv.DictReader(io.StringIO(z.read('stats.csv').decode())))
  assert int(a['graph_seed'])==s
  oldgraph.append(dict(id=i,q=u/10000,seed=s,nonlocal_edges=a['nonlocal']))
save(O/'prior1024.csv',oldgraph)
assert len(oldgraph)==450
for (l,u),batch in sorted(groups.items(),key=lambda k:(k[1],k[0])):
 modes=collections.Counter();folders=set();interior=diff=0
 for idx,(i,p,s) in enumerate(batch):
  if idx%60==0:light()
  a,caps=check(p,i,l,s)
  modes['/'.join(map(str,sorted(caps)))]+=10;folders.add(str(p.parent))
  interior+=sum(int(x['position'])>1 for x in a)
  diff+=sum(float(x['J'])!=float(x['J_request']) for x in a)
 n=len(batch)
 print(l,u,n,interior,diff,flush=True)
 results.append(dict(q=u/10000,L=l,C=l*l,histories=n*10,graphs=n,reps=10,unit='edge',BFS_caps_histories=str(dict(modes)),initial_hist=n,before_hist=10*n,position_gt1=interior,J_diff_request=diff,AVD='yes',Pm_Sm_J='yes',FSS='yes',category='A',folders=' | '.join(sorted(folders))))
assert len(results)==42
save(O/'inventory.csv',results)
atomic(O/'survey.json',dict(blocks=len(jobs),seed_slots=len(seen),existing1024=len(oldgraph),conditions=len(results),verified=sum(x['histories'] for x in results)))
