import csv,gzip,json,os,sys,time,zipfile,collections,math,shutil
from pathlib import Path
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='1'
O=Path(__file__).resolve().parent
os.chdir(O.parents[2])
Q=Path('output/edge29-fractal-q/20261228-135948')
F=Path('output/edge27-volume/20261227-010649/final-6274f55')
W=Path('output/edge28-watts/20261227-224359')
L=[32,64,128,256,512,1024]
U=[0,1,5,6,7,10,100]
def status():return json.loads((Q/'logs/status.json').read_text())
def rows(p):
 with (gzip.open if p.suffix=='.gz' else open)(p,'rt',encoding='utf-8-sig') as h:yield from csv.DictReader(h)
def key(x):return round(float(x['q'])*100),int(x['L']),x['state']
def prepare(test):
 s=status()
 T=Q/('preview' if test else 'aggregated')
 if not test:
  assert s['stage']=='complete' and not s['errors'] and not s['active']
  raw={p.stem for p in (Q/'raw').glob('*.zip')}
  assert len(raw)*10==s['completed'] and not list((Q/'raw').glob('*.part'))
  assert raw<={x['id'] for x in rows(Q/'config/plan.csv')}
 else:raw=set()
 ids=set();seeds=set();blocks=collections.defaultdict(collections.Counter)
 mass=collections.Counter();counts=collections.Counter();added=collections.Counter()
 def take(x,i,seed):
  u,l,st=k=key(x)
  assert i not in ids and seed not in seeds,(i,seed)
  ids.add(i);seeds.add(seed)
  counts[k]+=1;mass[k]+=int(x['M'])
  if st=='B':
   blocks[u,l][x['block']]+=1
   if i.startswith('Y'):added[u,l]+=1
 for x in rows(T/'measurements.csv.gz'):
  take(x,x['id'],x['seed'])
 assert {i for c in blocks.values() for i in c if i.startswith('Y')}==raw
 for x in rows(T/'conditions.csv'):
  u,l,st=k=key(x)
  assert counts[k]==int(x['measurements']) and int(x['K'])==64
  assert int(x['histories'])==counts[u,l,'B']==int(x['old'])+added[u,l]
  if not test:assert added[u,l]==s['counts'][f'{l}:{u/100}']
 for name in ['graphs','trials']:
  for x in rows(F/(name+'.csv')):
   if int(x['q10000'])!=700 or x['primary']!='True' or int(x['cap'])!=64:continue
   a=x['state']=='A'
   take(x,x['graph' if a else 'run'],x['graph_seed' if a else 'pair_seed'])
 curves=collections.defaultdict(list)
 for p,is7 in [(T/'curves.csv.gz',False),(W/'curves64.csv.gz',True)]:
  for x in rows(p):
   if (float(x['q'])==.07)!=is7 or float(x['q']) not in [u/100 for u in U]:continue
   k=key(x)
   if is7:assert int(x['n'])==counts[k] and int(x['cap'])==64
   y=float(x['A']);assert len(curves[k])==int(x['r']) and math.isfinite(y) and y>=0
   curves[k].append(y)
 table=[]
 for u in U:
  for l in L:
   a=counts[u,l,'A'];b=counts[u,l,'B'];n=added[u,l]
   assert b-n==(200 if l==1024 else 5000 if u in [5,6] and l in [128,256] else 1000)
   assert a==(b//10 if u else 1) and set(blocks[u,l].values())=={10}
   if u:assert set(blocks[u,l])<=ids
   for st in 'AB':
    k=u,l,st;v=curves[k]
    assert v[0]==1 and abs(math.fsum(v)*counts[k]-mass[k])<.001
    while v[-1]==0:v.pop()
    assert min(v)>0 and len(v)>1
   table.append([f'{u/100:.2f}',l,a,b-n,n,b,64,'edge27 / edge28（edge29追加対象外）' if u==7 else 'edge29'])
 assert len(curves)==84
 print('checked',sum(x[5] for x in table),'histories',sum(x[2] for x in table),'initial structures',flush=True)
 return curves,table
def draw(curves,table):
 import matplotlib as mpl
 mpl.use('Agg')
 import matplotlib.pyplot as plt
 from PIL import Image
 mpl.rcParams.update({'font.family':'Meiryo','font.size':11,'axes.labelsize':13,'axes.titlesize':14,'xtick.direction':'in','ytick.direction':'in','axes.linewidth':.9})
 D=O/'staging';D.mkdir(exist_ok=True)
 V=O/'review';V.mkdir(exist_ok=True)
 for u in U:
  fig,axs=plt.subplots(1,2,figsize=(13,5.55))
  fig.subplots_adjust(left=.078,right=.985,top=.785,bottom=.225,wspace=.24)
  fig.suptitle(f'q = {u/100:.2f}',fontsize=18,y=.983)
  for ax,st,title in zip(axs,'AB',['張り替え直後・SPP開始前','辺単位の最大ジャンプ直前']):
   ax.set_title(title,pad=12);ax.set_yscale('log')
   for l,c in zip(L,['#202838','#0072b2','#008561','#d55e00','#954bb4','#b58700']):
    y=curves[u,l,st][1:]
    ax.plot(range(1,len(y)+1),y,color=c,lw=1.25,label=f'L={l}')
   ax.set(xlabel='距離 r',ylabel='平均頂点数 A(r)')
   ax.set_xlim(left=0);ax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(6,integer=True))
  fig.legend(*axs[0].get_legend_handles_labels(),loc='lower center',ncol=6,frameon=False,bbox_to_anchor=(.5,.006),fontsize=12)
  name=f'F3_q{u/100:.2f}.png'
  fig.savefig(D/name,dpi=320);plt.close(fig)
  with Image.open(D/name) as im:
   assert min(im.info['dpi'])>=300
   im.thumbnail((1150,550));im.save(V/name)
 with (D/'counts.csv').open('w',encoding='utf-8-sig',newline='') as h:
  w=csv.writer(h);w.writerow(['q','L','初期グラフ数','既存SPP履歴数','edge29追加履歴数','使用SPP履歴数','BFS始点数','出典']);w.writerows(table)
 (O/'ready').write_text(str(sum(x[5] for x in table)))
 print('ready for visual review',flush=True)
def publish():
 assert (O/'ready').exists() and status()['stage']=='complete'
 D=O/'staging';names=[f'F3_q{u/100:.2f}.png' for u in U]
 with zipfile.ZipFile(D/'F3.zip','w',zipfile.ZIP_DEFLATED) as z:
  for name in names:z.write(D/name,name)
 with zipfile.ZipFile(D/'F3.zip') as z:assert z.namelist()==names and z.testzip() is None
 D.rename(O/'final')
if __name__=='__main__':
 action=sys.argv[1]
 if action=='check':prepare(True)
 elif action=='publish':publish()
 elif action=='wait':
  print('waiting',os.getpid(),flush=True)
  while status()['stage'] in ('running','analysis'):
   if time.time()>__import__('datetime').datetime.fromisoformat(status()['deadline']).timestamp()+600:raise TimeoutError
   time.sleep(15)
  if not (O/'ready').exists():draw(*prepare(False))
