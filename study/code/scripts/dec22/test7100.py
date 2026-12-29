"""Use only copies of existing small archives. No SPP or production writes."""
from reduced import *
from unittest.mock import patch
from analysis import pd,np,calculate
from summarize import summarize
from collections import Counter
rows,main=plans()
assert len(set(x['run_id'] for x in main))==7100
assert [sum(reps(x)==k for x in main) for k in [10,6,4,3]]==[5000,600,1200,300]
d=D/('test-'+uuid.uuid4().hex);d.mkdir()
test=list(a.plan(True));small=[x for x in test if x['q']=='0.07' or x['run_id']%10==0]
source=next(a.BASE.glob('validation-*/runs')).parent
write(d/'cost.csv',[dict(q=q,L=6,job_sec=1,init_sec=1) for q in ['0.07','1.00']])
for x in test:
 t=a.folder(d,x)
 if not t.exists():shutil.copytree(a.folder(source,x)/'initial',t/'initial')
 if x!=small[0]:shutil.copyfile(a.result(source,x),a.result(d,x))
keep={a.result(d,x):a.sha(a.result(d,x)) for x in test if x not in small}
m=Manager(d,d,test,small,2)
def publish_copy(base,x,locks):
 assert base==d and x==small[0] and not a.result(base,x).exists()
 shutil.copyfile(a.result(source,x),a.result(d,x))
with patch.object(a,'execute',side_effect=publish_copy) as fake:
 m.stop.touch()
 m.handle('Resume')
 assert fake.call_count==0 and len(m.done)==5 and len(m.extra)==2
 m.stop.rename(d/'oldstop')
 with patch.object(a,'execute',side_effect=RuntimeError('injected')):
  try:m.handle('Resume')
  except RuntimeError:pass
  else:raise AssertionError()
 m.handle('Resume');m.handle('Retry')
 assert fake.call_count==1 and len(m.done)==6 and len(m.extra)==2
assert all(a.sha(p)==v for p,v in keep.items())
states={json.loads(x)['state'] for x in m.log.read_text().splitlines()}
assert states==set('running verifying failed verified paused'.split())
print('PASS states, resume, retry, untouched reserve',states)
out=summarize(d,small,output_root=d)
r=pd.read_csv(out/'runs.csv')
assert len(r)==6 and set(r.run_id)==m.ids
for q,t in r.groupby('q'):
 assert t.groupby('graph_id').size().eq(2 if q==.07 else 1).all()
 assert len(pd.read_csv(out/'mean_curve.csv').query('q==@q'))==4097
for count in [10,6,4,3]:
 t=pd.DataFrame(dict(q=.07,L=1024,graph_id=np.repeat(np.arange(100),count),y=np.arange(100*count)))
 z=calculate(t,['y'],True)
 assert z.shape==(10001,1) and z[0,0]==t.y.mean()
 boot=np.random.default_rng([20261222,70000,1024]).integers(100,size=(10000,100))
 np.testing.assert_allclose(z[1:,0],t.groupby('graph_id').y.mean().values[boot].mean(axis=1))
print('PASS mixed repeats, curves and 10000 graph resamples for 10/6/4/3')
with lock():
 for r in csv.DictReader((D/'saved.csv').open()):
  folder=P/'runs'/r['graph_id']
  assert a.sha(folder/(r['run_id']+'.zip'))==r['sha'] and a.sha(folder/'initial/manifest.json')==r['manifest']
 for r in csv.DictReader((D/'interrupted.csv').open()):assert a.sha(P/r['path'])==r['sha']
print('PASS archived ZIP, initial manifests and interruption remnants unchanged')
