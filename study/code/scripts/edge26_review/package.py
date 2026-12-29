from pathlib import Path
import zipfile,json
r=Path('output/edge26-fractal')
f=Path((r/'latest.txt').read_text())
v=r/'review'
p=json.loads((r/'progress.json').read_text())
assert p['complete']==p['total']==1540 and p['stage']=='complete'
assert (r/'errors.log').stat().st_size==0
for i in range(1,19):
 for suffix in ['png','pdf']:
    files=[x for d in [f,r/'figures'] for x in d.glob(f'F{i:02}*.{suffix}')]
    assert files and all(x.stat().st_size>0 for x in files)
with (v/'REPORT_JA.md').open('x',encoding='utf8') as report:
 report.write((v/'conclusions.md').read_text(encoding='utf8')+'\n\n---\n\n'+(f/'REPORT_JA.md').read_text(encoding='utf8'))
with zipfile.ZipFile(f.with_suffix('.zip')) as src,zipfile.ZipFile(r/'edge26-review.zip','x',compression=zipfile.ZIP_DEFLATED) as dst:
 assert src.testzip() is None
 for item in src.namelist():dst.writestr(item,src.read(item))
 for path in [*v.glob('*'),*Path('scripts/edge26_review').glob('*.py'),r/'progress.json',r/'errors.log']:
    dst.write(path,str(path.relative_to(r) if r in path.parents else path))
with zipfile.ZipFile(r/'edge26-review.zip') as z:
 assert z.testzip() is None
 print(len(z.namelist()),(r/'edge26-review.zip').stat().st_size)
