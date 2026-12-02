"""Task 7 experiment script (Tabu Search side).

Usage:
  python run_experiments.py test                 # short smoke test + delta verification
  python run_experiments.py bench                # 4 benchmark (+ MediDrone), 10 seed
  python run_experiments.py bench --only A-n32-k5
  python run_experiments.py tenure --only A-n45-k6
  python run_experiments.py cand --only A-n45-k6     # candidate list size study
  python run_experiments.py cw                   # Clarke-Wright baseline on all instances (deterministic)

Outputs (results/ folder):
  runs.csv            every run: instance, seed, cost, gap, time, iterations, s/iter, feasible
  histories/*.csv     convergence data of every run (seconds, best_cost)
  best_routes_<instance>.csv   best Tabu Search solution over all seeds (route_id, clinic_sequence, total_demand)
  tenure_study.csv    tenure parameter study
  cand_study.csv      candidate list (neighbor_k) study: gap and iteration count
  cw_runs.csv         Clarke-Wright baseline: cost, routes, K check, runtime, gap (single deterministic run)

SAME time budget as the GA: 30 s for n <= 50, 60 s for larger instances.
Every run is verified independently with check_solution. Seeds 1..10 are fixed and recorded.
"""
import csv
import glob
import os
import statistics
import sys
import time

from cvrplib_parser import check_solution, gap_percent
from tabu_search import tabu_search_k_safe, greedy_initial
from benchmark_instances import (BENCHMARKS, load_instance, exact_optimum, DATA_DIR,
                                 RESULTS_DIR)

SEEDS = list(range(1, 11))
OUT = RESULTS_DIR
TS_PARAMS = {"tenure": (10, 25), "neighbor_k": 20}


