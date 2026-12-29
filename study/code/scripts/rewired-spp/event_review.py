"""Read-only replay of existing paths: request events versus two edge replay orders."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("pilot_analysis", HERE / "analyze.py")
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)
FIELDS = ["removed", "r", "P", "S", "survival_A", "survival_B", "remaining_A", "remaining_B"]
ORDERS = ["source_to_target", "target_to_source"]


def hashes(directory):
    return {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(directory.rglob("*")) if p.is_file()}


def union_stats(n, edges, active):
    """Independent union-find check of the DFS reconstruction, including isolates."""
    parent = list(range(n))
    size = [1]*n
    def root(v):
        while parent[v] != v:
            v = parent[v]
        return v
    for i in active:
        a,b = map(root,edges[i])
        if a != b:
            parent[b] = a
            size[a] += size[b]
    sizes = sorted((size[v] for v in range(n) if parent[v] == v),reverse=True)
    finite = sizes[1:]
    return len(sizes), sizes[0], sum(s*s for s in finite)/sum(finite) if finite else np.nan


def reconstruct(n, topology, trace, order):
    """Replay saved edge IDs ONLY. Never calls a shortest-path routine."""
    if order not in ORDERS:
        raise ValueError("unknown replay order")
    edges = list(zip(topology.source.astype(int),topology.target.astype(int)))
    types = topology.type.tolist()
    m = len(edges)
    if topology.edge_id.tolist() != list(range(m)):
        raise ValueError("edge IDs must be contiguous")
    a0,b0 = types.count("A"),types.count("B")
    if a0+b0 != m:
        raise ValueError("unknown edge type")
    a,b = a0,b0
    active = set(range(m))
    adj = [set() for _ in range(n)]
    for u,v in edges:
        if u == v or v in adj[u]: raise ValueError("not a simple graph")
        adj[u].add(v); adj[v].add(u)
    rows = []
    def record(event,step,edge_id,path_order,replay_order):
        count,largest,S = pilot.components(adj)
        independent = union_stats(n,edges,active)
        np.testing.assert_allclose([count,largest,S],independent,equal_nan=True)
        k = m-len(active)
        assert a+b == len(active)
        rows.append(dict(removed=k,r=k/m,components=count,largest=largest,P=largest/n,S=S,
                         remaining_A=a,remaining_B=b,survival_A=a/a0 if a0 else np.nan,
                         survival_B=b/b0 if b0 else np.nan,parent_request=event,step=step,
                         edge_id=edge_id,path_order=path_order,replay_order=replay_order))
    record(0,0,-1,-1,-1)
    for event,path in trace.groupby("accepted_event",sort=True):
        path = path.sort_values("path_order")
        if path.path_order.tolist() != list(range(len(path))):
            raise ValueError("invalid saved path order")
        # Verify the stored oriented path before changing edge order.
        current = int(path.source.iloc[0])
        for edge in path.itertuples():
            u,v = edges[edge.edge_id]
            if current not in (u,v): raise ValueError("discontinuous saved path")
            current = v if current == u else u
        if current != int(path.target.iloc[0]): raise ValueError("wrong saved endpoint")
        ordered = path if order == "source_to_target" else path.iloc[::-1]
        for j,edge in enumerate(ordered.itertuples()):
            e = edge.edge_id
            if e not in active: raise ValueError("duplicate deletion")
            u,v = edges[e]
            adj[u].remove(v); adj[v].remove(u); active.remove(e)
            if types[e] == "A": a -= 1
            else: b -= 1
            record(int(event),int(edge.step),int(e),int(edge.path_order),j)
    return pd.DataFrame(rows)


def maxima(states):
    drops = -np.diff(states.largest.to_numpy(dtype=int))
    if len(drops) == 0: raise ValueError("no events")
    if np.any(drops < 0): raise ValueError("largest component increased")
    candidates = np.flatnonzero(drops == drops.max())+1
    return int(candidates[0]), candidates.tolist(), int(drops.max())


def event_values(states, index, prefix):
    values = {}
    for side,offset in [("before",index-1),("after",index)]:
        for field in FIELDS:
            values[f"{prefix}_{field}_{side}"] = states.iloc[offset][field]
    return values


def fixed_grid(states, m):
    # Integer arithmetic avoids floor(0.58*M0) rounding just below an exact boundary.
    ticks = np.arange(201)
    k = (ticks*m)//200
    indices = np.searchsorted(states.removed.to_numpy(),k,side="right")-1
    selected = states.iloc[indices]
    return pd.DataFrame(dict(grid_tick=ticks,r_grid=ticks/200,k_grid=k,
                             r_observed=selected.r.to_numpy(),
                             survival_A=selected.survival_A.to_numpy(),
                             survival_B=selected.survival_B.to_numpy(),
                             D=selected.survival_A.to_numpy()-selected.survival_B.to_numpy()))


def draw(output, comparison, fixed, named):
    colors = {"1":"#777777","2":"#176b9e","N":"#ce6926"}
    fig,axes = plt.subplots(1,2,figsize=(11,4.8))
    for ax,order in zip(axes,ORDERS):
        data = comparison[comparison.order==order]
        for label in ["1","2","N"]:
            sub = data[data.budget_label==label]
            ax.scatter(sub.request_r_after,sub.edge_r_before,s=24,label=f"C={label}",color=colors[label],alpha=.8)
        ax.plot([0,1],[0,1],"k--",lw=.7)
        ax.set(xlim=(.25,.85),ylim=(.25,.85),xlabel="r_request_max_after (current convention)",
               ylabel="r_edge_max_before (SF Eq. 3 form)",title=order.replace("_"," "))
        ax.grid(alpha=.2); ax.legend()
    fig.suptitle("Same 72 saved trials: different event units AND different sides")
    fig.tight_layout(); fig.savefig(output/"event_positions.png",dpi=160); plt.close(fig)

    for L in sorted(fixed.L.unique()):
        fig,axes = plt.subplots(2,3,figsize=(12,7),sharex=True,sharey=True)
        for ri,q in enumerate([.05,.3]):
            for ci,observation in enumerate(["request_hold",*ORDERS]):
                ax = axes[ri,ci]
                sub = fixed[(fixed.L==L)&(fixed.q==q)&(fixed.observation==observation)]
                for label in ["1","2","N"]:
                    cdata = sub[sub.budget_label==label]
                    for _,trial in cdata.groupby("id"):
                        ax.plot(trial.r_grid,trial.D,color=colors[label],alpha=.2,lw=.8)
                    mean = cdata.groupby("r_grid").D.mean()
                    ax.plot(mean.index,mean.values,color=colors[label],label=f"C={label}",lw=1.8)
                ax.axhline(0,color="black",lw=.6); ax.grid(alpha=.2)
                ax.set_title(f"q={q:g}; {observation.replace('_',' ')}",fontsize=10)
                if ci==0: ax.set_ylabel("D = survival A - survival B")
                if ri==1: ax.set_xlabel("fixed r grid (last available state)")
        axes[0,0].legend()
        fig.suptitle(f"L={L}: 3 paired initial graphs; thin = trials, thick = means; no inference")
        fig.tight_layout(); fig.savefig(output/f"D_fixed_r_L{L}.png",dpi=150); plt.close(fig)

        fig,axes = plt.subplots(4,3,figsize=(10,9),sharex=True,sharey=True)
        grid = np.linspace(0,1,201)
        for ri,q in enumerate([0,.05,.3,1]):
            for ci,label in enumerate(["1","2","N"]):
                ax=axes[ri,ci]
                sub=named[(named.L==L)&(named.q==q)&(named.budget_label==label)]
                for field,color in [("survival_A","#176b9e"),("survival_B","#ce6926")]:
                    vals=[pilot.held_values(t.x_request_after.to_numpy(),t[field].to_numpy(),grid) for _,t in sub.groupby("id")]
                    vals=np.array(vals); count=np.isfinite(vals).sum(axis=0)
                    mean=np.divide(np.nansum(vals,axis=0),count,out=np.full(len(grid),np.nan),where=count>0)
                    if count.max(): ax.plot(grid,mean,color=color,label=field[-1])
                    else: ax.text(.03,.08,f"{field[-1]} undefined",transform=ax.transAxes,fontsize=8)
                ax.set_title(f"q={q:g}, C={label}",fontsize=9); ax.grid(alpha=.2); ax.set_ylim(-.02,1.04)
                if ci==0: ax.set_ylabel("survival fraction")
                if ri==3: ax.set_xlabel("x_request_after",fontsize=9)
        axes[1,0].legend()
        fig.suptitle(f"L={L}: x_request_after = r / r_request_max_after\nRequest states; x=1 is AFTER max request, not SF's single-edge BEFORE")
        fig.tight_layout(rect=(0,0,1,.94)); fig.savefig(output/f"request_x_named_L{L}.png",dpi=150); plt.close(fig)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("pilot",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    source=args.pilot.resolve(); output=args.output.resolve()
    if output.is_relative_to(source): raise ValueError("output must be outside protected pilot directory")
    output.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter(); before_hashes=hashes(source)
    provenance={"protected_pilot":str(source),"protected_sha256":before_hashes,
                "orders":ORDERS,"D_definition":"survival_A - survival_B; positive means lower B survival",
                "tie_rule":"maximum integer largest-size loss; earliest event; all ties saved",
                "grid_rule":"r=j/200; k=floor(j*M0/200) in integer arithmetic; last completed state at k",
                "no_new_simulation":True}
    (output/"provenance.json").write_text(json.dumps(provenance,indent=2),encoding="utf-8")
    for filename in ["event_review.py","analyze.py","test_event_review.py"]:
        (output/filename).write_bytes((HERE/filename).read_bytes())
    data=source/"data"; runs=pd.read_csv(data/"runs.csv")
    comparisons=[]; all_fixed=[]; ties=[]; named=[]; edge_tables=[]; graph_checks={}
    for run in runs.itertuples(index=False):
        request,_=pilot.validate_run(data,run)
        folder=data/f"run-{run.id:03d}"
        topology=pd.read_csv(folder/"topology.csv"); trace=pd.read_csv(folder/"trace.csv")
        budget_label="N" if run.C==run.N else str(run.C)
        meta=dict(id=run.id,L=run.L,N=run.N,q=run.q,C=run.C,budget_label=budget_label,
                  replicate=run.replicate,graph_seed=str(run.graph_seed),A0=run.A0,B0=run.B0)
        graphkey=(run.L,run.q,str(run.graph_seed))
        topohash=hashlib.sha256((folder/"topology.csv").read_bytes()).hexdigest()
        if graphkey in graph_checks: assert graph_checks[graphkey]==topohash
        graph_checks[graphkey]=topohash
        req,req_ties,req_drop=maxima(request)
        assert req==run.event_state
        req_path=trace[trace.accepted_event==req]
        req_k_before=int(request.removed.iloc[req-1]); req_k_after=int(request.removed.iloc[req])
        req_named=request.copy()
        for k,v in meta.items(): req_named[k]=v
        req_named["r_request_max_after"]=run.r_after
        req_named["x_request_after"]=req_named.r/run.r_after
        named.append(req_named)
        for index in req_ties:
            ties.append(dict(**meta,observation="request",event_index=index,parent_request=index,
                             edge_id=None,drop_vertices=req_drop,selected=index==req))
        grid=fixed_grid(request,run.M0)
        for k,v in meta.items(): grid[k]=v
        grid["observation"]="request_hold"; all_fixed.append(grid)
        for order in ORDERS:
            edge=reconstruct(run.N,topology,trace,order)
            # Every request endpoint must recover the saved physical state, in BOTH orders.
            for field in ["removed","r","largest","components","P","S","remaining_A","remaining_B","survival_A","survival_B"]:
                np.testing.assert_allclose(edge.iloc[request.removed.astype(int)][field],request[field],equal_nan=True)
            eidx,edge_ties,edge_drop=maxima(edge)
            parent=int(edge.parent_request.iloc[eidx]); path=trace[trace.accepted_event==parent]
            assert edge_drop <= req_drop
            if run.C==1:
                assert req==eidx and req_ties==edge_ties and req_drop==edge_drop
                np.testing.assert_allclose(edge[FIELDS],request[FIELDS],equal_nan=True)
            comp=dict(**meta,order=order,request_event=req,request_step=int(req_path.step.iloc[0]),
                      request_source=int(req_path.source.iloc[0]),request_target=int(req_path.target.iloc[0]),
                      request_path=json.dumps(req_path.edge_id.tolist()),request_ties=len(req_ties),
                      request_drop_vertices=req_drop,request_deltaP=req_drop/run.N,
                      edge_index=eidx,edge_id=int(edge.edge_id.iloc[eidx]),edge_parent_request=parent,
                      edge_parent_step=int(path.step.iloc[0]),edge_parent_source=int(path.source.iloc[0]),
                      edge_parent_target=int(path.target.iloc[0]),edge_parent_path=json.dumps(path.edge_id.tolist()),
                      edge_path_order=int(edge.path_order.iloc[eidx]),edge_replay_order=int(edge.replay_order.iloc[eidx]),
                      edge_ties=len(edge_ties),edge_drop_vertices=edge_drop,edge_deltaP=edge_drop/run.N,
                      same_selected_parent=parent==req,edge_parent_is_request_max_tie=parent in req_ties,
                      request_path_contains_edge_max_tie=any(int(edge.parent_request.iloc[k])==req for k in edge_ties),
                      r_request_max_after=run.r_after,r_edge_max_before=float(edge.r.iloc[eidx-1]),
                      r_edge_max_after=float(edge.r.iloc[eidx]))
            comp.update(event_values(request,req,"request"))
            comp.update(event_values(edge,eidx,"edge"))
            comp.update(event_values(request,parent,"edge_parent_request"))
            within=-np.diff(edge.largest.to_numpy()[req_k_before:req_k_after+1])
            comp["largest_edge_drop_in_request_max_path"]=int(within.max())
            comp["sum_edge_drops_in_request_max_path"]=int(within.sum())
            assert within.sum()==req_drop
            comparisons.append(comp)
            for index in edge_ties:
                ties.append(dict(**meta,observation=order,event_index=index,
                                 parent_request=int(edge.parent_request.iloc[index]),edge_id=int(edge.edge_id.iloc[index]),
                                 drop_vertices=edge_drop,selected=index==eidx))
            grid=fixed_grid(edge,run.M0)
            for k,v in meta.items(): grid[k]=v
            grid["observation"]=order; all_fixed.append(grid)
            for k,v in meta.items(): edge[k]=v
            edge["order"]=order; edge["D"]=edge.survival_A-edge.survival_B
            edge_tables.append(edge)
        if (run.id+1)%12==0: print(f"validated and replayed {run.id+1} trials",flush=True)
    comparison=pd.DataFrame(comparisons); fixed=pd.concat(all_fixed,ignore_index=True); names=pd.concat(named,ignore_index=True)
    comparison.to_csv(output/"event_comparison.csv",index=False)
    pd.DataFrame(ties).to_csv(output/"all_maximum_ties.csv",index=False)
    pd.concat(edge_tables,ignore_index=True).to_csv(output/"edge_states.csv",index=False)
    names.to_csv(output/"request_states_named.csv",index=False)
    fixed["D_defined"]=np.isfinite(fixed.D)
    fixed.to_csv(output/"fixed_r_D_by_trial.csv",index=False)
    keys=["L","q","graph_seed","replicate","observation","grid_tick"]
    reference=fixed[fixed.C==1][keys+["D","id"]].rename(columns={"D":"D_C1","id":"C1_id"})
    paired=fixed[fixed.C!=1].merge(reference,on=keys,validate="many_to_one")
    paired["D_minus_C1"]=paired.D-paired.D_C1
    paired.to_csv(output/"paired_C1_D_contrasts.csv",index=False)
    sensitivity=[]
    for rid,group in comparison.groupby("id"):
        f=group[group.order==ORDERS[0]].iloc[0]; b=group[group.order==ORDERS[1]].iloc[0]
        sensitivity.append(dict(id=rid,L=f.L,q=f.q,C=f.C,budget_label=f.budget_label,
                                edge_changed=bool(f.edge_id!=b.edge_id),parent_changed=bool(f.edge_parent_request!=b.edge_parent_request),
                                max_drop_changed=bool(f.edge_drop_vertices!=b.edge_drop_vertices),
                                delta_r_edge_before=float(b.edge_r_before-f.edge_r_before),
                                delta_P_edge_before=float(b.edge_P_before-f.edge_P_before),
                                delta_S_edge_before=float(b.edge_S_before-f.edge_S_before)))
    sensitivity=pd.DataFrame(sensitivity); sensitivity.to_csv(output/"order_sensitivity.csv",index=False)
    counts=comparison.groupby(["budget_label","order"]).agg(runs=("id","size"),
              same_selected_parent=("same_selected_parent","sum"),request_tied_runs=("request_ties",lambda s:int((s>1).sum())),
              edge_tied_runs=("edge_ties",lambda s:int((s>1).sum())))
    counts.to_csv(output/"comparison_counts.csv")
    draw(output,comparison,fixed,names)
    assert hashes(source)==before_hashes,"protected pilot changed"
    report=dict(trials=len(runs),edge_replay_orders=ORDERS,edge_deletions_checked=int(runs.M0.sum()*2),
                request_boundaries_match_both_orders=True,c1_all_states_and_ties_match=True,
                dfs_union_find_agree_all_edge_states=True,protected_files_unchanged=len(before_hashes),
                graph_paired_groups=len(graph_checks),elapsed_seconds=time.perf_counter()-start,
                sensitivity_counts=sensitivity.groupby("budget_label")[["edge_changed","parent_changed","max_drop_changed"]].sum().to_dict(),
                no_hypothesis_test=True,no_simulation=True)
    (output/"verification.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    (output/"COMPLETE").write_text("existing-history replay only\n",encoding="utf-8")
    print(json.dumps(report))


if __name__=="__main__":
    main()
