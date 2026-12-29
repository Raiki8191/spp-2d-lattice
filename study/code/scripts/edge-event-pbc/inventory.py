"""Inventory q=0 historical experiments and reconstruct certified earliest edge maxima."""
import csv
import json
from pathlib import Path
import numpy as np
import pandas as pd

PBC = Path("app/out/pbc")
OUT = PBC / "edge-event-L256-20261126"
records = {}
coverage = set()

def register(L,c,seed,j,pre,S,loss,final,path):
    coverage.add((L,c))
    if loss < final//2:
        return
    key = L,c,int(seed)
    row = dict(L=L,C=c,seed=int(seed),j=j,P_minus=pre/(L*L),S_minus=S,
               r_minus=(j-1)/(2*L*L),delta_P_max=loss/(L*L),source=str(path))
    if key in records:
        old=records[key]
        assert old['j']==j and old['P_minus']==row['P_minus'] and np.isclose(old['S_minus'],S,equal_nan=True), (key,old,row)
    else:
        records[key]=row

def standard(L):
    n=L*L
    return [(u,u//L*L+(u%L+1)%L) for u in range(n)]+[(u,(u+L)%n) for u in range(n)]

def replay(L,c,seed,ids,uv,path,expected):
    n=L*L
    active=set(range(2*n))-set(ids)
    assert len(ids)==len(set(ids)) and len(ids)+len(active)==2*n
    parent=[-1]*n
    largest=1
    squares=n
    def root(i):
        while parent[i]>=0:
            if parent[parent[i]]>=0:parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    def add(e):
        nonlocal squares,largest
        a,b=uv[e];a=root(a);b=root(b)
        if a==b:return
        if parent[a]>parent[b]:a,b=b,a
        squares+=2*parent[a]*parent[b];parent[a]+=parent[b];parent[b]=a
        largest=max(largest,-parent[a])
    for e in active:add(e)
    final=largest
    assert (len(ids),final)==expected,(path,seed,expected,len(ids),final)
    best=-1
    for k in range(len(ids)-1,-1,-1):
        after=largest;add(ids[k]);loss=largest-after
        if loss>=best:
            best=loss;j=k+1;pre=largest;S=(squares-pre*pre)/(n-pre) if n>pre else np.nan
    if best>=0:register(L,c,seed,j,pre,S,best,final,path)

def run():
    for p in PBC.rglob('metadata.json'):
        if any('adapter-test' in s for s in p.parts):continue  # synthetic resume tests
        m=json.loads(p.read_text(encoding='utf-8-sig'))
        if m.get('boundary_condition')!='PBC' or 'lattice_size' not in m:continue
        L,c=m['lattice_size'],m['C'];n=L*L
        assert m['edge_count']==2*n and m['node_count']==n
        coverage.add((L,c))
        trace=p.with_name('edge_removals.csv')
        if not trace.exists() and c!=1:continue
        summary=pd.read_csv(p.with_name('run_summary.csv')).set_index('run')
        if trace.exists():
            df=pd.read_csv(trace)
            for i,g in df.groupby('run'):
                s=summary.loc[i];seed=int(g.seed.iloc[0])
                assert str(seed)==m['run_seeds'][i] and (g.seed==seed).all() and np.array_equal(g.edge_order,np.arange(len(g)))
                replay(L,c,seed,g.edge_id.tolist(),standard(L),trace,(int(s.final_removed_edges),round(s.final_largest_cluster_fraction*n)))
        else:
            f=p.with_name('results.csv')
            for i,g in pd.read_csv(f).groupby('run'):
                k=g.removed_edges.to_numpy();v=g.largest_cluster_size.to_numpy()
                if k[0]!=0 or not np.all(np.diff(k)==1) or len(k)<2:continue
                assert (g.remaining_edges+k==2*n).all() and (np.diff(v)<=0).all()
                assert k[-1]==summary.loc[i].final_removed_edges and v[-1]==round(summary.loc[i].final_largest_cluster_fraction*n)
                seed=int(g.seed.iloc[0]);assert str(seed)==m['run_seeds'][i] and (g.seed==seed).all()
                loss=-np.diff(v);idx=loss.argmax();pre=v[idx]
                register(L,c,seed,idx+1,pre,g.mean_cluster_size.iloc[idx] if pre<n else np.nan,loss[idx],v[-1],f)
    for p in PBC.glob('*/metadata.csv'):
        m={r['key']:r['value'] for r in csv.DictReader(p.open()) if r['realization_id']=='-1'}
        if m.get('boundary_condition')!='PBC' or m.get('graph')!='lattice':continue
        L,c=int(m['L']),int(m['C']);n=L*L
        topology=pd.read_csv(p.with_name('topology.csv'))
        s=pd.read_csv(p.with_name('summary.csv')).set_index('realization_id')
        trace=p.with_name('edge_removals.csv')
        for i,g in pd.read_csv(trace).groupby('run'):
            uv=list(topology[topology.realization_id==i].sort_values('edge_id')[['source','target']].itertuples(index=False,name=None))
            assert set(map(frozenset,uv))==set(map(frozenset,standard(L)))
            replay(L,c,int(g.seed.iloc[0]),g.edge_id.tolist(),uv,trace,(s.loc[i].final_edge_index,round(s.loc[i].final_P*n)))
    for p in Path('app/out/rewired-spp').glob('*/data/runs.csv'):
        for r in csv.DictReader(p.open()):
            if float(r['q'])!=0:continue
            L,c=int(r['L']),int(r['C']);n=L*L
            d=p.parent/('run-%03d'%int(r['id']));t=pd.read_csv(d/'topology.csv')
            uv=list(t.sort_values('edge_id')[['source','target']].itertuples(index=False,name=None))
            assert len(uv)==2*n and set(map(frozenset,uv))==set(map(frozenset,standard(L))) and int(r['B0'])==0
            states=pd.read_csv(d/'states.csv');last=states.iloc[-1];trace=d/'trace.csv'
            replay(L,c,int(r['trial_seed']),pd.read_csv(trace).edge_id.tolist(),uv,trace,(last.removed,last.largest))
    df=pd.DataFrame(records.values()).sort_values(['L','C','seed'])
    df.to_csv(OUT/'historical_runs.csv',index=False)
    data=[]
    for L in sorted({L for L,c in coverage}):
        for c in [1,2,3,L*L]:
            g=df[(df.L==L)&(df.C==c)]
            data.append(dict(L=L,C=c,certified=len(g),all_four=g.S_minus.notna().sum()))
    counts=pd.DataFrame(data);counts.to_csv(OUT/'historical_counts.csv',index=False)
    print(counts.pivot(index='L',columns='C',values='all_four').fillna('').to_string())

if __name__=='__main__':run()
