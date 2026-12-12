from __future__ import annotations

import csv
import json
import os
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parent
EXTRA_SEARCH_DIRS = [
    REPO_ROOT,
    REPO_ROOT / "benchmark_and_tabu_search",
    REPO_ROOT / "theory_and_genetic_algorithm",
    REPO_ROOT / "theory_and_genetic_algorithm" / "theory_and_genetic_algorithm",
    REPO_ROOT / "medidrone_and_clarke_wright",
]
for p in EXTRA_SEARCH_DIRS:
    if p.exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))

from benchmark_instances import (  # type: ignore
    BENCHMARKS,
    DATA_DIR,
    RESULTS_DIR,
    exact_optimum,
    load_instance,
    make_tiny,
)
from cvrplib_parser import check_solution, gap_percent  # type: ignore

try:
    from theory_and_genetic_algorithm.genetic_algorithm_split_dp import (  # type: ignore
        GAResult,
        run_genetic_algorithm,
    )
except ImportError:
    from genetic_algorithm_split_dp import (  # type: ignore
        GAResult,
        run_genetic_algorithm,
    )


SEEDS: List[int] = list(range(1, 11))
TINY_SIZES: Tuple[int, ...] = (7, 8, 9)


def budget_for_n(n: int) -> float:
    """Match Tabu Search time budgets: 30s for n <= 50, 60s for larger instances."""
    return 30.0 if n <= 50 else 60.0


def strip_depots(routes: Sequence[Sequence[int]]) -> List[List[int]]:
    """Convert routes like [0, 3, 5, 0] into customer-only lists [3, 5] for check_solution."""
    cleaned: List[List[int]] = []
    for r in routes:
        seq = list(r)
        if len(seq) >= 2 and seq[0] == 0 and seq[-1] == 0:
            seq = seq[1:-1]
        if seq:
            cleaned.append(seq)
    return cleaned


def run_ga_on_instance(
    inst: Dict[str, Any],
    seed: int,
    time_budget_s: float,
    max_vehicles: Optional[int] = None,
) -> Tuple[GAResult, List[List[int]], bool, float]:
    res: GAResult = run_genetic_algorithm(
        num_customers=int(inst["n"]),
        demands=inst["demand"],
        capacity=int(inst["capacity"]),
        dist=inst["dist"],
        max_vehicles=max_vehicles,
        time_budget_s=time_budget_s,
        seed=seed,
    )
    cust_routes = strip_depots(res.best_routes)
    recomputed_cost = check_solution(dict(inst, K=None), cust_routes)
    feasible = True
    try:
        check_solution(inst, cust_routes, claimed_cost=recomputed_cost)
    except AssertionError:
        feasible = False
    return res, cust_routes, feasible, float(recomputed_cost)


