"""Local tests only. Never submit a production job."""
from after37 import *
def tests():
 original()
 assert not (O/'status.json').exists()
 assert not (O/'raw').exists()
 assert not (O/'verified.json').exists()
 assert not check38status(js(H/'status.json'))
 try:verify38.verify()
 except AssertionError:pass
 else:raise AssertionError('early release')
 for stage in ('blocked','paused','failed','unknown','complete'):
  try:check38status(dict(stage=stage,completed=1000,total=5000))
  except AssertionError:pass
  else:raise AssertionError(stage)
 for stage in ('analyse38.py','fig38.py','release38.py','final38.py'):
  assert not check38status(dict(stage=stage))
 assert check38status(dict(stage='complete',completed=5000,total=5000))
 assert verify38.recovery36()['total']==56770
 p=sp.run([sys.executable,'-B',Z/'test_gate38.py','-v'],capture_output=True)
 assert p.returncode==0,p.stderr
 print(p.stderr.decode(errors='replace'))
 f=lock('after38/test-only.lock')
 try:lock('after38/test-only.lock')
 except OSError:pass
 else:raise AssertionError('lock failed')
 f.close()
 assert not m.ready(0,95,dict(freeMB=10000,commitMB=9000,diskGB=10))
 assert not m.ready(5,40,dict(freeMB=10000,commitMB=3000,diskGB=150))
 assert m.ready(5,40,dict(freeMB=10000,commitMB=5000,diskGB=150))
 # Check one completed process per available q against source ZIPs; no simulated observations.
 folders={i:next(H.glob(f'{i:02}_*')) for i in (2,3)}
 workers=verify38._workers()
 seen=set()
 for block in rows(folders[2]/'plan.csv'):
  u=int(block['u'])
  if int(block['L'])!=512 or u in seen:continue
  path=folders[3]/(block['id']+'_0.json.gz')
  if not path.exists():continue
  with gzip.open(path,'rt') as z:pid=json.load(z)['worker']
  if (512,pid) not in workers:continue
  with zipfile.ZipFile(block['path']) as z:old=next(csv.DictReader(io.StringIO(z.read('stats.csv').decode())))
  verify38._run(path,block,old,js(folders[2]/'p0.json')['512']['p0'],workers)
  seen.add(u)
 assert len(seen)==10,seen
 # Exercise exactly the same worker protocol on a tiny test only.
 LOG.mkdir(exist_ok=True)
 p=launch()
 try:
  x=dict(id='tester',L=8,q=.06,seed=320100)
  sig=m.send(p,x,0)
  data=[m.readone(p,x,j) for j in range(10)]
  check(data,x['id'],8,x['seed'])
  assert sig==m.send(p,x,8) and [m.readone(p,x,j) for j in [8,9]]==data[8:]
 finally:close(p)
 assert not (O/'status.json').exists()
 atomic(W/'windows-checks.json',dict(passed=True,at=stamp(),gateTests=8,edge38Samples=len(seen),earlyRelease=False,lock=True,resources=True,protocol=True))
 files=[O/k for k in ['seal.json','after37.py','StartAfter38.ps1','pre37.py','publish37.py','comparison37.py','verify38.py','checkAfter38.py']]
 files += [W/k for k in ['preflight.json','tested.json','windows-checks.json','manifest.json']]
 files += list(Z.rglob('*.py'))+list(Z.rglob('*.csv'))+[Z/'Windows_Codex.md',EXPORT/'DataCollapse_All.zip',EXPORT/'source.csv',H/'seal-recovery01.json',B/'FROZEN.json']
 atomic(W/'seal.json',{str(k):sha(k) for k in files})
 seal()
 print('passed',len(files))
if __name__=='__main__':tests()
