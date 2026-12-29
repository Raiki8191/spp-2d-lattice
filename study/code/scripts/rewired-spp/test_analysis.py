import importlib.util
from pathlib import Path
import numpy as np

spec = importlib.util.spec_from_file_location("rewired_analysis",Path(__file__).with_name("analyze.py"))
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


def test_individual_normalization_differs_from_normalizing_by_mean_event():
    # Both runs have a drop at their OWN x=1, although the r positions differ.
    grid = np.array([.9,1.])
    r1,r2 = np.array([0.,.2,1.]),np.array([0.,.8,1.])
    values = np.array([1.,.3,0.])
    correct = (analysis.held_values(r1/.2,values,grid)+analysis.held_values(r2/.8,values,grid))/2
    incorrect = (analysis.held_values(r1/.5,values,grid)+analysis.held_values(r2/.5,values,grid))/2
    np.testing.assert_allclose(correct,[1.,.3])
    assert not np.allclose(correct,incorrect)


def test_state_hold_does_not_invent_within_path_observations():
    np.testing.assert_allclose(analysis.held_values(np.array([0.,.4,1.]),np.array([1.,.5,0.]),
                                                   np.array([0.,.2,.399,.4,1.])),[1.,1.,1.,.5,0.])


def test_components_exclude_exactly_one_largest_and_keep_isolates():
    assert analysis.components([{1},{0},{3},{2},set()]) == (3,2,5/3)
    assert np.isnan(analysis.components([{1},{0}])[2])
