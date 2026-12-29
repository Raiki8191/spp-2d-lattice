"""Independent replay validation and descriptive plots; never fits exponents."""
import argparse
from collections import deque
import json
import hashlib
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def components(adj):
    unseen = set(range(len(adj)))
    sizes = []
    while unseen:
        todo = [unseen.pop()]
        count = 0
        while todo:
            v = todo.pop()
            count += 1
            new = adj[v] & unseen
            unseen.difference_update(new)
            todo.extend(new)
        sizes.append(count)
    sizes.sort(reverse=True)
    finite = sizes[1:]
    return len(sizes), sizes[0], sum(s*s for s in finite)/sum(finite) if finite else np.nan


def distance(adj, source, target):
    distances = {source: 0}
    todo = deque([source])
    while todo:
        u = todo.popleft()
        if u == target:
            return distances[u]
        for v in adj[u]:
            if v not in distances:
                distances[v] = distances[u] + 1
                todo.append(v)
    return None


def held_values(coordinates, values, grid):
    """Last completed request state; this is a display rule, not edge-level replay."""
    indices = np.searchsorted(coordinates, grid, side="right") - 1
    if np.any(indices < 0) or np.any(grid > coordinates[-1]):
        raise ValueError("grid outside observed range")
    return values[indices]


def validate_run(data, run):
    folder = data / f"run-{run.id:03d}"
    topology = pd.read_csv(folder / "topology.csv")
    states = pd.read_csv(folder / "states.csv")
    trace = pd.read_csv(folder / "trace.csv")
    n, m, L = run.N, run.M0, run.L
    assert n == L*L and m == 2*n and len(topology) == m
    assert run.rewiring_decisions == m
    assert np.array_equal(topology.edge_id, np.arange(m))
    assert np.array_equal(topology.original_source, np.repeat(np.arange(n),2))
    expected_targets = []
    for v in range(n):
        expected_targets.extend([(v//L)*L+(v%L+1)%L, ((v//L+1)%L)*L+v%L])
    assert list(topology.original_target) == expected_targets
    types = np.array(topology.type == "B")
    assert set(topology.type) <= {"A", "B"}
    assert sum(types) == run.B0 and m-sum(types) == run.A0
    assert np.isclose(run.realized_q, run.B0/m)
    adj = [set() for _ in range(n)]
    edges = []
    seen = set()
    for edge in topology.itertuples():
        u,v = edge.source,edge.target
        assert 0 <= u < n and 0 <= v < n and u != v and u == edge.original_source
        pair = tuple(sorted((u,v)))
        assert pair not in seen
        seen.add(pair)
        dr,dc = abs(u//L-v//L),abs(u%L-v%L)
        nearest = min(dr,L-dr)+min(dc,L-dc) == 1
        if edge.type == "B": assert not nearest
        else: assert v == edge.original_target and nearest
        adj[u].add(v); adj[v].add(u); edges.append((u,v))
    assert sum(map(len,adj)) == 4*n and min(map(len,adj)) >= 2
    if run.q == 0: assert all(len(a) == 4 for a in adj) and run.B0 == 0
    if run.q == 1: assert run.A0 == 0
    assert len(states) == run.accepted+1
    assert run.accepted+run.rejected == run.requests
    assert list(states.state) == list(range(len(states)))
    assert states.step.iloc[0] == 0 and np.all(np.diff(states.step) > 0)
    assert states.step.iloc[-1] <= run.requests
    removed = set()
    a,b = run.A0,run.B0

    def check_state(i):
        state = states.iloc[i]
        count,largest,S = components(adj)
        assert state.components == count and state.largest == largest
        assert np.isclose(state.S,S,equal_nan=True)
        assert state.remaining_A == a and state.remaining_B == b
        assert state.removed_A == run.A0-a and state.removed_B == run.B0-b
        assert state.removed == len(removed) == m-a-b
        assert np.isclose(state.r,len(removed)/m) and np.isclose(state.P,largest/n)
        assert np.isclose(state.survival_A, a/run.A0 if run.A0 else np.nan, equal_nan=True)
        assert np.isclose(state.survival_B, b/run.B0 if run.B0 else np.nan, equal_nan=True)
        assert 0 <= state.r <= 1 and 0 <= state.P <= 1

    check_state(0)
    assert states.components.iloc[0] == run.initial_components
    assert states.largest.iloc[0] == run.initial_largest
    groups = list(trace.groupby("accepted_event",sort=True))
    assert len(groups) == run.accepted
    for i,(event,path) in enumerate(groups,1):
        assert event == i and np.array_equal(path.path_order,np.arange(len(path)))
        assert path.source.nunique() == path.target.nunique() == path.step.nunique() == 1
        source,target = int(path.source.iloc[0]),int(path.target.iloc[0])
        assert source != target
        assert distance(adj,source,target) == len(path) <= run.C
        assert path.step.iloc[0] == states.step.iloc[i]
        current = source
        for e in path.itertuples():
            assert e.edge_id not in removed and e.type == ("B" if types[e.edge_id] else "A")
            u,v = edges[e.edge_id]
            assert current in (u,v) and v in adj[u]
            current = v if current == u else u
            adj[u].remove(v); adj[v].remove(u); removed.add(e.edge_id)
            if types[e.edge_id]: b -= 1
            else: a -= 1
        assert current == target
        check_state(i)
    assert run.stop_reason == "ALL_EDGES_REMOVED" and len(removed) == m
    assert states.largest.iloc[-1] == 1
    drops = -np.diff(states.largest.to_numpy())
    assert np.all(drops >= 0)
    event = int(np.argmax(drops))+1
    assert event == run.event_state
    before,after = states.iloc[event-1], states.iloc[event]
    for name,expected in [("r_before",before.r),("r_after",after.r),("r_mid",(before.r+after.r)/2),
                          ("P_before",before.P),("P_after",after.P),("deltaP",before.P-after.P),
                          ("S_before",before.S),("S_after",after.S),("A_before",before.remaining_A),("B_before",before.remaining_B)]:
        assert np.isclose(getattr(run,name),expected,equal_nan=True), name
    if run.C == 1:
        assert np.all(np.diff(states.removed) == 1)  # request and edge state sequences coincide
    thresholds = []
    for fraction in [.9,.99]:
        hits = states[states.removed_B >= fraction*run.B0] if run.B0 else states.iloc[:0]
        status = "UNDEFINED_NO_B" if not run.B0 else "REACHED" if len(hits) else "NOT_REACHED"
        thresholds.append(dict(id=run.id,fraction_removed_B=fraction,status=status,
                               state=int(hits.state.iloc[0]) if len(hits) else None,
                               r=float(hits.r.iloc[0]) if len(hits) else None))
    return states, thresholds


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    source = Path(__file__).resolve()
    (args.output/"analysis_source.py").write_bytes(source.read_bytes())
    provenance = {"analysis_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                  "input_sha256": {str(p.relative_to(args.input)): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in sorted(args.input.rglob("*.csv"))}}
    (args.output/"provenance.json").write_text(json.dumps(provenance,indent=2),encoding="utf-8")
    runs = pd.read_csv(args.input / "runs.csv")
    assert len(runs) == 72 and runs.id.is_unique and runs.trial_seed.is_unique
    assert (args.input / "COMPLETE").exists()
    tables,thresholds = {},[]
    for run in runs.itertuples(index=False):
        tables[run.id], found = validate_run(args.input,run)
        thresholds.extend(found)
    pd.DataFrame(thresholds).to_csv(args.output/"B_thresholds.csv",index=False)
    normalized, event_rows = [], []
    for run in runs.itertuples(index=False):
        state = tables[run.id].copy()
        state.insert(0,"id",run.id)
        state["x"] = state.r/run.r_after
        normalized.append(state)
        before = state.iloc[run.event_state-1]
        event_rows.append(dict(id=run.id,L=run.L,q=run.q,C=run.C,rc_star=run.r_after,
                               x_before=before.x,survival_A_before=before.survival_A,
                               survival_B_before=before.survival_B,P_before=before.P,S_before=before.S))
    pd.concat(normalized,ignore_index=True).to_csv(args.output/"normalized_run_states.csv",index=False)
    pd.DataFrame(event_rows).to_csv(args.output/"pre_event.csv",index=False)
    # Aggregate only AFTER computing each realization's x=r/r_after.
    aggregates = []
    for (L,q,C), group in runs.groupby(["L","q","C"]):
        for coordinate in ["r","x"]:
            grid = np.linspace(0,1,201)
            for field in ["survival_A","survival_B","P"]:
                values = []
                for run in group.itertuples(index=False):
                    state = tables[run.id]
                    axis = state.r.to_numpy()/(run.r_after if coordinate == "x" else 1)
                    values.append(held_values(axis,state[field].to_numpy(),grid))
                values = np.array(values)
                count = np.sum(np.isfinite(values),axis=0)
                mean = np.divide(np.nansum(values,axis=0),count,out=np.full(len(grid),np.nan),where=count>0)
                for position,avg,k in zip(grid,mean,count):
                    aggregates.append(dict(L=L,q=q,C=C,coordinate=coordinate,position=position,observable=field,mean=avg,n_defined=k))
    aggregate = pd.DataFrame(aggregates)
    aggregate.to_csv(args.output/"means.csv",index=False)
    for L in sorted(runs.L.unique()):
        for coordinate,fields,stem in [("r",["survival_A","survival_B"],"survival_r"),
                                       ("x",["survival_A","survival_B"],"survival_x"),
                                       ("r",["P"],"P_r")]:
            fig,axes = plt.subplots(4,3,figsize=(11,10),sharex=True,sharey=True)
            for ri,q in enumerate([0,.05,.3,1]):
                for ci,C in enumerate([1,2,L*L]):
                    ax = axes[ri,ci]
                    for field in fields:
                        select = aggregate[(aggregate.L==L)&(aggregate.q==q)&(aggregate.C==C)&(aggregate.coordinate==coordinate)&(aggregate.observable==field)]
                        label = {"survival_A":"A: retained lattice", "survival_B":"B: rewired", "P":"P: largest / N"}[field]
                        if select.n_defined.max() == 0:
                            ax.text(.04,.16 if field == "survival_A" else .05,f"{field[-1]} undefined (initial count 0)",transform=ax.transAxes,fontsize=8)
                        else:
                            ax.plot(select.position,select["mean"],label=label,lw=1.7,
                                    color={"survival_A":"#2563a6","survival_B":"#dc6b25","P":"#365b49"}[field])
                    ax.set_title(f"q={q:g}, C={'N' if C == L*L else C}",fontsize=10)
                    ax.set_ylim(-.02,1.04); ax.set_xlim(0,1); ax.grid(alpha=.2)
                    if ci == 0: ax.set_ylabel("survival fraction" if len(fields)==2 else "P")
                    if ri == 3: ax.set_xlabel("r = removed / M0" if coordinate=="r" else "x = r / individual r_after*")
            handles = [plt.Line2D([],[],color="#2563a6",label="A: retained lattice"),plt.Line2D([],[],color="#dc6b25",label="B: rewired")]
            if len(fields)==2: fig.legend(handles=handles,loc="upper center",bbox_to_anchor=(.5,.954),ncol=2,frameon=False)
            fig.suptitle(f"Source-fixed rewired torus | L={L}, N={L*L} | 3 runs per panel",fontsize=13)
            fig.text(.5,.012,"Pilot only. Last completed request state held on grid; no fitted exponents. " +
                     ("x=1 includes the maximum-drop request's AFTER state." if coordinate=="x" else "r is edge-removal progress, not execution time."),ha="center",fontsize=8)
            fig.tight_layout(rect=(0,.035,1,.925))
            fig.savefig(args.output/f"{stem}_L{L}.png",dpi=150)
            plt.close(fig)
    report = dict(runs_verified=len(runs),accepted_events=int(runs.accepted.sum()),removed_edges=int(runs.M0.sum()),
                  initial_disconnected_runs=int((runs.initial_components>1).sum()),
                  undefined_B_runs=int((runs.B0==0).sum()),undefined_A_runs=int((runs.A0==0).sum()),
                  checks="original edge list; topology; type counts; active shortest paths; independent components and S; all states; maximum event; full deletion; thresholds",
                  rc_star="r_after of earliest maximum request loss; before and midpoint retained separately",
                  scope="No exponent fits, no q boundary estimate, no hypothesis test")
    (args.output/"verification.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
