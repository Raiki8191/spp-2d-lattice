"""Validate pre-production baseline and ingestion without writing trials."""
from analysis import *
from launch import plan
v,h=baseline()
old=pd.read_csv(D/'fits.csv')
new=pd.read_csv(BASE/'full/before/fits.csv')
a=old[old.scope=='primary'].copy()
a.metric=a.metric.replace({'b-':'b_minus','g-':'g_minus','b+':'b_plus','g+':'g_plus'})
m=a.merge(new[new.scope=='common4'],on=['q','metric'],validate='1:1')
assert len(m)==18
for k in ['estimate','lo','hi']:
 np.testing.assert_allclose(m[k+'_x'],m[k+'_y'],atol=1e-11,rtol=0)
print('PASS existing common4 estimates and intervals',len(m))
assert ((new.lo<=new.estimate)&(new.hi>=new.estimate)).all()
for f,cols in [('means',K+H)]:
 d=pd.read_csv(BASE/('full/before/'+f+'.csv'))
 for k in cols:
  y=d[d[k].notna()]
  assert (y[k]>=y[k+'_lo']-1e-12).all() and (y[k]<=y[k+'_hi']+1e-12).all(),k
for f,key in [('F0_changes','F0_2_minus_1'),('contrasts','diff')]:
 d=pd.read_csv(BASE/('full/before/'+f+'.csv'))
 assert ((d.lo<=d[key]+1e-12)&(d.hi>=d[key]-1e-12)).all()
print('PASS interval checks',len(new))
c=pd.read_csv(BASE/'full/coverage.csv')
assert len(c)==56 and len(h)==138701 and c.measured.sum()==len(h)
assert (h[h.q==0].F0==1).all() and h[h.q==0].graph_id.is_unique
for q,l in c[c.measured>0][['q','L']].values:
 sel=h[(h.q==q)&(h.L==l)]
 b=c[(c.q==q)&(c.L==l)].iloc[0]
 assert (sel.graph_id.nunique() if q else 1)==b.graphs
 assert np.allclose(sel.groupby('graph_id')[['ell','F0']].mean().mean().values,[b.ell,b.F0])
print('PASS coverage',len(h))
keys=set(zip(v.q,v.L))
for extra in [False,True]:
 p=pd.DataFrame(plan(False,extra)); p.q=p.q.astype(float)
 assert not keys&set(zip(p.q,p.L))
 keys.update(zip(p.q,p.L))
 assert (p.groupby(['q','L','graph_id']).size()==10).all()
 assert p.groupby('graph_seed').graph_id.nunique().eq(1).all()
for q in c.q.unique():
 assert all((q,l) in keys for l in LL)
test=max(BASE.glob('validation-*/analysis-*/runs.csv'),key=lambda p:p.stat().st_mtime)
r=pd.read_csv(test,float_precision='round_trip')
ref=pd.DataFrame(plan(True));ref.q=ref.q.astype(float)
pd.testing.assert_frame_equal(r[ref.columns].sort_values('run_id').reset_index(drop=True),ref.sort_values('run_id').reset_index(drop=True),check_exact=True)
vv,hh=append(v,h,r)
assert len(vv)==len(v)+8 and len(hh)==len(h)+8
assert np.allclose(hh.tail(8).ell,r.ell_before)
assert np.allclose(vv.tail(8).P_minus,r.P_before)
try:append(vv,hh,r)
except ValueError as e:assert 'overlap' in str(e)
else:raise AssertionError()
print('PASS separate small fixture ingestion and duplicate rejection')
