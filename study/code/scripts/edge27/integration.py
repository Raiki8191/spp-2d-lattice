"""Separate acceptance run, never opens production for writing."""
import manage as m,analysis27 as a,report as r
from core import *
d=D/'test'/uuid.uuid4().hex[:8]
p=d/'production';p.mkdir(parents=True);(d/'test').mkdir()
jobs={f'W32q{u:05}_000':(f'W32q{u:05}_000',32,u/10000,271000050000000+h*100,10) for h,u in enumerate([0,500,650,1000])}
for mod in [a,m]:
 mod.new=lambda:jobs
 mod.path=lambda i:p/(i+'.zip')
 mod.legacy=lambda:{}
m.D=d;m.P=p;m.stop=d/'stop';m.status=d/'status.json'
for name in ['Volume.java','inventory.csv','seeds.csv','plan.csv','budget.json','tests.txt','bench.csv','micro.csv','refs.csv']:
 shutil.copy(D/name,d/name)
atomic(d/'frozen.json',m.fingerprint())
m.extras=lambda:None
m.rates=lambda:{(32,u):2 for u in Q}
# Exercise actual worker and checkpoint/recovery with test size substituted at dispatch.
m.stop.touch()
m.sim()
assert not list(p.glob('*.zip'))
m.stop.rename(d/'requested')
m.sim()
before={i:digest(m.path(i)) for i in jobs}
m.path(next(iter(jobs))).write_bytes(b'broken fixture')
m.sim()
assert all(m.path(i).exists() for i in jobs) and len(list((d/'test').glob('*.invalid')))==1
assert all(digest(m.path(i))==before[i] for i in list(jobs)[1:])
a.D=D
f=a.analyze(d)
assert len(f[f.cap==256]) and len(pd.read_csv(d/'trials.csv'))==120
m.verify()
r.summarize(d)
r.draw(d,f);r.document(d,f)
print('integration OK',d)
