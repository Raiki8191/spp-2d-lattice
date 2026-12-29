from pathlib import Path
import csv,gzip,collections,math,json,ctypes,statistics
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),64)
O=Path(__file__).resolve().parent
F=Path('output/edge27-volume/20261227-010649/final-6274f55')
W=Path('output/edge28-watts/20261227-224359')
def rows(f):
 with (gzip.open if f.suffix=='.gz' else open)(f,'rt',encoding='utf-8-sig',newline='') as s:yield from csv.DictReader(s)
def save(f,a):
 with (O/f).open('w',encoding='utf-8-sig',newline='') as s:
    w=csv.DictWriter(s,fieldnames=list(a[0]));w.writeheader();w.writerows(a)
def key(x):return float(x['q']),int(x['L']),x['state']
def near(x,y):return math.isclose(float(x),float(y),rel_tol=1e-9,abs_tol=1e-10)
def main():
 scal={key(r):r for r in rows(W/'scaling.csv') if r['source']=='old'}
 grow={key(r):r for r in rows(W/'growth_old.csv') if r['first']=='4' and float(r['limit'])==.1}
 pre={key(r):r for r in rows(W/'pre_saturation.csv')}
 print(len(scal),len(pre),collections.Counter((k[2],v['reason']) for k,v in grow.items()))
 curves=collections.defaultdict(dict);peaks={};q5=[]
 for a in rows(W/'curves64.csv.gz'):
    k=key(a);r=int(a['r'])
    if not r:continue
    h=float(a['A']);v=float(a['V']);u=float(a['reach']);dw=float(a['DW'])
    assert near(dw,r*h/v)
    if k not in peaks or peaks[k][0]<h:peaks[k]=(h,r)
    if k[0]==.05:q5.append(a)
    if r==8:curves[k]['r8']=a
    for i in (1,5,10,25):
        if u<=i/100:curves[k][str(i)]=a
 print('curves',len(curves))
 save('q005_curves.csv',q5)
 allrows=[];edge=collections.defaultdict(list);ids=set();orig=collections.Counter()
 for name in ('graphs','trials'):
    for a in rows(F/(name+'.csv')):
        if a['cap']!='64':continue
        k=key(a);q,l,s=k;assert a['primary']=='True'
        if s=='B':
            assert a['run'] not in ids and int(a['remaining'])==2*l*l-int(a['k'])+1 and int(a['M'])==float(a['Pm'])*l*l
            ids.add(a['run']);orig[a['origin']]+=1
        edge[k].append([float(a[x]) for x in ('mean_dist','inside','shortcuts','M')]+[float(a['inside'])/int(a['M'])])
 print(len(ids),orig)
 assert len(ids)==98800 and len(scal)==len(edge)==len(grow)==len(curves)==228
 for k,s in sorted(scal.items()):
    q,l,state=k;g=grow[k];h=curves[k]
    m=[statistics.mean(x) for x in zip(*edge[k])]
    assert near(s['ell'],m[0]) and near(s['density'],m[4]) and near(s['fraction'],m[3]/l**2)
    assert len(edge[k])==((200 if l==1024 else 1000) if state=='B' else (1 if not q else 20 if l==1024 else 100))
    assert near(h['10']['DW'],pre[k]['end_D']) and int(h['10']['r'])==int(pre[k]['last_r'])
    a=dict(q=q,L=l,state=state,n=len(edge[k]),ell=m[0],ellLo=s['lo'],ellHi=s['hi'],fraction=s['fraction'],peakShell=peaks[k][1],inside=m[1],remainingSelected=m[2],insidePerM=m[4],corrDensityEll=s['corr_density_ell'],growth=g['reason'],first=4,last=g['last'],points=g['points'],expRMSE=g['exp_rmse'],powerRMSE=g['power_rmse'])
    for j in ['r8','1','5','10','25']:
        for col in ['r','reach','A','V','DW','lo','hi']:a[col+'_'+j]=h.get(j,{}).get(col,'')
    allrows.append(a)
 save('measurements.csv',allrows)
 summary=[]
 for a,b in zip(allrows[::2],allrows[1::2]):
    assert a['state']=='A' and b['state']=='B' and a['L']==b['L'] and a['q']==b['q']
    t=dict(q=a['q'],L=a['L'])
    for c in ['r_10','DW_10','ell','growth','peakShell','fraction','DW_r8','DW_1','DW_5','DW_25','expRMSE','powerRMSE']:
        for z in [a,b]:t[z['state']+'_'+c]=z[c]
    summary.append(t)
 save('all114.csv',summary)
 for x in allrows:
    if x['q']==.05 or x['L']==1024 and x['state']=='B':
        print(' '.join(str(round(float(x[z]),5)) if x[z]!='' and z not in ['state','growth'] else str(x[z]) for z in 'q L state r_10 DW_10 ell peakShell DW_r8 DW_1 DW_5 DW_25 fraction inside remainingSelected insidePerM growth'.split()))
 print('dips',[(i,sum(float(a['A_DW_'+i])>float(a['B_DW_'+i]) for a in summary if a['A_DW_'+i] and a['B_DW_'+i]),sum(bool(a['A_DW_'+i] and a['B_DW_'+i]) for a in summary)) for i in ['1','5','10','25','r8']])
 print('supp',collections.Counter(a['model'] for a in rows(W/'data.csv')))
if __name__=='__main__':main()