def write_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def run_benchmarks_and_medidrone(results_dir: Path) -> None:
    summary_rows: List[Dict[str, Any]] = []
    run_rows: List[Dict[str, Any]] = []
    medidrone_rows: List[Dict[str, Any]] = []
    histories_dir = results_dir / "histories"
    histories_dir.mkdir(parents=True, exist_ok=True)

    for name, (path, bks) in BENCHMARKS.items():
        if not os.path.exists(path):
            print(f"[skipped] {path} not found")
            continue

        inst = load_instance(path)
        t_budget = budget_for_n(int(inst["n"]))
        max_k = inst.get("K")

        costs: List[float] = []
        runtimes: List[float] = []
        best_feasible_tuple: Optional[Tuple[float, List[List[int]], int]] = None

        side = inst.get("side")
        if side and side[0] == "Depot":
            side = ["Asia"] + list(side[1:])

        for s in SEEDS:
            t0 = time.perf_counter()
            res, cust_routes, feasible, true_cost = run_ga_on_instance(
                inst, seed=s, time_budget_s=t_budget, max_vehicles=max_k
            )
            elapsed = time.perf_counter() - t0
            gap = round(gap_percent(true_cost, bks), 3) if bks else ""

            costs.append(true_cost)
            runtimes.append(elapsed)
            if feasible and (best_feasible_tuple is None or true_cost < best_feasible_tuple[0]):
                best_feasible_tuple = (true_cost, cust_routes, s)

            run_rows.append(
                {
                    "instance": name,
                    "n": inst["n"],
                    "seed": s,
                    "budget_s": t_budget,
                    "cost": round(true_cost, 2),
                    "gap_pct": gap,
                    "routes": len(cust_routes),
                    "elapsed_s": round(elapsed, 2),
                    "feasible": feasible,
                }
            )

            with (histories_dir / f"{name}_ga_s{s}.csv").open("w", newline="", encoding="utf-8") as hf:
                hw = csv.writer(hf)
                hw.writerow(["seconds", "best_cost"])
                hw.writerows(res.history)

            if name == "MediDrone":
                crossings = 0
                if side:
                    for r in cust_routes:
                        full_path = [0] + list(r) + [0]
                        crossings += sum(side[a] != side[b] for a, b in zip(full_path, full_path[1:]))
                medidrone_rows.append(
                    {
                        "instance": name,
                        "seed": s,
                        "budget_s": t_budget,
                        "cost": round(true_cost, 2),
                        "routes": len(cust_routes),
                        "feasible": feasible,
                        "strait_crossings": crossings,
                        "elapsed_s": round(elapsed, 2),
                    }
                )

            print(f"  {name} seed={s}: cost={true_cost:.2f} gap={gap} feasible={feasible}", flush=True)

        best_cost = min(costs)
        mean_cost = statistics.mean(costs)
        std_cost = statistics.stdev(costs) if len(costs) > 1 else 0.0
        summary_rows.append(
            {
                "instance": name,
                "n": inst["n"],
                "n_seeds": len(SEEDS),
                "budget_s": t_budget,
                "bks": bks if bks else "",
                "best": round(best_cost, 2),
                "mean": round(mean_cost, 2),
                "std": round(std_cost, 2),
                "best_gap_pct": round(gap_percent(best_cost, bks), 3) if bks else "",
                "mean_gap_pct": round(gap_percent(mean_cost, bks), 3) if bks else "",
                "avg_elapsed_s": round(statistics.mean(runtimes), 2),
            }
        )

        if best_feasible_tuple is not None:
            b_cost, b_routes, b_seed = best_feasible_tuple
            with (results_dir / f"best_routes_ga_{name}.csv").open("w", newline="", encoding="utf-8") as rf:
                rw = csv.writer(rf)
                rw.writerow(["route_id", "clinic_sequence", "total_demand"])
                for rid, r in enumerate(b_routes, start=1):
                    rw.writerow(
                        [rid, "-".join(map(str, [0] + list(r) + [0])), sum(inst["demand"][c] for c in r)]
                    )

    write_csv(
        results_dir / "ga_benchmark_summary.csv",
        [
            "instance",
            "n",
            "n_seeds",
            "budget_s",
            "bks",
            "best",
            "mean",
            "std",
            "best_gap_pct",
            "mean_gap_pct",
            "avg_elapsed_s",
        ],
        summary_rows,
    )
    write_csv(
        results_dir / "ga_runs.csv",
        ["instance", "n", "seed", "budget_s", "cost", "gap_pct", "routes", "elapsed_s", "feasible"],
        run_rows,
    )
    if medidrone_rows:
        write_csv(
            results_dir / "ga_medidrone_runs.csv",
            ["instance", "seed", "budget_s", "cost", "routes", "feasible", "strait_crossings", "elapsed_s"],
            medidrone_rows,
        )


def run_tiny(results_dir: Path) -> None:
    tiny_dir = Path(DATA_DIR) / "tiny"
    tiny_dir.mkdir(parents=True, exist_ok=True)
    detail_rows: List[Dict[str, Any]] = []
    summary_rows: List[Dict[str, Any]] = []

    for n in TINY_SIZES:
        inst = make_tiny(n, seed=100 + n)
        opt, opt_routes = exact_optimum(inst)
        assert check_solution(inst, opt_routes, claimed_cost=opt) == opt

        json_path = tiny_dir / f"{inst['name']}.json"
        if not json_path.exists():
            json_path.write_text(json.dumps(inst), encoding="utf-8")

        t_budget = budget_for_n(n)
        hits = 0
        costs: List[float] = []
        for s in SEEDS:
            _, _, feasible, true_cost = run_ga_on_instance(
                inst, seed=s, time_budget_s=t_budget, max_vehicles=inst.get("K")
            )
            hit = feasible and abs(true_cost - opt) <= 1e-6
            hits += int(hit)
            costs.append(true_cost)
            detail_rows.append(
                {
                    "instance": inst["name"],
                    "n": n,
                    "optimum": opt,
                    "seed": s,
                    "ga_cost": round(true_cost, 2),
                    "feasible": feasible,
                    "hit_optimum": hit,
                }
            )

        summary_rows.append(
            {
                "instance": inst["name"],
                "n": n,
                "optimum": opt,
                "exact_hits": f"{hits}/{len(SEEDS)}",
                "best": round(min(costs), 2),
                "mean": round(statistics.mean(costs), 2),
                "std": round(statistics.stdev(costs), 2) if len(costs) > 1 else 0.0,
            }
        )
        print(f"  {inst['name']}: optimum={opt}, GA hit optimum: {hits}/{len(SEEDS)}", flush=True)

    write_csv(
        results_dir / "ga_tiny_runs.csv",
        ["instance", "n", "optimum", "seed", "ga_cost", "feasible", "hit_optimum"],
        detail_rows,
    )
    write_csv(
        results_dir / "ga_tiny_summary.csv",
        ["instance", "n", "optimum", "exact_hits", "best", "mean", "std"],
        summary_rows,
    )


def main() -> None:
    results_dir = Path(RESULTS_DIR)
    run_benchmarks_and_medidrone(results_dir)
    run_tiny(results_dir)
    print(f"Completed GA experiments. Outputs saved to {results_dir}")


if __name__ == "__main__":
    main()