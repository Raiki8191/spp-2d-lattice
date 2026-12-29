from estimate import *
from manage import sizes
import hashlib,platform
def main():
 d=pd.read_csv(D/'data.csv');p=pd.read_csv(D/'plan.csv')
 assert d[['model','L','code','seed','K']].equals(p)
 assert not d.duplicated(['model','L','code','seed']).any()
 g=pd.read_csv(D/'growth_low.csv')
 out=[];tau=[]
 for (kind,l,u),group in d.groupby(['model','L','code']):
    if kind=='NW' and l!=100000:continue
    a=[]
    for h in group.itertuples():
        j=(kind,l,u,h.seed,64);a.append(parse(dest(j),j)[1])
    q=u/1e9
    if kind=='NW':
        r=np.arange(1,max(map(len,a)))
        r=r[(4*q*r>=.1)&(4*q*r<=1)]
    else:
        z=g[(g.L==l)&np.isclose(g.q,q)&(g.first==4)&(g.limit==.1)&(g.reason=='accepted')]
        if not len(z):continue
        r=np.arange(4,int(z.iloc[0]['last'])+1)
    y=np.stack([np.pad(t,(0,max(0,r[-1]+1-len(t))))[r] for t in a])
    w=weights(len(group))
    v=slope(r,np.log(np.vstack([y.mean(0),w@y])))
    assert (v>0).all()
    if kind=='NW':tau.append((q,4/v))
    else:out.append([l,q,r[0],r[-1],1/v[0],*ci(1/v[1:])])
 pd.DataFrame(out,columns='L q first last length lo hi'.split()).to_csv(D/'growth_low_interval.csv',index=False)
 x=np.log([r[0] for r in tau]);tau=-slope(x,np.log(np.stack([r[1] for r in tau],axis=1)))
 print('tau',tau[0],ci(tau[1:]))
 p=pd.read_csv(D/'new_curves.csv.gz')
 p['code']=p.code.astype(int)
 data=[]
 for (k,l,u),g in p.groupby(['model','L','code']):
    assert g.V.is_monotonic_increasing and np.isclose(g.V.iloc[-1],l if k=='NW' else l*l)
    assert np.allclose(np.diff(g.V),g.A.values[1:]) and g.V.iloc[0]==1
    data.append([k,l,u,g.r.max(),*[g.r[g.reach>t].min() for t in [.1,.25,.9]]])
 pd.DataFrame(data,columns='model L code end r10 r25 r90'.split()).to_csv(D/'new_bounds.csv',index=False)
 src=[*S.glob('*.*'),*D.glob('spp/*.class'),D/'paper.pdf',E/'edge27-98800-review.zip',F/'trials.csv',F/'graphs.csv',F/'curves.csv.gz',F/'counts.csv',F/'inventory.csv',Path('scripts/method1/MethodOne.java'),Path('scripts/edge25/Edge.java'),E/'Volume.java']
 info=dict(files={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in src},python=sys.version,numpy=np.__version__,pandas=pd.__version__,OS=platform.platform(),tau=[tau[0],*ci(tau[1:])],bootstrap=2000,seed=281227)
 (D/'inputs.json').write_text(json.dumps(info,indent=2))
if __name__=='__main__':main()
