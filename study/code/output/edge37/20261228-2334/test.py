from manager import *
from statistics37 import *
p=launch();mid=tie=diff=0
try:
 for h in range(35):
  x=dict(id='test'+str(h),L=8,q=qs[h%7]/10000,seed=120000+h*100)
  sig=send(p,x,0)
  a=[readone(p,x,j) for j in range(10)]
  check(a,x['id'],8,x['seed'])
  mid+=sum(int(y['position'])>1 for y in a);tie+=sum(int(y['ties'])>1 for y in a)
  diff+=sum(y['J']!=y['J_request'] for y in a)
  assert send(p,x,8)==sig and [readone(p,x,j) for j in [8,9]]==a[8:]
 for x in list(rows(O/'reuse.csv')):
  if x['L']=='64' and x['id'].endswith('_000'):
   send(p,x,0)
   with zipfile.ZipFile(x['path']) as z:data=list(csv.DictReader(io.StringIO(z.read('stats.csv').decode())))
   for j in range(10):
    a=readone(p,x,j)
    for k in fields:assert float(a[k])==float(data[j][k]),(x,k)
finally:close(p)
print(mid,tie,diff,flush=True)
assert mid*tie*diff
for s in [1,-1]:
 rng=np.random.default_rng(370)
 xx=[rng.integers(10,50,n).astype(float)*4**(-s*i*(.1 if s==1 else .8)) for i,n in enumerate([100]*3+[40])]
 actual=opt([x[None] for x in xx],s)[0]
 for a in range(2):
  def val(t):
   return round(sum(ks(xx[i],xx[j]*4.**((j-i)*s*t/10000)) for i,j in itertools.combinations(range(a,4),2)),10),t
  center=min(map(val,range(*((-1000,4001,10) if s==1 else (3000,12001,10)))))[1]
  best=min(map(val,range(center-100,center+101)))[1]/10000
  assert best==actual[1-a],(best,actual)
print('KS OK',flush=True)
atomic(O/'checks.json',dict(middle=mid,tie=tie,different=diff,small=350,replay64=70,KS=True))

