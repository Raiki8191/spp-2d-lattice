import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

spec=importlib.util.spec_from_file_location("review",Path(__file__).with_name("event_review.py"))
review=importlib.util.module_from_spec(spec); spec.loader.exec_module(review)


def chain_fixture():
    topology=pd.DataFrame(dict(edge_id=range(4),source=range(4),target=range(1,5),type=["A","B","A","B"]))
    trace=pd.DataFrame(dict(accepted_event=[1,1,2,2],step=[3,3,7,7],source=[0,0,2,2],target=[2,2,4,4],
                            path_order=[0,1,0,1],edge_id=range(4),type=["A","B","A","B"]))
    return topology,trace


def test_manual_chain_order_changes_edge_max_but_not_request_boundaries(monkeypatch):
    topology,trace=chain_fixture()
    def forbidden(*args): raise AssertionError("must not recompute shortest paths during replay")
    monkeypatch.setattr(review.pilot,"distance",forbidden)
    forward=review.reconstruct(5,topology,trace,"source_to_target")
    reverse=review.reconstruct(5,topology,trace,"target_to_source")
    assert forward.largest.tolist()==[5,4,3,2,1]
    assert reverse.largest.tolist()==[5,3,3,2,1]
    assert review.maxima(forward)==(1,[1,2,3,4],1)
    assert review.maxima(reverse)==(1,[1],2)
    np.testing.assert_allclose(forward.iloc[[0,2,4]][review.FIELDS],reverse.iloc[[0,2,4]][review.FIELDS],equal_nan=True)
    assert forward.S.iloc[1]==1 and reverse.S.iloc[1]==2
    assert forward.survival_A.iloc[1]==.5 and reverse.survival_B.iloc[1]==.5
    assert review.maxima(forward.iloc[[0,2,4]])==(1,[1,2],2)


def test_c1_same_events_both_orders():
    topology,trace=chain_fixture()
    trace.accepted_event=np.arange(1,5); trace.path_order=0
    trace.source=np.arange(4); trace.target=np.arange(1,5)
    forward=review.reconstruct(5,topology,trace,"source_to_target")
    reverse=review.reconstruct(5,topology,trace,"target_to_source")
    pd.testing.assert_frame_equal(forward,reverse)


def test_grid_exact_boundary_and_no_interpolation():
    state=pd.DataFrame(dict(removed=[0,58,100],r=[0,.58,1],survival_A=[1,.4,0],survival_B=[1,.2,0]))
    grid=review.fixed_grid(state,100)
    assert grid.iloc[116].k_grid==58 and grid.iloc[116].D==pytest.approx(.2)
    assert grid.iloc[115].r_observed==0 and grid.iloc[115].D==0


def test_undefined_type_is_not_zero_and_duplicate_trace_fails():
    topology,trace=chain_fixture(); topology.type="A"
    state=review.reconstruct(5,topology,trace,"source_to_target")
    assert state.survival_B.isna().all()
    assert review.fixed_grid(state,4).D.isna().all()
    duplicate=pd.concat([trace,trace.assign(accepted_event=trace.accepted_event+2)])
    with pytest.raises(ValueError,match="duplicate deletion"):
        review.reconstruct(5,topology,duplicate,"source_to_target")
