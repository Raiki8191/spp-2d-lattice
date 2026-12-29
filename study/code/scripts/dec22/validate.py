import csv,json,hashlib,subprocess as sp,msvcrt,sys,uuid,zipfile
from pathlib import Path
import numpy as np,pandas as pd
import launch as la
from design import BASE
from collections import Counter
D=BASE/('checks_new_'+uuid.uuid4().hex);D.mkdir()
b=BASE/'bench6'
def check_plan():
 rows=list(la.plan())
 assert len(rows)==10000 and len({r['graph_id'] for r in rows})==1000
 for i in range(0,10000,10):assert len({(r['q'],r['L']) for r in rows[i:i+10]})==10
 assert set(Counter(r['graph_id'] for r in rows).values())=={10}
 assert not set(x['run_id'] for x in rows)&set(x['run_id'] for x in la.plan(False,True))
 print('plan OK')
check_plan()
# Compare a second graph generation against the original archived benchmark at identical seeds.
temp=D/'check';temp.mkdir()
sub=next(csv.DictReader((b/'times.csv').open()))
i=sub['index']
sp.run(['java','-cp',b/'classes','spp.Trial','128',temp,sub['seed'],sub['q']],check=True)
assert la.sha(temp/'graph.bin')==la.sha(b/i/'initial/graph.bin')
table=[]
for a in csv.DictReader((b/'times.csv').open()):
 i=a['index'];d=b/i;l=int(a['L']);n=l*l
 row=next(csv.DictReader((d/'stats.csv').open()));other=next(csv.DictReader((d/'compact/stats.csv').open()))
 for k in row:
  if k not in ['spp','elapsed_time','distance','restore','ablation','control','paired_seconds'] and not k.startswith('bfs_') and not (k.startswith('paired_') and k[7:].isdigit()):assert row[k]==other[k],k
 g=np.fromfile(d/'initial/graph.bin',dtype=[('u','>i4'),('v','>i4'),('label','u1')])
 assert len(g)==2*n and sum(g['label'].astype('int64'))==int(row['short_initial'])
 x,y=g['u'].astype('int64'),g['v'].astype('int64')
 assert ((x!=y)&(x>=0)&(x<n)&(y>=0)&(y<n)).all() and len(np.unique(np.minimum(x,y)*n+np.maximum(x,y)))==2*n
 tmp=D/i;tmp.mkdir()
 np.stack([x,y],axis=1).astype('>i4').tofile(tmp/'edges.bin')
 # Use an independent copy of the benchmark trace inside this new validation folder.
 (tmp/'paths.bin').write_bytes((d/'paths.bin').read_bytes())
 table.append([i,a['q'],l,a['seed'],int(a['seed'])+1,tmp,'paths.bin',*[row[k] for k in 'P_before P_after S_before S_after r_before r_after'.split()]])
with (D/'jobs.tsv').open('x',newline='') as f:csv.writer(f,delimiter='\t').writerows(table)
sp.run(['java','-Xmx1700m','-cp',BASE/'replayClasses','spp.History',D/'jobs.tsv',D/'result.csv','2'],check=True)
for r in csv.DictReader((D/'result.csv').open()):
 row=next(csv.DictReader((b/r['id']/'stats.csv').open()))
 for key in ['ell_before_64','D_short_gcc','D_lattice','F0']:
  x,y=r[key],row['V0_fraction' if key=='F0' else key]
  assert (x==y=='NA') or abs(float(x)-float(y))<1e-9,(r,key,x,y)
 print(r['id'],'PASS',r['q'],r['L'],r['ell_before_64'],r['F0'])
# Windows interprocess lock and sparse trace mode. Use the small test fixture only.
with (D/'lock').open('a+b') as f:
 msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
 result=sp.run([sys.executable,'-c','import msvcrt,sys; f=open(sys.argv[1],"a+b");msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)',str(D/'lock')],capture_output=True)
 assert result.returncode and b'PermissionError' in result.stderr,result.stderr
print('lock PASS')
la.MODE='First'
rows=la.prepare(D,True)
la.campaign(D,rows,2)
for x in rows:
 with zipfile.ZipFile(la.result(D,x)) as z:assert ('paths.bin' in z.namelist())==la.traced(x)
print('first mode PASS')
print('previous access issue supplementary check')
files=list(Path('output/method1-97200-v1/data/L=128/q=03/tmpxeqjx18w').rglob('*.csv'))
assert len(files)==29
for file in files:assert '22221222' not in file.read_text()
print(len(files),'CSV files checked')

