from audit import *
import shutil,gzip
from xml.etree import ElementTree as et
base=D/'share'
for p in S.glob('*.md'):shutil.copyfile(p,D/p.name)
with zipfile.ZipFile(base/'Professor.pptx') as z:
 assert not z.testzip()
 assert len([n for n in z.namelist() if n.endswith('.xlsx')])==8
 for i in range(1,7):
    xml=et.fromstring(z.read(f'ppt/notesSlides/notesSlide{i}.xml'))
    assert '9904419' in ''.join(xml.itertext())
 for j,g in enumerate(sum(json.loads((D/'charts.json').read_text(encoding='utf8')),[]),1):
    xml=et.fromstring(z.read(f'ppt/slides/charts/chart{j}.xml'))
    data=xml.findall('.//{*}ser')
    assert len(data)==len(g['series'])
    for a,b in zip(data,g['series'].values()):
        v=[float(y.text) for y in a.findall('./{*}val//{*}pt/{*}v')]
        assert len(v)==len(b) and max(abs(x-y) for x,y in zip(v,b))<1e-8
figs=list((D/'fig').glob('*.pdf'))
for f in figs:
 assert f.with_suffix('.png').read_bytes().startswith(b'\x89PNG')
 assert gzip.decompress(f.with_suffix('.csv.gz').read_bytes())
assert len(figs)==41,len(figs)
for name in ['Professor','Analysis']:
 p=D/(name+'.zip')
 with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
    for f in [base/'Professor.pdf',base/'Professor.pptx',D/'REPORT.md',D/'references.md']:z.write(f,f.name)
    if name=='Analysis':
        for folder in [D/'fig',D/'raw',S]:
            for f in folder.glob('*.*'):
                if f.is_file():z.write(f,folder.name+'/'+f.name)
        for f in D.glob('*.*'):
            if f.suffix in ('.csv','.gz','.json','.log','.err','.py','.md') and f.name not in z.namelist():z.write(f,f.name)
        for f in [*map(lambda k:F/k,['counts.csv','precision.csv.gz','growth.csv','accuracy.csv.gz','bench.csv','methods.md','tests.txt','inventory.csv']),E/'Volume.java',Path('scripts/edge25/Edge.java'),Path('scripts/method1/MethodOne.java'),Path('scripts/edge27/analysis27.py'),E/'review27/verify_all.py']:z.write(f,'prior/'+f.name)
 with zipfile.ZipFile(p) as z:
    assert not z.testzip() and len(z.namelist())==len(set(z.namelist()))
    print(p.resolve(),len(z.namelist()),p.stat().st_size)
    for n in z.namelist():
        if n.endswith('.gz'):gzip.decompress(z.read(n))

