"""Scientific and lifecycle checks for the new lattice-curves artifacts."""
import csv
import gzip
import json
from pathlib import Path
import uuid

import numpy as np
import pandas as pd
import pytest

import plot
import verify


@pytest.fixture
def work():
    path = verify.ROOT / "tmp/lattice-curves-python-tests" / uuid.uuid4().hex
    path.mkdir(parents=True)
    return path


def _states(L, paths):
    """Independent forward component BFS for tiny synthetic fixtures."""
    n, E1 = L * L, 2 * L * (L - 1)
    active = set(range(E1))
    result = []
    for path in [[], *paths]:
        active.difference_update(path)
        adjacent = [[] for _ in range(n)]
        for edge in active:
            a, b = verify.edge_endpoints(L, edge)
            adjacent[a].append(b)
            adjacent[b].append(a)
        visited, sizes = set(), []
        for vertex in range(n):
            if vertex in visited:
                continue
            queue = [vertex]
            visited.add(vertex)
            for current in queue:
                for neighbor in adjacent[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            sizes.append(len(queue))
        sizes.sort(reverse=True)
        S = sum(s * s for s in sizes[1:]) / sum(sizes[1:]) if len(sizes) > 1 else None
        result.append((sizes[0], S))
    return result


def make_attempt(parent, budget="1", run=0, seed="9007199254740993", completed=True):
    attempt = parent / f"L=2/C={budget}/run={run:04d}/attempt=synthetic"
    attempt.mkdir(parents=True)
    if budget == "1":
        paths, sources, targets, times = [[0], [1], [2]], [0, 2, 0], [1, 3, 2], [2, 5, 8]
    else:
        paths, sources, targets, times = [[0, 3], [2]], [0, 0], [3, 2], [2, 5]
    metadata = {"schema": verify.SCHEMA, "L": 2, "N": 4, "C": 4 if budget == "N" else int(budget),
        "budget": budget, "run_id": run, "seed": seed, "pair_seed": "-9007199254740995",
        "path_seed": "9007199254740997", "wait_seed": "9007199254740999",
        "p_stop": .75 if completed else 1.0, "engine": "original" if budget == "N" else "exact-local",
        "implementation_sha256": "a" * 64}
    states = _states(2, paths)
    rows, k = [], 0
    for index, (s1, S) in enumerate(states):
        if index:
            k += len(paths[index - 1])
        rows.append(dict(t=times[index - 1] if index else 0, accepted_requests=index,
                         removed_edges=k, p=k / 4, s1=s1, P=s1 / 4,
                         S="" if S is None else S, S_defined=S is not None))
    with gzip.open(attempt / "trajectory.csv.gz", "wt", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with gzip.open(attempt / "removals.csv.gz", "wt", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=["accepted_index", "t", "source", "target", "path_length", "edge_ids"])
        writer.writeheader()
        for index, path in enumerate(paths):
            writer.writerow(dict(accepted_index=index + 1, t=times[index], source=sources[index],
                target=targets[index], path_length=len(path), edge_ids=";".join(map(str, path))))
    losses = [states[i - 1][0] - states[i][0] for i in range(1, len(states))]
    event = losses.index(max(losses)) + 1
    summary = dict(metadata, completed=completed, full_deletion_observed=False,
        termination_reason="P_STOP" if completed else "TIME_LIMIT", t=times[-1],
        accepted_requests=len(paths), rejected_requests=times[-1] - len(paths), removed_edges=3,
        E1=4, final_p=.75, P=states[-1][0] / 4, S=states[-1][1],
        max_drop_vertices=max(losses), max_delta_P=max(losses) / 4, max_drop_t=times[event - 1],
        p_before=rows[event - 1]["p"], p_after=rows[event]["p"],
        s1_before=states[event - 1][0], s1_after=states[event][0],
        S_before=states[event - 1][1], S_after=states[event][1],
        simulation_seconds=.1, analysis_seconds=.1, wall_seconds=.2, cpu_seconds=.1, peak_heap_bytes=1024)
    (attempt / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    (attempt / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    if completed:
        (attempt / ".complete").write_text("complete\n", encoding="utf-8")
    return attempt


def test_request_hold_uses_last_completed_state_on_both_sides_of_jump():
    values = plot.hold_values([0, 2, 5], [1, .8, .3], [0, 1, 2, 3, 4, 5])
    assert values.tolist() == [1, 1, .8, .8, .8, .3]
    with pytest.raises(ValueError, match="extrapolate"):
        plot.hold_values([0, 2], [1, .8], [3])


def test_fixed_n_common_p_mean_does_not_create_within_path_states():
    a = pd.DataFrame({"removed_edges": [0, 2, 5], "P": [1, .8, .3], "S": [np.nan, 1, 2]})
    b = pd.DataFrame({"removed_edges": [0, 3, 5], "P": [1, .6, .2], "S": [np.nan, 3, 4]})
    result = plot.aggregate_curves([a, b], 1, 5)
    assert result["k"].tolist() == [0, 2, 3, 5]
    assert np.allclose(result["P_mean"], [1, .9, .7, .25])
    assert np.isnan(result["S_mean"][:2]).all()
    assert result["n_S"].tolist() == [0, 1, 2, 2]
    assert np.allclose(result["S_mean"][2:], [2, 3])
    assert np.allclose(result["P_sem"], result["P_sd"] / np.sqrt(2))


def test_c1_deep_reconstruction_and_exact_seed(work):
    attempt = make_attempt(work)
    report = verify.verify_attempt(attempt, deep=True, require_complete=True)
    assert report["passed"] and report["seed"] == "9007199254740993"
    assert report["trace_edges"] == report["trace_events"] == 3
    assert report["independent_request_states"] == 4
    assert report["independent_shortest_path_checks"] == 3
    assert report["max_drop_vertices"] == 2


def test_c2_deep_reconstruction_earliest_tie_and_whole_path(work):
    attempt = make_attempt(work, "2")
    report = verify.verify_attempt(attempt, deep=True)
    assert report["trace_events"] == 2 and report["trace_edges"] == 3
    assert report["max_drop_vertices"] == 1
    summary = verify.load_json(attempt / "summary.json")
    summary["max_drop_t"] = 5
    (attempt / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    with pytest.raises(ValueError, match="earliest-tie"):
        verify.verify_attempt(attempt)


def test_twenty_run_mean_cannot_be_selected_from_ten(work):
    for run in range(10):
        make_attempt(work, run=run, seed=str(9007199254740993 + run))
    assert len(verify.select_runs(work, 2, "1", 10)) == 10
    with pytest.raises(ValueError, match="run=10"):
        verify.select_runs(work, 2, "1", 20)


def test_incomplete_attempt_is_not_reusable(work):
    attempt = make_attempt(work, completed=False)
    assert not verify.verify_attempt(attempt)["completed"]
    with pytest.raises(ValueError, match="incomplete"):
        verify.verify_attempt(attempt, require_complete=True)
    with pytest.raises(ValueError, match="completed attempt"):
        verify.select_runs(work, 2, "1", 1)


def test_mixed_seed_collision_is_rejected(work):
    make_attempt(work, "1")
    make_attempt(work, "2")
    with pytest.raises(ValueError, match="Duplicate run seed"):
        verify.validate_campaign(work, 2, ["1", "2"], 1)


def test_float_seed_and_missing_complete_marker_are_rejected(work):
    attempt = make_attempt(work)
    metadata = verify.load_json(attempt / "metadata.json")
    summary = verify.load_json(attempt / "summary.json")
    metadata["seed"] = summary["seed"] = 9007199254740992.0
    (attempt / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    (attempt / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    with pytest.raises(ValueError, match="integer strings"):
        verify.verify_attempt(attempt)


def test_zero_event_time_limit_and_trailing_rejections_are_valid(work):
    attempt = make_attempt(work, completed=False)
    metadata = verify.load_json(attempt / "metadata.json")
    summary = dict(metadata, completed=False, full_deletion_observed=False,
        termination_reason="TIME_LIMIT", t=123, accepted_requests=0, rejected_requests=123,
        removed_edges=0, E1=4, final_p=0, P=1, S=None, max_drop_vertices=0,
        max_delta_P=0, max_drop_t=0, p_before=0, p_after=0, s1_before=4, s1_after=4,
        S_before=None, S_after=None, simulation_seconds=.01, analysis_seconds=.01,
        wall_seconds=.02, cpu_seconds=None, peak_heap_bytes=1024)
    (attempt / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    with gzip.open(attempt / "trajectory.csv.gz", "wt", encoding="utf-8", newline="") as target:
        target.write("t,accepted_requests,removed_edges,p,s1,P,S,S_defined\n0,0,0,0.0,4,1.0,,false\n")
    with gzip.open(attempt / "removals.csv.gz", "wt", encoding="utf-8", newline="") as target:
        target.write("accepted_index,t,source,target,path_length,edge_ids\n")
    report = verify.verify_attempt(attempt, deep=True)
    assert not report["completed"] and report["accepted_requests"] == 0
    assert report["t"] == 123 and report["trace_edges"] == 0
    trailing = make_attempt(work, run=1, completed=False)
    summary = verify.load_json(trailing / "summary.json")
    summary["t"] += 17
    summary["rejected_requests"] += 17
    (trailing / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    report = verify.verify_attempt(trailing, deep=True)
    assert report["t"] == 25 and report["accepted_requests"] == 3


def test_campaign_manifest_binds_seed_stop_and_implementation(work):
    attempt = make_attempt(work)
    manifest = {"schema": verify.SCHEMA, "base_seed": str(9007199254740993 - 2_000_000),
                "p_stop": .75, "implementation_sha256": "a" * 64, "engine_override": "auto"}
    path = work / "campaign.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    assert verify.validate_campaign(work, 2, ["1"], 1)["passed"]
    manifest["implementation_sha256"] = "b" * 64
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="implementation differs"):
        verify.validate_campaign(work, 2, ["1"], 1)
    manifest["implementation_sha256"] = "a" * 64
    manifest["base_seed"] = str(int(manifest["base_seed"]) + 1)
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="seed differs"):
        verify.validate_campaign(work, 2, ["1"], 1)


def test_display_thinning_preserves_extrema_and_explicit_maximum_endpoints():
    values = np.zeros(1000)
    values[451], values[450] = 100, -10
    indices = plot.display_indices(values, maximum=100, mandatory=[788, 789])
    assert {0, 999, 450, 451, 788, 789}.issubset(indices)


def test_plot_generation_exports_three_formats_and_full_statistics(work):
    make_attempt(work)
    output = work / "figures"
    report = plot.make_plots(work, 2, ["1"], 1, output, max_display_points=32)
    assert report["conditions"][0]["runs"] == 1
    assert len(list(output.glob("C=1/*.png"))) == 6
    assert len(list(output.glob("C=1/*.svg"))) == 6
    assert len(list(output.glob("C=1/*.pdf"))) == 6
    mean = pd.read_csv(output / "C=1/mean_1_runs.csv.gz")
    assert mean.n.eq(1).all() and mean.P_sem.isna().all()
    assert mean.k.tolist() == [0, 1, 2, 3]
    with pytest.raises(ValueError, match="already exists"):
        plot.make_plots(work, 2, ["1"], 1, output)
