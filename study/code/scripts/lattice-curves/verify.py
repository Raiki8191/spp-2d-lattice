"""Validate new lattice-curves attempts without changing research inputs.

Completion means the requested removed-edge threshold was reached, not that all
edges were removed.  ``--deep`` independently reconstructs every request state
from the deletion trace using reverse Union-Find; tiny graphs additionally have
every accepted path checked against an independent forward BFS.
"""
from __future__ import annotations

import argparse
from array import array
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "lattice-curves-v1"
IDENTITY_KEYS = ("schema", "L", "N", "C", "budget", "run_id", "seed",
                 "pair_seed", "path_seed", "wait_seed", "p_stop", "engine",
                 "implementation_sha256")


def require(condition, message):
    if not bool(condition):
        raise ValueError(message)


def inside(path):
    path = Path(path).resolve()
    require(path.is_relative_to(ROOT), f"Path escapes authorized repository: {path}")
    return path


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_json(path):
    with inside(path).open(encoding="utf-8-sig") as source:
        return json.load(source)


def write_report(path, report):
    path = inside(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as target:
        json.dump(report, target, indent=2, ensure_ascii=False, allow_nan=False)
        target.write("\n")


def near(actual, expected, context, tolerance=2e-12):
    if expected is None or (isinstance(expected, float) and math.isnan(expected)):
        require(actual is None or pd.isna(actual), f"{context}: expected undefined")
    else:
        require(actual is not None and math.isfinite(float(actual)) and
                math.isclose(float(actual), float(expected), rel_tol=tolerance,
                             abs_tol=tolerance),
                f"{context}: observed={actual!r}, expected={expected!r}")


def signed_seed(value, context):
    require(isinstance(value, str), f"{context}: seeds must be exact integer strings")
    require(value == str(int(value)) and -(1 << 63) <= int(value) < (1 << 63),
            f"{context}: invalid signed-long seed")
    return value


def select_runs(root, L, budget, runs):
    """Select exactly the first requested run IDs; never reduce the sample size."""
    root = inside(root)
    require(runs >= 1, "runs must be positive")
    selected = []
    for run in range(runs):
        directory = root / f"L={L}" / f"C={budget}" / f"run={run:04d}"
        complete = sorted(path.parent for path in directory.glob("attempt=*/.complete"))
        require(len(complete) == 1,
                f"L={L} C={budget} run={run}: need one completed attempt, found {len(complete)}")
        summary = load_json(complete[0] / "summary.json")
        require(summary.get("completed") is True and int(summary["run_id"]) == run
                and int(summary["L"]) == int(L) and str(summary["budget"]) == str(budget),
                f"Completion identity disagrees: {complete[0]}")
        selected.append(complete[0])
    return selected


def read_trajectory(path):
    data = pd.read_csv(inside(path), dtype={"t": "int64", "accepted_requests": "int64",
                       "removed_edges": "int64", "s1": "int64"})
    required = {"t", "accepted_requests", "removed_edges", "p", "s1", "P", "S", "S_defined"}
    require(required.issubset(data.columns), "Missing trajectory columns")
    if pd.api.types.is_bool_dtype(data.S_defined.dtype):
        require(not data.S_defined.isna().any(), "Invalid S_defined flags")
    else:
        flags = data.S_defined.astype(str).str.lower()
        require(flags.isin(["true", "false"]).all(), "Invalid S_defined flags")
        data["S_defined"] = flags.eq("true")
    return data


def edge_endpoints(L, edge):
    horizontal = L * (L - 1)
    if edge < horizontal:
        row, column = divmod(edge, L - 1)
        first = row * L + column
        return first, first + 1
    first = edge - horizontal
    return first, first + L


def _tiny_shortest(L, active, source, target):
    """Independent BFS built from edge IDs, used only on small validation runs."""
    adjacency = [[] for _ in range(L * L)]
    for edge, present in enumerate(active):
        if present:
            a, b = edge_endpoints(L, edge)
            adjacency[a].append(b)
            adjacency[b].append(a)
    distance = [-1] * len(adjacency)
    distance[source] = 0
    queue = [source]
    for vertex in queue:
        for neighbor in adjacency[vertex]:
            if distance[neighbor] == -1:
                distance[neighbor] = distance[vertex] + 1
                queue.append(neighbor)
    return distance[target]


def validate_trace(attempt, metadata, data, deep):
    L, n = int(metadata["L"]), int(metadata["N"])
    budget = int(metadata["C"])
    expected_times = data.t.to_numpy(np.int64, copy=False)
    expected_removed = data.removed_edges.to_numpy(np.int64, copy=False)
    expected_lengths = np.diff(expected_removed)
    expected_events = len(data) - 1
    edges = 2 * L * (L - 1)
    deleted = bytearray(edges)
    order = array("i")
    boundaries = array("i", [0])
    tiny = bool(deep and n <= 256)
    active = bytearray([1]) * edges if tiny else None
    count = 0
    with gzip.open(inside(attempt / "removals.csv.gz"), "rt", encoding="utf-8-sig", newline="") as source:
        for count, row in enumerate(csv.DictReader(source), 1):
            require(count <= expected_events, "Trace has more events than trajectory")
            require(int(row["accepted_index"]) == count, "Trace accepted indices are not contiguous")
            require(int(row["t"]) == expected_times[count], "Trace request time differs from trajectory")
            first, target = int(row["source"]), int(row["target"])
            require(0 <= first < n and 0 <= target < n and first != target, "Invalid OD vertices")
            path = [int(value) for value in row["edge_ids"].split(";") if value != ""]
            length = int(row["path_length"])
            require(length == len(path) and length > 0 and length <= budget,
                    "Invalid path length or finite-budget violation")
            require(length == expected_lengths[count - 1],
                    "Trace length differs from removed-edge increment")
            if tiny:
                require(_tiny_shortest(L, active, first, target) == length,
                        f"Accepted event {count} is not a current shortest path")
            vertex, visited = first, {first}
            for edge in path:
                require(0 <= edge < edges and not deleted[edge], "Invalid or repeated removed edge")
                a, b = edge_endpoints(L, edge)
                require(vertex in (a, b), "Trace edges do not form an OD path")
                vertex = b if vertex == a else a
                require(vertex not in visited, "A shortest path cannot revisit a vertex")
                visited.add(vertex)
                deleted[edge] = 1
                if tiny:
                    active[edge] = 0
                order.append(edge)
            require(vertex == target, "Trace path ends at the wrong target")
            boundaries.append(len(order))
    require(count == expected_events, "Trace/trajectory accepted-event count mismatch")
    require(len(order) == expected_removed[-1], "Trace/final removed count mismatch")
    if deep:
        _reconstruct(L, deleted, order, boundaries, data)
    return {"trace_events": count, "trace_edges": len(order),
            "independent_request_states": len(data) if deep else 0,
            "independent_shortest_path_checks": count if tiny else 0}


def _reconstruct(L, deleted, order, boundaries, data):
    n = L * L
    parent, sizes = list(range(n)), [1] * n
    largest, squared = 1, n

    def find(vertex):
        while parent[vertex] != vertex:
            parent[vertex] = parent[parent[vertex]]
            vertex = parent[vertex]
        return vertex

    def union(a, b):
        nonlocal squared, largest
        a, b = find(a), find(b)
        if a == b:
            return
        if sizes[a] < sizes[b]:
            a, b = b, a
        squared += 2 * sizes[a] * sizes[b]
        parent[b] = a
        sizes[a] += sizes[b]
        largest = max(largest, sizes[a])

    for edge, absent in enumerate(deleted):
        if not absent:
            union(*edge_endpoints(L, edge))

    reconstructed_s1 = np.empty(len(data), dtype=np.int64)
    reconstructed_S = np.empty(len(data), dtype=float)

    def save_state(index):
        reconstructed_s1[index] = largest
        reconstructed_S[index] = np.nan if n == largest else (squared - largest * largest) / (n - largest)

    save_state(len(data) - 1)
    for event in range(len(boundaries) - 1, 0, -1):
        for position in range(boundaries[event] - 1, boundaries[event - 1] - 1, -1):
            union(*edge_endpoints(L, order[position]))
        save_state(event - 1)

    mismatches = np.flatnonzero(reconstructed_s1 != data.s1.to_numpy(np.int64, copy=False))
    require(not len(mismatches),
            f"Independent largest component mismatch at request {int(mismatches[0]) if len(mismatches) else ''}")
    mismatches = np.flatnonzero(np.isfinite(reconstructed_S) != data.S_defined.to_numpy(bool, copy=False))
    require(not len(mismatches),
            f"Independent S_defined mismatch at request {int(mismatches[0]) if len(mismatches) else ''}")
    mismatches = np.flatnonzero(~np.isclose(reconstructed_S, data.S.to_numpy(float, copy=False),
                                            rtol=2e-12, atol=2e-12, equal_nan=True))
    require(not len(mismatches),
            f"Independent S mismatch at request {int(mismatches[0]) if len(mismatches) else ''}")


def verify_attempt(attempt, deep=False, require_complete=False):
    attempt = inside(attempt)
    metadata, summary = load_json(attempt / "metadata.json"), load_json(attempt / "summary.json")
    for key in IDENTITY_KEYS:
        require(key in metadata and summary.get(key) == metadata[key], f"Metadata/summary {key} mismatch")
    require(metadata["schema"] == SCHEMA, "Unsupported attempt schema")
    for key in ("L", "N", "C", "run_id"):
        require(type(metadata[key]) is int, f"Metadata {key} must be an integer")
    for key in ("t", "accepted_requests", "rejected_requests", "removed_edges", "E1",
                "max_drop_vertices", "max_drop_t", "s1_before", "s1_after"):
        require(type(summary[key]) is int, f"Summary {key} must be an integer")
    L, n, c = int(metadata["L"]), int(metadata["N"]), int(metadata["C"])
    require(L >= 2 and n == L * L, "Not an L x L lattice")
    budget = str(metadata["budget"])
    require(budget in ("1", "2", "N") and c == (n if budget == "N" else int(budget)), "Budget identity mismatch")
    require(metadata["engine"] in ("original", "exact-local") and not
            (metadata["engine"] == "exact-local" and budget == "N"), "Unsupported request engine")
    require(isinstance(metadata["implementation_sha256"], str) and
            len(metadata["implementation_sha256"]) == 64, "Missing implementation hash")
    for key in ("seed", "pair_seed", "path_seed", "wait_seed"):
        signed_seed(metadata[key], key)
    p_stop = float(metadata["p_stop"])
    require(math.isfinite(p_stop) and 0 < p_stop <= 1, "Invalid p_stop")
    E1 = 2 * L * (L - 1)
    require(int(summary["E1"]) == E1, "Initial edge count mismatch")
    require(isinstance(summary["completed"], bool), "completed must be Boolean")
    marker = (attempt / ".complete").is_file()
    require(marker == summary["completed"], "Completion marker/summary disagree")
    if require_complete:
        require(marker, "Attempt is incomplete")
    data = read_trajectory(attempt / "trajectory.csv.gz")
    require(len(data) > 0, "Empty trajectory")
    integer_columns = ("t", "accepted_requests", "removed_edges", "s1")
    for column in integer_columns:
        require(not data[column].isna().any(), f"Missing trajectory {column}")
    require(np.array_equal(data.accepted_requests.to_numpy(), np.arange(len(data))),
            "Trajectory does not contain every accepted endpoint exactly once")
    require(int(data.t.iloc[0]) == 0 and int(data.removed_edges.iloc[0]) == 0 and int(data.s1.iloc[0]) == n,
            "Invalid initial state")
    require(data.t.diff().iloc[1:].gt(0).all() and data.removed_edges.diff().iloc[1:].gt(0).all(),
            "Request time and removed count must strictly increase at each endpoint")
    require((data.t - data.accepted_requests).diff().iloc[1:].ge(0).all(), "Rejected request count decreased")
    require(data.t.ge(data.accepted_requests).all() and data.removed_edges.between(0, E1).all(), "Invalid counters")
    require(data.s1.between(1, n).all() and data.s1.diff().iloc[1:].le(0).all(), "Impossible largest component")
    for actual, expected, name in ((data.p, data.removed_edges / E1, "p"), (data.P, data.s1 / n, "P")):
        require(np.isfinite(actual).all() and np.allclose(actual, expected, rtol=0, atol=2e-14), f"Trajectory {name} mismatch")
    require(data.S.isna().eq(~data.S_defined).all(), "Undefined S must be blank, and only undefined S may be blank")
    require(data.S_defined.eq(data.s1.ne(n)).all(), "S is undefined exactly when there is one component")
    defined = data.S_defined
    require(np.isfinite(data.loc[defined, "S"]).all() and data.loc[defined, "S"].ge(1).all(), "Invalid defined S")
    require(data.loc[defined, "S"].le(data.loc[defined, "s1"] + 1e-10).all(), "S exceeds maximum component size")
    accepted = len(data) - 1
    t = int(summary["t"])
    require(t >= int(data.t.iloc[-1]) and int(summary["accepted_requests"]) == accepted
            and int(summary["rejected_requests"]) == t - accepted, "Summary request counters mismatch")
    removed = int(data.removed_edges.iloc[-1])
    require(int(summary["removed_edges"]) == removed, "Summary removed count mismatch")
    for key, expected in (("final_p", removed / E1), ("P", float(data.P.iloc[-1])),
                          ("S", float(data.S.iloc[-1]) if data.S_defined.iloc[-1] else None)):
        near(summary[key], expected, f"Summary {key}")
    require(summary["full_deletion_observed"] is (removed == E1), "Full deletion flag mismatch")
    if marker:
        require(removed / E1 >= p_stop and summary["termination_reason"] in ("P_STOP", "ALL_EDGES_REMOVED"),
                "Completed attempt did not reach the requested threshold")
        if accepted:
            require(int(data.removed_edges.iloc[-2]) / E1 < p_stop, "Run continued past first p_stop crossing")
    else:
        require(summary["termination_reason"] not in ("P_STOP", "ALL_EDGES_REMOVED"), "Successful reason without completion")
        require(removed / E1 < p_stop, "Incomplete stopping reason despite threshold already reached")
    if budget != "N":
        require(data.removed_edges.diff().iloc[1:].le(c).all(), "Finite-budget increment too large")
    if budget == "1":
        require(data.removed_edges.diff().iloc[1:].eq(1).all(), "C=1 must delete one edge per accepted request")
    maximum = 0
    if accepted:
        losses = -np.diff(data.s1.to_numpy(np.int64))
        index = int(np.argmax(losses)) + 1
        maximum = int(losses[index - 1])
        require(int(summary["max_drop_vertices"]) == maximum and int(summary["max_drop_t"]) == int(data.t.iloc[index]),
                "Maximum request drop or earliest-tie time differs from raw endpoints")
        for key, expected in (("max_delta_P", maximum / n), ("p_before", float(data.p.iloc[index - 1])),
                              ("p_after", float(data.p.iloc[index])), ("s1_before", int(data.s1.iloc[index - 1])),
                              ("s1_after", int(data.s1.iloc[index])),
                              ("S_before", float(data.S.iloc[index - 1]) if data.S_defined.iloc[index - 1] else None),
                              ("S_after", float(data.S.iloc[index]) if data.S_defined.iloc[index] else None)):
            near(summary[key], expected, f"Maximum event {key}")
    else:
        require(int(summary["max_drop_vertices"]) == 0, "No accepted request but nonzero maximum")
    for name in ("simulation_seconds", "analysis_seconds", "wall_seconds", "peak_heap_bytes"):
        require(math.isfinite(float(summary[name])) and float(summary[name]) >= 0, f"Invalid {name}")
    require(summary["cpu_seconds"] is None or math.isfinite(float(summary["cpu_seconds"]))
            and float(summary["cpu_seconds"]) >= 0, "Invalid cpu_seconds")
    trace = validate_trace(attempt, metadata, data, deep)
    peak = int(data.S.idxmax()) if defined.any() else None
    return {"passed": True, "attempt": str(attempt.relative_to(ROOT)), "completed": marker,
            "L": L, "budget": budget, "run_id": int(metadata["run_id"]), "seed": metadata["seed"],
            "engine": metadata["engine"], "p_stop": p_stop,
            "implementation_sha256": metadata["implementation_sha256"],
            "t": t, "accepted_requests": accepted, "removed_edges": removed,
            "final_p": removed / E1, "max_drop_vertices": maximum,
            "S_peak_p": float(data.p.iloc[peak]) if peak is not None else None,
            "S_peak_at_final_endpoint": peak == len(data) - 1 if peak is not None else None,
            "S_final_over_peak": float(data.S.iloc[-1] / data.S.iloc[peak]) if peak is not None and data.S_defined.iloc[-1] else None,
            "deep": bool(deep), **trace,
            "input_sha256": {name: digest(attempt / name) for name in
                ("metadata.json", "summary.json", "trajectory.csv.gz", "removals.csv.gz")}}


def validate_campaign(root, L, budgets, runs, deep=False):
    root = inside(root)
    manifest_path = root / "campaign.json"
    is_pilot = root.name == "pilot" and (root.parent / "campaign.json").is_file()
    if is_pilot:
        manifest_path = root.parent / "campaign.json"
    manifest = load_json(manifest_path) if manifest_path.is_file() else None
    if manifest is not None:
        require(manifest.get("schema") == SCHEMA, "Unsupported campaign schema")
        signed_seed(manifest["base_seed"], "Campaign base_seed")
    reports, seeds, engines, hashes, stops = [], set(), set(), set(), set()
    for budget in budgets:
        for attempt in select_runs(root, L, budget, runs):
            report = verify_attempt(attempt, deep=deep, require_complete=True)
            if manifest is not None:
                require(float(report["p_stop"]) == float(manifest["p_stop"]), "Run p_stop differs from campaign manifest")
                if manifest.get("implementation_sha256"):
                    require(report["implementation_sha256"] == manifest["implementation_sha256"],
                            "Run implementation differs from campaign manifest")
                budget_index = {"1": 0, "2": 1, "N": 2}[str(budget)]
                expected_seed = (int(manifest["base_seed"]) + L * 1_000_000
                                 + budget_index * 10_000 + report["run_id"]
                                 + (1_000_000_000_000 if is_pilot else 0))
                require(report["seed"] == str(expected_seed), "Run seed differs from campaign condition/run key")
                override = manifest.get("engine_override", "auto")
                if override != "auto":
                    require(report["engine"] == override, "Run engine differs from campaign override")
            require(report["seed"] not in seeds, "Duplicate run seed across selected conditions")
            seeds.add(report["seed"])
            hashes.add(report["implementation_sha256"])
            stops.add(report["p_stop"])
            engines.add((report["budget"], report["engine"]))
            reports.append(report)
    require(len(hashes) == 1 and len(stops) == 1, "Mixed implementation hashes or stop thresholds")
    for budget in budgets:
        require(len({engine for b, engine in engines if b == str(budget)}) == 1, "Mixed engines within one condition")
    return {"passed": True, "root": str(root.relative_to(ROOT)), "L": L,
            "budgets": list(budgets), "requested_runs_per_condition": runs,
            "completed_runs": len(reports), "deep": bool(deep), "runs": reports,
            "campaign_manifest_sha256": digest(manifest_path) if manifest is not None else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--attempt", type=Path)
    mode.add_argument("--root", type=Path)
    parser.add_argument("--L", type=int)
    parser.add_argument("--budgets", nargs="+", choices=("1", "2", "N"), default=["1", "2", "N"])
    parser.add_argument("--runs", type=int)
    parser.add_argument("--deep", action="store_true")
    parser.add_argument("--require-complete", action="store_true")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.attempt:
            report = verify_attempt(args.attempt, args.deep, args.require_complete)
        else:
            require(args.L is not None and args.runs is not None, "Campaign mode requires --L and --runs")
            require(len(set(args.budgets)) == len(args.budgets), "Duplicate budgets")
            report = validate_campaign(args.root, args.L, args.budgets, args.runs, args.deep)
        write_report(args.report, report)
        print(json.dumps({"passed": True, "report": str(args.report),
                          "completed_runs": report.get("completed_runs"), "completed": report.get("completed")}))
    except (ValueError, OSError, EOFError, UnicodeError, KeyError, TypeError, OverflowError, pd.errors.ParserError) as error:
        report = {"passed": False, "error": str(error)}
        if not inside(args.report).exists():
            write_report(args.report, report)
        print(json.dumps(report), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
