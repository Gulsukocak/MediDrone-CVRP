import csv
import glob
import math
import os
import statistics
import sys
from collections import defaultdict

from benchmark_instances import RESULTS_DIR, PLOTS_DIR

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = RESULTS_DIR


def main(cmd, arg=None):
    os.makedirs(PLOTS_DIR, exist_ok=True)
    def read(path):
        with open(path) as f:
            return list(csv.DictReader(f))

    def summary():
        rows = [r for r in read(f"{OUT}/runs.csv") if r.get("feasible", "True") == "True"]
        by = defaultdict(list)
        for r in rows:
            by[r["instance"]].append(r)
        print("instance,n,best,mean,std,gap_best%,gap_mean%,mean_time_s")
        for name, rs in by.items():
            costs = [float(r["cost"]) for r in rs]
            best, mean = min(costs), statistics.mean(costs)
            std = statistics.stdev(costs) if len(costs) > 1 else 0.0
            gaps = [float(r["gap_pct"]) for r in rs if r["gap_pct"] != ""]
            gb = f"{min(gaps):.2f}" if gaps else "-"
            gm = f"{statistics.mean(gaps):.2f}" if gaps else "-"
            t = statistics.mean(float(r["elapsed_s"]) for r in rs)
            print(f"{name},{rs[0]['n']},{best:.2f},{mean:.1f},{std:.1f},{gb},{gm},{t:.1f}")

    def convergence(name):
        # Tabu Search files: histories/<name>_ts_s<seed>.csv (written by run_experiments.py).
        # GA files (optional, from the GA part, same columns "seconds,best_cost"):
        # histories/<name>_ga_s<seed>.csv  -> drawn in a second colour on the same plot.
        plt.figure(figsize=(6, 4))
        for tag, color, label in (("ts", "tab:blue", "Tabu Search"),
                                  ("ga", "tab:orange", "GA")):
            files = sorted(glob.glob(f"{OUT}/histories/{name}_{tag}_s*.csv"))
            if not files:
                print(f"note: no {label} history files found for {name}")
            for i, path in enumerate(files):
                h = read(path)
                xs = [float(r["seconds"]) for r in h]
                ys = [float(r["best_cost"]) for r in h]
                plt.step(xs, ys, where="post", alpha=0.5, color=color,
                         label=label if i == 0 else None)
        plt.legend()
        plt.xlabel("time (s)")
        plt.ylabel("best cost")
        plt.title(f"Convergence - {name} (one line per seed)")
        plt.tight_layout()
        plt.savefig(f"{PLOTS_DIR}/convergence_{name}.png", dpi=150)
        print(f"written: {PLOTS_DIR}/convergence_{name}.png")

    def study(fname, xcol, xlabel):
        # only valid (capacity and K respected) runs are used
        rows = [r for r in read(f"{OUT}/{fname}.csv") if r.get("feasible", "True") == "True"]
        by = defaultdict(lambda: defaultdict(list))
        for r in rows:
            by[r["instance"]][r[xcol]].append(float(r["gap_pct"]))
        plt.figure(figsize=(6, 4))
        for name, d in by.items():
            labels = list(d)
            plt.errorbar(range(len(labels)), [statistics.mean(d[k]) for k in labels],
                         yerr=[statistics.stdev(d[k]) if len(d[k]) > 1 else 0 for k in labels],
                         marker="o", capsize=3, label=name)
            plt.xticks(range(len(labels)), labels)
        plt.xlabel(xlabel)
        plt.ylabel("mean gap to BKS (%)")
        plt.legend()
        plt.tight_layout()
        plt.savefig(f"{PLOTS_DIR}/{fname}.png", dpi=150)
        print(f"written: {PLOTS_DIR}/{fname}.png")

    def wilcoxon():
        """GA vs TS: Wilcoxon signed-rank test paired by seed on the same instance.
        results/ga_runs.csv: instance,seed,cost (produced by the GA part)."""
        from scipy.stats import wilcoxon as wtest
        ts = {(r["instance"], r["seed"]): float(r["cost"]) for r in read(f"{OUT}/runs.csv")}
        ga = {(r["instance"], r["seed"]): float(r["cost"]) for r in read(f"{OUT}/ga_runs.csv")}
        for name in sorted({k[0] for k in ts} & {k[0] for k in ga}):
            seeds = sorted(s for (i, s) in ts if i == name and (i, s) in ga)
            x = [ts[(name, s)] for s in seeds]
            y = [ga[(name, s)] for s in seeds]
            if all(a == b for a, b in zip(x, y)):
                print(f"{name}: all differences are 0, test not applicable")
                continue
            stat, p = wtest(x, y)
            print(f"{name}: TS mean={statistics.mean(x):.1f} GA mean={statistics.mean(y):.1f} "
                  f"W={stat:.1f} p={p:.4f} ({'significant' if p < 0.05 else 'not significant'}, alpha=0.05)")

    def loglog():
        rows = read(f"{OUT}/runs.csv")
        by = defaultdict(list)
        for r in rows:
            by[int(r["n"])].append(float(r["sec_per_iter"]))
        ns = sorted(by)
        ts = [statistics.mean(by[n]) for n in ns]
        lx, ly = [math.log(n) for n in ns], [math.log(t) for t in ts]
        mx, my = statistics.mean(lx), statistics.mean(ly)
        slope = (sum((a - mx) * (b - my) for a, b in zip(lx, ly))
                 / sum((a - mx) ** 2 for a in lx))
        print(f"log-log slope = {slope:.2f}  (theory: neighbourhood ~ O(n^2) -> ~2)")
        plt.figure(figsize=(5, 4))
        plt.loglog(ns, ts, "o-")
        plt.xlabel("n")
        plt.ylabel("seconds / iteration")
        plt.title(f"Tabu iteration cost, slope={slope:.2f}")
        plt.tight_layout()
        plt.savefig(f"{PLOTS_DIR}/loglog.png", dpi=150)
        print(f"written: {PLOTS_DIR}/loglog.png")

    {"summary": summary,
     "tenure": lambda: study("tenure_study", "tenure", "tabu tenure range"),
     "cand": lambda: study("cand_study", "k", "candidate list size k"),
     "wilcoxon": wilcoxon,
     "loglog": loglog}.get(cmd, lambda: convergence(arg))()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