def run_all(mode, only=None):
    def initial(inst):
        """Starting solution: medidrone_and_clarke_wright/clarke_wright_savings.py
        clarke_wright(distance_matrix, demands, capacity). That function
        returns routes as [0, ..., 0]; Tabu Search wants customer lists without the depot."""
        try:
            sys.path.append(os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "medidrone_and_clarke_wright"))
            from clarke_wright_savings import clarke_wright
        except ImportError:
            print("WARNING: clarke_wright_savings not found, using the greedy start")
            return greedy_initial(inst)
        routes = clarke_wright(inst["dist"], inst["demand"], inst["capacity"])
        return [r[1:-1] for r in routes]

    def verify(inst, routes, cost):
        try:
            check_solution(inst, routes, claimed_cost=cost)
            return True
        except AssertionError as e:
            print(f"  WARNING: invalid solution: {e}", flush=True)
            return False

    def budget(inst):
        return 30.0 if inst["n"] <= 50 else 60.0

    def append_rows(path, header, rows):
        new = not os.path.exists(path)
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(header)
            w.writerows(rows)

    def summarize(name, costs, bks):
        if not costs:
            print(f"{name}: no valid solution")
            return
        best, mean = min(costs), statistics.mean(costs)
        std = statistics.stdev(costs) if len(costs) > 1 else 0.0
        line = f"{name}: best={best:.2f} mean={mean:.1f} std={std:.1f}"
        if bks:
            line += f" | gap best={gap_percent(best, bks):.2f}% mean={gap_percent(mean, bks):.2f}%"
        print(line, flush=True)

    os.makedirs(f"{OUT}/histories", exist_ok=True)

    # ---------- Clarke-Wright baseline: one deterministic run per instance ----------
    if mode == "cw":
        # Reference value: BKS for the benchmarks, exact optimum for the tiny instances.
        targets = [(name, path, bks) for name, (path, bks) in BENCHMARKS.items()]
        for path in sorted(glob.glob(os.path.join(DATA_DIR, "tiny", "*.json"))):
            targets.append((os.path.basename(path)[:-5], path, "exact"))
        rows = []
        for name, path, ref in targets:
            if not os.path.exists(path):
                print(f"[skipped] {path} not found")
                continue
            inst = load_instance(path)
            if ref == "exact":
                ref = exact_optimum(inst)[0]
            initial(inst)                                         # warm-up (imports the module)
            t0 = time.perf_counter()
            for _ in range(5):                                    # mean of 5 identical runs
                routes = initial(inst)
            runtime = (time.perf_counter() - t0) / 5
            # capacity and "every customer once" are checked without the K limit; K is reported separately
            cost = check_solution(dict(inst, K=None), routes)
            within_k = inst["K"] is None or len(routes) <= inst["K"]
            gap = round(gap_percent(cost, ref), 3) if ref else ""
            rows.append([name, inst["n"], inst["K"], round(cost, 2), len(routes), within_k,
                         round(runtime, 6), ref if ref else "", gap])
            flag = "" if within_k else "  <-- uses more routes than K"
            print(f"{name:16s} cost={cost:.2f} routes={len(routes)} (K={inst['K']}) "
                  f"time={runtime*1000:.1f} ms gap={gap}{flag}", flush=True)
        with open(f"{OUT}/cw_runs.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["instance", "n", "K", "cost", "routes", "within_K", "runtime_s",
                        "reference", "gap_pct"])
            w.writerows(rows)
        print(f"saved to {OUT}/cw_runs.csv")
        return

    # ---------- smoke test: short run + frequent delta verification ----------
    if mode == "test":
        for name, (path, bks) in BENCHMARKS.items():
            if not os.path.exists(path):
                print(f"[skipped] {path} not found")
                continue
            inst = load_instance(path)
            start = initial(inst)
            stats = {}
            routes, cost, _ = tabu_search_k_safe(inst, start, time_limit=5, seed=1,
                                          verify_every=50, stats=stats, **TS_PARAMS)
            ok = verify(inst, routes, cost)
            print(f"{name}: {'OK' if ok else 'INVALID'} cost={cost} iters={stats['iters']} "
                  f"(delta verification passed)")
        return

    # ---------- tenure parameter study ----------
    if mode == "tenure":
        tenures = [(1, 5), (5, 15), (10, 25), (20, 40), (40, 80)]
        for name, (path, bks) in BENCHMARKS.items():
            if (only and name != only) or not os.path.exists(path) or not bks:
                continue
            inst = load_instance(path)
            for ten in tenures:
                rows = []
                for s in SEEDS:
                    routes, cost, _ = tabu_search_k_safe(inst, initial(inst), time_limit=10,
                                                         tenure=ten, seed=s,
                                                         neighbor_k=TS_PARAMS["neighbor_k"])
                    ok = verify(inst, routes, cost)
                    rows.append([name, f"{ten[0]}-{ten[1]}", s, cost,
                                 round(gap_percent(cost, bks), 3), ok])
                append_rows(f"{OUT}/tenure_study.csv",
                            ["instance", "tenure", "seed", "cost", "gap_pct", "feasible"], rows)
                good = [r[4] for r in rows if r[5]]           # invalid solutions are not counted
                print(f"{name} tenure={ten}: mean gap="
                      f"{statistics.mean(good) if good else float('nan'):.2f}% "
                      f"({len(good)}/{len(rows)} valid runs)", flush=True)
        return

    # ---------- candidate list study: quality vs speed ----------
    if mode == "cand":
        for name, (path, bks) in BENCHMARKS.items():
            if (only and name != only) or not os.path.exists(path) or not bks:
                continue
            inst = load_instance(path)
            for k in (None, 5, 10, 20):
                rows = []
                for s in SEEDS:
                    stats = {}
                    routes, cost, _ = tabu_search_k_safe(inst, initial(inst), time_limit=10,
                                                         tenure=TS_PARAMS["tenure"], seed=s,
                                                         neighbor_k=k, stats=stats)
                    ok = verify(inst, routes, cost)
                    rows.append([name, "full" if k is None else k, s, cost,
                                 round(gap_percent(cost, bks), 3), stats["iters"], ok])
                append_rows(f"{OUT}/cand_study.csv",
                            ["instance", "k", "seed", "cost", "gap_pct", "iters", "feasible"], rows)
                good = [r for r in rows if r[6]]               # invalid solutions are not counted
                print(f"{name} k={k}: mean gap="
                      f"{statistics.mean(r[4] for r in good) if good else float('nan'):.2f}% "
                      f"mean iters={statistics.mean(r[5] for r in rows):.0f} "
                      f"({len(good)}/{len(rows)} valid runs)", flush=True)
        return

    # ---------- main experiment: 10 seeds, equal budget ----------
    for name, (path, bks) in BENCHMARKS.items():
        if (only and name != only) or not os.path.exists(path):
            continue
        inst = load_instance(path)
        T = budget(inst)
        costs, rows = [], []
        best_run = None                                          # (cost, routes, seed)
        for s in SEEDS:
            stats = {}
            routes, cost, hist = tabu_search_k_safe(inst, initial(inst), time_limit=T,
                                                    seed=s, stats=stats, **TS_PARAMS)
            ok = verify(inst, routes, cost)                      # independent verification
            if ok:
                costs.append(cost)
                if best_run is None or cost < best_run[0]:
                    best_run = (cost, routes, s)
            gap = round(gap_percent(cost, bks), 3) if bks else ""
            rows.append([name, inst["n"], s, T, cost, gap, len(routes),
                         round(stats["elapsed"], 2), stats["iters"],
                         stats["elapsed"] / stats["iters"], ok])
            with open(f"{OUT}/histories/{name}_ts_s{s}.csv", "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["seconds", "best_cost"])
                w.writerows(hist)
            print(f"  {name} seed={s}: cost={cost} gap={gap}", flush=True)
        append_rows(f"{OUT}/runs.csv",
                    ["instance", "n", "seed", "budget_s", "cost", "gap_pct", "routes",
                     "elapsed_s", "iters", "sec_per_iter", "feasible"], rows)
        summarize(name, costs, bks)
        if best_run is not None:
            # Best solution over all seeds, same format as the Clarke-Wright routes.csv,
            # so it can be plotted (e.g. with visualize_routes.py) and analysed.
            best_cost, best_routes, best_seed = best_run
            with open(f"{OUT}/best_routes_{name}.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["route_id", "clinic_sequence", "total_demand"])
                for rid, r in enumerate(best_routes, start=1):
                    w.writerow([rid, "-".join(map(str, [0] + list(r) + [0])),
                                sum(inst["demand"][c] for c in r)])
            print(f"  best solution (seed {best_seed}, cost {best_cost:.2f}) saved to "
                  f"{OUT}/best_routes_{name}.csv", flush=True)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "test"
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    run_all(mode, only)
