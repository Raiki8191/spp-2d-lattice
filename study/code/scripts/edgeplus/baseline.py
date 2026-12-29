from pathlib import Path
import pandas as pd,numpy as np
a=Path('output/edge25/analysis-1bdd5492')
out=Path('output/edgeplus')
f=pd.read_csv(a/'exponents.csv')
f['span']=f.high-f.low
f.to_csv(out/'ranges.csv',index=False)
s=pd.read_csv(a/'structure.csv')
s=s[s.level=='主'].copy()
s['success']=s.valid/s.total
m=pd.read_csv(a/'means.csv')
m=m.merge(s.pivot(index=['q','L'],columns='state',values=['df','success','valid','total','ell']).pipe(lambda v:v.set_axis(['_'.join(t) for t in v.columns],axis=1)),on=['q','L'])
m.to_csv(out/'sizes.csv',index=False)
wide=f[f.sizes==4].pivot(index='q',columns='metric',values=['estimate','low','high'])
wide.columns=[v+'_'+k for k,v in wide.columns]
wide.join(m[m.L==256].set_index('q').add_suffix('_256')).to_csv(out/'all_q.csv')
print(f[(f.metric=='Pm')&(f.Lmax==256)&f.q.between(.0525,.08)].pivot(index='q',columns='Lmin',values='estimate'))
print(m[(m.L==256)&(m.q>=.06)][['q','df_A','df_B','success_B']])
if __name__=='__main__':
 d=pd.read_csv(a/'trials.csv.gz')
 rows=[];leave=[]
 for (q,l),r in d.groupby(['q','L']):
    for k in 'Pm Pp Sm Sp J tc t_end rp'.split():
        if q:
            v=r.groupby('graph')[k]
            assert v.size().eq(10).all()
            within=v.var().mean();between=v.mean().var()
            raw=between-within/10
            g=max(raw,0)
            rho=g/(g+within)
            eff=len(r)/(1+9*rho)
            # Same 1000 new trials: 100 new graphs vs 10 more repeats per old graph.
            ratio=(g/100+within/2000)/((g+within/10)/200)
        else:
            within=r[k].var();raw=between=rho=np.nan;eff=len(r);ratio=1
        rows.append(dict(q=q,L=l,metric=k,graph_mean_sd=np.sqrt(between),within_sd=np.sqrt(within),graph_variance_raw=raw,ICC=rho,effective_n=eff,repeat_vs_new_variance=ratio))
    for k in 'Pm Pp Sm Sp J tc t_end width'.split():
        v=m[(m.q==q)&(m.L!=l)]
        z=np.polyfit(np.log(v.N),np.log(v[k]),1)[0]*(-1 if k in ('Pm','Pp','J','width') else 1)
        leave.append(dict(q=q,omit=l,metric=k,value=z,change=z-wide.loc[q,k+'_estimate']))
 pd.DataFrame(leave).to_csv(out/'leave_size.csv',index=False)
 v=pd.DataFrame(rows);v.to_csv(out/'precision.csv',index=False)
 print(v[(v.metric=='Pm')&v.q.between(.04,.065)&(v.L>=128)].to_string(index=False))
 print(v[v.q>0].groupby('metric').ICC.agg(['median','max']))
