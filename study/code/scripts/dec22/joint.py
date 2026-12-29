"""Combine both verified, already analyzed campaigns without launching SPP."""
import json,uuid,msvcrt
import launch as la
from analysis import baseline,append,process,BASE,pd
def read_verified(name):
 d=BASE/name
 with (d/'lock').open('a+b') as lock:
  msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  la.MODE=(d/'history.txt').read_text().strip()
  rows=la.prepare(d,False)
  la.require(not la.scan(d,rows),'unfinished')
  candidates=list(d.glob('analysis-*/runs.csv'))
  files=sorted([p for p in candidates if (p.parent/'after/fits.csv').exists()],key=lambda f:f.stat().st_mtime)
  la.require(files,'Analyze first: '+name)
  p=files[-1]
  df=pd.read_csv(p,float_precision='round_trip')
  ref=pd.DataFrame(rows).sort_values('run_id').reset_index(drop=True)
  ref['q']=ref.q.astype(float)
  pd.testing.assert_frame_equal(df[ref.columns].sort_values('run_id').reset_index(drop=True),ref,check_exact=True)
  return df,dict(file=str(p),sha=la.sha(p))
if __name__=='__main__':
 v,h=baseline()
 out=BASE/('joint-'+uuid.uuid4().hex);out.mkdir()
 log=[]
 for k in ['production','supplement']:
  t,entry=read_verified(k);log.append(entry)
  v,h=append(v,h,t)
 (out/'sources.json').write_text(json.dumps(log,indent=2))
 process(v,h,out/'both')
 print(out)
