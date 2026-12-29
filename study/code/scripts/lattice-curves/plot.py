"""Plot complete request states and exact fixed-n common-p means.

All statistics use the full saved endpoints. Display-only min/max thinning keeps
the requested observable's extrema and the actual maximum-drop endpoints; it
never supplies a maximum-drop estimate. Full common-p statistics are exported.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

from verify import ROOT, inside, read_trajectory, require, select_runs, validate_campaign, write_report


STATE_RULE = ("last completed request: Y_r(p)=Y_r,j for j=max{j:p_r,j<=p}; "
              "searchsorted(side='right')-1; no physical within-path states; "
              "fixed requested run count and no extrapolation")


def hold_values(removed, values, common_k):
    removed, values, common_k = np.asarray(removed), np.asarray(values), np.asarray(common_k)
    require(len(removed) == len(values) and len(removed) > 0, "Empty or mismatched curve")
    require(np.all(np.diff(removed) > 0), "Endpoint counts must strictly increase")
    require(np.all((common_k >= removed[0]) & (common_k <= removed[-1])), "Common grid would extrapolate")
    return values[np.searchsorted(removed, common_k, side="right") - 1]


def aggregate_curves(curves, p_stop, E1):
    """Aggregate on the union of exact integer endpoint knots, through floor(p_stop E1)."""
    require(bool(curves), "No curves")
    stop_k = math.floor(p_stop * E1 + 1e-10)
    require(stop_k <= min(int(data.removed_edges.iloc[-1]) for data in curves), "Incomplete common coverage")
    knots = np.unique(np.concatenate([np.array([0, stop_k], dtype=np.int64)] +
        [data.removed_edges.to_numpy(np.int64)[data.removed_edges.to_numpy(np.int64) <= stop_k]
         for data in curves]))
    result = {"k": knots, "p": knots / E1, "n": np.full(len(knots), len(curves), dtype=np.int64)}
    for observable in ("P", "S"):
        samples = np.stack([hold_values(data.removed_edges.to_numpy(np.int64),
                            data[observable].to_numpy(float), knots) for data in curves])
        counts = np.isfinite(samples).sum(axis=0)
        full = counts == len(curves)
        mean, sd, sem = (np.full(len(knots), np.nan) for _ in range(3))
        mean[full] = samples[:, full].mean(axis=0)
        if len(curves) > 1:
            sd[full] = samples[:, full].std(axis=0, ddof=1)
            sem[full] = sd[full] / math.sqrt(len(curves))
        result.update({f"{observable}_mean": mean, f"{observable}_sd": sd,
                       f"{observable}_sem": sem, f"n_{observable}": counts})
    return result


def display_indices(values, maximum=10000, mandatory=()):
    """Keep local extrema in equal-index bins, plus explicit event endpoints."""
    values = np.asarray(values, dtype=float)
    length = len(values)
    if length <= maximum:
        return np.arange(length)
    indices = {0, length - 1, *(int(i) for i in mandatory if 0 <= int(i) < length)}
    bins = max(1, (maximum - len(indices)) // 4)
    for lo, hi in zip(np.linspace(0, length, bins + 1, dtype=int)[:-1],
                      np.linspace(0, length, bins + 1, dtype=int)[1:]):
        indices.update((lo, hi - 1))
        section = values[lo:hi]
        if np.isfinite(section).any():
            indices.update((lo + int(np.nanargmin(section)), lo + int(np.nanargmax(section))))
    return np.array(sorted(indices), dtype=np.int64)


def _write_mean(path, mean):
    names = list(mean)
    with gzip.open(path, "xt", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(names)
        for row in zip(*(mean[name] for name in names)):
            writer.writerow(["" if isinstance(value, (float, np.floating)) and not math.isfinite(value) else value for value in row])


def make_plots(root, L, budgets, runs, output, max_display_points=10000):
    report = validate_campaign(root, L, budgets, runs, deep=False)
    output = inside(output)
    require(not output.exists(), f"Output already exists: {output}")
    output.mkdir(parents=True, exist_ok=False)
    cache = ROOT / "tmp/lattice-curves-matplotlib-cache"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 12, "axes.labelsize": 14, "axes.titlesize": 14,
        "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": "white",
        "savefig.dpi": 300, "svg.fonttype": "path", "pdf.fonttype": 42,
        "path.simplify": False})
    provenance = {"schema": "lattice-curves-plots-v1", "state_rule": STATE_RULE,
        "mean_estimator": "Arithmetic mean of all requested complete runs at common p; no interpolation",
        "S_undefined_rule": "S blank for one component; mean/SD/SEM blank unless n_S equals requested n",
        "uncertainty": "sample SD uses ddof=1; SEM=SD/sqrt(n); SEM is not a 95% interval; blank for n=1",
        "display_rule": "At most approximately max_display_points per curve; retain per-bin minima/maxima, first/last points, and raw maximum-drop endpoints; all CSV statistics use full endpoints",
        "max_display_points": max_display_points, "verification": report,
        "warnings": [], "conditions": []}
    E1 = 2 * L * (L - 1)
    for budget in budgets:
        attempts = select_runs(root, L, budget, runs)
        summaries = [json.loads((path / "summary.json").read_text(encoding="utf-8-sig")) for path in attempts]
        curves = [read_trajectory(path / "trajectory.csv.gz") for path in attempts]
        p_stop = float(summaries[0]["p_stop"])
        common = aggregate_curves(curves, p_stop, E1)
        directory = output / f"C={budget}"
        directory.mkdir()
        _write_mean(directory / f"mean_{runs}_runs.csv.gz", common)
        condition = {"L": L, "N": L * L, "C": budget, "runs": runs,
            "p_stop": p_stop, "common_final_p": float(common["p"][-1]),
            "common_grid_points": len(common["k"]), "files": [], "display_points": {}}
        clipped = [item["run_id"] for item in report["runs"]
                   if item["budget"] == str(budget) and item["S_peak_at_final_endpoint"]]
        condition["S_peak_at_final_endpoint_run_ids"] = clipped
        if clipped:
            provenance["warnings"].append(f"C={budget}: S peaks at the final endpoint in runs {clipped}; the observation window may clip the peak or its tail")
        for observable in ("P", "S"):
            kept = []
            for data in curves:
                losses = -np.diff(data.s1.to_numpy(np.int64))
                event = int(np.argmax(losses)) + 1 if len(losses) else 0
                kept.append(display_indices(data[observable].to_numpy(float), max_display_points,
                                            (event - 1, event)))
            mean_kept = display_indices(common[f"{observable}_mean"], max_display_points)
            condition["display_points"][observable] = {"individuals": [len(i) for i in kept], "mean": len(mean_kept)}
            for style in ("individuals", "mean", "overlay"):
                fig, ax = plt.subplots(figsize=(9.2, 5.5), constrained_layout=True)
                colors = plt.get_cmap("tab20")
                if style in ("individuals", "overlay"):
                    for run, (data, indices) in enumerate(zip(curves, kept)):
                        ax.step(data.p.to_numpy()[indices], data[observable].to_numpy()[indices], where="post",
                            color=colors((2 * run) % 20 + (run // 10) % 2), lw=1.1 if style == "individuals" else .9,
                            alpha=.82 if style == "individuals" else .42, zorder=2,
                            label=f"run {run}" if style == "individuals" else None)
                if style in ("mean", "overlay"):
                    x = common["p"][mean_kept]
                    values = common[f"{observable}_mean"][mean_kept]
                    ax.step(x, values, where="post", lw=2.3, color="#172D41", label=f"Mean, n={runs}", zorder=4)
                    if runs > 1:
                        sem = common[f"{observable}_sem"][mean_kept]
                        ax.fill_between(x, values - sem, values + sem, step="post", color="#377EB8",
                                        alpha=.16, label="Mean ± SEM", zorder=1)
                ax.set(xlabel="Removed-edge fraction p", ylabel=observable, xlim=(0, p_stop),
                       title=f"Open square lattice, L={L}, C={budget} — {style}, n={runs}")
                if observable == "P":
                    ax.set_ylim(0, 1.02)
                else:
                    ax.set_ylim(bottom=0)
                ax.grid(alpha=.25, linestyle=":")
                ax.legend(frameon=False, fontsize=8 if style == "individuals" else 10,
                          ncol=min(5, runs) if style == "individuals" else 1)
                caption = "Whole-request endpoints; held state between endpoints. Display thinning only; exact data retained."
                if observable == "S" and clipped:
                    caption += f"\nS peak at final endpoint in {len(clipped)}/{runs} runs; observation window may clip the peak or tail."
                fig.supxlabel(caption, fontsize=8)
                stem = f"{observable}_{style}_{runs}_runs"
                for extension in ("png", "svg", "pdf"):
                    path = directory / f"{stem}.{extension}"
                    fig.savefig(path)
                    condition["files"].append(str(path.relative_to(output)))
                plt.close(fig)
        provenance["conditions"].append(condition)
    write_report(output / "provenance.json", provenance)
    return provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--L", type=int, required=True)
    parser.add_argument("--budgets", nargs="+", choices=("1", "2", "N"), default=["1", "2", "N"])
    parser.add_argument("--runs", type=int, choices=(1, 2, 10, 20), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-display-points", type=int, default=10000)
    args = parser.parse_args()
    try:
        require(args.max_display_points >= 32, "Display budget must be at least 32")
        require(len(set(args.budgets)) == len(args.budgets), "Duplicate budgets")
        provenance = make_plots(args.root, args.L, args.budgets, args.runs, args.output, args.max_display_points)
        print(json.dumps({"passed": True, "output": str(args.output),
                          "conditions": len(provenance["conditions"]), "runs": args.runs,
                          "warnings": provenance["warnings"]}))
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(json.dumps({"passed": False, "error": str(error)}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
