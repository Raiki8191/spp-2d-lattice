from launch import plan,BASE,sha
import re,csv,json
from pathlib import Path
import pandas as pd
from collections import Counter
rows=list(plan())+list(plan(False,True))
seed=set()
for x in rows:
 g,s=x['graph_seed'],x['spp_seed']
 seed.update([g,s,s+1,g^0x6c8e9cf570932bd5,s^0x6c8e9cf570932bd5,s^0x2de63a10ba821c7d,~s])
mask=(1<<48)-1
low={s&mask for s in seed}
assert len(low)==58240
ids={x['run_id'] for x in rows}
a=json.loads((BASE/'seedcheck_derived.json').read_text(encoding='utf8'))
assert len(a['warnings'])==1 and 'tmpxeqjx18w' in a['warnings'][0] and not a['conflicts']
files=list(Path('output/method1-97200-v1/data/L=128/q=03/tmpxeqjx18w').rglob('*.csv'))
assert len(files)==29
for file in files:
 for s in re.findall(r'-?\d+',file.read_text()):
  assert (int(s)&mask) not in low and int(s) not in ids
print('PASS additional CSV tables',len(files))
for src in [BASE/'history_index.csv',next(Path('output/dec17-request/production').glob('analysis-c051*/runs.csv'))]:
 t=pd.read_csv(src,low_memory=False)
 if 'gs' in t:
  assert t.groupby('gs').graph_id.nunique().eq(1).all()
  assert t.groupby('graph_id').gs.nunique().eq(1).all()
  assert t.seed.is_unique
 else:
  assert t.run_id.is_unique and not ids.intersection(t.run_id)
  assert t.spp_seed.is_unique and t.path_seed.is_unique
  assert t.groupby('graph_seed').graph_id.nunique().eq(1).all()
  assert t.groupby('graph_id').graph_seed.nunique().eq(1).all()
 for k in ['gs','seed','graph_seed','spp_seed','path_seed']:
  if k in t:assert not low.intersection(int(s)&mask for s in t[k])
 print('PASS',src,len(t),sha(src))
for name in ['production','supplement']:
 p=BASE/name/'plan.csv'
 assert not (p.parent/'runs').exists()
 if name=='production':assert (p.parent/'history.txt').read_text().strip()=='Full'
 print('Not started',name,sha(p))
