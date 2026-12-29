from compute import *
import zipfile,xml.etree.ElementTree as ET,shutil,platform
from PIL import Image
s=out/'share';src=Path(__file__).parent
sample=read(out/'sample.csv').set_index('run');h=read(out/'hist.csv')
used=read(out/'used.csv');e=used.set_index(['mode','q','side','var']).estimate
scaled=read(out/'scaled.csv.gz')
for (mode,q,side),t in scaled.groupby(['mode','q','side']):
 a=sample.loc[t.run]
 assert np.array_equal(a.L,t.L) and (a.q==q).all()
 for v,sign in [('P',1),('S',-1)]:
    assert np.allclose(t[v],a[v+side]*np.exp(sign*e[mode,q,side,v]*np.log(a.N)),rtol=1e-12,atol=0)
g=h.groupby(['q','side','var','mode','bins','L'])
area=g.apply(lambda t:(t.density*(t.right-t.left)).sum(),include_groups=False)
assert abs(area-1).max()<1e-12
for k,t in g:
 assert len(t)==k[-2] and t['count'].sum()==(200 if k[-1]==1024 else 1000)
for k,t in h.groupby(['q','side','var','mode','bins']):assert t.left.nunique()==k[-1] and t.right.nunique()==k[-1]
with zipfile.ZipFile(s/'SPP.pptx') as z:
 assert z.testzip() is None and sum(n.endswith('.xlsx') for n in z.namelist())==28
 for i,c in enumerate(json.loads((out/'charts.json').read_text()),1):
    tree=ET.fromstring(z.read(f'ppt/slides/charts/chart{i}.xml'))
    for ser,source in zip(tree.findall('.//{*}ser'),c['series'],strict=True):
        for name in ['x','y']:
            arr=[float(el.text) for el in ser.findall('.//{*}'+name+'Val//{*}pt/{*}v')]
            assert np.allclose(arr,source[name],rtol=1e-9,atol=1e-12)
plots=list((out/'plots').glob('*/*.*'))
assert len(plots)==552
for p in plots:
 if p.suffix=='.png':
    with Image.open(p) as im:im.verify()
 else:assert p.read_bytes().rstrip().endswith(b'%%EOF')
valid=dict(histograms=len(area),max_area_error=float(abs(area-1).max()),sample=len(sample),scaled_pairs=len(scaled),figures=len(plots)//4,files=len(plots),ppt_charts=28,boot=2000,seed=301228,python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__)
print(valid)
(out/'validation.json').write_text(json.dumps(valid,indent=2))
def table(d):
 return '\n'.join(['|'+'|'.join(d.columns)+'|','|'+'---|'*len(d.columns)]+['|'+'|'.join(map(str,row))+'|' for row in d.round(5).values.tolist()])
d=read(out/'comparison.csv');w=read(out/'width.csv')
a=d.groupby('q')[['raw128_KS','A32_KS','A128_KS','B128_KS','C256_KS','D32_test_KS','B512_KS','H128_KS','ER128_KS','B128_Wrel']].mean().reset_index()
a.to_csv(out/'overview.csv',index=False)
used[used['mode']=='B'].to_csv(out/'B_exponents.csv',index=False)
report=(src/'report.md').read_text(encoding='utf8')+'\n\n## 数値付録\n\n### 4分布を等重みで平均した距離\n\n'+table(a.fillna('—') if False else a.round(5).fillna('—'))+'\n\n### 観測量別のKS距離と相対Wasserstein距離\n\n'+table(d[['q','side','var','raw128_KS','B128_KS','B512_KS','D512_KS','raw128_Wrel','B128_Wrel']])+'\n\n### 主解析の平均値由来の指数と幅からの推定\n\n'+table(w[['q','side','var','mean_exp','sd_exp','sd_exp_lo','sd_exp_hi','ratio']])+'\n\n### 全解析で使用した指数\n\n'+table(used[used['mode']!='raw'].round(6).fillna('—'))+'\n'
(out/'REPORT.md').write_text(report,encoding='utf8')
small=[s/'SPP.pptx',out/'REPORT.md',*[out/(x+'.csv') for x in ['B_exponents','comparison','width','overview','bin_sensitivity','sd_plot','means']],*(out/'plots/labeled').glob('B_*_30.pdf')]
assert sum(p.suffix=='.pdf' for p in small)==14
(out/'code').mkdir(exist_ok=True)
for p in src.glob('*.*'):
 if p.suffix in ['.py','.mjs','.md']:shutil.copyfile(p,out/'code'/p.name)
big=[*plots,*out.glob('*.csv*'),*out.glob('*.json'),*out.glob('*.md'),*(out/'code').glob('*.*'),s/'SPP.pptx',s/'SPP.pdf']
for name,items in [('Figures',small),('Analysis',big)]:
 p=s/(name+'.zip')
 with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
    for item in items:z.write(item,item.relative_to(out))
 with zipfile.ZipFile(p) as z:
    assert len(set(z.namelist()))==len(items) and z.testzip() is None
    print(name,len(items),p.stat().st_size,'CRC OK')
    (s/(name+'.txt')).write_text('\n'.join(z.namelist())+'\nSHA256 '+hashlib.sha256(p.read_bytes()).hexdigest())
