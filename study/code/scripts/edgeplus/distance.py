import csv,zipfile,io,sys
from pathlib import Path
from collections import defaultdict
import numpy as np,pandas as pd
from engine import base,old
def fit(m,limit,lo=4):
 end=np.searchsorted(m,limit*m[-1],side='right')-1
 if end<lo*4:return end,np.nan,np.nan,np.nan,np.nan,np.nan
 ix=np.unique(np.rint(np.geomspace(lo,end,30)).astype(int))
 x=np.log(ix);y=np.log(m[ix])
 def slope(a,b):
    v=a-a.mean();return (v@b)/(v@v)
 power=slope(x,y);exp=slope(ix,y)
 ss=np.sum(((y-y.mean())-power*(x-x.mean()))**2)
 es=np.sum(((y-y.mean())-exp*(ix-ix.mean()))**2)
 mid=len(ix)//2
 drift=abs(slope(x[:mid],y[:mid])-slope(x[mid:],y[mid:]))
 r2=1-ss/np.sum((y-y.mean())**2)
 return end,power,ss,es,r2,power if power>0 and ss<es and r2>=.985 and drift<.25*power else np.nan
def process(folder,jobs,out):
 rows=[];profiles={}
 for name,l,q,*_ in jobs:
    with zipfile.ZipFile(folder/(name+'.zip')) as z:
        for r in csv.DictReader(io.StringIO(z.read('mass.csv').decode())):
            b=int(r['sources']);state='A' if r['run']==name else 'B'
            v=np.fromstring(r['shell_cumulative'].replace(':',' '),sep=' ',dtype=np.int64).reshape(-1,2)
            m=v[:,1]/b
            assert np.array_equal(v[:,0].cumsum(),v[:,1]) and m[-1]==int(r['G']) and m[0]==1
            key=(l,q,state,b)
            if key not in profiles:profiles[key]=[0,np.zeros(0),np.zeros(0)]
            a=profiles[key]
            # Average complete cumulative curves, extending a saturated ball with its final mass.
            if len(m)>len(a[1]):
                a[1]=np.pad(a[1],(0,len(m)-len(a[1])),constant_values=a[1][-1] if a[0] else 0)
                a[2]=np.pad(a[2],(0,len(m)-len(a[2])),constant_values=a[0])
            a[0]+=1;a[1][:len(m)]+=m;a[1][len(m):]+=m[-1]
            a[2][:len(m)]+=m/m[-1];a[2][len(m):]+=1
            hi,power,ss,es,r2,df=fit(m,.25)
            rows.append(dict(run=r['run'],L=l,q=q,state=state,b=b,G=m[-1],occupancy=m[-1]/l**2,ell=float(r['ell']),inside=int(r['inside']),shortcuts=int(r['shortcuts']),hi=hi,power=power,power_rss=ss,exp_rss=es,r2=r2,df=df,df15=fit(m,.15)[-1] if b==64 else np.nan,df35=fit(m,.35)[-1] if b==64 else np.nan,df6=fit(m,.25,6)[-1] if b==64 else np.nan))
 d=pd.DataFrame(rows)
 if folder==old.base/'production':
    ref=pd.read_csv(old.base/'analysis-1bdd5492/mass.csv.gz',usecols=['run','sources','df']).set_index(['run','sources']).sort_index()
    y=d.set_index(['run','b']).sort_index()
    assert ref.index.equals(y.index)
    np.testing.assert_allclose(ref.df,y.df,atol=1e-9,equal_nan=True)
 d.to_csv(out/'distance.csv.gz',index=False)
 curves=[]
 for (l,q,state,b),(n,s,t) in profiles.items():
    x=np.arange(len(s))
    local=np.r_[np.nan,np.gradient(np.log(s[1:]/n),np.log(x[1:]))]
    curves.append(pd.DataFrame(dict(L=l,q=q,state=state,b=b,n=n,radius=x,M=s/n,fraction=t/n,local=local)))
 pd.concat(curves).to_csv(out/'profiles.csv.gz',index=False)
 return d
def summary(d,out):
 data=[]
 for (l,q,state),v in d.groupby(['L','q','state']):
    a=v[v.b==64].set_index('run')
    b=v[v.b==32].set_index('run')
    valid=a.df.notna()
    row=dict(L=l,q=q,state=state,total=len(a),valid=valid.sum(),failure=1-valid.mean(),df=a.df.mean(),df32=b.df.mean(),paired_delta=(a.df-b.df).mean(),paired_n=(a.df-b.df).count(),fit_hi=a.hi.mean(),power_better=(a.power_rss<a.exp_rss).sum(),testable=a.power.count())
    for k in ['df15','df35','df6']:row[k]=a[k].mean();row[k+'_n']=a[k].count()
    for k in ['occupancy','ell','inside','shortcuts','power']:
        row[k]=a[k].mean();row[k+'_pass']=a.loc[valid,k].mean();row[k+'_fail']=a.loc[~valid,k].mean()
    data.append(row)
 v=pd.DataFrame(data);v.to_csv(out/'structure.csv',index=False)
 return v
if __name__=='__main__':
 out=base/'original';out.mkdir(exist_ok=False)
 d=process(old.base/'production',old.plan(),out)
 print(summary(d,out).query("L==256 and state=='B' and .07<=q<=.1").to_string(index=False))
