from pre37 import *
from finish import finish
from comparison37 import compare
from PIL import Image

sys.path.insert(0,str(Z))
import compare37 as independent

def crosscheck(d,ind):
 def key(r):return (r['data'],r['OLS_fit'],float(r['q']),r['var'],int(r['L']),int(r['upper']))
 ref={key(r):r for r in rows(ind/'ols_pairs.csv')}
 assert len(ref)==336
 for r in rows(d/'pairs.csv'):
  t=ref.pop(key(r))
  for k in ['KS','exponent']:independent.match(float(r[k]),float(t[k]),(key(r),k))
 assert not ref
 def group(r):return (r['data'],r['OLS_fit'],float(r['q']),r['var'])
 ref={group(r):r for r in rows(ind/'ols_summary.csv')}
 assert len(ref)==56
 for r in rows(d/'scores.csv'):
  t=ref.pop(group(r))
  for k in ['meanKS','maxKS']:independent.match(float(r[k]),float(t[k]),group(r))
 assert not ref

def publish(base=O,test=False):
 assert (test and base.parent==W and base.name.startswith('fixture')) or (not test and base==O)
 light()
 out=base/'final'
 finish(base,test)
 print('Training frozen, validation and standard plots complete',flush=True)
 d=out/'comparisons'
 compare(d,base,test)
 # Separate implementation uses math.fsum, direct CDF merge and the actual old archive.
 ind=out/('independent-'+str(time.time_ns()))
 independent.compare(EXPORT/'DataCollapse_All.zip',base/'all.csv',ind)
 crosscheck(d,ind)
 receipt=js(out/'FROZEN.json')
 assert sha(base/'all.csv')==receipt['source'] and receipt['old']==sha(B/'FROZEN.json')
 assert receipt['sha']==sha(out/'fits.csv')
 assert len(list(rows(out/'conditions.csv')))==28 and len(list(rows(out/'validation1024.csv')))==42
 assert len(list(rows(d/'matched_draws.csv')))==28*(4 if test else 1000)
 for name in ('OLS','KS','Unit'):
  pngs=list((out/name).glob('*.png'));assert len(pngs)==7
  for p in pngs:
   with Image.open(p) as im:assert min(im.info['dpi'])>=340;im.verify()
 with zipfile.ZipFile(out/'DataCollapse_OLS.zip') as z:
  assert z.testzip() is None and set(z.namelist())=={p.name for p in (out/'OLS').glob('*.png')}
 result=dict(ok=True,runs=119000,images=21,comparisonImages=21,cells=28,ksPairs=336,validation=1400,test=test,
             frozen=sha(out/'FROZEN.json'),independent=ind.name)
 atomic(out/'checks_final.json',result)
 report=out/'REPORT.md'
 report.write_text(('**DRY TEST / 複製標本。研究利用不可**\n' if test else '')+report.read_text(encoding='utf8')+
    '\n\n'+(d/'README.md').read_text(encoding='utf8').replace('# OLSによる','## OLSによる')+
    '\n比較表の同数抽出は1,000組。初期の補助表 comparison.csv は従来計画の100組。独立実装で全336組のKS距離と指数を照合済み。\n',encoding='utf8')
 # Assemble full archive on the same volume. Leave the original finalization output usable on failure.
 tmp=out/'Analysis.part'
 with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
  for p in out.rglob('*'):
   if p.is_file() and p.suffix not in ('.part','.zip'):z.write(p,p.relative_to(out))
  for pat in ('*.csv','*.py','*.java','*.ps1','*.md','seal.json','checks.json','approved.json'):
   for p in base.glob(pat):z.write(p,'experiment/'+p.name)
  for p in [*Z.glob('*.py'),Z/'Windows_Codex.md',Z/'plan28.csv',*Z.glob('baseline/*.csv'),*W.glob('*.json')]:
   if p.name not in ['state.json','verified.json']:
    z.write(p,'experiment/after38/'+p.relative_to(W).as_posix())
 with zipfile.ZipFile(tmp) as z:
  assert z.testzip() is None and len(set(z.namelist()))==len(z.infolist())
  assert {'REPORT.md','comparisons/pairs.csv','comparisons/scores.csv','experiment/all.csv','validation1024.csv','FROZEN.json'}<=set(z.namelist())
  if not test:assert {'experiment/added.csv','experiment/existing.csv','experiment/actual.csv','experiment/after38/proof.json'}<=set(z.namelist())
 for i in range(8):
  try:os.replace(tmp,out/'Analysis.zip');break
  except PermissionError:
   if i==7:raise
   time.sleep(.5*(i+1))
 result['archives']={n:sha(out/n) for n in ('DataCollapse_OLS.zip','Analysis.zip')}
 atomic(base/'publish.json',result)
 print(result,flush=True)
 return result

def dry():
 source=O/'dry1798468742542559600'
 test=W/('fixture'+str(time.time_ns()));test.mkdir()
 # Use only old synthetic copies. Preserve run IDs of the first copy for the baseline join.
 with open(source/'all.csv',encoding='utf-8-sig') as f,open(test/'all.csv','x',encoding='utf-8-sig',newline='') as g:
  for line in f:g.write(line.replace(',dry0',','))
 shutil.copyfile(source/'actual.csv',test/'actual.csv')
 for u in qs:shutil.copytree(source/f'boot{u}',test/f'boot{u}')
 print(test,flush=True)
 result=publish(test,True)
 atomic(W/'tested.json',dict(at=stamp(),folder=test.name,result=result))

if __name__=='__main__':
 if sys.argv[1:]==['--dry']:dry()
 elif sys.argv[1:]==['--publish']:
  assert (W/'proof.json').exists() and js(O/'status.json')['stage']=='publishing'
  publish()
 else:raise ValueError('expected --dry or --publish')
